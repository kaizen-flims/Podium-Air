"""Smoke test on a new, offline AVD, with the signed universal APK."""
from pathlib import Path
import re
import subprocess
import time
import xml.etree.ElementTree as ET

PACKAGE = 'com.podium.air'
out = Path('preview')
out.mkdir(exist_ok=True)


def adb(*args, timeout=25):
    try:
        return subprocess.check_output(['adb', *map(str, args)], timeout=timeout)
    except subprocess.CalledProcessError:
        if args[:2] != ('exec-out','screencap'): raise
        subprocess.run(['adb','wait-for-device'],timeout=25,check=True)
        time.sleep(1)
        return subprocess.check_output(['adb', *map(str, args)],timeout=timeout)


def shell(*args):
    return adb('shell', *args).decode().strip()


def snapshot(name):
    (out / (name + '.png')).write_bytes(adb('exec-out', 'screencap', '-p'))


def tree():
    for _ in range(6):
        shell('rm', '-f', '/sdcard/ui-check.xml')
        shell('uiautomator', 'dump', '/sdcard/ui-check.xml')
        try:
            document = ET.fromstring(adb('exec-out', 'cat', '/sdcard/ui-check.xml'))
            return [n.attrib for n in document.iter('node')]
        except (ET.ParseError, subprocess.CalledProcessError):
            time.sleep(1)
    raise RuntimeError('No accessible hierarchy returned by the emulator')


def point(node):
    x, y, r, b = map(int, re.findall(r'-?\d+', node['bounds']))
    return (x+r)//2, (y+b)//2


def find(nodes, *labels):
    names = {x.casefold() for x in labels}
    return next((n for n in sorted(nodes, key=lambda item: point(item)[1], reverse=True) if any(n.get(k, '').strip().casefold() in names
                 for k in ('text', 'content-desc'))), None)


def tap(node):
    assert node is not None
    shell('input', 'tap', *point(node))
    time.sleep(2.1)


def alive():
    assert shell('pidof', PACKAGE).split()[0] == pid, 'Process restarted'
    assert PACKAGE in shell('dumpsys', 'window', 'windows').split('mCurrentFocus=', 1)[-1].splitlines()[0] or \
        PACKAGE in next((l for l in shell('dumpsys', 'activity', 'activities').splitlines()
                        if 'mResumedActivity' in l or 'topResumedActivity' in l), ''), 'App not foreground'



def record(name, seconds):
    target = "/sdcard/" + name + ".mp4"
    proc = subprocess.Popen(["adb","shell","screenrecord","--bit-rate","5400000",
                             "--time-limit",str(seconds),target])
    start = time.monotonic()
    time.sleep(1.1)
    def finish():
        time.sleep(max(0, seconds+1-(time.monotonic()-start)))
        try:
            proc.wait(timeout=10)
            subprocess.run(["adb","pull",target,str(out/(name+".mp4"))],timeout=20,check=True)
            print("Captured",name,(out/(name+".mp4")).stat().st_size,flush=True)
        except Exception as e:
            print("Recording needs review",repr(e),flush=True)
    return finish


