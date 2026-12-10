---
title: Instalación
parent: Español
nav_order: 1
---

# Instalación

El editor funciona en **Windows**. Necesitas estas cosas (las dos últimas solo para algunas herramientas):

| Qué | Para qué | ¿Obligatorio? |
|---|---|---|
| Tu disco de **Wii Party europeo** (`SUPP01`) en ISO, RVZ o WBFS | El mod se fabrica a partir de **tu propio disco**: el editor no trae archivos del juego | Sí |
| **[PartyLauncher](https://github.com/prstance/wp-launcher)** | Es donde se instala y se juega el mod | Sí |
| **[Python](https://www.python.org/downloads/)** 3.11 o más nuevo, con **Pillow** | El editor está hecho en Python | Sí |
| **[Wii Party Mod SDK](https://prstance.github.io/wp-mod-sdk/) 0.2.0** | Convierte tus cambios en un mod | Sí |
| **[RiiStudio](https://github.com/riidefi/RiiStudio/releases)** | Importar modelos 3D y animaciones | Solo para modelos |
| **[Blender](https://www.blender.org/download/)** | Hacer animaciones y cambiar la forma del terreno | Solo para animaciones |

## Paso a paso

### 1. Instala PartyLauncher
Descárgalo de su página e instálalo. Ábrelo una vez para comprobar que tu disco funciona, y ciérralo.

### 2. Instala Python y Pillow
1. Descarga Python de [python.org](https://www.python.org/downloads/) e instálalo. En la primera pantalla marca
   **«Add python.exe to PATH»**.
2. Abre **PowerShell** (búscalo en el menú Inicio) y escribe:
   ```powershell
   py -m pip install pillow
   ```

### 3. Prepara las carpetas
Crea una carpeta llamada `WiiPartyMods` (por ejemplo en Documentos) y deja dentro esto:

```
WiiPartyMods\
├─ party-mod-editor\              el editor
├─ sdk\WiiParty-ModSDK-0.2.0\     el SDK descomprimido
└─ tools\RiiStudio\rszst.exe      RiiStudio (opcional)
```

1. Descarga **`party-mod-editor-windows.zip`** de la
   [última versión](https://github.com/Chamorro2/party-mod-editor/releases/latest) y descomprímelo en
   `WiiPartyMods\party-mod-editor`.
2. Descarga el **SDK 0.2.0** y descomprímelo en `WiiPartyMods\sdk\WiiParty-ModSDK-0.2.0`.
3. (Opcional) Descarga **RiiStudio** y copia `rszst.exe` en `WiiPartyMods\tools\RiiStudio\`.

### 4. Abre el editor
Haz doble clic en **`Party Mod Editor.exe`**. La primera vez:

1. Pulsa **«Elegir disco…»** y elige tu copia de Wii Party.
2. Pulsa **«Abrir el editor»**. La primera vez tarda un poco: saca el mapa de la isla de tu disco.
3. Sale la ventana **«¡Bienvenido a Party Mod Editor!»**, que comprueba si tienes todo:

![La ventana de bienvenida](../img/es/bienvenida.jpg)

- Una marca verde quiere decir que lo tienes.
- Una cruz roja quiere decir que falta y es obligatorio. Debajo pone cómo conseguirlo.
- Si falta algo opcional, puedes usar el resto del editor igual.

Esta ventana se puede volver a abrir en **Crear mod › Comprobar lo que necesita el editor**.

### 5. El recorrido
Después sale un **recorrido** que te enseña cada parte del editor. Puedes verlo otra vez en
**Crear mod › Recorrido por el editor**.

![El recorrido por el editor](../img/es/recorrido.jpg)

¡Listo! Sigue con **[Tu primer mod](primer-mod)**.

{: .note }
Si algo no funciona, mira **[Problemas frecuentes](problemas)**.
