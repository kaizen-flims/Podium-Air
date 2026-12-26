# Podium Air for Android 2.3.0

This is the editable Android and Wear OS source for the [signed test build](https://github.com/kaizen-flims/Podium-Air/actions/runs/51932448903). The production Android release remains on its own channel. Open this android directory in Android Studio, or run `./gradlew :app:assembleDevDebug` here with JDK 17, Android SDK 37.0, NDK 27.2.12479018 and CMake 3.22.1. Production signing material stays out of source control.

The previous signed 2.2.2 release used [BitChord v1.10.1](https://github.com/TeamBitChord/BitChord/tree/v1.10.1). The [build configuration](https://github.com/kaizen-flims/Premiere-Pro-IDE/tree/c8e75771b3b990427a8f1da12164c5e2898ce039) applies Podium Air branding, Cloud, playback preferences, Liquid Glass, Encore and sharing to [v1.12](https://github.com/TeamBitChord/BitChord/tree/115cde8e55dd189baed086b0a4f4f2ac4cf13348). See [the full upstream comparison](https://github.com/TeamBitChord/BitChord/compare/v1.10.1...v1.12).

## Android changes by release

- [v1.11](https://github.com/TeamBitChord/BitChord/releases/tag/v1.11) introduced on-device Karaoke, Speed Dial, custom Home sections, a rebuilt Android Auto experience, Connect handoff, Resonance, Bluetooth options, playback haptics, queue and player settings, multilingual lyrics and improved sharing, playlist downloads and updated import and sign-in flows.
- [v1.11.1](https://github.com/TeamBitChord/BitChord/releases/tag/v1.11.1) updated the playback engine, handling of stale links and stream interruptions, network recovery, account-aware playback, video fallbacks, debugging, addon stability and background vocals.
- [v1.12](https://github.com/TeamBitChord/BitChord/releases/tag/v1.12) introduced the opt-in lock screen player and smart buffering, revised Automix timing, a vocals-only fallback, Library filters and search, tablet and landscape improvements, Home changes, seasonal controls, instrumental breaks, Connect fixes, Discord session recovery, addon timeouts and translations.

## Using Karaoke

Enable Karaoke in Settings → Playback. The first use downloads a model with an integrity check. Open Lyrics, tap the mic and adjust the vocal slider. Device performance determines which separation mode is available. Automix pauses during Karaoke. Smart track buffering is a separate playback option.

## Integration notes

The app and bundled watch app use `com.podium.air` and version code 29. App updates come from Podium Air. The package retains existing backup compatibility, the PodiumAir Cloud integration and the Podium Air launcher. Third-party features may require credentials or a compatible service. The upstream GPL v3 license and attribution are included.
