---
title: Animaciones
parent: Español
nav_order: 7
---

# Animaciones

Puedes crear animaciones nuevas para los **Mii** y para **tus modelos**, y usarlas en tus
[eventos](eventos). Se hacen en **Blender**, que el editor abre por ti. Están en la pestaña **Eventos**.

{: .note }
Necesitas [Blender](https://www.blender.org/download/) instalado. La ventana de bienvenida te dice si el editor
lo encuentra.

![Las animaciones](../img/es/animaciones.jpg)

## Animación de un Mii
1. En **Animaciones del Mii**, escribe un nombre (por ejemplo «Baile»).
2. Elige desde qué animación empezar y pulsa **➕ Crear en Blender**. Blender se abre con el cuerpo del Mii y su
   esqueleto (sacado de tu disco).
3. En Blender, cambia a **Pose Mode** (modo pose), gira los huesos, y pulsa **I** para guardar un fotograma
   clave.
4. Ve a otro fotograma (más adelante en la línea de tiempo), cambia la postura y vuelve a pulsar **I**.
5. Guarda con **Ctrl+S** y cierra Blender.

Al crear el mod se convierte sola. Para usarla, añade un paso **🙂 Animación del Mii** a un evento y elígela.

## Animación de un modelo
1. En **Animaciones de modelos**, escribe un nombre (por ejemplo «Salto») y elige el modelo.
2. Pulsa **➕ Crear en Blender**.
3. En Blender, en **Object Mode** (modo objeto), mueve, gira o cambia el tamaño del modelo, y pulsa **I** para
   guardar un fotograma clave. Repite en otros fotogramas.
4. Guarda con **Ctrl+S** y cierra Blender.

Para usarla, añade un paso **🎬 Animar el modelo** a un evento que tenga ese modelo.

Puedes tener hasta **8** animaciones de cada tipo. Para cambiar una, pulsa su botón de editar y Blender se abre
otra vez.
