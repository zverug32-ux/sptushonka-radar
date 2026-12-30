# SPT Web Radar

**Version:** 1.0.4  
**Target:** SPT 5.0.0 · SOLO  
**Platform:** Windows

A local web radar for SPT. A BepInEx IL2CPP client plugin publishes raid snapshots to a local Python server; the browser UI can be opened on the PC or on a phone connected to the same trusted Wi-Fi network.

> **Download the ready-to-install Windows ZIP from [Releases](https://github.com/zverug32-ux/sptushonka-radar/releases) → Assets.** It includes the precompiled plugin DLL and `SETUP.cmd`; do not download the automatically generated “Source code” archives for normal installation. Map artwork is not included. See [MAPS.md](MAPS.md) for local map setup.

## Features

- PMC, Scav, boss, bot and corpse markers.
- Entity heading lines and above/below elevation indicators.
- Loot filters, item search, categories, price sorting and item icons.
- Full item catalogue and persistent favorites available before entering a SOLO raid; expandable multi-select subcategories for catalogue and live loot. Favorites are saved in the current browser.
- Quest objectives, zones, exits and transits.
- Hideout requirement highlighting.
- Automatic/manual floor selection and merged floor layers.
- Desktop and mobile layouts.
- Token-protected local web server.

## Requirements

- SPT 5.0.0, initialized once to generate BepInEx interop assemblies.
- Windows.
- Python 3.10 or newer.
- .NET 10 SDK only if you intend to compile the plugin from source; the release ZIP includes a precompiled DLL.
- Internet access for the initial item/task/map-metadata sync.

## Install

1. Download `SPT-Web-Radar-1.0.4-Windows.zip` from [Releases](https://github.com/zverug32-ux/sptushonka-radar/releases) → Assets. Do not use the GitHub-generated “Source code (zip)” link.
2. To publish this exact source tree to the empty GitHub repository, double-click `PUBLISH_TO_GITHUB.cmd`. Git for Windows must be installed; Git Credential Manager will handle GitHub sign-in. The script refuses to push if the remote repository is no longer empty.
3. If you want map artwork, add your own compatible SVGs to `maps/` for local use. The artwork is not distributed here and is excluded from Git.
4. Start SPT once, wait for the main menu, then close it.
5. Run `SETUP.cmd` and select the main SPT game directory. The release ZIP already contains the compiled plugin, so .NET 10 SDK is not needed for a normal installation; only Python 3.10+ is required.
6. Accept the initial data sync, or run `SYNC.cmd` later.
7. Start SPT and stay in the lobby or enter a SOLO raid.
8. Run `START.cmd`. The item catalogue and favorites are available before entering a raid.
9. Open the printed PC URL on the computer. Open the printed PHONE URL on a phone connected to the same trusted Wi-Fi network.

For updates, download the latest Windows ZIP from Releases, extract it, and run `SETUP.cmd` again.

## Maps

The map coordinate metadata is included, but SVG artwork is not. Put your own legally obtained map files in `maps/` using the exact names documented in [MAPS.md](MAPS.md).

The server can return metadata for maps whose artwork is missing, but the corresponding map view cannot render until a matching SVG is provided. `maps/*.svg` is excluded by `.gitignore` to avoid accidentally committing map assets.

## Build and tests

Build the client plugin manually (developers only; requires .NET 10 SDK):

```powershell
dotnet restore plugin/Radar.csproj
dotnet build plugin/Radar.csproj -c Release
```

Run the Python tests:

```powershell
python -m unittest discover -s tests -v
```

Check frontend JavaScript syntax (Node.js required):

```powershell
node --check web/app.js
```

## Network and privacy

`START.cmd` starts the server for access from the local network and prints a URL containing a random access token. Keep that URL private. Use a trusted Wi-Fi network and do not expose the radar port directly to the public internet.

The local `config.json` (SPT path), cache, item catalogue, task data and map metadata are runtime/user data and are not part of this repository.

## Compatibility and limitations

This is an experimental client plugin for SPT 5.0.0 SOLO. Game updates can change reflected game members; check `BepInEx/LogOutput.log` if entity or loot scanning stops working. Map alignment must be checked with the exact SVG artwork supplied by the user.

This project is unofficial and is not affiliated with Battlestate Games, SPT or Tarkov.dev.

## License

No license file is included yet. Until the project owner selects a license, all rights remain with the respective copyright holders; publication on GitHub does not by itself grant permission to reuse or redistribute the code.
