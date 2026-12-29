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

def set_blue():
    category('Liquid Glass','a-editor')
    custom=seek('Custom selected icon','a-toggle',800)
    snapshot('a-toggle')
    tap(custom)
    swatch=seek('Selected icon colour #2680FF','a-blue')
    tap(swatch)
    snapshot('a-blue')

def reset_accent():
    category('Liquid Glass','b-editor')
    custom=seek('Custom selected icon','b-toggle',797)
    snapshot('b-toggle')
    tap(custom)
    snapshot('b-auto')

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

def counts(p):
    pix=list(p.crop((16,1050,524,1164)).getdata())
    red=sum(1 for r,g,b in pix if r>165 and r>g+96 and r>b+88)
    blue=sum(1 for r,g,b in pix if b>185 and b>r+95 and b>g+50)
    return red,blue

def ink(im,loc,dark):
    x,y=loc
    crop=im.crop((x-23,1065,x+23,1123))
    return sum(1 for pixel in crop.getdata() if (min(pixel)>237 if dark else max(pixel)<18))

def delta(im1,im2):
    return sum(1 for p in ImageChops.difference(im1,im2).crop((16,1032,525,1170)).getdata() if max(p)>14)


def change_motion(label):
    category('Appearance',label)
    tap(seek("Reduce animation",label+'-row'))
    snapshot(label+'-changed')
    alive()

def overhang(before,held):
    # At a fixed 540x1200 and 240dpi the Library tab occupies
    # x 315..411 and y 1066..1149. The tab's built-in pressed highlight
    # stays clipped there even with reduced motion. Glass lifts past it.
    diff=ImageChops.difference(before,held)
    diff.paste((0,0,0),(315,1066,412,1150))
    return sum(1 for p in diff.crop((16,1032,525,1170)).getdata() if max(p)>14)

def compare_hold(label):
    nodes=launch_home()
    x,y=point(find(nodes,'Library'))
    shell('input','tap',x,y)
    time.sleep(2.5)
    initial=shot(label+"-library")
    finger=subprocess.Popen(['adb','shell','input','swipe',str(x),str(y),str(x),str(y),'3850'])
    time.sleep(2.1)
    held=shot(label+"-held")
    assert finger.wait(timeout=12)==0
    time.sleep(1.7)
    settled=shot(label+"-settled")
    print("CHECK",label,"red,blue",counts(initial),"pressed",delta(initial,held),"outside the original shape",overhang(initial,held),"settled",delta(initial,settled),flush=True)
    alive()
    return counts(initial),overhang(initial,held),delta(initial,settled)

adb('install','-r','Podium-Air-v2.4.4.apk',timeout=105)
cold_launch()
time.sleep(6)
snapshot('fresh')
onboard()
assert 'versionName=2.4.4' in shell('dumpsys','package',PACKAGE)
change_motion('01-reduce')
r,off,off_end=compare_hold('02-reduced')
launch_home()
change_motion('03-restore')
s,on,on_end=compare_hold('04-normal')
launch_home()
category('Liquid Glass','05-editor')
tap(seek('Custom inactive icons','05-inactive',800))
tap(seek('Inactive icon colour #2680FF','05-blue',935))
snapshot('05-picker')
t,col,col_end=compare_hold('06-inactive')
assert off<20 and on>390 and col>390, 'Check motion on a stationary press with and without Reduce animation'
assert max(off_end,on_end,col_end)<120, 'Pressed material did not settle back to grey'
assert min(r[0],s[0],t[0])>250 and t[1]>350 and max(r[1],s[1])<35, 'Inactive colour should not affect selected red'
print('CHECK Reduce animation on and off, reactivation, independent inactive colour and press release passed',flush=True)
