## Podium Air PC 2.0.0

This release brings Podium Air to Windows, macOS and Linux on the BitChord for PC v1.12 desktop engine.

| Platform | Download |
| --- | --- |
| Windows x64 | `Podium-Air-2.0.0-win-x64.exe` |
| Mac with Apple silicon | `Podium-Air-2.0.0-mac-arm64.dmg` |
| Mac with Intel | `Podium-Air-2.0.0-mac-x64.dmg` |
| Linux x64 | `Podium-Air-2.0.0-linux-x86_64.AppImage` |
| Debian and Ubuntu x64 | `Podium-Air-2.0.0-linux-amd64.deb` |

### Playback

- Open Lyrics and use the microphone to lower vocals while following the words. Karaoke pauses Automix. Models download on first use and can be removed in Settings.
- Automix plans transitions earlier, displays a mixing animation and handles source changes more smoothly. Playback can start on the original source while an optional addon loads.
- Source switching, FLAC playback, audio quality labels and reconnecting to interrupted streams have been updated. Windows includes the native WASAPI Exclusive output option.

### Library and controls

- Search, sort, shuffle and download complete playlists. Choose which artist to open on collaborations.
- Improved support for Indic lyrics and better handling of home shelves, music videos, artwork and cancelled downloads.
- Pair your phone on the same network to control playback. Connect includes fixes for discovery, mute and handoff. Listen Together has improved seek synchronization.
- Discord presence and sign-out behavior have been updated. ListenBrainz and Resonance support queued submissions.

### Before installing

The new desktop app uses a separate profile from the 1.0.1 beta. You may need to sign in again. The installer leaves the old app and its saved data in place. Windows and Linux packages are unsigned. Mac builds are ad-hoc signed and are not notarized. Last.fm and addons that require the upstream verification service are unavailable without those service credentials.

The release includes SHA-256 checksums and a desktop source archive. Based on [BitChord for PC v1.12](https://github.com/TeamBitChord/BitChord-PC/releases/tag/v1.12) by Kushagra Singh and contributors, with Podium Air changes by Prem Das. Distributed under GPL v3.
