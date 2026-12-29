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
    return subprocess.check_output(['adb', *map(str, args)], timeout=timeout)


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
# No writes to private application data, calendar changes or test-only app code.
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

def preview_tab(name,items):
    visible=[point(n) for n in items if (n.get('text','')==name or n.get('content-desc','')==name) and 135<point(n)[1]<962]
    if not visible: return None
    return (int(sum(p[0] for p in visible)/len(visible)),int(sum(p[1] for p in visible)/len(visible)))

def preview_positions(label):
    for _ in range(8):
        items=tree()
        home=preview_tab('Home',items)
        lib=preview_tab('Library',items)
        if home and lib and find(items,'Lens'):
            return home,lib
        shell('input','swipe',342,334,342,963,460)
        time.sleep(1.7)
    snapshot(label+'-missing')
    labels()
    raise AssertionError("Missing live glass preview")

def crop(img,pos):
    x,y=pos
    return img.crop((x-52,y-45,x+52,y+45))
def difference(a,b):
    return sum(1 for px in ImageChops.difference(a,b).getdata() if max(px)>17)
def hold(position,duration=4170):
    return subprocess.Popen(['adb','shell','input','swipe',*map(str,position+position),str(duration)])

def edge_sample(label,home,lib):
    # Park the curved edge on the two glyphs. Keep this sample separate
    # from screen recording to remove any encoder timing from the comparison.
    x,y=home
    end=x+round((lib[0]-x)/6)+12
    shell('input','tap',x,y)
    time.sleep(1.25)
    shell('input','touchscreen','motionevent','DOWN',x,y)
    try:
        for tx in (x+15,x+31,end):
            shell('input','touchscreen','motionevent','MOVE',tx,y)
        time.sleep(2)
        img=shot(label+'-between')
        return img.crop((x-24,y-39,x+111,y+12))
    finally:
        shell('input','touchscreen','motionevent','UP',end,y)
        time.sleep(1.4)
def pair(label,film=False):
    home,lib=preview_positions(label)
    print('CHECK',label,'live preview positions',home,lib,flush=True)
    shell('input','tap',*home)
    time.sleep(1.6)
    done=record("glass-over-colour",17) if film else None
    try:
        resting=crop(shot(label+'-rest'),home)
        finger=hold(home)
        time.sleep(2.55)
        held=crop(shot(label+'-hold'),home)
        assert finger.wait(timeout=9)==0
        time.sleep(1.6)
        settled=crop(shot(label+'-settle'),home)
        print("CHECK",label,"lift",difference(resting,held),"release",difference(resting,settled),flush=True)
        if film:
            drag=subprocess.Popen(['adb','shell','input','swipe',*map(str,home+lib),'2300'])
            time.sleep(1.18)
            snapshot(label+'-drag')
            assert drag.wait(timeout=10)==0
            time.sleep(1.55)
            shell('input','swipe',*lib,*home,2100)
            time.sleep(1.2)
    finally:
        if done: done()
    edge=edge_sample(label,home,lib)
    alive()
    assert difference(resting,settled)<70, "Lens did not settle back to rest"
    return resting,held,edge

def toggle(label,name):
    item=seek(name,label,910)
    snapshot(label+'-setting')
    tap(item)
    snapshot(label+'-changed')
    # Fully reset list position. This gives each layer the same local coordinates.
    for _ in range(4):
        shell('input','swipe',110,345,110,945,480)
        time.sleep(1.25)
    time.sleep(.7)

adb('install','-r','Podium-Air-v2.4.4.apk',timeout=100)
cold_launch()
time.sleep(6.1)
snapshot("fresh")
onboard()
assert 'versionName=2.4.4' in shell('dumpsys','package',PACKAGE)
print('CHECK fresh guest profile',flush=True)
category('Liquid Glass','original')
tap(seek('Lens','lens'))
time.sleep(1.2)
a,b,ab=pair('01-stack',True)
toggle('02-bar','Refract the dock')
c,d,cd=pair('02-page')
toggle('03-back','Refract the dock')
toggle('04-glyphs','Refract tab icons')
e,f,ef=pair('03-sharp')
toggle('05-restore','Refract tab icons')
g,h,gh=pair('04-restored')
print('CHECK differences between pressed frames, dock / glyphs / restored',
      difference(b,d),difference(b,f),difference(b,h),flush=True)
print('CHECK differences at the curved edge, dock / glyphs / restored',
      difference(ab,cd),difference(ab,ef),difference(ab,gh),flush=True)
assert all(difference(r,t)>340 for r,t in ((a,b),(c,d),(e,f),(g,h))), "Live preview failed to lift"
assert difference(b,d)>120, "Switching off the dock layer did not change the held lens"
assert difference(ab,ef)>35, "Switching off the glyph layer did not change the curved edge over the icons"
assert difference(ab,gh)<difference(ab,ef), "Restored edge did not match"
assert difference(b,h)<difference(b,d), "Restoring the layer did not restore the material"
print('CHECK Independent dock and icon refraction in the live preview passed',flush=True)
