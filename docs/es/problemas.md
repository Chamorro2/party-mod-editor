---
title: Problemas frecuentes
parent: Español
nav_order: 12
---

# Problemas frecuentes

## Al instalar o abrir el editor

**«Ese disco es…». Tiene que ser Wii Party europeo (SUPP01)**
: El editor solo funciona con la versión europea (PAL) del juego. Elige una copia `SUPP01` en ISO, RVZ o WBFS.

**«No puedo arrancar Python»**
: Instala Python desde [python.org](https://www.python.org/downloads/) marcando **«Add python.exe to PATH»**,
  y vuelve a abrir el editor.

**En la ventana de bienvenida sale ❌**
: Debajo de cada ❌ pone qué falta y dónde ponerlo. Lo más habitual: el SDK no está en
  `WiiPartyMods\sdk\WiiParty-ModSDK-0.2.0`, o falta Pillow (`py -m pip install pillow` en PowerShell).

**«El editor se ha cerrado: cierra esta ventana y vuelve a abrir Party Mod Editor»**
: El programa de fondo se cerró. Cierra la ventana y vuelve a abrirlo. Tu trabajo está guardado.

## Al editar

**«El camino da vueltas en círculo»**
: Has hecho que un camino vuelva hacia atrás, y en el juego la partida se quedaría en negro. Cambia la
  **Siguiente casilla** para que el camino siga hacia delante.

**No puedo poner una liana, un precipicio o un evento en una casilla**
: Solo se pueden poner en casillas de la isla que no tengan ya un evento del juego ni otro reto.
  El editor te explica el motivo debajo de cada botón.

**«La IA cambió el proyecto a la vez: se ha recargado»**
: Una IA (con el MCP) cambió el tablero mientras editabas. El editor se recarga: repite tu último cambio.

## Al crear el mod

**«⛔ No se ha creado nada: antes arregla los problemas de “Revisar antes de crear”»**
: Mira la lista de **🔍 Revisar antes de crear** y pulsa **Llévame ahí** en cada ⛔.

**«PartyLauncher está abierto (quizá con el juego). ¿Lo cierro para instalar el mod?»**
: Para instalar el mod hay que cerrar PartyLauncher. Contesta que sí, o ciérralo tú y vuelve a crear el mod.

**«No encuentro RiiStudio»**
: Para importar modelos hace falta `rszst.exe` en `WiiPartyMods\tools\RiiStudio\`.

**«El modelo convertido está vacío (¿tiene esqueleto o no tiene caras?)»**
: Exporta el modelo en Blender con **Archivo › Exportar › FBX**, sin esqueleto, y con las caras visibles.

**«nota: … es exclusivo: solo un mod activado a la vez puede usarlo»**
: No es un error. Significa que solo un mod activado a la vez puede usar las lianas extra. Si tienes otro mod
  que también las usa, desactívalo en PartyLauncher.

## En el juego

**No veo mis cambios**
: Comprueba que el mod está **activado** en PartyLauncher y que juegas a **Party de la isla**. Si cambiaste
  algo después, vuelve a pulsar **Crear e instalar**.

**El juego se cierra o se queda en negro**
: Usa **▶ Probar en el juego**: debajo salen **los mensajes del juego**, que dicen qué estaba haciendo tu mod.
  Si no sabes qué significan, abre un aviso en
  [GitHub](https://github.com/Chamorro2/party-mod-editor/issues) y pega esos mensajes.

## ¿Otra cosa?
Pregunta en [GitHub](https://github.com/Chamorro2/party-mod-editor/issues) o en la página de
[GameBanana](https://gamebanana.com/tools/25348).
