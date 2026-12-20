[简体中文](README.md) · **English**

# D2RNav

Navigation and monster markers for Diablo II: Resurrected on Windows, HD graphics, Hell difficulty. Target game build 95039.

## Repository build · 3.1.0 · BIN

The 12 packages and editor in this checkout use camera positioning and recover map seeds in all five acts. They preserve the original player definitions and select a monster source according to the active lighting path. The filenames retain the previous version number. These builds have their own checksums and have not been published as a new release. The game UI draws both navigation and monster markers. Immunities can change during combat.

The mod metadata sets only the mod name. If you previously used a shared save path, back up your saves first. Your character list may differ. The editor leaves all saves in place.

Choose **one ZIP** by navigation mode and language. Each includes monster markers on the automap. The editor is optional.

| Mode | 简体中文 · zhCN | English · enUS | 한국어 · koKR |
|---|---|---|---|
| Full | [zhCN · Full](packages/D2RNav-3.1.0-zhCN-Full.zip) | [enUS · Full](packages/D2RNav-3.1.0-enUS-Full.zip) | [koKR · Full](packages/D2RNav-3.1.0-koKR-Full.zip) |
| Map | [zhCN · Map](packages/D2RNav-3.1.0-zhCN-Map.zip) | [enUS · Map](packages/D2RNav-3.1.0-enUS-Map.zip) | [koKR · Map](packages/D2RNav-3.1.0-koKR-Map.zip) |
| Head | [zhCN · Head](packages/D2RNav-3.1.0-zhCN-Head.zip) | [enUS · Head](packages/D2RNav-3.1.0-enUS-Head.zip) | [koKR · Head](packages/D2RNav-3.1.0-koKR-Head.zip) |
| Feet | [zhCN · Feet](packages/D2RNav-3.1.0-zhCN-Feet.zip) | [enUS · Feet](packages/D2RNav-3.1.0-enUS-Feet.zip) | [koKR · Feet](packages/D2RNav-3.1.0-koKR-Feet.zip) |

## Installation

1. Exit the game and back up any existing `mods/D2RNav` directory. Extract the ZIP into the game's `mods` directory.
2. Verify `mods/D2RNav/D2RNav.mpq/modinfo.json`. The .mpq suffix belongs to a directory of loose files.
3. Launch with `-mod D2RNav -txt`. All modes and languages share this name. Replace the whole folder to switch packages. Avoid merging files from different builds.

## Modes

- **Full** points towards off-screen targets and marks visible targets with diamonds. It reserves space above the lower HUD.
- **Map** follows the automap. The center, upper-left and upper-right layouts stabilize labels and markers as you move. Closing the map hides both navigation and monster markers.
- **Head** and **Feet** place directions above or below your character.

Monster markers follow automap visibility. Arrows show direction and cannot route around walls. Navigation may take time to acquire a position after loading.

[Package hashes](packages/SHA256SUMS) · [Windows editor](developer/D2RNavBuilder.exe) · [Editor guide in Chinese](developer/README.md) · [Build notes](docs/project.md)


## License

Copyright (c) 2026 D2RHub contributors. The original code and documentation use the [MIT license](LICENSE). Game assets, trademarks, fonts and third-party materials remain the property of their respective owners. This project is unaffiliated with the game publisher.
