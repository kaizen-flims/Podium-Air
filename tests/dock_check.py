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
    shell("monkey","-p",PACKAGE,"-c","android.intent.category.LAUNCHER","1")
    time.sleep(3)
    pid=shell("pidof",PACKAGE).split()[0]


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
            print("CHECK Original APK showed a slow-start prompt, waiting",flush=True)
            tap(find(nodes,'Wait'))
            time.sleep(6)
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

def capture(mode,nodes):
    home=point(find(nodes,'Home'))
    library=point(find(nodes,'Library'))
    assert min(home[1],library[1])>800
    start=shot(mode+'-home')
    finish=record('dock-'+mode,14)
    try:
        shell('input','tap',*library)
        time.sleep(2.3)
        resting=shot(mode+'-resting')
        # A stationary finger must lift the glass before a drag exceeds slop.
        x,y=library
        finger=subprocess.Popen(['adb','shell','input','swipe',str(x),str(y),str(x),str(y),'1750'])
        time.sleep(.94)
        held=shot(mode+'-held')
        assert finger.wait(timeout=10)==0
        time.sleep(1.55)
        released=shot(mode+'-released')
        drag=subprocess.Popen(['adb','shell','input','swipe',*map(str,library),*map(str,home),'1890'])
        time.sleep(.95)
        moving=shot(mode+'-drag')
        assert drag.wait(timeout=10)==0
        time.sleep(2)
        landed=shot(mode+'-landed')
    finally:
        finish()
    alive()
    info=dict(mode=mode,red=counts(resting)[0],burgundy=counts(landed)[0],ink=ink(resting,home,mode!='light'),
              hold=delta(resting,held),drag=delta(resting,moving),settle=delta(resting,released))
    print("CHECK",info,flush=True)
    return info

if sys.argv[1]=='baseline':
    adb('install','-r','Podium-Air-v2.4.3.apk',timeout=100)
    cold_launch()
    time.sleep(6)
    snapshot("fresh")
    onboard()
    assert 'versionName=2.4.3' in shell('dumpsys','package',PACKAGE)
    capture("original",nodes)
    launch_home()
    category('Appearance','a-appearance')
    before=tree()
    reduce=find(before,'Reduce animation')
    if reduce:
        print('CHECK Reduce animation setting visible',reduce['bounds'],flush=True)
    snapshot('a-animation')
    launch_home()
    try:
        set_blue()
    except Exception as e:
        print('CHECK Picker navigation needs review',str(e),flush=True)
        snapshot('a-picker-review')
    launch_home()
    previous=counts(shot('a-before-upgrade'))
    print('CHECK 2.4.3 before update red and blue',previous,flush=True)
    shell('am','force-stop',PACKAGE)
    sys.exit(0)

assert 'versionName=2.4.3' in shell('dumpsys','package',PACKAGE)
adb('install','-r','Podium-Air-v2.4.4.apk',timeout=105)
launch_home()
assert 'versionName=2.4.4' in shell('dumpsys','package',PACKAGE)
print('CHECK signed 2.4.3 upgrade and retained guest profile',flush=True)
previous=counts(Image.open(out/'a-before-upgrade.png').convert('RGB'))
after=counts(shot('b-after-upgrade'))
print('CHECK 2.4.4 after update red and blue',after,flush=True)
if max(previous+after)>55 and previous[1]>55:
    reset_accent()
elif (out/'a-toggle.png').exists():
    reset_accent()
nodes=launch_home()
d=capture('dark',nodes)
launch_home()
set_light()
nodes=launch_home()
l=capture('light',nodes)
# ASSERT AFTER BOTH RECORDINGS. Check paint on the actual dock, not just the UI tree.
for data in (d,l):
    assert min(data['red'],data['burgundy'])>65, 'Expected default selected red glyph'
    assert data['ink']>150, 'Wrong inactive glyph ink for '+data['mode']
    assert data['drag']>800, 'No visible lens movement'
    assert data['hold']>390, 'No visible selection lift on down'
    assert data['settle']<data['hold']*.7, 'Tint did not return at rest'
assert previous[1]>60 and after[1]>60, 'Custom selected blue must persist'
print('CHECK custom colour upgrade, default red, theme contrast, touch and release passed',flush=True)
