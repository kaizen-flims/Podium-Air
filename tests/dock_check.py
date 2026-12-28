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
    time.sleep(1.4)


def alive():
    assert shell('pidof', PACKAGE).split()[0] == pid, 'Process restarted'
    assert PACKAGE in shell('dumpsys', 'window', 'windows').split('mCurrentFocus=', 1)[-1].splitlines()[0] or \
        PACKAGE in next((l for l in shell('dumpsys', 'activity', 'activities').splitlines()
                        if 'mResumedActivity' in l or 'topResumedActivity' in l), ''), 'App not foreground'


shell('svc', 'wifi', 'disable')
shell('svc', 'data', 'disable')
shell('input', 'keyevent', 'KEYCODE_WAKEUP')
shell('wm', 'dismiss-keyguard')
shell('settings', 'put', 'secure', 'show_ime_with_hard_keyboard', '0')
shell('settings', 'put', 'system', 'screen_off_timeout', '1800000')
shell('wm', 'size', '540x1200')
shell('wm', 'density', '240')
adb('install', '-r', 'Podium-Air-v2.4.2.apk', timeout=90)
# Fixture for a returning, signed-out listener. Only the optional welcome
# and glass display preference are populated. Refuse an existing profile.
assert shell('getprop', 'ro.kernel.qemu') == '1'
assert shell('getprop', 'ro.debuggable') == '1'
adb('root')
adb('wait-for-device')
assert shell('id', '-u') == '0'
base = '/data/user/0/' + PACKAGE
owner = shell('stat', '-c', '%u', base)
assert owner.isdigit() and int(owner) >= 10000
folder = base + '/shared_prefs'
config = folder + '/bitchord_settings.xml'
shell('test', '!', '-e', config)
Path('listener.xml').write_text('<map><boolean name="onboarding_complete" value="true" /><boolean name="liquid_glass" value="true" /></map>')
shell('mkdir', '-p', folder)
adb('push', 'listener.xml', config)
shell('chown', owner + ':' + owner, folder, config)
shell('chmod', '700', folder)
shell('chmod', '600', config)
shell('restorecon', '-R', folder)
adb('unroot')
adb('wait-for-device')
shell('monkey', '-p', PACKAGE, '-c', 'android.intent.category.LAUNCHER', '1')
time.sleep(8)
snapshot("fresh")
pid = shell('pidof', PACKAGE).split()[0]
for pass_number in range(4):
    nodes = tree()
    print([(n.get("class","").split(".")[-1], n.get("text") or n.get("content-desc"), n["bounds"]) for n in nodes if n.get("text") or n.get("content-desc") or n.get("class")=="android.widget.EditText"][-14:], flush=True)
    snapshot('screen-' + str(pass_number))
    dismiss = find(nodes, 'Don’t allow', "Don't allow", 'Not now', 'No thanks', 'Later', 'Maybe later')
    if dismiss:
        tap(dismiss)
    elif find(nodes, 'Home') and find(nodes, 'Library'):
        break
    else:
        time.sleep(1)
else:
    raise RuntimeError('The initial navigation bar did not appear')

alive()
snapshot('dock-home')
home = point(find(nodes, 'Home'))
library = point(find(nodes, 'Library'))
print('Tab centres', home, library)
assert home != library and min(home[1], library[1]) > 800
tap(find(nodes, 'Library'))
alive()
snapshot('dock-library')
drag = subprocess.Popen(['adb', 'shell', 'input', 'swipe', *map(str, library), *map(str, home), '1600'])
time.sleep(.85)
snapshot('dock-drag')
assert drag.wait(timeout=10) == 0
time.sleep(1.8)
alive()
snapshot('dock-landed')
assert find(tree(), 'Home'), 'Dock disappeared'
print('Offline cold launch, tab tap, hold, drag and release completed with the same foreground process.')
