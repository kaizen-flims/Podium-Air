#!/bin/bash
set -euo pipefail
test "$(adb shell getprop ro.kernel.qemu)" = 1
test "$(adb shell settings get global wifi_on)" != 1
if adb shell pm path com.instagram.android | grep -q package:; then exit 1; fi
cd "$(dirname "$0")"
export PATH="$(find "$ANDROID_HOME/build-tools" -name aapt2 | sort -V | tail -1 | xargs dirname):$PATH"
jar="$ANDROID_HOME/platforms/android-35/android.jar"
test -f "$jar"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
javac -source 11 -target 11 -classpath "$jar" -d "$out" Receiver.java
d8 --lib "$jar" --min-api 29 --output "$out" "$out/test/story/Receiver.class"
aapt2 link -I "$jar" --manifest AndroidManifest.xml -o "$out/fixture.apk"
cd "$out"
zip -q fixture.apk classes.dex
zipalign -f 4 fixture.apk aligned.apk
keytool -genkeypair -keyalg RSA -keystore temporary.jks -alias test -storepass disposable -keypass disposable -dname "CN=Offline AVD Test" -validity 5
apksigner sign --ks temporary.jks --ks-pass pass:disposable aligned.apk
adb install aligned.apk
