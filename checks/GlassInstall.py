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
    return subprocess.check_output(['adb','-e',*map(str,args)],timeout=160)

def shell(*args):
    return adb('shell',*args).decode().strip()

def capture(label):
    time.sleep(2)
    (out/(label+'.png')).write_bytes(adb('exec-out','screencap','-p'))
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
    time.sleep(10)
    capture(label)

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
assert 'Success' in adb('install','-r','-g','Podium-Air-v2.1.13.apk').decode()
assert 'versionName=2.1.13' in shell('dumpsys package '+APP)
start('03-updated-home')
see('Open Encore',True)
time.sleep(4)
capture('04-updated-dashboard')
shell('input keyevent KEYCODE_BACK')
time.sleep(3)
see('Open Encore')
print('Passed signed upgrade',flush=True)
assert 'Success' in adb('uninstall',APP).decode()
assert 'Success' in adb('install','-g','Podium-Air-v2.1.13.apk').decode()
start('05-new-install')
see('Next')
print('Passed fresh signed install',flush=True)
