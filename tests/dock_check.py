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
    for _ in range(4):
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


def simulated_date(day):
    # Only on the disposable emulator. Leave app settings and the production schedule intact.
    assert shell('getprop','ro.kernel.qemu')=='1'
    shell('settings','put','global','auto_time','0')
    adb('root')
    adb('wait-for-device')
    try:
        for spec in (['date','-u',day[4:]+'0700'+day[:4]+'.00'],
                     ['date','-u','-s',day[4:]+'0700'+day[:4]+'.00']):
            subprocess.run(['adb','shell',*spec],timeout=12)
            if day==shell("date","-u","+%Y%m%d"):
                print('AVD calendar',day,flush=True)
                return
        raise RuntimeError("Could not change the test calendar")
    finally:
        adb('unroot')
        adb('wait-for-device')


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
    time.sleep(.84)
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
adb('install', '-r', 'Podium-Air-v2.4.1.apk', timeout=90)
shell('monkey', '-p', PACKAGE, '-c', 'android.intent.category.LAUNCHER', '1')
time.sleep(8)
snapshot("fresh")
pid = shell('pidof', PACKAGE).split()[0]
for pass_number in range(7):
    nodes = tree()
    print([(n.get("class","").split(".")[-1], n.get("text") or n.get("content-desc"), n["bounds"]) for n in nodes if n.get("text") or n.get("content-desc") or n.get("class")=="android.widget.EditText"][-14:], flush=True)
    snapshot('screen-' + str(pass_number))
    dismiss = find(nodes, 'Don’t allow', "Don't allow", 'Not now', 'No thanks', 'Later', 'Maybe later')
    edit = next((n for n in nodes if n.get('class') == 'android.widget.EditText'), None)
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

capture_dock("2.4.1")
shell("am","force-stop",PACKAGE)
simulated_date("20270102")
cold_launch()
snapshot("test-date")
alive()