def cold_launch():
    global pid
    component = shell("cmd", "package", "resolve-activity", "--brief", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER", PACKAGE).splitlines()[-1]
    assert component.startswith(PACKAGE+"/"),component
    print("CHECK launcher",component,flush=True)
    start = adb("shell", "am", "start", "-W", "-a","android.intent.action.MAIN","-c","android.intent.category.LAUNCHER","-n",component,timeout=65).decode()
    print(start,flush=True)
    time.sleep(4)
    pid=shell("pidof",PACKAGE).split()[0]

def capture_anr(label):
    snapshot(label)
    print("CHECK first launch response-time warning. Capturing process diagnostics",flush=True)
    logs=adb("logcat","-d","-v","brief","-s","ActivityManager:E","AndroidRuntime:E","ActivityTaskManager:W").decode(errors="replace")
    print(logs[-3600:],flush=True)
    print(shell("dumpsys","activity","lastanr")[:1400],flush=True)
    shell("am","force-stop",PACKAGE)
    time.sleep(4)
    cold_launch()

def labels():
    data=tree()
    print('Labels',[(n['text'] or n['content-desc'])[:55] for n in data
                     if n.get('text') or n.get('content-desc')][-18:],flush=True)
    return data

shell('svc', 'wifi', 'disable')
shell('svc', 'data', 'disable')
shell('input', 'keyevent', 'KEYCODE_WAKEUP')
shell('wm', 'dismiss-keyguard')
shell('settings', 'put', 'secure', 'show_ime_with_hard_keyboard', '0')
shell('settings', 'put', 'system', 'screen_off_timeout', '1800000')
shell('wm', 'size', '540x1200')
shell('wm', 'density', '240')
def onboard():
    global nodes
    for pass_number in range(13):
        nodes = tree()
        print([(n.get("class","").split(".")[-1], n.get("text") or n.get("content-desc"), n["bounds"]) for n in nodes if n.get("text") or n.get("content-desc") or n.get("class")=="android.widget.EditText"][-14:], flush=True)
        snapshot('screen-' + str(pass_number))
        dismiss = find(nodes, 'Don’t allow', "Don't allow", 'Not now', 'No thanks', 'Later', 'Maybe later')
        edit = next((n for n in nodes if n.get('class') == 'android.widget.EditText'), None)
        if find(nodes,'Wait') and find(nodes,'Close app'):
            if pass_number>=2:
                print(shell("dumpsys","activity","lastanr")[:1400],flush=True)
                raise RuntimeError("Repeated unresponsive launch")
            capture_anr("anr-launch-"+str(pass_number))
            continue
        if dismiss:
            tap(dismiss)
        elif find(nodes, 'Skip sign in'):
            tap(find(nodes, 'Skip sign in'))
        elif edit and find(nodes, 'Next'):
            tap(edit)
            shell('input', 'keyevent', 'KEYCODE_P')
            time.sleep(1)
            snapshot('named')
            named=tree()
            if not find(named,'Next'):
                shell('input', 'keyevent', 'KEYCODE_BACK')
                time.sleep(1.4)
                named=tree()
            tap(find(named, 'Next'))
            time.sleep(2)
        elif find(nodes, 'Home') and find(nodes, 'Library'):
            break
        else:
            time.sleep(1)
    else:
        raise RuntimeError('The initial navigation bar did not appear')

import sys
from PIL import Image, ImageChops

assert shell("getprop","ro.kernel.qemu")=="1", "Test requires a disposable AVD"

# All interactions below are gestures on the release-signed app on a new guest AVD.
# No writes to private application data, test-only app code or connections to live music services.
def launch_home():
    shell('am','force-stop',PACKAGE)
    cold_launch()
    time.sleep(5.2)
    nodes=labels()
    if find(nodes,'Close app') and find(nodes,'Wait'):
        tap(find(nodes,'Wait'))
        time.sleep(3)
        nodes=labels()
    alive()
    assert find(nodes,'Library') and find(nodes,'Home'), 'Expected onboarded guest'
    return nodes

def seek(text,prefix,bottom=927):
    for k in range(10):
        nodes=tree()
        row=find(nodes,text)
        if row and 134 < point(row)[1] < bottom:
            return row
        if row and point(row)[1] <= 134:
            shell('input','swipe',255,340,255,602,530)
        else:
            shell('input','swipe',255,896,255,591,650)
        time.sleep(1.1)
    snapshot(prefix+'-missing')
    labels()
    raise AssertionError('Missing visible '+text)

def category(title,prefix):
    shell('input','tap',482,231)
    time.sleep(2.7)
    snapshot(prefix+'-settings')
    nodes=labels()
    if not find(nodes,'Search settings') and find(nodes,'Settings') and not find(nodes,'Account & integrations'):
        tap(find(nodes,'Settings'))
    tap(seek(title,prefix))
    time.sleep(.8)
    snapshot(prefix+'-opened')

def set_light():
    category('Appearance','e-appearance')
    tap(seek('Light','e-light'))
    time.sleep(1.8)
    snapshot('e-appearance-light')

def shot(name):
    snapshot(name)
    p=Image.open(out/(name+'.png')).convert('RGB')
    assert p.size==(540,1200)
    return p

import json
from PIL import Image
def require_row(label,loops=5):
    for i in range(loops):
        entries=tree()
        node=find(entries,label)
        if node: return node
        time.sleep(1)
    labels()
    snapshot('missing-'+label.replace(' ','-'))
    raise RuntimeError('Missing '+label)
def install_new(upgrade):
    if upgrade: assert 'versionName=2.4.7' in shell('dumpsys','package',PACKAGE)
    adb('install','-r','Podium-Air-v2.4.8.apk',timeout=110)
    assert 'versionName=2.4.8' in shell('dumpsys','package',PACKAGE)
    print('CHECK 2.4.8 installed', 'over 2.4.7' if upgrade else 'fresh',flush=True)
    cold_launch()
    time.sleep(5)
    snapshot("candidate-launch")
    if not upgrade: onboard()
    require_row("Library")
    alive()
def scene(prefix,recording=True,consume=16):
    # One real tap on the same public title artwork. Wait for the animation
    # using fixed sampling points, independent of accessibility idling.
    snapshot(prefix+'-home')
    print('CHECK one Home tap',prefix,flush=True)
    done=record(prefix+'-show',consume+3) if recording else None
    try:
        time.sleep(3.55 if recording else .4)
        shell('input','tap',55,231)
        start=time.monotonic()
        for instant,what in [(1.72,'fireworks'),(3.91,'enter'),(5.1,'fade'),(7.2,'record'),(10.2,'turned')]:
            time.sleep(max(0,instant-(time.monotonic()-start)))
            snapshot(prefix+'-'+what)
    finally:
        if done: done()
    alive()
    items=labels()
    assert find(items,'Close Founder’s Edition'),"One logo tap failed"
    assert find(items,'Instagram Story'),"Story control missing"
    for t in ['December to Forever','Choose audio files','Happy new year','End of Beginning','Djo','Last Christmas','Snowman','Play from the beginning']:
        assert not find(items,t),"Playlist UI leaked on the record: "+t
    assert all('PLU0I09Udd19A' not in (n.get('text','')+n.get('content-desc','')) for n in items)
    print('CHECK no playlist panel, song list, picker or URLs',flush=True)
    # Release R8 removes Log.i. Check actual gold pixels, highlights, movement
    # and the accessible 3D control so a flat fallback can't pass the assertion.
    assert find(items,'Spin the gold record'),"3D surface missing"
    still=shot(prefix+'-settled').crop((40,190,500,606))
    gold=sum(1 for r,g,b in still.getdata() if r>118 and g>55 and r-b>60)
    time.sleep(1.2)
    later=shot(prefix+'-later').crop((40,190,500,606))
    moving=sum(1 for px in ImageChops.difference(still,later).getdata() if max(px)>20)
    print('CHECK visible gold pixels and changed pixels',gold,moving,flush=True)
    assert gold>24000,"3D record missing or not fully lit"
    if prefix=='reduced':assert moving<100
    else:assert moving>2000,"No automatic movement"
    print('CHECK GL scene visible and controls present',prefix,flush=True)
    return items

def close_founder():
    tap(require_row('Close Founder’s Edition'))
    time.sleep(1.2)
    alive()
def back_to_disc():
    tap(require_row('Back to record'))
    require_row('Instagram Story')
RECEIVER="com.instagram.android"

def received(ext):
    name="story."+ext
    for _ in range(150 if ext=='mp4' else 15):
        result=subprocess.run(["adb","shell","run-as",RECEIVER,"ls","files/"+name],capture_output=True,timeout=10)
        if result.returncode==0:
            break
        time.sleep(2)
    else:
        labels()
        raise AssertionError("Receiver did not obtain "+name)
    dest=out/("live-"+name)
    with dest.open("wb") as f:
        subprocess.run(["adb","exec-out","run-as",RECEIVER,"cat","files/"+name],stdout=f,timeout=60,check=True)
    print("CHECK read granted to offline receiver",name,dest.stat().st_size,flush=True)
    snapshot("received-"+ext)
    shell("input","keyevent","KEYCODE_BACK")
    time.sleep(1)
    require_row("Back to record")
    return str(dest)

def no_gallery():
    for folder in ["Pictures","Movies"]:
        found=shell("if [ -d /sdcard/"+folder+" ]; then find /sdcard/"+folder+" -name 'PodiumAir-2027-*'; fi")
        assert not found,found
    print("CHECK no gallery copies",flush=True)

def stories(prefix,video):
    tap(require_row("Instagram Story"))
    require_row("Share image to Story",10)
    snapshot(prefix+"-panel")
    assert not any("preview" in (n.get("text","")+" "+n.get("content-desc","")).lower() for n in labels())
    tap(require_row("Share image to Story"))
    dest=received("png")
    pic=Image.open(dest)
    pic.load()
    assert pic.size==(1080,1920)
    print("CHECK PNG 1080x1920",flush=True)
    if video:
        tap(require_row("Share 10s video to Story"))
        dest=received("mp4")
        streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",dest]))["streams"]
        assert len(streams)==1
        v=streams[0]
        print("CHECK shared video",v["codec_name"],v["width"],v["height"],v["nb_frames"],v["duration"],flush=True)
        assert v["codec_name"]=="h264" and v["width"]==1080 and v["height"]==1920 and int(v["nb_frames"])==300
        assert abs(float(v["duration"])-10)<.08
        # Inspect encoded frames, including the final frame in the loop.
        subprocess.run(["ffmpeg","-v","error","-i",dest,"-vf",
            "select=eq(n\\,0)+eq(n\\,149)+eq(n\\,299)","-fps_mode","passthrough",
            str(out/"dedication-%d.png")],check=True)
        frames=[Image.open(out/("dedication-%d.png"%i)).convert("L") for i in range(1,4)]
        for frame in frames:
            for y0,y1 in [(250,309),(310,442),(1290,1364),(1366,1432),(1440,1510),(1520,1606),(1610,1662)]:
                band=frame.crop((50,y0,1030,y1))
                assert sum(band.histogram()[140:])>500,("Unreadable line",y0)
            for box in [(0,0,1080,440),(0,1240,1080,1920)]:
                diff=ImageChops.difference(frame.crop(box),frames[0].crop(box))
                assert sum(diff.histogram()[50:])<2000,("Moving text",box)
        print("CHECK greeting, dedication, signature and founder credit across the video",flush=True)
    no_gallery()
    adb("uninstall",RECEIVER)
    time.sleep(1.5)
    tap(require_row("Share image to Story"))
    time.sleep(1)
    snapshot("no-instagram-chooser")
    activities=shell("dumpsys","activity","activities")
    assert "ChooserActivity" in activities or "IntentResolver" in activities or "com.android.intentresolver" in activities,activities[:800]
    print("CHECK system share sheet fallback",flush=True)
    shell("input","keyevent","KEYCODE_BACK")
    time.sleep(1.5)
    no_gallery()
    back_to_disc()

def mascot(name,static=False):
    items=labels()
    assert find(items,'Tap me!')
    crop=(12,97,333,285)
    finish=None if static else record(name,8)
    try:
        images=[]
        start=time.monotonic()
        for index,instant in enumerate([0.,.38,.77,1.15,1.55,2.13,2.87,3.38,3.82,4.37] if not static else [0.,1.05,2.12]):
            time.sleep(max(0,instant-(time.monotonic()-start)))
            images.append(shot(name+'-'+str(index)).crop(crop))
    finally:
        if finish:finish()
    def count(image,box):
        return sum(max(v)>25 for v in ImageChops.difference(images[0],image).crop(box).getdata())
    face=max(count(im,(5,57,91,175)) for im in images[1:])
    sky=max(count(im,(73,9,185,133)) for im in images[1:])
    print('CHECK character motion',name,face,sky,flush=True)
    if static: assert face<38 and sky<38, 'Reduce animation ignored'
    else: assert face>280 and sky>140, 'No visible Home show'

def clock_test(unix):
    assert shell('getprop','ro.kernel.qemu')=='1' and shell('getprop','ro.build.type')!='user'
    print("CHECK disposable emulator time fixture",unix,flush=True)
    shell('settings','put','global','auto_time','0')
    def close():return abs(int(shell("date","+%s"))-unix)<1500
    if not close():
        subprocess.run(['adb','shell','cmd','alarm','set-time',str(unix*1000)],timeout=12)
        time.sleep(1)
    if not close():
        # Only the disposable, offline Android Studio test emulator. Use its
        # supported userdebug clock control if the AlarmManager call is absent.
        subprocess.run(['adb','root'],timeout=20)
        adb('wait-for-device',timeout=30)
        shell('date','-u','@'+str(unix))
        subprocess.run(['adb','unroot'],timeout=20)
        adb('wait-for-device',timeout=30)
    print("CHECK fixture date",shell("date"),flush=True)
    assert close(),'Test device clock fixture unavailable'


def number(nodes):
    text=' '.join(n.get('text','') for n in nodes)
    m=re.search(r'NO\.\s*(\d{4} \d{4} \d{4})',text)
    return m[1] if m else None
clock_test(1798785000)
if sys.argv[1]=="prepare":
    adb("install","-r","Podium-Air-v2.4.7.apk",timeout=110)
    cold_launch()
    time.sleep(6)
    onboard()
    shell("am","force-stop",PACKAGE)
    subprocess.run(["bash","tests/story-receiver/install.sh"],check=True,timeout=120)
    print("CHECK previous version onboarded and receiver installed",flush=True)
    sys.exit(0)
install_new(True)
items=scene("active",False)
assert not any("preview" in n.get("text","").lower() for n in items)
errors=[]
if not (find(items,'Use Champagne Gold') or find(items,'Restore my colours')): errors.append('No reward')
serial=number(items)
print('CHECK numbered collectible present',serial is not None,flush=True)
if not serial:errors.append('No serial')
try: stories('live',True)
except Exception as exc:
    print("CHECK export exception",repr(exc),flush=True)
    snapshot('export-exception')
    errors.append('export')
    if find(tree(),'Back to record'):back_to_disc()
close_founder()
snapshot('active-after-close')
shell('am','force-stop',PACKAGE)
clock_test(1799450000)
launch_home()
snapshot('expired-home')
post=tree()
if find(post,'Tap me!'):errors.append('Expired hint')
category('Appearance','expired')
tap(seek('Founder’s Edition ’27','reward'))
time.sleep(10)
snapshot('expired-owned')
after=labels()
if not find(after,'Instagram Story'): errors.append('Permanent reward')
if number(after)!=serial: errors.append('Serial changed')
print("CHECK same serial after event",number(after)==serial and serial is not None,flush=True)
print('CHECK active session and expiry completed',errors,flush=True)
assert not errors,errors
