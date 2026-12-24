# Maps and coordinate data

## Map artwork is not included

This repository intentionally contains **no map artwork**. The `maps/` directory contains only `.gitkeep`.

To use the radar, place your own legally obtained SVG map files in `maps/` using these exact filenames:

- `Customs.svg`
- `Factory.svg`
- `GroundZero.svg`
- `Interchange.svg`
- `Labs.svg`
- `Lighthouse.svg`
- `Reserve.svg`
- `Shoreline.svg`
- `StreetsOfTarkov.svg`
- `Terminal.svg`
- `Woods.svg`

The server exposes map metadata even when an SVG is absent, but the corresponding map view cannot be rendered until the matching SVG is supplied. The project does not download map artwork automatically.

Do not commit map files to this repository unless you have permission to redistribute them. The `.gitignore` excludes `maps/*.svg` by default.

## Coordinate metadata

World bounds, coordinate rotation and floor-height ranges are coordinate metadata maintained in `server.py`. Some values are based on the public Tarkov.dev `maps.json` data:
https://github.com/the-hideout/tarkov-dev/blob/main/src/data/maps.json

For Interchange, explicit SVG bounds are used: top-left world corner `(598, -442)`, bottom-right `(-433, 426)`, coordinate rotation `180°`.

The SVG viewBox and layer IDs must match the coordinate metadata expected by the radar. Floor groups use IDs such as `Ground_Level`, `First_Floor` and `Second_Floor`. Check alignment in a local SPT raid before relying on marker precision.

This project is unofficial and is not affiliated with Battlestate Games, SPT or Tarkov.dev.
