## 1.0.4 — Lobby favorites and loot subcategories
- Browse the full cached SPT item catalogue before entering a SOLO raid.
- Search and star items; favorites are stored in the same browser and shared with raid view.
- Expand categories and select multiple subcategories for catalogue and raid filters.
- Added a token-protected item catalogue endpoint and regression tests.

## 1.0.3 — Windows PowerShell native argument hotfix
- Removed embedded quotation marks from the Python smoke-test command; Windows PowerShell 5.1 can no longer strip them before Python receives the code.
- The check now prints Python's version tuple without string literals.
- No radar UI, game scanning, marker, loot, quest, Hideout or map behavior changed.

## 1.0.2 — Windows PowerShell setup hotfix
- Save PowerShell installers as UTF-8 with BOM so Windows PowerShell 5.1 parses Russian text correctly.
- Switch the setup console to UTF-8 before launching PowerShell.
- Quote the embedded Python smoke-test command in a PowerShell-safe way.
- No radar UI, marker, loot, quest, Hideout or map behavior changed.

## 1.0.1 — Final visual polish and guided setup
- Replaced the tiny vertical badge with a large up/down arrow filling almost the whole loot or actor marker; markers expand slightly when needed for readability.
- Replaced the corpse X with a custom skull icon while preserving corpse-type colour coding and labels.
- Added an in-panel Hideout legend explaining the turquoise #58D8E8 highlight.
- Documented that Hideout highlighting is based on the next available station upgrade level and the current SPT profile levels.
- Added SETUP.cmd / Setup.ps1 for guided prerequisite checks, optional winget installation of Python 3.12 and .NET 10 SDK, SPT folder selection, NuGet restore, plugin compilation/install and initial data sync.
- Kept INSTALL.cmd as a compatibility alias and made START / SYNC / DEMO / TEST work with either py -3 or python.

## 1.0.0 — Final interface and quality-of-life pass
- Put the above/below height cue inside the circular loot/entity marker as a compact in-marker badge.
- Replaced quest-zone and possible quest-item location symbols with magnifying-glass markers.
- Added a separate map loot-label font-size control, independent of loot icon size and actor nickname size.
- Reorganized layer controls into Entities, Loot, Quests, Map and General groups; Entities has a master toggle and individual layer switches.
- Added a manual minimum-price field synchronized with the range slider at unit precision.
- Added a draggable desktop sidebar-width / mobile sidebar-height splitter and one-click sidebar hide/show.
- Made loot, nearest entities, detected corpses and active quests collapsible, with remembered open/closed state.
- Moved coordinates, quest diagnostics and map-source information into a collapsed technical-information section.
- Preserved per-layout desktop/mobile settings.

## 0.7.2 — Quest tracking and map matching
- Resolve task-zone map IDs through the normalized map catalogue, including opaque IDs without normalizedName.
- Sync map metadata before tasks and report the number of tasks, zones and possible item locations.
- Normalize map display-name variants and repair map references in existing task caches at runtime.
- Match active SPT quest IDs against task IDs, Tarkov data IDs and normalized names.
- Read quest status collections from multiple profile paths, preserve dictionary keys as ID fallbacks, and support enum/string/numeric status values.
- Add live quest-source diagnostics to the plugin log and web UI.
- Distinguish missing task catalogue, unreadable active quest data, ID mismatches and quests without coordinates on the current map.
- Added regression tests for opaque map IDs and alternate task identifiers.

## 0.7.1 — Loot labels and favourite markers
- Show each loot item's name in both map display modes: beside its item icon, or beside the simple dot when icons are disabled.
- Keep the existing close-zoom label behavior to avoid clutter when viewing the whole map.
- Give favourite loot a cyan outline and a small cyan corner dot in both display modes; favourite labels use the same cyan accent.
- Keep map loot labels name-only; prices remain in the loot list and item details.

# Changelog

## 0.3.0

- Bundled all 11 user-provided SVG maps.
- Removed manual four-point calibration and its API/UI.
- Added automatic world X/Z to SVG coordinate mapping using Tarkov.dev map bounds and rotation metadata.
- Added per-map floor selection, automatic height-based layer switching where ranges are available, and manual floor overrides.
- Added SVG viewBox parsing and local SVG rendering; map artwork no longer needs to download at runtime.
- Added explicit Interchange SVG bounds and coordinate mapping as the first verified alignment target.
- Added a note that Labs alignment is provisional because the current map metadata does not expose an SVG-backed interactive map entry.

## 0.2.0

- Bot markers show a short forward direction line; height difference uses up/down arrows.
- Added nearest-bot list with distance and elevation.
- Added loot scanning diagnostics and broader IL2CPP collection handling.
- Added filters for active quest requirements, ammo, valuables, barter, keys, medical, weapons, food and other items.
- Added item search, minimum price, and price/distance sorting.
- Added local SPT quest-template matching and static JSON item/task metadata sync.
- Updated client plugin references for the SPT 5.0 IL2CPP/NuGet toolchain.


