---
title: Custom events
parent: English
nav_order: 5
---

# Custom events

In the **Events** tab (the star) you make your own events: what happens when a player passes a space. An event
is a list of **steps** done one after another.

![The Events tab](../img/en/eventos.jpg)

## Making an event
- **➕ New event** makes an empty one.
- **Start from an example** + **Use** copies one of the examples (Rocket, Bouncy ball, Heads or tails,
  Crazy swap, Back to the start, Earthquake…). It's the easiest way to learn.
- **📥 Load from a file…** opens a `.pmevent` event someone gave you.

You can have up to **8** events placed on the board, with up to **16 steps** each.

## Editing an event

![Editing an event](../img/en/evento.jpg)

- **Name**: what your event is called.
- **Model beside the space**: one of your models (see [Models](models)) shown beside the space.
  **Distance from the path** and **Size** place it.
- **Steps**: press **➕ Add step** and pick one. The arrows change the order and ✕ removes it.

### The steps

| Step | What it does |
|---|---|
| 🪧 Sign | Shows the "Challenge time!" sign |
| 🎲 Event die | The player rolls a die (Normal 1-6, Silver 1-3 or Bronze 1-2). Later steps can use the number |
| 🙂 Mii animation | The Mii plays an animation: jump, cheer, get dizzy, trip… or [one of yours](animations) |
| ⬆ Jump onto the model | The Mii jumps on top of the event's model |
| 🚀 Fly to another space | The Mii flies to another space |
| 📍 Go to a space | Takes the Mii to a space: flying or with **Travel (through black)** |
| 🏁 Back to the start | The Mii goes back to the start space |
| 🔄 Swap places with another player | Swaps position with another player |
| 🪙 Heads or tails | Tosses a coin: the next steps only happen if it goes well |
| ⏱ Wait | A pause |
| 🎬 Animate the model | The model plays [one of your animations](animations) |
| 🔊 Play a sound | A sound from the game (listen to it with ▶) |
| ✨ Show an effect | A game effect ("!" mark, dizzy stars, smoke, sparks, sand…) on the Mii, the model or the space |
| 🎥 Move the camera | Closer to the Mii, further away, look at the model, shake or back to normal |

## Preview on the board
Press **▶ Preview on the board**: the editor plays the event in the 3D view, step by step, and highlights the
step it's doing. It's a rough idea; the real result is in the game.

![An event preview](../img/en/vista-previa.jpg)

## Putting it on a space
1. Go to **Spaces** and select a normal space on the island.
2. At the bottom, in **Events**, pick your event in the **"— No custom event —"** list.

The space gets a **pink star**. To remove it, pick "— No custom event —" again.

## New zones
With **📍 Go to a space → Travel (through black)** you can take the player to a new zone you made, such as a
floating island. In the Events tab, open **🏝 How to make a new zone** to see the steps.

## Sharing events
Open the event and press **📤 Save to a file**: it's saved as a `.pmevent` file to give to others. If it uses a
model, the model goes inside the file.
