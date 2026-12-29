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


def capture_dock(version):
    alive()
    snapshot(version+'-home')
    home = point(find(nodes, 'Home'))
    library = point(find(nodes, 'Library'))
    assert home != library and min(home[1], library[1]) > 800
    finish=record('dock-'+version,14)
    shell('input','tap',*library)
    time.sleep(3)
    snapshot(version+'-library')
    drag=subprocess.Popen(['adb','shell','input','swipe',*map(str,library),*map(str,home),'1750'])
    time.sleep(.87)
    snapshot(version+'-drag')
    assert drag.wait(timeout=18)==0
    time.sleep(2)
    shell('input','swipe',260,957,260,327,530)
    time.sleep(1.6)
    shell('input','swipe',260,357,260,1020,610)
    finish()
    time.sleep(1)
    snapshot(version+'-landed')
    alive()
    print('Tab centres',home,library,'completed on',version,flush=True)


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
if sys.argv[1]=='baseline':
    adb('install','-r','Podium-Air-v2.4.1.apk',timeout=100)
    cold_launch()
    time.sleep(5)
    snapshot("fresh")
    onboard()
    assert 'versionName=2.4.1' in shell('dumpsys','package',PACKAGE)
    capture_dock('2.4.1')
    shell('am','force-stop',PACKAGE)
    adb('install','-r','Podium-Air-v2.4.2.apk',timeout=100)
    cold_launch()
    time.sleep(5)
    alive()
    assert 'versionName=2.4.2' in shell('dumpsys','package',PACKAGE)
    snapshot('before-install')
    shell('am','force-stop',PACKAGE)
    print('CHECK Original version captured, 2.4.2 installed',flush=True)
    sys.exit(0)

assert sys.argv[1]=='preview'
assert 'versionName=2.4.2' in shell('dumpsys','package',PACKAGE)
adb('install','-r','Podium-Air-v2.4.1-preview.apk',timeout=100)
cold_launch()
time.sleep(1.6)
snapshot("01-hint")
time.sleep(7)
nodes=labels()
assert find(nodes,'Home') and find(nodes,'Library'), 'Upgrade lost onboarding state'
assert 'versionName=2.4.1-preview' in shell('dumpsys','package',PACKAGE)
print('CHECK Signed in-place upgrade passed',flush=True)
capture_dock('preview')
# Capture the lens during a physical drag independently of the final tab state.
def area(name,rect):
    with Image.open(out/(name+'.png')) as im:
        return im.convert('RGB').crop(rect)
def delta(a,b,threshold=24):
    p=ImageChops.difference(a,b)
    return sum(1 for r,g,b in p.getdata() if max(r,g,b)>threshold)
for ver in ['2.4.1','preview']:
    roi=(15,1036,525,1167)
    count=delta(area(ver+'-library',roi),area(ver+'-drag',roi))
    print('CHECK dock difference during drag',ver,count,flush=True)

def logo(nodes):
    return next((n for n in nodes if 'open new year preview' in n.get('content-desc','').lower()),None)

def artwork(name):
    crop=area(name,(60,200,480,620))
    n=sum(1 for r,g,b in crop.getdata() if r>115 and r-b>60 and g>58)
    print("CHECK gold surface",name,n,flush=True)
    return crop,n

mark=logo(labels())
if mark is None:
    shell('am','force-stop',PACKAGE)
    cold_launch()
    time.sleep(4.2)
    mark=logo(labels())
assert mark, 'Missing one-tap logo'
print('CHECK Home logo',mark['bounds'],shell('date'),flush=True)
snapshot("02-home")
finish=record('new-year',22)
try:
    shell('input','tap',*point(mark))
    time.sleep(1.25)
    snapshot('03-opening')
    time.sleep(7.1)
    snapshot('04-record')
    finger=subprocess.Popen(['adb','shell','input','swipe','115','436','394','273','1320'])
    time.sleep(.83)
    snapshot('05-spin')
    assert finger.wait(timeout=15)==0
    time.sleep(4.1)
    snapshot('06-settled')
    time.sleep(3)
    snapshot('07-preview')
finally:
    finish()
alive()
a,n=artwork('04-record')
b,m=artwork('06-settled')
c,k=artwork('07-preview')
changed=max(delta(a,b,12),delta(b,c,12))
print('CHECK scene changes',changed,flush=True)
assert max(n,m)>16000 and k>16000 and changed>7000, "Record missing or static"
img=area('07-preview',(0,0,540,1200))
def gold(x,y):
    r,g,b=img.getpixel((x,y))
    return r>168 and g>117 and r-b>42
rows=[y for y in range(820,1110) if all(gold(x,y) for x in (95,130,410,445))]
assert len(rows)>35,'No visible preview button'
shell('input','tap',270,rows[len(rows)//2])
time.sleep(3)
snapshot('08-closed')
alive()
home=labels()
assert logo(home) and find(home,'Home')
shell('input','tap',*point(logo(home)))
time.sleep(10.5)
snapshot('09-replay')
assert artwork('09-replay')[1]>16000
shell('input','keyevent','KEYCODE_BACK')
time.sleep(3)
alive()
snapshot('10-return')
assert logo(labels()) is not None
print('CHECK One-tap, moving gold, close, replay, back and return to Home passed',flush=True)
