---
title: Eventos propios
parent: Español
nav_order: 5
---

# Eventos propios

En la pestaña **Eventos** (la estrella) creas tus propios eventos: lo que pasa cuando un jugador pasa por una
casilla. Un evento es una lista de **pasos** que se hacen uno detrás de otro.

![La pestaña Eventos](../img/es/eventos.jpg)

## Crear un evento
- **➕ Nuevo evento** crea uno vacío.
- **Empezar desde un ejemplo** + **Usar** copia uno de los ejemplos (Cohete, Pelota saltarina, Cara o cruz,
  Cambio loco, Vuelta a la salida, Terremoto…). Es la forma más fácil de aprender.
- **📥 Cargar de un archivo…** abre un evento `.pmevent` que te haya pasado otra persona.

Puedes tener hasta **8** eventos puestos en el tablero, con hasta **16 pasos** cada uno.

## Editar un evento

![Editando un evento](../img/es/evento.jpg)

- **Nombre**: cómo se llama tu evento.
- **Modelo junto a la casilla**: un modelo tuyo (ver [Modelos](modelos)) que sale al lado de la casilla.
  **Distancia al camino** y **Tamaño** lo colocan.
- **Pasos**: pulsa **➕ Añadir paso** y elige uno. Las flechas cambian el orden y la ✕ lo quita.

### Los pasos

| Paso | Qué hace |
|---|---|
| 🪧 Cartel | Enseña el cartel «¡Hora del reto!» |
| 🎲 Dado de evento | El jugador tira un dado (Normal 1-6, Plata 1-3 o Bronce 1-2). Los pasos siguientes pueden usar el número |
| 🙂 Animación del Mii | El Mii hace una animación: saltar, celebrar, marearse, caerse… o [una tuya](animaciones) |
| ⬆ Saltar encima del modelo | El Mii salta encima del modelo del evento |
| 🚀 Volar a otra casilla | El Mii sale volando hasta otra casilla |
| 📍 Ir a una casilla | Lleva al Mii a una casilla: volando o con **Viajar (fundido a negro)** |
| 🏁 Volver a la salida | El Mii vuelve a la casilla de salida |
| 🔄 Cambiarte de sitio con otro jugador | Intercambia la posición con otro jugador |
| 🪙 Cara o cruz | Lanza una moneda: los pasos siguientes solo pasan si sale bien |
| ⏱ Esperar | Una pausa |
| 🎬 Animar el modelo | El modelo hace una [animación tuya](animaciones) |
| 🔊 Poner un sonido | Un sonido del juego (puedes escucharlo con ▶) |
| ✨ Mostrar un efecto | Un efecto del juego (signo «!», estrellas de mareo, humo, chispas, arena…) en el Mii, el modelo o la casilla |
| 🎥 Mover la cámara | Acercarse al Mii, alejarse, mirar al modelo, temblor o volver a la normal |

## Verlo en el tablero
Pulsa **▶ Verlo en el tablero**: el editor hace el evento en la vista 3D, paso a paso, y resalta el paso
que está haciendo. Es una idea aproximada; el resultado real se ve en el juego.

![La vista previa de un evento](../img/es/vista-previa.jpg)

## Ponerlo en una casilla
1. Ve a **Casillas** y elige una casilla normal de la isla.
2. Abajo, en **Eventos**, elige tu evento en la lista **«— Sin evento propio —»**.

La casilla tendrá una **estrella rosa**. Para quitarlo, vuelve a elegir «— Sin evento propio —».

## Zonas nuevas
Con **📍 Ir a una casilla → Viajar (fundido a negro)** puedes llevar al jugador a una zona nueva hecha por ti,
por ejemplo una isla flotante. En la pestaña Eventos, abre **🏝 Cómo hacer una zona nueva** para ver los pasos.

## Compartir eventos
Abre el evento y pulsa **📤 Guardar en archivo**: se guarda en un archivo `.pmevent` para pasárselo a otros.
Si usa un modelo, el modelo va dentro del archivo.
