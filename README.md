# Party Mod Editor

**An open-source, visual board editor for Wii Party mods.**

![Changing a space's type, moving it and adding a vine in Party Mod Editor](docs/editor-demo.gif)

**[⬇ Download the latest release](https://github.com/Chamorro2/party-mod-editor/releases/latest)** · [Also on GameBanana](https://gamebanana.com/tools/25348) · **[📖 Step-by-step guide](https://chamorro2.github.io/party-mod-editor/)** ([en español](https://chamorro2.github.io/party-mod-editor/es/))

Party Mod Editor lets you redesign the Island Tour board of Wii Party (PAL, `SUPP01`) without touching a hex editor: click a space and change its type, drag it somewhere else, add new spaces, put vines, cliffs and rope bridges where you want them, recolour textures, drop in your own 3D models, and press one button to build and install the mod in [PartyLauncher](#requirements).

The editor runs in four languages: **English, Español, Deutsch and Français**.

> Party Mod Editor is a fan project. It is not affiliated with or endorsed by Nintendo.
> It ships **no game files**: every mod is built from *your own* copy of the game.

---

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Using the editor](#using-the-editor)
- [The desktop app (Rust/Tauri)](#the-desktop-app-rusttauri)
- [Editing with an AI assistant (MCP)](#editing-with-an-ai-assistant-mcp)
- [Command-line usage](#command-line-usage)
- [How it works](#how-it-works)
- [Project layout](#project-layout)
- [Project file format](#project-file-format)
- [Limits](#limits)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [Credits](#credits)
- [Legal](#legal)
- [License](#license)

---

## Features

| Area | What you can do |
|---|---|
| **Spaces** | Change the type of any space (normal, forward/back, duel, special, dinosaur, tornado, skull, UFO, eruption…), set how many spaces forward/back, move spaces in 3D, re-route paths, add up to the allowed number of new spaces and auto-spread a stretch of spaces evenly along the path. |
| **Events** | Add extra **vines** (roll and swing forward), **cliffs** (roll or fall into the volcano cave) and **rope bridges** (the player walks across), reusing the game's own challenge code. |
| **Custom events** | Build your own events step by step and place them on spaces, with a 3D model beside the space: banner, die roll, Mii animation, hop, fly, wait, model animation, go to a space (flying or travelling through black), back to the start, swap places, heads or tails, sounds of the game (with previews), effects of the game, camera moves. Comes with ready-made examples (bouncy ball, rocket, heads or tails, crazy swap, back to the start, earthquake). **▶ Preview on the board** plays an event roughly on the 3D view, without opening the game. |
| **New zones** | Put a big model away from the board (a floating island comes as an example), add spaces on it and travel there with an event. |
| **Opening cutscene** | Make a cutscene for the start of a new game: shots taken from the editor's own view, with moves, transitions, shakes and sounds, and a preview in the editor. |
| **Mii accessories** | Every Mii on the board wears up to 3 accessories (a party hat, a crown or your own models) on the head, a hand or the body. |
| **Mii animations** | Make new Mii animations in Blender: the editor builds a rig with the real Mii body and skeleton from your disc, optionally starting from one of the game's animations, and converts it when you build the mod. |
| **Model animations** | Animate your imported models in Blender with keyframes (move, turn, resize) and play them in an event. |
| **Sharing** | Save an event (`.pmevent`) or the whole board (`.pmboard`) with its models and animations to a file, and load ones made by others. |
| **Music** | Put another song of the game on the island or in the volcano cave, choosing it by ear (previews read from your disc). |
| **Textures** | Browse every texture of the board, shift hue/saturation/brightness or replace it with your own image. |
| **3D models** | Import `.fbx` models made in Blender (converted with RiiStudio), place, rotate, scale and duplicate them on the board. |
| **Board shape** | Optional Blender round-trip (`blender.py`) to reshape the terrain itself. |
| **Base map** | Start from the original board or from an already-modified one (`map.brres.lz` from another mod, a `map.brres` or a modified ISO/RVZ). |
| **Build & install** | One button: generates the C++ hooks, packs the mod with the Wii Party Mod SDK and installs it in PartyLauncher. **▶ Test in the game** also opens PartyLauncher and shows the mod's messages while you play. **Check before building** lists what would stop the mod (or may not be what you want) with a *Take me there* button. |
| **Board picture** | Save a big picture (1920×1080) of your board with the mod's name, ready for GameBanana. |
| **Comfort** | Undo/redo (Ctrl+Z / Ctrl+Y), a first-run check of everything the editor needs, a short tour of the editor, and a notice when a new version is out. |
| **Your mod** | Set the mod's name, author, version and description as they will appear in PartyLauncher. |
| **AI editing** | An MCP server lets an AI assistant (e.g. Claude) do everything the editor does: board, challenges, custom events, models, accessories, textures, music, cutscene, sharing and testing; the editor reloads live. |
| **Languages** | UI in English, Spanish, German and French, switchable at any time. |

The 3D view is plain WebGL2 rendered in the browser: the board, the real space models and textures, paths, events and your models.

## Requirements

You need all of these on **Windows**:

1. **Your own Wii Party disc image**, European version (`SUPP01`), as ISO, RVZ, WBFS, WIA or CISO.
2. **PartyLauncher** installed in `%LOCALAPPDATA%\Wii Party Launcher`. The editor uses its bundled `DolphinTool.exe` to read the disc and installs the finished mod there.
3. **Python 3.11+** (tested with 3.14) with **Pillow**:
   ```powershell
   py -m pip install pillow
   ```
   `tkinter` (included with the standard Windows installer) is used for file pickers.
4. **[Wii Party Mod SDK](https://prstance.github.io/wp-mod-sdk/) 0.2.0**, unpacked next to this folder as `..\sdk\WiiParty-ModSDK-0.2.0` (the SDK also needs its compiler, which it sets up itself the first time).
5. **RiiStudio** command line (`rszst.exe`) in `..\tools\RiiStudio\` — only needed to import 3D models.
6. **Blender** — optional, to reshape the terrain and to make new Mii animations.
7. **Microsoft Edge** (preinstalled on Windows) — the editor opens in an Edge app window. Any modern browser works too at `http://127.0.0.1:8765`.

The expected folder layout is:

```
WiiPartyMods\
├─ party-mod-editor\          ← this repository
├─ sdk\WiiParty-ModSDK-0.2.0\
└─ tools\RiiStudio\rszst.exe
```

## Installation

**Easiest:** download `party-mod-editor-windows.zip` from the [latest release](https://github.com/Chamorro2/party-mod-editor/releases/latest), unzip it into `WiiPartyMods\party-mod-editor`, install Pillow (`py -m pip install pillow`) and double-click **`Party Mod Editor.exe`**.

**From source:**

```powershell
cd WiiPartyMods
git clone https://github.com/Chamorro2/party-mod-editor.git
py -m pip install pillow
```

Either way, put the SDK and RiiStudio in the folders shown above.

## Using the editor

1. Double-click **`Party Mod Editor.bat`** (or run the [desktop app](#the-desktop-app-rusttauri)).
2. The first time, choose your Wii Party disc. The editor extracts the board map from it into `cache\` (this takes a moment).
3. Pick your language with the selector at the bottom-left.
4. Edit:
   - **Spaces tab** — click a space on the board. Change its type, drag the yellow dot to move it, set the height, change the next space, add/delete spaces, add events.
   - **Textures tab** — pick a texture, adjust colour or upload an image.
   - **Models tab** — import an `.fbx`, press *Place* and click on the board. Drag the yellow square to move it.
   - **Build tab** — fill in *Your mod* (name, author…), close PartyLauncher and press **Build and install**.
5. Open PartyLauncher and press Play.

Everything is saved automatically to `project.json` while you work.

Mouse controls in the 3D view: **left drag** rotate · **right drag** pan · **wheel** zoom · **click** select.

## The desktop app (Rust/Tauri)

`app-rust/` contains a small native app built with [Tauri 2](https://tauri.app/). It shows a start screen that asks for your disc (and checks that it is `SUPP01`), starts `editor.py` in the background and shows the editor in its own window. Closing the window stops the editor.

Build it (needs [Rust](https://rustup.rs/) and the MSVC build tools):

```powershell
cd app-rust
cargo build --release
```

The executable is `app-rust\target\release\party-mod-editor.exe`. It must live inside the repository folder (it finds `editor.py` by walking up from its own location), or set the `PARTY_MOD_EDITOR` environment variable to the folder.

The chosen disc is stored in `%APPDATA%\party-mod-editor\config.json` and shared with the Python side.

## Editing with an AI assistant (MCP)

`mcp_editor.py` is a [Model Context Protocol](https://modelcontextprotocol.io/) server over stdio. It lets an AI assistant do what the editor does, with the same checks. When the editor is open it reloads automatically with the assistant's changes.

| Area | Tools |
|---|---|
| Board | `view_board`, `view_space`, `set_type`, `move_space`, `set_path`, `add_space`, `delete_space`, `restore_space` |
| Challenges | `add_vine`, `remove_vine`, `add_cliff`, `remove_cliff`, `add_bridge`, `remove_bridge` |
| Custom events | `view_event_options`, `list_events`, `view_event`, `save_event`, `add_preset_event`, `delete_event`, `place_event`, `remove_event_from_space` |
| Models and accessories | `list_models`, `import_model`, `delete_model`, `place_model`, `remove_placed_model`, `add_accessory`, `remove_accessory` |
| Textures, music and mod details | `list_textures`, `set_texture`, `restore_texture`, `set_music`, `set_mod_info` |
| Opening cutscene | `view_intro`, `set_intro` |
| Animations | `new_animation` (opens Blender, where a person animates it), `delete_animation` |
| Sharing | `export`, `import` (`.pmevent` / `.pmboard`) |
| Build and test | `build_mod`, `read_game_log`, `check_setup` |

Copy `.mcp.json.example` to `.mcp.json` and fix the paths to your Python and to `mcp_editor.py`:

```json
{
  "mcpServers": {
    "party-mod-editor": {
      "command": "C:\\path\\to\\python.exe",
      "args": ["C:\\path\\to\\party-mod-editor\\mcp_editor.py"]
    }
  }
}
```

## Command-line usage

| Command | What it does |
|---|---|
| `python editor.py` | Starts the local server on port 8765 and opens the editor window. `--no-window` starts only the server. |
| `python build_mod.py` | Builds the mod from `project.json` and installs it in PartyLauncher (same as the *Build and install* button). |
| `python mcp_editor.py` | MCP server (stdio). |
| `blender --python blender.py` | Creates/opens `board.blend` to reshape the terrain. |

Environment variables: `PARTY_MOD_DISC` (path to the disc image, overrides the saved one), `PARTY_MOD_EDITOR` (project folder, for the desktop app).

## How it works

```
 your disc ──DolphinTool──► cache/map.brres ──┐
                                              │  editor.py (HTTP server, 127.0.0.1:8765)
 project.json ◄── app/index.html (WebGL) ────┤      ▲
 textures/edited/                           │      │ mcp_editor.py (AI)
 models/                                      ▼
                         build_mod.py ── patched map.brres.lz
                              │          + generated C++ (generated_events.cpp, generated_models.cpp)
                              │          + wpmod.json
                              ▼
                     Wii Party Mod SDK ──► .wpmod package ──► PartyLauncher
```

- **Spaces** are bones of the board model (`mr001/map.brres`, models `m001_77` island and `m001_78` cave) with user data (`ms_type`, …). Their `connect` children point to the next space. `spaces.py` reads and writes them; `new_spaces.py` clones a space (bone + connect + mesh + material) to add new ones.
- **Textures** are decoded/encoded by `textures.py` and patched back into the map.
- **Events** (vines, cliffs, bridges) cannot be expressed in the map alone: `events.py` generates C++ that hooks the game (`Island_challengeActions`, `Tarzan_action`, `Player_step`) and creates extra instances of the game's own challenge actions.
- **Models** are converted from FBX to BRRES with RiiStudio (`models.py`) and placed by generated C++ hooked into `Island_setupBoard` / `Island_calc` / `Island_destroy`.
- **The mod** is described by `wpmod.json`, generated from `wpmod.template.json` plus the *Your mod* info, then packed and compiled by the SDK.

## Project layout

| Path | Purpose |
|---|---|
| `Party Mod Editor.bat` | Launcher for Windows. |
| `editor.py` | Local HTTP server + API used by the web UI; opens the Edge app window. |
| `app/index.html` | The whole editor UI (HTML/CSS/JS, WebGL2). |
| `app/i18n.js` | Translations (es/en/de/fr). |
| `spaces.py` | Read/apply space types, positions and paths in `map.brres`. |
| `new_spaces.py` | Add new spaces by cloning existing ones. |
| `geometry.py` | Minimal BRRES/MDL0 reader/writer (standard library only). |
| `textures.py` | Texture export/import. |
| `events.py` | Vines, cliffs and bridges: validation and C++ generation. |
| `custom_events.py` | Custom events: validation and C++ generation. |
| `anims.py`, `blender_anim.py` | Mii and model animations: Blender files and conversion to the game's format (with RiiStudio). |
| `intro.py` | Opening cutscene: validation and C++ generation. |
| `sounds.py` | Previews of the game's sounds (read from the disc's sound archive). |
| `music.py` | The board's music: previews of the game's songs (from the disc) and the C++ that plays the chosen one. |
| `share.py` | Export/import of events (`.pmevent`) and boards (`.pmboard`). |
| `models.py` | Import 3D models with RiiStudio and generate placement code. |
| `blender.py`, `blender_export.py`, `blender_import.py` | Blender round-trip for the terrain shape. |
| `build_mod.py` | Build and install the mod; reading discs and base maps. |
| `legacy.py` | Upgrades projects made with older versions (Spanish file names and JSON keys). |
| `mcp_editor.py` | MCP server for AI assistants. |
| `wpmod.template.json` | Template for the mod manifest. |
| `models/example/` | Example models: a tree and a floating island for new zones. |
| `models/accessories/` | The party hat and the crown for Mii accessories. |
| `models/ball/` | The beach ball used by the bouncy-ball event. |
| `app-rust/` | Native desktop app (Tauri 2). |

Generated at runtime and **not** in the repository: `cache/`, `build/`, `files/`, `textures/original/`, `textures/index.png`, `project.json`, `wpmod.json`, `generated_*.cpp`, `board.blend`, `base/`, `animations/`.

## Project file format

`project.json` holds everything you changed (never game data). Projects made with older versions, which used Spanish keys, are upgraded automatically when the editor starts:

```jsonc
{
  "mod":     {"name": "Crazy spaces", "author": "Ana", "version": "1.0.0", "description": "..."},
  "spaces":  {"msh12": {"type": 6, "pos": [x, y, z], "value": 3}},     // per-space changes
  "links":   {"connect2": "msh73"},                                    // re-routed paths (connect bone -> target)
  "added":   [{"name": "msh73", "template": "msh2", "pos": [x, y, z], "target": "msh3"}], // added spaces
  "vines":   [{"space": "msh20"}],                                     // extra vines
  "cliffs":  [{"space": "msh31"}],                                     // extra cliffs
  "bridges": [{"space": "tmsh4"}],                                     // extra bridges
  "models":  {"tree": {"source": "C:/.../tree.fbx"}},                 // imported models
  "placed":  [{"model": "tree", "pos": [x, y, z], "rotation": 0, "scale": 1}]
}
```

Space type ids: 0 normal, 1 forward, 2 back, 3 duel, 4 special, 5 dinosaur, 6 tornado, 7 skull, 8 UFO, 9 step, 10 path point, 11 eruption.

## Limits

- Only the PAL version (`SUPP01`) and only the Island Tour board (`mr001`) for now.
- Extra vines, cliffs and bridges are capped (the editor shows how many are left). Bridges always have the original bridge's length, because the game computes the plank count globally.
- Imported models: no skeleton; they can be moved, turned and resized with keyframes (Model animations), not bent.
- The number of new spaces and placed models is limited (shown in the editor).

## Troubleshooting

- **"Can't find your disc"** — choose it again in the *Build* tab or the desktop app. It must be `SUPP01`.
- **"Not installed: close PartyLauncher"** — PartyLauncher keeps its own copy of mods; close it and build again.
- **The editor window closed** — run `Party Mod Editor.bat` again. The log is in `cache\editor.log`.
- **Model import fails** — check that `rszst.exe` is in `..\tools\RiiStudio\`, and that textures are next to the `.fbx`.

## Contributing

Contributions of every size are welcome — new translations, other boards, other regions, bug fixes, docs. Read **[CONTRIBUTING.md](CONTRIBUTING.md)**.

## Credits

- The art of the editor is inspired by [Board Game Island Spots Editor](https://gamebanana.com/tools/23632) by [Dorian15](https://gamebanana.com/members/4937628).
- The layout (colours, side bar, cards and buttons) is inspired by [PartyLauncher](https://github.com/prstance/wp-launcher) by [prstance](https://github.com/prstance).

Thanks to both for the ideas!

Party Mod Editor was built by Chamorro2 with the help of an AI assistant (Claude). Ideas, design decisions and in-game testing are mine; most of the code was written with AI.

## Legal

Wii Party is a trademark of Nintendo. This project is not affiliated with, endorsed or sponsored by Nintendo.
The repository contains **no** game data (no maps, textures, models or code from the game). Users must supply their own legally obtained copy of the game. Please do not open issues or pull requests containing game files.

## License

[MIT](LICENSE) © Party Mod Editor contributors.
