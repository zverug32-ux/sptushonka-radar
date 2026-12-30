SPT WEB RADAR 1.0.4 — SPT 5.0.0, SOLO ONLY (WINDOWS RELEASE)
========================================

1.0.4 — LOBBY CATALOGUE AND READY-TO-INSTALL RELEASE
-----------------------------------------------------
- Added the full item catalogue and persistent favorites before entering a raid.
- Added expandable multi-select subcategory filters for catalogue and raid loot.
- The Windows release ZIP includes a precompiled SPTWebRadar.dll; .NET 10 SDK is no longer required for normal installation.
- Download the named ZIP from GitHub Releases → Assets, not the automatically generated Source code archives.

1.0.3 — WINDOWS POWERSHELL ARGUMENT HOTFIX
-------------------------------------------
- Removed all quoted string literals from the embedded Python smoke-test command so Windows PowerShell 5.1 cannot strip quotes from the code passed to Python.
- The smoke test now prints sys.version_info directly.
- No radar UI, gameplay, marker, loot, quest, Hideout or map behavior changed.

1.0.2 — WINDOWS POWERSHELL INSTALLER HOTFIX
--------------------------------------------
- Fixed Windows PowerShell 5.1 compatibility: Setup.ps1 and Install.ps1 are saved as UTF-8 with BOM.
- SETUP.cmd switches the console to UTF-8 before launching PowerShell so Russian prompts display correctly.
- Added a PowerShell-safe Python smoke-test command.
- No radar UI, marker, loot, quest, Hideout or map behavior changed in this hotfix.