## 0.4.0
- Reworked the UI into Desktop and Mobile layouts with a header switch and dedicated PC/PHONE startup URLs.
- Moved controls, loot and nearby bots into a left sidebar on Desktop; kept a compact bottom panel on Mobile.
- Added persistent user color customization for player, BEAR, USEC, Scav, bosses, other bots and loot.
- Exported faction side from the SPT client plugin for BEAR/USEC-specific marker colors.
- Fixed loot categories: quest-required items retain their real item category and can appear in both category filters and the active-quest filter.
- Added lazy item icon retrieval from Tarkov.dev item `baseImageLink` / `assets.tarkov.dev`; icons are cached locally and shown in loot rows, item details and map markers.


## 0.5.0
- Added a versioned item-category rules table (`data/item_category_rules.json`) and a full generated item catalog (`cache/item_catalog.json` + CSV export).
- Switched primary item sync to Tarkov.dev GraphQL with Russian names, `types`, category/handbook hierarchy, images, market data and per-trader `sellFor` offers; retained static JSON fallback.
- Added deterministic primary category mapping for ammo, valuables, barter, keys, medical, weapons, mods, armor, gear, food, grenades, containers, collectibles and other.
- Reworked loot valuation: use the best available RUB sale estimate from market average or trader cash offers, with local SPT handbook base price as fallback.
- Item detail now lists flea average and individual trader prices.
- Replaced player/bot dots and forward sticks with direction-oriented triangular arrowheads.
- Added independent controls for marker size, nickname font size and nickname visibility.
- Removed the quest loot filter from the UI; the quest module remains postponed.


## 0.5.1 — JSON API hotfix
- Removed the retired GraphQL API from the SYNC path; the current Tarkov.dev JSON API is the primary source.
- Parse the actual `data.items` object, item translation dictionary and trader directory.
- Convert `sellToTrader` ID-based offers into normalized trader prices.
- Resolve item names through Russian translations, then `wikiLink`, then `normalizedName`.
- Match Valuables by handbook category ID before the general Barter item type.
- Reject partial item catalogues under 1,000 records and preserve the previous valid cache.
- Skip quest synchronization while the quest module is postponed.


## 0.5.2 — Boss markers and compact loot labels
- Added individual compact badges for known bosses and special NPCs, with a separate heading arrow overlay.
- Added matching boss badges to the nearest-bots list.
- Added adaptive map loot labels at close zoom, with overlap suppression and a persisted show/hide toggle.
- Loot list now displays short names and a secondary descriptor; ammo displays its caliber separately.
- Preserved item properties and normalized common Tarkov caliber enums from the JSON item feed.
- Added caliber and caliberLabel to the generated item catalogue CSV.


## 0.5.3 — Floor merge and loot height
- Loot map markers and list entries now show the same above/below indicator as bots, controlled by the existing vertical toggle.
- Loot details include the vertical difference from the player in metres.
- Added a floor merge mode: the selected floor is composited over the default floor at 100% / 32% opacity respectively.
- Added a persistent Merge toggle beside the floor selector.
- Corrected SVG layer draw order when the base floor appears after the selected floor in the source file.
- Floor changes now preserve the current pan position.


## 0.6.0 — Global layers and progression
- Added independent persisted visibility switches for loot, PMC/player actors, ordinary bots/entities, bosses, quests, exits/transits and Hideout highlighting.
- Added browser-persisted item favourites, star controls in loot rows/details, a favourites filter and favourite map rings.
- Replaced the numeric minimum-price field with an adaptive range slider.
- Added independent player, entity and loot marker sizes.
- Added a forward heading ray for the local player.
- Added JSON API sync and cache files for tasks, maps and Hideout, with Russian translations and independent fallback retention.
- Normalized active task objectives, TaskZone polygons, possible quest-item locations, map extracts and transits.
- Added active quest region overlays and a collapsible current-map objective list.
- Exported Hideout station levels from the SPT profile and highlighted next-upgrade items in cyan.
- Preserved detailed static quest objectives when merging local SPT task item requirements.
- Added regression tests for progression data normalization and sync.


## 0.7.0 — Corpses, map cleanup and interface
- Added best-effort corpse discovery through dead Player.Corpse references and corpse/player-related GameWorld collections.
- Exported corpse position, owner kind, BOT/PLAYER owner type, side, role, nickname and profile ID when available.
- Added an independent corpse visibility switch, map markers, list/count and click details.
- Added loot map display modes: item icons or dots with item-name-only labels.
- Removed prices and secondary category/caliber text from map loot labels; prices remain in the list and details.
- Replaced actor direction triangles with small circular markers and thin forward heading rays for all actors.
- Removed the fallback coordinate grid and replaced it with a clean gradient background.
- Refined the cold-blue interface, responsive panels, controls and list styling.
- Added separate persisted preferences for Desktop and Mobile layouts.
- Added synthetic typed corpses to DEMO and regression tests for corpse data propagation.
- C# plugin remains uncompiled in this environment because .NET 10 SDK and SPT 5.0.0 assemblies are unavailable; verify corpse discovery in-game.
