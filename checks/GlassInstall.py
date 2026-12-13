"""Run only against an empty ephemeral emulator, using no accounts or network."""
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path
import re

APP = 'com.podium.air'
out = Path('ui-checks')
out.mkdir(exist_ok=True)

def adb(*args):
    return subprocess.check_output(['adb','-e',*map(str,args)],timeout=35)

def shell(*args):
    return adb('shell',*args).decode().strip()

def capture(label):
    time.sleep(1)
    shell('screencap -p /sdcard/check.png')
    adb('pull','/sdcard/check.png',out/(label+'.png'))
    assert shell('pidof',APP)
    events = adb('logcat','-b','events','-d').decode()
    assert not any(APP in s and ('am_anr' in s or 'am_crash' in s) for s in events.splitlines())
    print('Verified',label,flush=True)

def see(text,click=False,field=False):
    for _ in range(4):
        shell('uiautomator dump /sdcard/check.xml >/dev/null')
        tree=ET.fromstring(shell('cat /sdcard/check.xml'))
        for node in tree.iter('node'):
            if (field and node.get('class','').endswith('EditText')) or text in (node.get('text','')+' '+node.get('content-desc','')):
                if click:
                    x,y,w,h=map(int,re.findall(r'\d+',node.get('bounds')))
                    shell("input","tap",(x+w)//2,(y+h)//2)
                    time.sleep(2)
                print("Found",text,flush=True)
                return
        time.sleep(1)
    capture('unexpected')
    raise AssertionError(text)

def start(label):
    print(shell('am start -W -n '+APP+'/com.music.bitchord.MainActivity'),flush=True)
    time.sleep(7)
    capture(label)

def find_control(label, tap=False, allow_scroll=False):
    for i in range(6):
        shell('uiautomator dump /sdcard/controls.xml >/dev/null')
        root=ET.fromstring(shell('cat /sdcard/controls.xml'))
        for node in root.iter('node'):
            if label not in (node.get('text'),node.get('content-desc')):
                continue
            x,y,w,h=map(int,re.findall(r'\d+',node.get('bounds')))
            cy=(y+h)//2
            if allow_scroll and (cy>1360 or cy<170): continue
            if tap:
                shell('input','tap',(x+w)//2,cy)
                time.sleep(2)
            print('Found control',label,cy,flush=True)
            return cy
        if allow_scroll:
            shell("input swipe 330 1180 330 640 580")
        time.sleep(1)
    capture("missing-"+label.replace(" ","-"))
    raise AssertionError(label)

def check_dock():
    find_control('Switch account',True)
    find_control('Liquid Glass',True,True)
    capture('06-glass')
    find_control('Compact',True,True)
    find_control('Top',True,True)
    capture('07-custom')
    shell('am force-stop '+APP)
    start('08-after-restart')
    assert find_control('Library')<420
    find_control('Library',True)
    capture('09-library')
    find_control('Home',True)
    see('Open Encore')
    print('Passed compact top dock, restart persistence and two-way navigation',flush=True)

shell('wm size 720x1600')
shell('wm density 320')
shell('input keyevent KEYCODE_WAKEUP')
shell('wm dismiss-keyguard')
shell('cmd connectivity airplane-mode enable')
assert 'Success' in adb('install','-g','Podium-Air-v2.1.12.apk').decode()
start('01-previous')
see('Your name',True,True)
shell('input text Test')
time.sleep(1)
shell('input keyevent KEYCODE_ENTER')
time.sleep(3)
see('Skip sign in',True)
time.sleep(4)
see('Open Encore')
capture('02-previous-home')
shell('am force-stop '+APP)
assert 'Success' in adb('install','-r','-g','Podium-Air-v2.1.16.apk').decode()
assert 'versionName=2.1.16' in shell('dumpsys package '+APP)
print('Signed installation over previous version succeeded',flush=True)
start('03-updated-home')
see('Open Encore',True)
time.sleep(4)
capture('04-updated-dashboard')
shell('input keyevent KEYCODE_BACK')
time.sleep(3)
see('Open Encore')
print('Passed signed upgrade',flush=True)
check_dock()
assert 'Success' in adb('uninstall',APP).decode()
assert 'Success' in adb('install','-g','Podium-Air-v2.1.16.apk').decode()
start('05-new-install')
see('Next')
print('Passed fresh signed install',flush=True)
