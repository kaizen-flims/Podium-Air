# Podium Air PC 2.0.0

This desktop release uses the complete [BitChord for PC v1.12](https://github.com/TeamBitChord/BitChord-PC/releases/tag/v1.12) code from [8d66c75](https://github.com/TeamBitChord/BitChord-PC/tree/8d66c75b695f1b9fc340c89d3c8dd0fe41493ddc). The previous Podium Air desktop 1.0.1 beta used the October Kotlin project at [fe95bb6](https://github.com/TeamBitChord/BitChord/tree/fe95bb60aa9cd205cf4ab8bd25a5bec71a595b4f). Upstream moved desktop to Electron and TypeScript in PC v1.11.

## What to try

- Open Settings → Playback to enable Karaoke. In Lyrics, use the mic and vocal slider. The model downloads on demand. Automix pauses while you sing.
- Try a transition between two tracks, switching audio sources, playing an album offline and cancelling then restarting a download.
- Search, sort, queue, shuffle or download a long playlist. Open a song with more than one artist and pick one.
- In Settings → Connect to Phone, pair with Podium Air on the same network. Check both directions of playback handoff, mute and discovery.
- Check synced lyrics in an Indic script, tray controls, Discord presence and Listen Together. ListenBrainz and Resonance need your own accounts. Last.fm and addons requiring official authentication need separate app credentials or service configuration.

The desktop app has a separate profile. Sign in again if needed. Keep the old app and its files until you confirm your library and downloads. No old account tokens or databases are copied. The Windows installer does not remove legacy MSI products. The app is unsigned on Windows and Linux. macOS uses ad-hoc signing.

## Build

The Podium Air PC workflow prepares a complete source archive, tests it and packages Windows x64, macOS Apple silicon and Intel, and Linux x64. The main-branch release job publishes one desktop release after all installer checks pass. Android keeps its own update channel.

With the unpacked source artifact, open the Podium-Air-PC folder and skip the first five commands below. From this repository, run them from the root to get the static test fixtures from the same upstream revision. The desktop program itself lives in this folder.

```sh
git clone --filter=blob:none --no-checkout https://github.com/TeamBitChord/BitChord-PC.git .pc-test-data
git -C .pc-test-data checkout 8d66c75b695f1b9fc340c89d3c8dd0fe41493ddc -- fixtures
cp -R .pc-test-data/fixtures pc/
cd pc
test -f fixtures/karaoke-vectors.json
pnpm install --frozen-lockfile
pnpm --dir desktop icon
pnpm test
pnpm --filter @bitchord/desktop typecheck
pnpm --filter @bitchord/app typecheck
export VITE_PARTY_SERVER_URL=https://bitchord-listen-together.onrender.com
pnpm --filter @bitchord/desktop dist
```

Use Node 22 and the pnpm version in package.json. For Windows audio support, install Visual Studio C++ build tools and run `npx node-gyp install` before packaging. On Windows use Git Bash for the commands above.

Future PC updates use stable tags of the form `desktop-v2.0.0`. Each release needs the exact filenames produced by the workflow and GitHub SHA-256 digests. Mobile releases, drafts and previews are excluded.

## Credits

BitChord for PC by Kushagra Singh and contributors. Podium Air modifications by Prem Das (Kaizen) include application identity, artwork, local paths, release filtering and version-pinned model downloads. This independent project retains the upstream GNU GPL v3 license, source and third-party notices. See LICENSE, the [upstream README](https://github.com/TeamBitChord/BitChord-PC/blob/v1.12/README.md) and app/src/playback/automix/LICENSE in the source package.
