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
adb('install', '-r', 'Podium-Air-v2.4.2.apk', timeout=90)
shell('monkey', '-p', PACKAGE, '-c', 'android.intent.category.LAUNCHER', '1')
time.sleep(8)
snapshot("fresh")
pid = shell('pidof', PACKAGE).split()[0]
def onboard():
    global nodes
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

onboard()

snapshot('previous-install')
shell('am','force-stop',PACKAGE)
adb('install','-r','Podium-Air-v2.4.3.apk',timeout=90)
cold_launch()
time.sleep(5)
nodes=labels()
assert find(nodes,'Home') and find(nodes,'Library'), 'Upgrade lost onboarding state'
assert 'versionName=2.4.3' in shell('dumpsys','package',PACKAGE)
print("Production signing and in-place upgrade from 2.4.2 passed",flush=True)
capture_dock("2.4.3")

from PIL import Image
def sample_scene(name):
    raw=Image.open(out/(name+'.png')).convert('RGB').crop((60,120,480,517))
    pixels=list(raw.getdata())
    reflected=sum(1 for r,g,b in pixels if r-b>60 and r>115 and g>58)
    print(name,'gold surface coverage in record area',round(reflected/len(pixels),3),flush=True)
    return pixels,reflected>16000

def relaunch_at(day):
    shell('am','force-stop',PACKAGE)
    simulated_date(day)
    cold_launch()
    time.sleep(3.9)
    print("Device clock",shell('date'),flush=True)
    alive()

def item(choices,fragment):
    return next((n for n in choices if any(fragment.casefold() in n.get(k,'').casefold() for k in ['text','content-desc'])),None)

def verify_artwork():
    current=labels()
    print(shell("logcat","-d","-s","PodiumPress")[-900:],flush=True)
    assert find(current,'Spin the gold record') is not None,'Native turntable unavailable'
    alive()
    return current

def appearance(prefix):
    shell('input','tap',482,231)
    time.sleep(2.8)
    snapshot(prefix+"-profile")
    current=labels()
    if find(current,'Settings'):
        tap(find(current,'Settings'))
        snapshot(prefix+"-settings")
        current=labels()
    for _ in range(5):
        row=find(current,'Appearance')
        if row:
            tap(row)
            snapshot(prefix+"-appearance")
            return labels()
        shell('input','swipe',270,947,270,484,500)
        time.sleep(1.4)
        current=labels()
    snapshot(prefix+"-missing")
    return current

# Change the calendar of the disposable AVD only. No in-app debug actions or preset rewards.
relaunch_at("20270102")
snapshot('01-hint')
time.sleep(8.7)
snapshot('02-home')
nodes=labels()
mark=item(nodes,"open Founder")
assert mark is not None,'Missing single-tap logo'
print("Home icon",mark['bounds'],flush=True)
finish=record('founder',24)
try:
    shell('input','tap',*point(mark))
    time.sleep(1.25)
    snapshot('03-entrance')
    # Shader compilation on the AVD is slow. Allow the loading artwork to finish.
    deadline=time.monotonic()+12
    while time.monotonic()<deadline:
        if 'First 3D frame' in shell("logcat","-d","-s","PodiumPress"):
            break
        time.sleep(.35)
    time.sleep(5.5)
    snapshot('04-disc')
    finger=subprocess.Popen(['adb','shell','input','swipe','114','355','389','167','1250'])
    time.sleep(.83)
    snapshot('05-spin')
    assert finger.wait(timeout=10)==0
    time.sleep(3.3)
    snapshot('06-settled')
finally:
    finish()
current=verify_artwork()
early,visible1=sample_scene('04-disc')
later,visible2=sample_scene('06-settled')
changed=sum(1 for a,b in zip(early,later) if abs(a[0]-b[0])>12)
print("Scene changed pixels",changed,flush=True)
tap(find(current,'Use Champagne Gold'))
snapshot('07-claimed')
alive()
# Permanent reward and colour opt-in survive end date and cold start.
relaunch_at("20270110")
snapshot("08-restart")
mark2=item(labels(),'open Founder')
assert mark2 is not None
tap(mark2)
time.sleep(6.4)
snapshot("09-reopened")
current=verify_artwork()
assert find(current,'Restore my colours')
tap(find(current,'Restore my colours'))
snapshot("10-original-colours")
alive()
print("Single tap, colour restore and persistence passed",flush=True)
current=appearance("11-earned")
assert find(current,'Black & Gold app icon'), 'Missing unlocked icon preference'
if find(current,'Black & Gold app icon'):
    tap(find(current,'Black & Gold app icon'))
    snapshot('14-icon')
    launchers=shell('cmd','package','query-activities','--components','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER','-p',PACKAGE)
    print(launchers,flush=True)
    assert 'LauncherFounder' in launchers and 'LauncherDefault' not in launchers
    # Disabling the active launcher alias may put us back in the launcher.
    shell('am','force-stop',PACKAGE)
    cold_launch()
    time.sleep(5)
    tap(find(appearance("11-alternate"),'Black & Gold app icon'))
    launchers=shell('cmd','package','query-activities','--components','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER','-p',PACKAGE)
    assert 'LauncherDefault' in launchers and 'LauncherFounder' not in launchers
    print('Gold launcher alias and restoration verified',flush=True)
    shell('am','force-stop',PACKAGE)
    cold_launch()
    time.sleep(5)
alive()

# The initial test guest has no personal data and was created on this disposable AVD.
assert shell('pm','clear',PACKAGE)=='Success'
simulated_date('20261229')
cold_launch()
time.sleep(5)
onboard()
alive()
snapshot("12-before")
assert item(labels(),"open Founder") is None, "Active logo before start"
current=appearance("13-preview")
row=item(current,'Founder’s Edition')
assert row is not None,'No preview under Appearance'
tap(row)
time.sleep(6.3)
snapshot('14-preview')
current=verify_artwork()
tap(find(current,'Close preview'))
snapshot('15-closed')
assert not find(labels(),'Black & Gold app icon')
relaunch_at("20270110")
snapshot("16-expired")
assert item(labels(),'open Founder') is None
print("December preview and no premature or expired grant verified",flush=True)

# Check only the public campaign cached by the app. No user accounts on the AVD.
shell('am','force-stop',PACKAGE)
shell('settings','put','global','auto_time','1')
shell('svc','wifi','enable')
shell('svc','data','enable')
time.sleep(7)
cold_launch()
time.sleep(12)
alive()
assert shell('getprop','ro.kernel.qemu')=='1'
adb('root')
adb('wait-for-device')
import json
try:
    prefs=ET.fromstring(adb('exec-out','cat','/data/user/0/com.podium.air/shared_prefs/podium_founder_27.xml'))
    config=prefs.find("string[@name='config']")
    assert config is not None, 'No cloud schedule cached after reconnection'
    row,=json.loads(config.text)
    assert row['starts_ms']==1798741800000 and row['ends_ms']==1799346600000
    assert row['hint_seconds']==8 and row['enabled']
    print("Signed APK fetched and decoded cloud schedule, duration and hint",flush=True)
finally:
    adb('unroot')
    adb('wait-for-device')
assert visible1 and visible2 and changed>7000, "Record was dark or its pixels didn't move"
print("Visible metal and artwork motion verified in actual screenshots",flush=True)
