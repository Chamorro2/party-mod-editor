---
title: Installation
parent: English
nav_order: 1
---

# Installation

The editor runs on **Windows**. You need these things (the last two only for some tools):

| What | What for | Required? |
|---|---|---|
| Your **European Wii Party** disc (`SUPP01`) as ISO, RVZ or WBFS | The mod is made from **your own disc**: the editor ships no game files | Yes |
| **[PartyLauncher](https://github.com/prstance/wp-launcher)** | Where the mod is installed and played | Yes |
| **[Python](https://www.python.org/downloads/)** 3.11 or newer, with **Pillow** | The editor is written in Python | Yes |
| **[Wii Party Mod SDK](https://prstance.github.io/wp-mod-sdk/) 0.2.0** | Turns your changes into a mod | Yes |
| **[RiiStudio](https://github.com/riidefi/RiiStudio/releases)** | Importing 3D models and animations | Only for models |
| **[Blender](https://www.blender.org/download/)** | Making animations and reshaping the terrain | Only for animations |

## Step by step

### 1. Install PartyLauncher
Download it from its page and install it. Open it once to check your disc works, then close it.

### 2. Install Python and Pillow
1. Download Python from [python.org](https://www.python.org/downloads/) and install it. On the first screen tick
   **"Add python.exe to PATH"**.
2. Open **PowerShell** (search for it in the Start menu) and type:
   ```powershell
   py -m pip install pillow
   ```

### 3. Set up the folders
Make a folder called `WiiPartyMods` (for example in Documents) and put this inside:

```
WiiPartyMods\
├─ party-mod-editor\              the editor
├─ sdk\WiiParty-ModSDK-0.2.0\     the unzipped SDK
└─ tools\RiiStudio\rszst.exe      RiiStudio (optional)
```

1. Download **`party-mod-editor-windows.zip`** from the
   [latest release](https://github.com/Chamorro2/party-mod-editor/releases/latest) and unzip it into
   `WiiPartyMods\party-mod-editor`.
2. Download the **SDK 0.2.0** and unzip it into `WiiPartyMods\sdk\WiiParty-ModSDK-0.2.0`.
3. (Optional) Download **RiiStudio** and copy `rszst.exe` into `WiiPartyMods\tools\RiiStudio\`.

### 4. Open the editor
Double-click **`Party Mod Editor.exe`**. The first time:

1. Press **"Choose disc…"** and pick your copy of Wii Party.
2. Press **"Open the editor"**. The first time takes a moment: it extracts the island map from your disc.
3. The **"Welcome to Party Mod Editor!"** window checks whether you have everything:

![The welcome window](../img/en/bienvenida.jpg)

- A green tick means you have it.
- A red cross means it's missing and required. It says below how to get it.
- If something optional is missing, you can still use the rest of the editor.

You can open this window again in **Build mod › Check what the editor needs**.

### 5. The tour
Then a **tour** shows you each part of the editor. You can watch it again in
**Build mod › Tour of the editor**.

![The tour of the editor](../img/en/recorrido.jpg)

Done! Go on to **[Your first mod](first-mod)**.

{: .note }
If something doesn't work, see **[Troubleshooting](troubleshooting)**.