1.0.1 — LARGE HEIGHT ARROWS, CORPSE SKULL AND EASY SETUP
---------------------------------------------------------
- Replaced the tiny above/below badge with a large arrow filling almost the entire loot or actor marker. Up = above the local player; down = below.
- Enlarged a marker slightly when needed so the height arrow stays readable even with small icon-size settings.
- Replaced the corpse X marker with a custom skull icon; PMC / Scav / boss identity remains encoded by the skull ring colour and the adjacent label.
- Added a visible Hideout colour legend: turquoise (#58D8E8) means the item is required for the next available upgrade level of at least one Hideout station.
- Added SETUP.cmd / Setup.ps1: guided setup checks Python 3.10+, uses the precompiled release DLL when available, and builds from source only if the DLL is missing (requires .NET 10 SDK).
- INSTALL.cmd remains as an alias for SETUP.cmd. START.cmd, SYNC.cmd, DEMO.cmd and TEST.cmd accept either the Python launcher (py -3) or python.

1.0.0 — FINAL INTERFACE AND QUALITY-OF-LIFE PASS
-------------------------------------------------
- Embedded the above/below indicator inside loot and actor markers; version 1.0.1 replaces this with the larger full-marker arrow.
- Replaced quest-zone and possible quest-item map symbols with a small magnifying-glass icon.
- Added an independent map loot-label font-size slider, separate from player nickname size and loot icon size.
- Grouped layer switches into Entities, Loot, Quests, Map and General settings. The Entities group includes a master on/off control plus individual PMC, bot, boss and corpse switches.
- Added a manual minimum-price input synchronized with the price slider; manually entered values retain unit precision.
- Added a draggable sidebar splitter for desktop width and mobile panel height, plus a one-click hide/show button.
- Made nearest loot, nearest entities, detected corpses and active quests collapsible; collapsed states are remembered.
- Moved technical coordinates, quest diagnostics and map-source information into a collapsed Technical Information section to keep the main panel clean.
- Kept desktop/mobile sizing, layer, colour and layout preferences separate in the browser.

WHAT CHANGED IN 0.5
-------------------
- Removed four-point manual calibration completely.
- The original personal build bundled 11 user-supplied SVG maps. The public source package does not include those assets; see MAPS.md.
- Map coordinates are aligned automatically using each map's coordinate rotation, world bounds and SVG viewBox.
- Interchange uses the explicit SVG bounds from Tarkov.dev maps.json; its map position is calculated directly from the game X/Z coordinates.
- Added automatic floor switching from player height where Tarkov.dev provides usable height ranges, plus a manual floor selector.
- SVG layers are rendered locally. Map artwork must be supplied separately by each user.

IMPORTANT LIMITATIONS
---------------------
This is an experimental client plugin. The release workflow compiles the DLL against the declared SPT 5.0.0 package references, but the result still needs an in-game compatibility check on your exact client build. If a SPT patch changes a reflected member, the plugin logs the failed scan so it can be adjusted.

Map artwork is intentionally excluded from this public source package. To render a map, place your own legally obtained SVG files in maps/ using the exact filenames listed in MAPS.md. The project does not download map artwork. Coordinate metadata (world bounds, coordinateRotation and floor height ranges) is maintained in server.py; some values are based on Tarkov.dev's public maps.json. Check each supplied SVG's viewBox and floor-layer IDs, then verify alignment in a local raid before relying on marker precision.

INSTALL — QUICK SETUP
---------------------
1. Download `SPT-Web-Radar-1.0.4-Windows.zip` from GitHub Releases → Assets (do not download the automatically generated Source code ZIP). Extract it anywhere outside the SPT game folder.
2. Start SPT 5.0 once, wait until the main menu, then close it. This lets BepInEx generate interop assemblies.
3. Double-click SETUP.cmd. The release archive contains the compiled plugin DLL, so a normal install only needs Python 3.10+. If Python is missing, setup offers to install it through winget. .NET 10 SDK is only needed when building from source without the included DLL.
4. Choose the main SPT game folder in the folder picker. Setup copies the precompiled DLL into BepInEx/plugins/SPTWebRadar and saves the game path.
5. Accept the first data sync when prompted. This downloads item prices/categories, task objectives and regions, map exits/transits, and Hideout station requirements. If sync is skipped or fails, run SYNC.cmd later.
6. Start SPT and stay in the lobby or enter a SOLO raid. Double-click START.cmd in this project folder. It prints a PC URL and a PHONE URL.
7. Open the PHONE URL on your phone while it is on the same trusted Wi-Fi network.

For a later update, extract the new ZIP and run SETUP.cmd again. INSTALL.cmd is kept as a compatibility alias.

HIDEOUT HIGHLIGHT
-----------------
- The Hideout toggle highlights items needed for the next available upgrade level of any station, using the current station levels read from the SPT profile.
- The highlight colour is turquoise/cyan #58D8E8: item marker outline, loot label border, item-row accent and icon frame. The label text is pale cyan.
- The item detail shows the station, target level and required quantity.
- This is not a permanent list of every Hideout item: it updates as your Hideout levels change. The local Hideout catalogue must be downloaded with SETUP.cmd's initial sync or SYNC.cmd.
- If the technical Hideout status says the catalogue is missing or profile levels were not matched, the highlight cannot be calculated until the data sync / profile read succeeds.

MAPS AND FLOORS
---------------
- No A/B/C/D calibration is required when a compatible local SVG is supplied. The radar reads the current map ID, selects its local SVG and applies the map's coordinate transform.
- Interchange: Ground_Level below Y=25; First_Floor from Y=25 to 34; Second_Floor above Y=34. The floor selector can be set to Auto or manually overridden.
- Other maps expose the floor groups present in their SVG. Auto floor selection uses the configured height bands; layers marked manual-only can be selected from the floor menu but are not guessed automatically.
- If a marker appears offset, send the exact location ID, player X/Y/Z and a screenshot. Do not recalibrate by hand; adjust the map metadata or coordinate transform instead.

BOT DISPLAY
-----------
- Direction line: a short, thin heading ray is drawn for the local player, PMC, bots and bosses when the game exposes a valid direction vector. The detail panel shows the source (look/movement/head/body); body means the gaze vector was unavailable and the body-forward fallback is used.
- Height indicator: compares entity Y to the local player Y. Above +1.25 m = a large up arrow filling almost the whole marker; below -1.25 m = a large down arrow; otherwise no arrow.
- Bot distance uses horizontal X/Z distance.
- Actor markers are compact dots/badges; the direction is shown by a separate thin line rather than a large directional arrow.

CORPSES
-------
- Corpses have their own visibility switch, skull map markers, list and count.
- The plugin checks dead Player.Corpse references and corpse/player-related GameWorld registries. It resolves PMC, Scav and boss type from the owning player's profile side/role, and labels the owner as BOT or PLAYER using IsAI when available.
- The corpse name is shown when the profile data is still available. If identity cannot be resolved, the marker is explicitly labelled unknown rather than guessing.
- The first live raid must confirm which corpse registries are exposed by the exact SPT 5.0.0 build; the plugin logs the discovered candidate members and scan status.

LOOT FILTERS
------------
- The category dropdown is driven by data/item_category_rules.json, not by loose substring checks in the item name.
- Each item is assigned a primary category from Tarkov.dev ItemType and its full handbook/category ancestry.
- Available filters: ammo, valuables, barter, keys, medical, weapons, mods, armor, gear, food, grenades, containers, collectibles and other.
- Active quest objectives, 3D zones and possible quest-item locations are loaded from the task catalogue. Objectives without published coordinates remain in the active quest list without invented map pins.
- Map loot display can be switched between item icons + item names or simple dots + item names. The map label font size is independent from loot icon and actor nickname sizes; map labels never include prices. Prices remain in the loot list and item details.
- Prices and trader offers are normalized from the Tarkov.dev item catalogue; the local SPT handbook supplies a fallback base price for custom or missing items.

TROUBLESHOOTING
---------------
- No game data: check BepInEx/LogOutput.log for "SPT Web Radar". Confirm the plugin DLL is in BepInEx/plugins/SPTWebRadar and the core dependency is present.
- No bots: check the BepInEx log for actor/player scan errors. Some SPT 5.0 builds may rename generated interop members.
- No loot: read the "LootList / LootItems / ItemOwners / loose items" diagnostic in the BepInEx log. Send the full SPT Web Radar log lines; do not guess at offsets.
- No map: confirm the matching SVG exists in maps/ and that the SPT LocationId maps to a known alias in server.py.
- Markers off-map: send player X/Y/Z, LocationId and screenshot. Interchange is the first alignment target; other maps may need bounds refinements.
- Phone cannot connect: PC and phone must be on the same private Wi-Fi. Allow Python through Windows Firewall for Private networks only. Do not port-forward this server to the internet.
- Demo mode: run DEMO.cmd. It uses synthetic sample bots and loot; it does not read the game.

SECURITY
--------
The server binds to the local network only when START.cmd is used. It generates a random token in the URL. Keep that URL private, use a trusted Wi-Fi network, and do not expose the port to the public internet.


0.4 USER INTERFACE
------------------
- PC URL opens Desktop layout with the sidebar on the left, designed for a second monitor.
- PHONE URL opens Mobile layout with the compact control panel below the map.
- Use the ПК / Телефон buttons in the header to switch layouts manually.
- Marker colors can be edited in the "Цвета маркеров" section. They are saved per browser.
- Loot icons are loaded on demand and cached in cache/icons. Run SYNC.cmd first to refresh item metadata and baseImageLink values.


0.5 ITEM CATALOG AND PRICES
---------------------------
- Run SYNC.cmd after installing/updating the mod. It uses the current Tarkov.dev JSON API: regular/items, regular/items_ru and regular/traders. GraphQL is retired and is no longer requested.
- The item endpoint is read from data.items (an ID-keyed object); trader buy-back offers are joined from sellToTrader trader IDs against the traders endpoint. Russian name translations are read from items_ru, with wikiLink and normalizedName as fallbacks.
- The generated master table is cache/item_catalog.json; a human-readable spreadsheet-friendly export is cache/item_catalog.csv.
- Category rules are editable in data/item_category_rules.json. Every item receives one primary group: ammo, valuables, barter, keys, medical, weapons, mods, armor, gear, food, grenades, containers, collectibles or other.
- Active quest-required items can be distinguished from ordinary loot; exact map regions are shown when the data feed supplies coordinates.
- Loot row price is the best available sale estimate. Click an item to see market price and individual trader prices. If only the local handbook price exists, the detail labels it as the SPT base price.

0.5 PLAYER MARKERS
------------------
- Player and bot markers are directional arrowheads; the triangle rotates to the direction vector from the game.
- Player, entity and loot marker sizes, nickname font size, loot-label font size and nickname visibility can be adjusted independently. Preferences are stored in that browser.


0.5.1 JSON API HOTFIX
---------------------
- Removed the retired GraphQL endpoint from the sync path. The GraphQL service was retired in July 2026; use the current static JSON API.
- Fixed the JSON response parser to extract the actual data.items object instead of treating its top-level keys as individual items.
- Added the current sellToTrader -> traders ID join so trader buy-back prices are shown again.
- Added translation-dictionary lookup for item names, with wikiLink and normalizedName fallbacks.
- Added handbook category ID matching for Valuables, before the broad Barter type.
- Added a minimum catalogue-size guard. A partial response (fewer than 1,000 items) no longer overwrites a previous valid cache; the six-row cache from the broken 0.5 sync is discarded.
- Progression data is synced separately after the item catalogue: tasks, maps and Hideout. Failed endpoints do not erase working cached data.


0.5.2 BOSS MARKERS AND LOOT LABELS
----------------------------------
- Bosses now use individual compact badge markers for Killa, Tagilla, Reshala, Shturman, Sanitar, Glukhar, Kolontay, Kaban, Partisan, Zryachiy, the Goons and cultists. Unknown boss roles use a generic boss badge.
- The boss badge remains upright; a small arrow overlay rotates to the actor's look direction when direction display is enabled.
- The nearest-bots list also shows the boss badge.
- Loot map markers can show a compact name label when zoomed in. Labels are collision-filtered to avoid covering one another and can be toggled with "Подписи лута".
- Loot list rows show the short item name plus a secondary descriptor. Ammunition uses a separate caliber label (for example, SSA AP · 5.56×45); other items show the full name or category.
- Item normalization now preserves nested JSON properties and extracts common Tarkov caliber enum values.
- The item CSV export now includes caliber and caliberLabel columns.


0.5.3 FLOOR MERGE AND LOOT HEIGHT
---------------------------------
- Loot markers now use the same above/below indicators as bots. The existing "Выше / ниже" toggle controls both map markers and both lists.
- Loot list rows show a small up/down arrow when the item is on a different height from the player; item details show the height difference in metres.
- Multi-floor maps now support floor merge: the selected floor is drawn fully opaque over the default/main floor, which remains visible at 32% opacity.
- A compact "Merge" checkbox next to the floor selector enables/disables the underlay and remembers the preference.
- Floor switching keeps the current map pan position instead of recentering on the player.


0.6.0 GLOBAL LAYERS AND PROGRESSION
-----------------------------------
- Added independent global switches for loot, PMC/player actors, ordinary bots/entities, bosses, quest overlays, extracts/transits and Hideout highlighting. The local YOU marker remains visible as the position reference.
- Layer preferences persist in the browser and are shared between the desktop and phone layouts on that browser.
- Added a persistent item favourites list. Star any loot row or item detail, then choose ★ Избранное in the category selector. Favourite markers receive a separate ring.
- Replaced the minimum-price number field with an adaptive range slider. Its maximum follows the highest price in the current raid loot.
- Added independent map marker size controls for the local player, bots/entities and loot.
- Added a forward heading ray for the local player, controlled by the existing direction toggle.
- SYNC.cmd now downloads regular/tasks, regular/maps and regular/hideout plus Russian translation dictionaries, in addition to the item catalogue. Each dataset has its own cache and failed syncs preserve previous data.
- Active task objectives are matched against the raid's SPT quest status. Real TaskZone outlines and possible quest-item locations are rendered when the API provides positions; objectives without coordinates remain visible in the quest list without guessed pins.
- Map extracts and transits are rendered from the map dataset.
- The plugin exports current Hideout area levels from the SPT profile. Items required for the next available station upgrade are highlighted in cyan in the loot list and on the map.
- Hideout highlighting is disabled independently from the loot layer; disabling loot hides both the map markers and the loot list.
- The quest panel lists active objectives and the number of zones/possible locations on the current map.

LIMITATIONS TO VERIFY IN THE FIRST RAID
---------------------------------------
- The release build environment does not contain the user's SPT 5.0 installation or .NET 10 SDK, so the C# plugin must be compiled by SETUP.cmd on the user's PC and still needs an in-game compatibility check. The Python server, data normalization and browser JavaScript were checked separately.
- Hideout auto-highlighting depends on the SPT profile exposing Hideout.Areas and on its area type IDs matching Tarkov.dev station tarkovDataId values. If the diagnostic says no profile levels matched, send the Hideout status line and the SPT log.
- Quest regions and extract points depend on upstream map/task metadata. Missing coordinates are intentionally not fabricated.


0.7.1 — LOOT LABELS AND FAVOURITE MARKERS
- Item names are shown in both map display modes: next to icons, or next to simple dots when icons are disabled.
- Favourite loot receives a cyan ring and a small cyan dot; its map label uses the cyan accent.

0.7.0 — CORPSES, MAP CLEANUP AND INTERFACE
-----------------------------------------
- Added corpse snapshots and best-effort owner identity resolution (PMC / Scav / boss / unknown) from the game profile.
- Added a separate corpse layer, corpse map markers, a detected-corpses list and click-to-inspect details.
- Added a map loot display selector: item icons or dots with item names only. Map labels do not show prices.
- Replaced actor direction arrowheads with short thin heading lines for the local player, PMC, bots and bosses.
- Removed the fallback coordinate grid; the no-map background is now a clean dark gradient.
- Refined the interface with a restrained cold-blue palette, softer panels, improved spacing and clearer list cards.
- Desktop and Mobile now keep separate layer, color, size and loot-display preferences in the same browser.
- Demo mode now includes example PMC, Scav and boss corpses.

BUILD STATUS
------------
- Python server compilation, unit tests and browser tests are checked in the build environment.
- The C# plugin could not be compiled here because the .NET 10 SDK and SPT 5.0.0 game assemblies are not installed. Corpse discovery therefore needs confirmation in the first real raid. If the corpse panel stays empty, send the `corpse discovery members` and `corpse scan` lines from BepInEx/LogOutput.log.


0.7.2 — QUEST TRACKING DIAGNOSTICS AND MAP MATCHING
--------------------------------------------------
- Resolve task-zone map references using the normalized map catalogue, including opaque map IDs when the API omits normalizedName.
- Synchronize map metadata before task metadata so the task normalizer can resolve zone map IDs.
- Normalize display-name variants such as “The Lab” and “Ground Zero” to the bundled map keys.
- Repair older cached task map references at runtime using map IDs, names and normalized names.
- Match active quest IDs against task IDs, Tarkov data IDs and normalized task names.
- Read active quest status collections from multiple known profile paths and preserve dictionary keys as an ID fallback.
- Export a quest scan diagnostic with detected profile source, scanned quest count, active count and sample statuses.
- Show explicit UI messages for missing quest catalogue, unreadable active quest data, unmatched quest IDs, and objectives without coordinates on the current map.
- SYNC reports the number of downloaded quests, coordinate zones and possible quest-item locations.
- Added regression tests for opaque map IDs, cached map repair and alternate quest identifiers.

QUEST DIAGNOSTICS
----------------
After SYNC.cmd, check the line “Tasks: N quests | X quest zones | Y possible locations”. The web panel also shows active / matched quests and the number of coordinates for the current map. Hover the quest status line for the plugin scan details; the same line is written to BepInEx/LogOutput.log as “SPT Web Radar quest scan”.
- “sources=none” means the client plugin did not find a quest-status collection in the current SPT profile object.
- “active=0” means no Started / AvailableForFinish quest statuses were read.
- active > 0 but matched = 0 means the profile quest IDs do not match the downloaded task catalogue.
- matched > 0 but coordinates = 0 means the active objectives do not provide a TaskZone / possible location for the current map.
