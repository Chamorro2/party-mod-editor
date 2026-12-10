---
title: Troubleshooting
parent: English
nav_order: 12
---

# Troubleshooting

## Installing or opening the editor

**"That disc is…". It must be European Wii Party (SUPP01)**
: The editor only works with the European (PAL) version of the game. Pick a `SUPP01` copy as ISO, RVZ or WBFS.

**"Can't start Python"**
: Install Python from [python.org](https://www.python.org/downloads/) ticking **"Add python.exe to PATH"**, and
  open the editor again.

**The welcome window shows ❌**
: Below each ❌ it says what's missing and where to put it. Most often: the SDK isn't in
  `WiiPartyMods\sdk\WiiParty-ModSDK-0.2.0`, or Pillow is missing (`py -m pip install pillow` in PowerShell).

**"The editor has closed: close this window and open Party Mod Editor again"**
: The background program stopped. Close the window and open it again. Your work is saved.

## Editing

**"the path goes round in a circle"**
: You made a path go back on itself, and in the game the screen would go black. Change the **Next space** so the
  path keeps going forward.

**I can't put a vine, a cliff or an event on a space**
: They only go on island spaces that don't already have a game event or another challenge. The editor explains
  why below each button.

**"The AI changed the project at the same time: reloaded"**
: An AI (through the MCP) changed the board while you were editing. The editor reloads: repeat your last change.

## Building the mod

**"⛔ Nothing was built: fix the problems of “Check before building” first."**
: Look at the **🔍 Check before building** list and press **Take me there** on each ⛔.

**"PartyLauncher is open (maybe with the game). Shall I close it to install the mod?"**
: PartyLauncher must be closed to install the mod. Say yes, or close it yourself and build again.

**"I can't find RiiStudio"**
: Importing models needs `rszst.exe` in `WiiPartyMods\tools\RiiStudio\`.

**"the converted model is empty (does it have a skeleton or no faces?)"**
: Export the model from Blender with **File › Export › FBX**, without a skeleton, and with visible faces.

**"note: … is exclusive: only one enabled mod at a time can use it"**
: Not an error. It means only one enabled mod at a time can use that part of the game (for example the extra
  vines). If another mod uses it too, disable it in PartyLauncher.

## In the game

**I don't see my changes**
: Check the mod is **enabled** in PartyLauncher and that you're playing **Board Game Island**. If you changed
  something afterwards, press **Build and install** again.

**The game closes or goes black**
: Use **▶ Test in the game**: below it, **the game's messages** say what your mod was doing. If you don't know
  what they mean, open an issue on [GitHub](https://github.com/Chamorro2/party-mod-editor/issues) and paste them.

## Something else?
Ask on [GitHub](https://github.com/Chamorro2/party-mod-editor/issues) or on the
[GameBanana](https://gamebanana.com/tools/25348) page.
