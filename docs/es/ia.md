---
title: Editar con IA
parent: Español
nav_order: 13
---

# Editar con un asistente de IA (avanzado)

El editor trae un **servidor MCP** (`mcp_editor.py`). Con él, un asistente de IA compatible con
[MCP](https://modelcontextprotocol.io/), como **Claude**, puede hacer todo lo que haces tú en el editor:
cambiar casillas, poner retos, crear eventos, colocar modelos, cambiar texturas y música, hacer la cinemática,
crear el mod y leer los mensajes del juego.

Puedes pedirle cosas como:
- «Pon un precipicio en la casilla msh20 y una liana en la msh35.»
- «Crea un evento en el que el Mii tire el dado y vuele esas casillas hacia delante.»
- «Crea el mod, pruébalo y dime si el juego da algún error.»

La IA usa las **mismas comprobaciones** que el editor, así que no puede romper el tablero. Si tienes el editor
abierto, se recarga solo con los cambios de la IA.

## Conectarlo
1. En la carpeta del editor, copia **`.mcp.json.example`** y llama a la copia **`.mcp.json`**.
2. Ábrela con el Bloc de notas y cambia las dos rutas: la de tu `python.exe` y la de `mcp_editor.py`.
   ```json
   {
     "mcpServers": {
       "party-mod-editor": {
         "command": "C:\\ruta\\a\\python.exe",
         "args": ["C:\\ruta\\a\\party-mod-editor\\mcp_editor.py"]
       }
     }
   }
   ```
   En JSON, cada `\` de la ruta se escribe doble: `\\`.
3. Abre tu asistente (por ejemplo **Claude Code**) en esa carpeta. Detecta el servidor solo. Si te pregunta,
   permite usarlo.

Si usas otra aplicación (como Claude Desktop), añade el mismo bloque `party-mod-editor` en su archivo de
configuración de MCP.

## Qué puede hacer
La lista completa de herramientas está en el
[README del proyecto](https://github.com/Chamorro2/party-mod-editor#editing-with-an-ai-assistant-mcp).

Las animaciones son la excepción: la IA puede abrir Blender, pero **la animación la haces tú**.
