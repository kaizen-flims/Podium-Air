"""Smoke test on a new, offline AVD, with the isolated benchmark build."""
from pathlib import Path
import re
import subprocess
import time
import xml.etree.ElementTree as ET

PACKAGE = 'com.podium.air.benchmark'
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
# Uses an isolated benchmark package with a simulated metadata source.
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
    if upgrade: assert 'versionName=2.4.4' in shell('dumpsys','package',PACKAGE)
    adb('install','-r','probe.apk',timeout=110)
    assert 'versionName=2.4.6' in shell('dumpsys','package',PACKAGE)
    print('CHECK 2.4.6 benchmark installed', 'over 2.4.4' if upgrade else 'fresh',flush=True)
    cold_launch()
    time.sleep(5)
    snapshot("candidate-launch")
    if not upgrade: onboard()
    require_row("Library")
    alive()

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

def silent_files(files):
    # Zeroes with test tags only. No recording, music sample, download or network.
    for index,(title,performer) in enumerate(files):
        filename='local-silence-'+str(index+len(files)*10)+'.m4a'
        subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','anullsrc=r=44100:cl=stereo',
            '-t','120','-c:a','aac','-b:a','96k','-metadata','title='+title,'-metadata','artist='+performer,
            '-metadata','album=Test silence',filename],check=True)
        path='/sdcard/Music/'+filename
        adb('push',filename,path)
        shell('am','broadcast','-a','android.intent.action.MEDIA_SCANNER_SCAN_FILE','-d','file://'+path)
    time.sleep(4)
    shell('pm','grant',PACKAGE,'android.permission.READ_MEDIA_AUDIO')
    print("CHECK silent test metadata",shell('content','query','--uri','content://media/external/audio/media','--projection','title:artist')[:400],flush=True)


clock_test(1798785000)
install_new(False)
silent_files([('Happy new year','ABBA World Revival'),('Snowman','Sia'),('End of Beginning','Djo'),('Last Christmas','Wham!')])
launch_home()
tap(require_row('Library'))
tap(require_row('Local music'))
time.sleep(1.3)
snapshot('local-silent-files')
album=labels()
shuffle=find(album,'Shuffle','Shuffle play')
if shuffle:
    tap(shuffle)
    print("CHECK enabled shuffle on the four silent files",flush=True)
    snapshot('shuffle-on')
for i in range(3):
    rows=tree()
    if find(rows,'Local music') and find(rows,'Home'):break
    if find(rows,'Tap me!'):break
    shell('input','keyevent','KEYCODE_BACK')
    time.sleep(1.6)
if find(tree(),'Home'): tap(require_row('Home'))
if not find(tree(),'Tap me!'): launch_home()

def check_media(title):
    start=time.monotonic()
    while time.monotonic()-start < 18:
        state=shell('dumpsys','media_session')
        lines=[x.strip() for x in state.splitlines() if 'metadata:' in x or 'PlaybackState {' in x or 'description=' in x]
        if any(title in l for l in lines) and any('state=PLAYING' in l or 'state=3' in l for l in lines):
            print('CHECK simulated media page',title,'playing',round(time.monotonic()-start,2),flush=True)
            return
        time.sleep(.55)
    print("CHECK last state",lines[:10],flush=True)
    raise AssertionError(title)
def check_set(titles):
    before=time.monotonic()
    shell('input','tap',55,231)
    check_media(titles[0])
    print('CHECK opener after tap seconds',round(time.monotonic()-before,3),flush=True)
    time.sleep(10)
    entries=labels()
    assert find(entries,'Instagram Story') and not find(entries,'December to Forever')
    assert not any(find(entries,x) for x in titles)
    for title in titles[1:]:
        shell('cmd','media_session','dispatch','next')
        check_media(title)
    tap(require_row('Close Founder’s Edition'))
four=['End of Beginning','Happy new year','Last Christmas','Snowman']
check_set(four)
silent_files([('Extra fixture','Test')])
check_set(four+['Extra fixture'])
print('CHECK reshuffle isolation, complete order and new entry picked up on next tap passed',flush=True)
