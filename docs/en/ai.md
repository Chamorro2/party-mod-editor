---
title: Editing with AI
parent: English
nav_order: 13
---

# Editing with an AI assistant (advanced)

The editor comes with an **MCP server** (`mcp_editor.py`). With it, an AI assistant that supports
[MCP](https://modelcontextprotocol.io/), such as **Claude**, can do everything you do in the editor: change
spaces, add challenges, make events, place models, change textures and music, make the cutscene, build the mod
and read the game's messages.

You can ask it things like:
- "Put a cliff on space msh20 and a vine on msh35."
- "Make an event where the Mii rolls the die and flies that many spaces forward."
- "Build the mod, test it and tell me if the game shows any error."

The AI uses the **same checks** as the editor, so it can't break the board. If the editor is open, it reloads
by itself with the AI's changes.

## Connecting it
1. In the editor's folder, copy **`.mcp.json.example`** and name the copy **`.mcp.json`**.
2. Open it in Notepad and change the two paths: your `python.exe` and `mcp_editor.py`.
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
   In JSON, every `\` in a path is written twice: `\\`.
3. Open your assistant (for example **Claude Code**) in that folder. It finds the server by itself; if it asks,
   allow it.

If you use another app (such as Claude Desktop), add the same `party-mod-editor` block to its MCP settings file.

## What it can do
The full list of tools is in the
[project README](https://github.com/Chamorro2/party-mod-editor#editing-with-an-ai-assistant-mcp).

Animations are the exception: the AI can open Blender, but **you do the animating**.
