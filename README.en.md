[简体中文](README.md) · **English**

# D2RNav

Navigation and monster markers for Diablo II: Resurrected on Windows, HD graphics. Target game build 95039.

Normal, Nightmare and Hell share one solver. When several layouts fit the landing, the solver favors Hell. In the Tower it also checks which stair you left on the previous floor. Until the difficulty is clear, Normal and Nightmare may show the wrong exit or use Hell immunity colors for regular monsters. [Offline route checks](docs/destinations.md)

## [Version 4.3.0](VERSION) · [GitHub](https://github.com/gjy991229/D2RNav/releases) · [Gitee](https://gitee.com/garyi7e/D2RNav/releases)

New directions lead to Izual’s spawn point, Lam Esen’s Tome, two red portals in Act V and the stairs back from the Throne of Destruction. This release improves new game detection, Tower stair selection and Act III jungle routes. The editor now offers Chinese, English and Korean menus and 13 preview resolutions.

All 12 packages and the editor use camera positioning and recover map seeds in all five acts. They preserve the original player definitions and select a monster source according to the active lighting path. The game UI draws both navigation and monster markers. Immunities can change during combat.

All four modes and editor exports include `"savepath": "../"` in `modinfo.json` to share the base game's character directory. Back up your saves before updating. The editor leaves all saves in place.

Choose **one ZIP** by navigation mode and language. Each includes monster markers on the automap. The editor is optional.

| Mode | 简体中文 · zhCN | English · enUS | 한국어 · koKR |
|---|---|---|---|
| Full | [zhCN · Full](packages/D2RNav-4.3.0-zhCN-Full.zip) | [enUS · Full](packages/D2RNav-4.3.0-enUS-Full.zip) | [koKR · Full](packages/D2RNav-4.3.0-koKR-Full.zip) |
| Map | [zhCN · Map](packages/D2RNav-4.3.0-zhCN-Map.zip) | [enUS · Map](packages/D2RNav-4.3.0-enUS-Map.zip) | [koKR · Map](packages/D2RNav-4.3.0-koKR-Map.zip) |
| Head | [zhCN · Head](packages/D2RNav-4.3.0-zhCN-Head.zip) | [enUS · Head](packages/D2RNav-4.3.0-enUS-Head.zip) | [koKR · Head](packages/D2RNav-4.3.0-koKR-Head.zip) |
| Feet | [zhCN · Feet](packages/D2RNav-4.3.0-zhCN-Feet.zip) | [enUS · Feet](packages/D2RNav-4.3.0-enUS-Feet.zip) | [koKR · Feet](packages/D2RNav-4.3.0-koKR-Feet.zip) |

## Installation

1. Exit the game and back up any existing `mods/D2RNav` directory. Extract the ZIP into the game's `mods` directory.
2. Verify `mods/D2RNav/D2RNav.mpq/modinfo.json`. The .mpq suffix belongs to a directory of loose files.
3. Launch with `-mod D2RNav -txt`. All modes and languages share this name. Replace the whole folder to switch packages. Avoid merging files from different builds.

Re-export custom packages with the new builder. Only **Map** includes the original `units.sprite` and `units.lowend.sprite`. If you merge mods manually, use the Map copies of these two files in `data/hd/global/ui/automap/`.

## Modes

- **Full** points towards off-screen targets and marks visible targets with diamonds. It reserves space above the lower HUD.
- **Map** follows the automap. The center, upper-left and upper-right layouts stabilize labels and markers as you move. Closing the map hides both navigation and monster markers.
- **Head** and **Feet** place directions above or below your character.

The editor and all four standard modes use 80% scale for navigation labels, arrows and monster markers. Monster positions retain the original map projection.

Standard packages show directions to the Summoner, Nihlathak, Radament, Izual and Lam Esen’s Tome. Izual and the Summoner are marked at their spawn points. They hide navigation arrows and labels only for Blood Raven, the Countess, Andariel, the Cow King and Mephisto. Area entrances and live monster markers remain visible. The editor uses the same settings on first launch and reset. You can enable named boss directions manually. The six Uber bosses have no preset navigation targets.

Pixel1024 uses the original automap icons. The standard preset shows a red dot only for errors. Monster markers follow automap visibility. Arrows show direction and cannot route around walls. Navigation may take time to acquire a position after loading.

Red borders mark Dolls, Souls and Moon Lords. The editor lets you rename or hide individual labels, change colors, or export navigation alone. The Cow King name is hidden by default. A confirmed King has a red boss marker with gold horns. Empty modifier and immunity columns disappear together, leaving the crown and any named aura visible. Ordinary followers use regular dots. In the Secret Cow Level, hollow rings mark where ordinary cows were last seen as you walked or teleported away. Positions persist off screen, refresh on return, and clear on loading or leaving the area. A ring cannot confirm whether a cow is still alive or at that location.

[Package hashes](packages/SHA256SUMS) · [Windows editor](developer/D2RNavBuilder.exe) · [Editor guide in Chinese](developer/README.md) · [Build notes](docs/project.md)


## License

Copyright (c) 2026 D2RHub contributors. The original code and documentation use the [MIT license](LICENSE). Game assets, trademarks, fonts and third-party materials remain the property of their respective owners. This project is unaffiliated with the game publisher.
