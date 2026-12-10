---
title: Animations
parent: English
nav_order: 7
---

# Animations

You can make new animations for the **Miis** and for **your models**, and use them in your [events](events).
They're made in **Blender**, which the editor opens for you. They're in the **Events** tab.

{: .note }
You need [Blender](https://www.blender.org/download/) installed. The welcome window tells you whether the editor
finds it.

![Animations](../img/en/animaciones.jpg)

## A Mii animation
1. In **Mii animations**, type a name (for example "Dance").
2. Pick which animation to start from and press **➕ Create in Blender**. Blender opens with the Mii's body and
   its skeleton (taken from your disc).
3. In Blender, switch to **Pose Mode**, rotate the bones and press **I** to save a keyframe.
4. Go to another frame (later on the timeline), change the pose and press **I** again.
5. Save with **Ctrl+S** and close Blender.

It's converted by itself when you build the mod. To use it, add a **🙂 Mii animation** step to an event and pick
it.

## A model animation
1. In **Model animations**, type a name (for example "Jump") and pick the model.
2. Press **➕ Create in Blender**.
3. In Blender, in **Object Mode**, move, rotate or resize the model and press **I** to save a keyframe. Repeat on
   other frames.
4. Save with **Ctrl+S** and close Blender.

To use it, add a **🎬 Animate the model** step to an event that has that model.

You can have up to **8** animations of each kind. To change one, press its edit button and Blender opens again.
