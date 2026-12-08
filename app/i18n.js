// Party Mod Editor — translations (i18n).
//
// The Spanish text in index.html is the key. Each language below maps that key to its translation.
// Missing keys fall back to Spanish, so a half-done translation never breaks the editor.
//
// To add a language: copy the "en" block, translate the values (keep the {placeholders}),
// add the code to IDIOMAS and an <option> to #idioma in index.html. See CONTRIBUTING.md.
"use strict";

const IDIOMAS = ["es", "en", "de", "fr"];

const IDIOMA = (() => {
  const url = new URLSearchParams(location.search).get("lang");
  if (IDIOMAS.includes(url)) { localStorage.setItem("idioma", url); return url; }
  const guardado = localStorage.getItem("idioma");
  if (IDIOMAS.includes(guardado)) return guardado;
  const nav = (navigator.language || "en").slice(0, 2).toLowerCase();
  return IDIOMAS.includes(nav) ? nav : "en";
})();

// Space types (ids from editor_casillas.NOMBRES)
const TIPOS = {
  en: {0: "Normal", 1: "Forward", 2: "Back", 3: "Duel", 4: "Special", 5: "Dinosaur", 6: "Tornado", 7: "Skull", 8: "UFO", 9: "Step", 10: "Path", 11: "Eruption"},
  de: {0: "Normal", 1: "Vorwärts", 2: "Zurück", 3: "Duell", 4: "Spezial", 5: "Dinosaurier", 6: "Tornado", 7: "Totenkopf", 8: "UFO", 9: "Schritt", 10: "Weg", 11: "Ausbruch"},
  fr: {0: "Normale", 1: "Avancer", 2: "Reculer", 3: "Duel", 4: "Spéciale", 5: "Dinosaure", 6: "Tornade", 7: "Crâne", 8: "OVNI", 9: "Pas", 10: "Chemin", 11: "Éruption"},
};

// Paragraphs with markup inside: <p data-t="key">. Spanish stays as written in index.html.
const BLOQUES = {
  "ayuda.modelos": {
    en: "Make your model in Blender and export it with <b>File › Export › FBX</b>, with its textures in the same folder. Scale: from one space to the next is about 2.8 Blender metres.",
    de: "Erstelle dein Modell in Blender und exportiere es mit <b>Datei › Exportieren › FBX</b>, die Texturen im selben Ordner. Maßstab: von einem Feld zum nächsten sind es etwa 2,8 Blender-Meter.",
    fr: "Crée ton modèle dans Blender et exporte-le avec <b>Fichier › Exporter › FBX</b>, avec ses textures dans le même dossier. Échelle : d'une case à la suivante, il y a environ 2,8 mètres Blender.",
  },
  "ayuda.modelos2": {
    en: "No skeleton or animations. There is a tree to try in the <i>modelos\\ejemplo</i> folder.",
    de: "Ohne Skelett und Animationen. Im Ordner <i>modelos\\ejemplo</i> findest du einen Baum zum Ausprobieren.",
    fr: "Sans squelette ni animations. Dans le dossier <i>modelos\\ejemplo</i>, tu as un arbre pour essayer.",
  },
  "ayuda.base": {
    en: "The map your mod starts from. It can be the original or one that is already modified (a <b>map.brres.lz</b> from another mod, a <b>map.brres</b> or a modified <b>ISO/RVZ</b> disc). Your changes are made on top of it.",
    de: "Die Karte, auf der dein Mod aufbaut. Das kann das Original sein oder eine bereits veränderte Karte (eine <b>map.brres.lz</b> aus einem anderen Mod, eine <b>map.brres</b> oder ein verändertes <b>ISO/RVZ</b>-Abbild). Deine Änderungen kommen darüber.",
    fr: "La carte de départ de ton mod. Ce peut être l'originale ou une carte déjà modifiée (un <b>map.brres.lz</b> d'un autre mod, un <b>map.brres</b> ou un disque <b>ISO/RVZ</b> modifié). Tes changements s'appliquent par-dessus.",
  },
};

const TEXTOS = {
  en: {
    "Editor": "Editor", "Casillas": "Spaces", "Texturas": "Textures", "Modelos": "Models", "Crear mod": "Build mod", "Crear": "Build",
    "Idioma": "Language", "Cargando…": "Loading…",
    "isla": "island", "cueva": "cave",
    "Haz clic en una casilla del tablero para editarla.": "Click a space on the board to edit it.",
    "Ver puntos de camino (grises)": "Show path points (grey)",
    "Ver las casillas de la cueva": "Show the cave spaces",
    "Tipo": "Type", "Casillas que avanza": "Spaces forward", "Casillas que retrocede": "Spaces back", "Posición": "Position",
    "Arrastra la casilla seleccionada (el punto amarillo) para moverla. La altura se cambia aquí.": "Drag the selected space (the yellow dot) to move it. Change the height here.",
    "Altura": "Height", "Siguiente casilla": "Next space", "Casillas nuevas": "New spaces",
    "➕ Añadir casilla después": "➕ Add a space after", "🗑 Borrar esta casilla": "🗑 Delete this space",
    "Colocar automáticamente": "Auto-arrange",
    "Reparte esta casilla y sus vecinas a la misma distancia a lo largo del camino, apoyadas en el suelo. Las casillas con eventos, los puntos grises y los cruces no se mueven.":
      "Spreads this space and its neighbours evenly along the path, resting on the ground. Spaces with events, grey points and crossroads don't move.",
    "📏 Repartir este tramo": "📏 Spread this stretch", "Eventos": "Events",
    "🌿 Poner liana aquí": "🌿 Put a vine here", "✕ Quitar la liana": "✕ Remove the vine",
    "⛰ Poner precipicio aquí": "⛰ Put a cliff here", "✕ Quitar el precipicio": "✕ Remove the cliff",
    "🌉 Poner puente aquí": "🌉 Put a bridge here", "✕ Quitar el puente": "✕ Remove the bridge",
    "Deshacer cambios": "Undo changes", "Cerrar": "Close",
    "Tono": "Hue", "Saturación": "Saturation", "Brillo": "Brightness", "Aplicar color": "Apply colour", "Subir imagen…": "Upload image…",
    "Restaurar original": "Restore original", "Volver": "Back",
    "Elige una para cambiarle el color o sustituirla por tu propia imagen. En verde, las ya cambiadas.": "Pick one to recolour it or replace it with your own image. Already changed ones are green.",
    "Buscar (ej. t006)": "Search (e.g. t006)",
    "Modelos nuevos": "New models", "Importar modelo (.fbx)…": "Import model (.fbx)…", "Tus modelos": "Your models", "Colocados en el tablero": "Placed on the board",
    "Arrastra el cuadrado amarillo seleccionado para moverlo.": "Drag the selected yellow square to move it.",
    "Giro (grados)": "Rotation (degrees)", "Tamaño": "Size", "Duplicar": "Duplicate", "Quitar": "Remove",
    "Crear e instalar el mod": "Build and install the mod", "Tu mod": "Your mod", "Así se verá tu mod en PartyLauncher.": "This is how your mod will show up in PartyLauncher.",
    "Nombre": "Name", "Mi mod del tablero": "My board mod", "Autor": "Author", "Versión": "Version", "Descripción": "Description",
    "Junta tus casillas, texturas y cambios de Blender, crea el mod y lo instala en PartyLauncher.": "Puts together your spaces, textures and Blender changes, builds the mod and installs it in PartyLauncher.",
    "Antes, cierra PartyLauncher. Se abrirá solo al terminar, con el mod instalado.": "Close PartyLauncher first. It opens by itself when done, with the mod installed.",
    "Crear e instalar": "Build and install", "Modelo 3D": "3D model", "Tu disco de Wii Party": "Your Wii Party disc",
    "El mod se fabrica a partir de tu propio disco (europeo, SUPP01): ni el editor ni el mod llevan archivos del juego.": "The mod is built from your own disc (European, SUPP01): neither the editor nor the mod contain game files.",
    "💿 Cambiar disco…": "💿 Change disc…", "Mapa base": "Base map", "📂 Elegir mapa modificado…": "📂 Choose a modified map…", "Volver al original": "Back to the original",
    "Botón izquierdo: girar · Derecho: desplazar · Rueda: zoom · Clic en una casilla: seleccionar": "Left button: rotate · Right: pan · Wheel: zoom · Click a space: select",
    "Aquí hay una liana extra (la cuerda verde del mapa): al pasar o caer en esta casilla, el jugador tira un dado y la liana lo lleva ese número de casillas hacia delante. El árbol sale junto a la cuerda.":
      "There is an extra vine here (the green rope on the map): when passing or landing on this space, the player rolls a die and the vine carries them that many spaces forward. The tree appears next to the rope.",
    "En la cueva no se pueden poner lianas.": "Vines can't go in the cave.",
    "Esta casilla ya tiene un evento del juego: elige otra para la liana.": "This space already has a game event: pick another one for the vine.",
    "Pon aquí el reto de la liana (como el de tarzan1). Lianas extra: {n} de {max}": "Put the vine challenge here (like tarzan1). Extra vines: {n} of {max}",
    " (ya están todas: quita una para poner otra).": " (all used: remove one to add another).",
    "⚠ Delante solo hay {n} casillas normales seguidas: con un dado alto el jugador acabaría en {fin}. Mejor elige una casilla con al menos {pasos} normales delante.":
      "⚠ There are only {n} normal spaces in a row ahead: with a high roll the player would end up at {fin}. Better pick a space with at least {pasos} normal ones ahead.",
    " (un punto gris)": " (a grey point)", " (un cruce)": " (a crossroads)", "el final": "the end",
    "Aquí hay un precipicio extra (el pico naranja del mapa): al pasar, el jugador tira el dado para cruzar el borde. Si falla, cae a la cueva del volcán.":
      "There is an extra cliff here (the orange peak on the map): when passing, the player rolls to cross the edge. If they fail, they fall into the volcano cave.",
    "O pon aquí el reto del precipicio (como el de cliff1): si fallas la tirada, caes a la cueva del volcán. Precipicios extra: {n} de {max}.":
      "Or put the cliff challenge here (like cliff1): fail the roll and you fall into the volcano cave. Extra cliffs: {n} of {max}.",
    "⚠ Delante solo hay {n} casillas normales seguidas; mejor una casilla con {pasos}.": "⚠ There are only {n} normal spaces in a row ahead; better a space with {pasos}.",
    "Aquí empieza un puente colgante (las tablas marrones): al pasar, el jugador lo cruza andando hasta {sig}.": "A rope bridge starts here (the brown planks): when passing, the player walks across it to {sig}.",
    "⚠ {sig} ya no está al final del puente: quita el puente y vuelve a ponerlo para colocarla.": "⚠ {sig} is no longer at the end of the bridge: remove the bridge and add it again to place it.",
    "O pon aquí un puente colgante (como el de bridge1) hacia {sig}: mide siempre lo mismo que el original ({largo} de largo), así que {sig} se moverá al otro lado. Va mejor sobre un punto gris del camino. Puentes extra: {n} de {max}.":
      "Or put a rope bridge here (like bridge1) towards {sig}: it is always as long as the original ({largo} long), so {sig} will move to the other side. Works best on a grey path point. Extra bridges: {n} of {max}.",
    "nueva": "new", "original": "original", "cambiado": "changed",
    "«Añadir» pone una casilla nueva entre esta y la siguiente ({n} de {max} usadas). Luego arrástrala donde quieras.": "“Add” puts a new space between this one and the next ({n} of {max} used). Then drag it wherever you like.",
    "Desde esta casilla no se puede añadir otra: elige una casilla normal que tenga un solo camino.": "You can't add a space after this one: pick a normal space with a single path.",
    "Esta casilla tiene un evento del juego ({eventos}). Su tipo no se puede cambiar, y si la mueves el evento podría fallar.": "This space has a game event ({eventos}). Its type can't change, and if you move it the event might break.",
    "El tipo de esta casilla no se puede cambiar.": "This space's type can't be changed.",
    "Es un punto de camino: los jugadores pasan por aquí sin contarlo como casilla.": "This is a path point: players walk through it without counting it as a space.",
    "Haz clic en la casilla de destino…": "Click the destination space…", "Cancelar": "Cancel", "Cambiar": "Change",
    "Ninguna (final del recorrido).": "None (end of the route).", "Guardando…": "Saving…",
    "Esta casilla no se puede repartir (tiene un evento, es un punto gris o un cruce).": "This space can't be spread (it has an event, is a grey point or a crossroads).",
    "No hay casillas que repartir aquí.": "There are no spaces to spread here.",
    "Repartidas {n} casillas entre {a} y {b}: quedan a {d} de distancia": "Spread {n} spaces between {a} and {b}: they are now {d} apart",
    "(en el juego suelen estar a {sep}: siguen algo juntas; aleja {b} o quita alguna casilla).": "(in the game they are usually {sep} apart: still a bit close; move {b} away or remove a space).",
    "¿Borrar la casilla {c}? Las casillas que iban a ella pasarán a ir a la siguiente.": "Delete space {c}? Spaces that led to it will lead to the next one.",
    "↻ Actualizado con los cambios de la IA": "↻ Updated with the AI's changes",
    "⚠ La IA cambió el proyecto a la vez: se ha recargado (repite tu último cambio)": "⚠ The AI changed the project at the same time: reloaded (repeat your last change)",
    "✔ Guardado": "✔ Saved",
    "{w} × {h} píxeles. Una imagen subida se ajusta a este tamaño.": "{w} × {h} pixels. An uploaded image is resized to this.",
    "Ya está cambiada.": "Already changed.", "✔ Cambiada. Se verá en el juego al crear el mod.": "✔ Changed. You'll see it in the game after building the mod.",
    "✔ Textura guardada": "✔ Texture saved", "Colocar": "Place", "Quitar del proyecto": "Remove from the project", "Todavía ninguno.": "None yet.",
    "Haz clic en el tablero donde quieras ponerlo.": "Click on the board where you want it.",
    "¿Quitar {m} y todas sus copias del tablero?": "Remove {m} and all its copies from the board?",
    "({n} de {max})": "({n} of {max})", "Ver": "View", "Ninguno.": "None.", "Como mucho {max} modelos.": "{max} models at most.",
    "Elige el archivo en la ventana que se ha abierto (puede salir detrás)…": "Pick the file in the window that opened (it may be behind)…",
    "✔ {m} importado. Pulsa «Colocar» para ponerlo en el tablero.": "✔ {m} imported. Press “Place” to put it on the board.",
    "⚠ No se ha podido guardar el proyecto. Mira el aviso de arriba a la derecha.": "⚠ The project couldn't be saved. See the message at the top right.",
    "Creando… (puede tardar un par de minutos)": "Building… (it may take a couple of minutes)",
    "✔ ¡Mod instalado! Dale a Jugar en PartyLauncher.": "✔ Mod installed! Press Play in PartyLauncher.",
    "⚠ No se ha podido completar.": "⚠ It couldn't be completed.", "⚠ El editor se ha cerrado mientras creaba el mod.": "⚠ The editor closed while building the mod.",
    "Modificado:": "Modified:", "elegido el {fecha}": "chosen on {fecha}", "<b>El original</b> del disco": "<b>The original</b> from the disc",
    "⚠ Antes no se ha podido guardar el proyecto.": "⚠ The project couldn't be saved first.", "Leyendo el mapa…": "Reading the map…",
    "<b>{nombre}</b> no encaja del todo con lo que ya tienes hecho:": "<b>{nombre}</b> doesn't fully fit what you already made:",
    "Si sigues, guardo una copia de eso (no se pierde nada) y lo quito para empezar limpio con este mapa.": "If you go on, I'll back that up (nothing is lost) and remove it to start clean with this map.",
    "Usar este mapa": "Use this map", "Cargando el mapa nuevo…": "Loading the new map…",
    "elegido por ti": "chosen by you", "el de PartyLauncher": "PartyLauncher's", "⚠ No encuentro tu disco: elígelo.": "⚠ Can't find your disc: choose it.",
    "✔ Listo": "✔ Ready",
    "⚠ El editor se ha cerrado: cierra esta ventana y vuelve a abrir Party Mod Editor.": "⚠ The editor has closed: close this window and open Party Mod Editor again.",
    "Los cambios de forma que hagas en tablero.blend (Blender) también se incluyen al crear el mod. Esta vista muestra el tablero sin ellos.":
      "Shape changes you make in tablero.blend (Blender) are also included when building the mod. This view shows the board without them.",
    "Para cambiar la forma del tablero, usa Blender (ejecuta blender.py una vez).": "To change the shape of the board, use Blender (run blender.py once).",
    "Cargando el tablero…": "Loading the board…",
  },
  de: {
    "Editor": "Editor", "Casillas": "Felder", "Texturas": "Texturen", "Modelos": "Modelle", "Crear mod": "Mod erstellen", "Crear": "Erstellen",
    "Idioma": "Sprache", "Cargando…": "Wird geladen…",
    "isla": "Insel", "cueva": "Höhle",
    "Haz clic en una casilla del tablero para editarla.": "Klicke auf ein Feld des Spielbretts, um es zu bearbeiten.",
    "Ver puntos de camino (grises)": "Wegpunkte anzeigen (grau)",
    "Ver las casillas de la cueva": "Felder der Höhle anzeigen",
    "Tipo": "Typ", "Casillas que avanza": "Felder vorwärts", "Casillas que retrocede": "Felder zurück", "Posición": "Position",
    "Arrastra la casilla seleccionada (el punto amarillo) para moverla. La altura se cambia aquí.": "Ziehe das ausgewählte Feld (den gelben Punkt), um es zu verschieben. Die Höhe änderst du hier.",
    "Altura": "Höhe", "Siguiente casilla": "Nächstes Feld", "Casillas nuevas": "Neue Felder",
    "➕ Añadir casilla después": "➕ Feld danach einfügen", "🗑 Borrar esta casilla": "🗑 Dieses Feld löschen",
    "Colocar automáticamente": "Automatisch anordnen",
    "Reparte esta casilla y sus vecinas a la misma distancia a lo largo del camino, apoyadas en el suelo. Las casillas con eventos, los puntos grises y los cruces no se mueven.":
      "Verteilt dieses Feld und seine Nachbarn gleichmäßig entlang des Weges, auf dem Boden. Felder mit Ereignissen, graue Punkte und Kreuzungen bleiben stehen.",
    "📏 Repartir este tramo": "📏 Abschnitt verteilen", "Eventos": "Ereignisse",
    "🌿 Poner liana aquí": "🌿 Liane hier setzen", "✕ Quitar la liana": "✕ Liane entfernen",
    "⛰ Poner precipicio aquí": "⛰ Klippe hier setzen", "✕ Quitar el precipicio": "✕ Klippe entfernen",
    "🌉 Poner puente aquí": "🌉 Brücke hier setzen", "✕ Quitar el puente": "✕ Brücke entfernen",
    "Deshacer cambios": "Änderungen zurücknehmen", "Cerrar": "Schließen",
    "Tono": "Farbton", "Saturación": "Sättigung", "Brillo": "Helligkeit", "Aplicar color": "Farbe anwenden", "Subir imagen…": "Bild hochladen…",
    "Restaurar original": "Original wiederherstellen", "Volver": "Zurück",
    "Elige una para cambiarle el color o sustituirla por tu propia imagen. En verde, las ya cambiadas.": "Wähle eine aus, um ihre Farbe zu ändern oder sie durch ein eigenes Bild zu ersetzen. Bereits geänderte sind grün.",
    "Buscar (ej. t006)": "Suchen (z. B. t006)",
    "Modelos nuevos": "Neue Modelle", "Importar modelo (.fbx)…": "Modell importieren (.fbx)…", "Tus modelos": "Deine Modelle", "Colocados en el tablero": "Auf dem Spielbrett",
    "Arrastra el cuadrado amarillo seleccionado para moverlo.": "Ziehe das ausgewählte gelbe Quadrat, um es zu verschieben.",
    "Giro (grados)": "Drehung (Grad)", "Tamaño": "Größe", "Duplicar": "Duplizieren", "Quitar": "Entfernen",
    "Crear e instalar el mod": "Mod erstellen und installieren", "Tu mod": "Dein Mod", "Así se verá tu mod en PartyLauncher.": "So erscheint dein Mod in PartyLauncher.",
    "Nombre": "Name", "Mi mod del tablero": "Mein Spielbrett-Mod", "Autor": "Autor", "Versión": "Version", "Descripción": "Beschreibung",
    "Junta tus casillas, texturas y cambios de Blender, crea el mod y lo instala en PartyLauncher.": "Fügt deine Felder, Texturen und Blender-Änderungen zusammen, erstellt den Mod und installiert ihn in PartyLauncher.",
    "Antes, cierra PartyLauncher. Se abrirá solo al terminar, con el mod instalado.": "Schließe vorher PartyLauncher. Er öffnet sich danach von selbst, mit dem installierten Mod.",
    "Crear e instalar": "Erstellen und installieren", "Modelo 3D": "3D-Modell", "Tu disco de Wii Party": "Deine Wii-Party-Disc",
    "El mod se fabrica a partir de tu propio disco (europeo, SUPP01): ni el editor ni el mod llevan archivos del juego.": "Der Mod wird aus deiner eigenen Disc (europäisch, SUPP01) erstellt: Weder der Editor noch der Mod enthalten Spieldateien.",
    "💿 Cambiar disco…": "💿 Disc ändern…", "Mapa base": "Basiskarte", "📂 Elegir mapa modificado…": "📂 Veränderte Karte wählen…", "Volver al original": "Zurück zum Original",
    "Botón izquierdo: girar · Derecho: desplazar · Rueda: zoom · Clic en una casilla: seleccionar": "Linke Taste: drehen · Rechte: verschieben · Mausrad: Zoom · Klick auf ein Feld: auswählen",
    "Aquí hay una liana extra (la cuerda verde del mapa): al pasar o caer en esta casilla, el jugador tira un dado y la liana lo lleva ese número de casillas hacia delante. El árbol sale junto a la cuerda.":
      "Hier ist eine zusätzliche Liane (das grüne Seil auf der Karte): Wer über dieses Feld läuft oder darauf landet, würfelt, und die Liane trägt ihn so viele Felder nach vorne. Der Baum erscheint neben dem Seil.",
    "En la cueva no se pueden poner lianas.": "In der Höhle kann man keine Lianen setzen.",
    "Esta casilla ya tiene un evento del juego: elige otra para la liana.": "Dieses Feld hat schon ein Spielereignis: Wähle ein anderes für die Liane.",
    "Pon aquí el reto de la liana (como el de tarzan1). Lianas extra: {n} de {max}": "Setze hier die Lianen-Herausforderung (wie tarzan1). Zusätzliche Lianen: {n} von {max}",
    " (ya están todas: quita una para poner otra).": " (alle verbraucht: Entferne eine, um eine neue zu setzen).",
    "⚠ Delante solo hay {n} casillas normales seguidas: con un dado alto el jugador acabaría en {fin}. Mejor elige una casilla con al menos {pasos} normales delante.":
      "⚠ Davor liegen nur {n} normale Felder am Stück: Bei einem hohen Wurf landet der Spieler bei {fin}. Wähle besser ein Feld mit mindestens {pasos} normalen Feldern davor.",
    " (un punto gris)": " (ein grauer Punkt)", " (un cruce)": " (eine Kreuzung)", "el final": "dem Ende",
    "Aquí hay un precipicio extra (el pico naranja del mapa): al pasar, el jugador tira el dado para cruzar el borde. Si falla, cae a la cueva del volcán.":
      "Hier ist eine zusätzliche Klippe (die orange Spitze auf der Karte): Beim Überqueren würfelt der Spieler. Scheitert er, fällt er in die Vulkanhöhle.",
    "O pon aquí el reto del precipicio (como el de cliff1): si fallas la tirada, caes a la cueva del volcán. Precipicios extra: {n} de {max}.":
      "Oder setze hier die Klippen-Herausforderung (wie cliff1): Wer den Wurf verpatzt, fällt in die Vulkanhöhle. Zusätzliche Klippen: {n} von {max}.",
    "⚠ Delante solo hay {n} casillas normales seguidas; mejor una casilla con {pasos}.": "⚠ Davor liegen nur {n} normale Felder am Stück; besser ein Feld mit {pasos}.",
    "Aquí empieza un puente colgante (las tablas marrones): al pasar, el jugador lo cruza andando hasta {sig}.": "Hier beginnt eine Hängebrücke (die braunen Bretter): Der Spieler läuft über sie bis {sig}.",
    "⚠ {sig} ya no está al final del puente: quita el puente y vuelve a ponerlo para colocarla.": "⚠ {sig} ist nicht mehr am Ende der Brücke: Entferne die Brücke und setze sie neu, um es zu platzieren.",
    "O pon aquí un puente colgante (como el de bridge1) hacia {sig}: mide siempre lo mismo que el original ({largo} de largo), así que {sig} se moverá al otro lado. Va mejor sobre un punto gris del camino. Puentes extra: {n} de {max}.":
      "Oder setze hier eine Hängebrücke (wie bridge1) Richtung {sig}: Sie ist immer so lang wie das Original ({largo}), daher wird {sig} auf die andere Seite verschoben. Am besten auf einem grauen Wegpunkt. Zusätzliche Brücken: {n} von {max}.",
    "nueva": "neu", "original": "Original", "cambiado": "geändert",
    "«Añadir» pone una casilla nueva entre esta y la siguiente ({n} de {max} usadas). Luego arrástrala donde quieras.": "„Einfügen“ setzt ein neues Feld zwischen dieses und das nächste ({n} von {max} benutzt). Danach ziehst du es, wohin du willst.",
    "Desde esta casilla no se puede añadir otra: elige una casilla normal que tenga un solo camino.": "Nach diesem Feld kann kein weiteres eingefügt werden: Wähle ein normales Feld mit nur einem Weg.",
    "Esta casilla tiene un evento del juego ({eventos}). Su tipo no se puede cambiar, y si la mueves el evento podría fallar.": "Dieses Feld hat ein Spielereignis ({eventos}). Sein Typ lässt sich nicht ändern, und wenn du es verschiebst, kann das Ereignis fehlschlagen.",
    "El tipo de esta casilla no se puede cambiar.": "Der Typ dieses Feldes lässt sich nicht ändern.",
    "Es un punto de camino: los jugadores pasan por aquí sin contarlo como casilla.": "Das ist ein Wegpunkt: Spieler laufen hindurch, ohne ihn als Feld zu zählen.",
    "Haz clic en la casilla de destino…": "Klicke auf das Zielfeld…", "Cancelar": "Abbrechen", "Cambiar": "Ändern",
    "Ninguna (final del recorrido).": "Keins (Ende der Strecke).", "Guardando…": "Wird gespeichert…",
    "Esta casilla no se puede repartir (tiene un evento, es un punto gris o un cruce).": "Dieses Feld kann nicht verteilt werden (Ereignis, grauer Punkt oder Kreuzung).",
    "No hay casillas que repartir aquí.": "Hier gibt es keine Felder zu verteilen.",
    "Repartidas {n} casillas entre {a} y {b}: quedan a {d} de distancia": "{n} Felder zwischen {a} und {b} verteilt: Abstand jetzt {d}",
    "(en el juego suelen estar a {sep}: siguen algo juntas; aleja {b} o quita alguna casilla).": "(im Spiel meist {sep}: noch etwas eng; schiebe {b} weiter weg oder entferne ein Feld).",
    "¿Borrar la casilla {c}? Las casillas que iban a ella pasarán a ir a la siguiente.": "Feld {c} löschen? Felder, die dorthin führten, führen dann zum nächsten.",
    "↻ Actualizado con los cambios de la IA": "↻ Mit den Änderungen der KI aktualisiert",
    "⚠ La IA cambió el proyecto a la vez: se ha recargado (repite tu último cambio)": "⚠ Die KI hat das Projekt gleichzeitig geändert: neu geladen (wiederhole deine letzte Änderung)",
    "✔ Guardado": "✔ Gespeichert",
    "{w} × {h} píxeles. Una imagen subida se ajusta a este tamaño.": "{w} × {h} Pixel. Ein hochgeladenes Bild wird auf diese Größe angepasst.",
    "Ya está cambiada.": "Bereits geändert.", "✔ Cambiada. Se verá en el juego al crear el mod.": "✔ Geändert. Im Spiel sichtbar, sobald du den Mod erstellst.",
    "✔ Textura guardada": "✔ Textur gespeichert", "Colocar": "Platzieren", "Quitar del proyecto": "Aus dem Projekt entfernen", "Todavía ninguno.": "Noch keine.",
    "Haz clic en el tablero donde quieras ponerlo.": "Klicke auf das Spielbrett, wo es hin soll.",
    "¿Quitar {m} y todas sus copias del tablero?": "{m} und alle Kopien vom Spielbrett entfernen?",
    "({n} de {max})": "({n} von {max})", "Ver": "Zeigen", "Ninguno.": "Keine.", "Como mucho {max} modelos.": "Höchstens {max} Modelle.",
    "Elige el archivo en la ventana que se ha abierto (puede salir detrás)…": "Wähle die Datei im geöffneten Fenster (es kann dahinter liegen)…",
    "✔ {m} importado. Pulsa «Colocar» para ponerlo en el tablero.": "✔ {m} importiert. Drücke „Platzieren“, um es aufs Spielbrett zu setzen.",
    "⚠ No se ha podido guardar el proyecto. Mira el aviso de arriba a la derecha.": "⚠ Das Projekt konnte nicht gespeichert werden. Siehe Hinweis oben rechts.",
    "Creando… (puede tardar un par de minutos)": "Wird erstellt… (kann ein paar Minuten dauern)",
    "✔ ¡Mod instalado! Dale a Jugar en PartyLauncher.": "✔ Mod installiert! Drücke in PartyLauncher auf Spielen.",
    "⚠ No se ha podido completar.": "⚠ Konnte nicht abgeschlossen werden.", "⚠ El editor se ha cerrado mientras creaba el mod.": "⚠ Der Editor wurde beim Erstellen des Mods geschlossen.",
    "Modificado:": "Verändert:", "elegido el {fecha}": "gewählt am {fecha}", "<b>El original</b> del disco": "<b>Das Original</b> von der Disc",
    "⚠ Antes no se ha podido guardar el proyecto.": "⚠ Das Projekt konnte vorher nicht gespeichert werden.", "Leyendo el mapa…": "Karte wird gelesen…",
    "<b>{nombre}</b> no encaja del todo con lo que ya tienes hecho:": "<b>{nombre}</b> passt nicht ganz zu dem, was du schon gemacht hast:",
    "Si sigues, guardo una copia de eso (no se pierde nada) y lo quito para empezar limpio con este mapa.": "Wenn du fortfährst, sichere ich das (nichts geht verloren) und entferne es, um mit dieser Karte neu zu beginnen.",
    "Usar este mapa": "Diese Karte verwenden", "Cargando el mapa nuevo…": "Neue Karte wird geladen…",
    "elegido por ti": "von dir gewählt", "el de PartyLauncher": "die von PartyLauncher", "⚠ No encuentro tu disco: elígelo.": "⚠ Deine Disc wurde nicht gefunden: Wähle sie aus.",
    "✔ Listo": "✔ Bereit",
    "⚠ El editor se ha cerrado: cierra esta ventana y vuelve a abrir Party Mod Editor.": "⚠ Der Editor wurde beendet: Schließe dieses Fenster und öffne Party Mod Editor erneut.",
    "Los cambios de forma que hagas en tablero.blend (Blender) también se incluyen al crear el mod. Esta vista muestra el tablero sin ellos.":
      "Formänderungen in tablero.blend (Blender) werden beim Erstellen des Mods ebenfalls übernommen. Diese Ansicht zeigt das Spielbrett ohne sie.",
    "Para cambiar la forma del tablero, usa Blender (ejecuta blender.py una vez).": "Um die Form des Spielbretts zu ändern, nutze Blender (führe blender.py einmal aus).",
    "Cargando el tablero…": "Spielbrett wird geladen…",
  },
  fr: {
    "Editor": "Éditeur", "Casillas": "Cases", "Texturas": "Textures", "Modelos": "Modèles", "Crear mod": "Créer le mod", "Crear": "Créer",
    "Idioma": "Langue", "Cargando…": "Chargement…",
    "isla": "île", "cueva": "grotte",
    "Haz clic en una casilla del tablero para editarla.": "Clique sur une case du plateau pour la modifier.",
    "Ver puntos de camino (grises)": "Afficher les points de chemin (gris)",
    "Ver las casillas de la cueva": "Afficher les cases de la grotte",
    "Tipo": "Type", "Casillas que avanza": "Cases à avancer", "Casillas que retrocede": "Cases à reculer", "Posición": "Position",
    "Arrastra la casilla seleccionada (el punto amarillo) para moverla. La altura se cambia aquí.": "Fais glisser la case sélectionnée (le point jaune) pour la déplacer. La hauteur se règle ici.",
    "Altura": "Hauteur", "Siguiente casilla": "Case suivante", "Casillas nuevas": "Nouvelles cases",
    "➕ Añadir casilla después": "➕ Ajouter une case après", "🗑 Borrar esta casilla": "🗑 Supprimer cette case",
    "Colocar automáticamente": "Placement automatique",
    "Reparte esta casilla y sus vecinas a la misma distancia a lo largo del camino, apoyadas en el suelo. Las casillas con eventos, los puntos grises y los cruces no se mueven.":
      "Répartit cette case et ses voisines à égale distance le long du chemin, posées sur le sol. Les cases avec événements, les points gris et les carrefours ne bougent pas.",
    "📏 Repartir este tramo": "📏 Répartir ce tronçon", "Eventos": "Événements",
    "🌿 Poner liana aquí": "🌿 Mettre une liane ici", "✕ Quitar la liana": "✕ Retirer la liane",
    "⛰ Poner precipicio aquí": "⛰ Mettre une falaise ici", "✕ Quitar el precipicio": "✕ Retirer la falaise",
    "🌉 Poner puente aquí": "🌉 Mettre un pont ici", "✕ Quitar el puente": "✕ Retirer le pont",
    "Deshacer cambios": "Annuler les changements", "Cerrar": "Fermer",
    "Tono": "Teinte", "Saturación": "Saturation", "Brillo": "Luminosité", "Aplicar color": "Appliquer la couleur", "Subir imagen…": "Importer une image…",
    "Restaurar original": "Restaurer l'original", "Volver": "Retour",
    "Elige una para cambiarle el color o sustituirla por tu propia imagen. En verde, las ya cambiadas.": "Choisis-en une pour changer sa couleur ou la remplacer par ta propre image. En vert, celles déjà modifiées.",
    "Buscar (ej. t006)": "Rechercher (ex. t006)",
    "Modelos nuevos": "Nouveaux modèles", "Importar modelo (.fbx)…": "Importer un modèle (.fbx)…", "Tus modelos": "Tes modèles", "Colocados en el tablero": "Placés sur le plateau",
    "Arrastra el cuadrado amarillo seleccionado para moverlo.": "Fais glisser le carré jaune sélectionné pour le déplacer.",
    "Giro (grados)": "Rotation (degrés)", "Tamaño": "Taille", "Duplicar": "Dupliquer", "Quitar": "Retirer",
    "Crear e instalar el mod": "Créer et installer le mod", "Tu mod": "Ton mod", "Así se verá tu mod en PartyLauncher.": "Voici comment ton mod apparaîtra dans PartyLauncher.",
    "Nombre": "Nom", "Mi mod del tablero": "Mon mod de plateau", "Autor": "Auteur", "Versión": "Version", "Descripción": "Description",
    "Junta tus casillas, texturas y cambios de Blender, crea el mod y lo instala en PartyLauncher.": "Rassemble tes cases, textures et changements Blender, crée le mod et l'installe dans PartyLauncher.",
    "Antes, cierra PartyLauncher. Se abrirá solo al terminar, con el mod instalado.": "Ferme d'abord PartyLauncher. Il s'ouvrira tout seul à la fin, avec le mod installé.",
    "Crear e instalar": "Créer et installer", "Modelo 3D": "Modèle 3D", "Tu disco de Wii Party": "Ton disque Wii Party",
    "El mod se fabrica a partir de tu propio disco (europeo, SUPP01): ni el editor ni el mod llevan archivos del juego.": "Le mod est fabriqué à partir de ton propre disque (européen, SUPP01) : ni l'éditeur ni le mod ne contiennent de fichiers du jeu.",
    "💿 Cambiar disco…": "💿 Changer de disque…", "Mapa base": "Carte de base", "📂 Elegir mapa modificado…": "📂 Choisir une carte modifiée…", "Volver al original": "Revenir à l'original",
    "Botón izquierdo: girar · Derecho: desplazar · Rueda: zoom · Clic en una casilla: seleccionar": "Bouton gauche : tourner · Droit : déplacer · Molette : zoom · Clic sur une case : sélectionner",
    "Aquí hay una liana extra (la cuerda verde del mapa): al pasar o caer en esta casilla, el jugador tira un dado y la liana lo lleva ese número de casillas hacia delante. El árbol sale junto a la cuerda.":
      "Il y a une liane en plus ici (la corde verte sur la carte) : en passant ou en tombant sur cette case, le joueur lance un dé et la liane l'emmène d'autant de cases en avant. L'arbre apparaît à côté de la corde.",
    "En la cueva no se pueden poner lianas.": "On ne peut pas mettre de lianes dans la grotte.",
    "Esta casilla ya tiene un evento del juego: elige otra para la liana.": "Cette case a déjà un événement du jeu : choisis-en une autre pour la liane.",
    "Pon aquí el reto de la liana (como el de tarzan1). Lianas extra: {n} de {max}": "Mets ici le défi de la liane (comme tarzan1). Lianes en plus : {n} sur {max}",
    " (ya están todas: quita una para poner otra).": " (toutes utilisées : retires-en une pour en mettre une autre).",
    "⚠ Delante solo hay {n} casillas normales seguidas: con un dado alto el jugador acabaría en {fin}. Mejor elige una casilla con al menos {pasos} normales delante.":
      "⚠ Il n'y a que {n} cases normales d'affilée devant : avec un gros lancer, le joueur finirait sur {fin}. Choisis plutôt une case avec au moins {pasos} cases normales devant.",
    " (un punto gris)": " (un point gris)", " (un cruce)": " (un carrefour)", "el final": "la fin",
    "Aquí hay un precipicio extra (el pico naranja del mapa): al pasar, el jugador tira el dado para cruzar el borde. Si falla, cae a la cueva del volcán.":
      "Il y a une falaise en plus ici (le pic orange sur la carte) : en passant, le joueur lance le dé pour franchir le bord. S'il échoue, il tombe dans la grotte du volcan.",
    "O pon aquí el reto del precipicio (como el de cliff1): si fallas la tirada, caes a la cueva del volcán. Precipicios extra: {n} de {max}.":
      "Ou mets ici le défi de la falaise (comme cliff1) : si tu rates le lancer, tu tombes dans la grotte du volcan. Falaises en plus : {n} sur {max}.",
    "⚠ Delante solo hay {n} casillas normales seguidas; mejor una casilla con {pasos}.": "⚠ Il n'y a que {n} cases normales d'affilée devant ; mieux vaut une case avec {pasos}.",
    "Aquí empieza un puente colgante (las tablas marrones): al pasar, el jugador lo cruza andando hasta {sig}.": "Un pont suspendu commence ici (les planches marron) : en passant, le joueur le traverse à pied jusqu'à {sig}.",
    "⚠ {sig} ya no está al final del puente: quita el puente y vuelve a ponerlo para colocarla.": "⚠ {sig} n'est plus au bout du pont : retire le pont et remets-le pour la placer.",
    "O pon aquí un puente colgante (como el de bridge1) hacia {sig}: mide siempre lo mismo que el original ({largo} de largo), así que {sig} se moverá al otro lado. Va mejor sobre un punto gris del camino. Puentes extra: {n} de {max}.":
      "Ou mets ici un pont suspendu (comme bridge1) vers {sig} : il a toujours la même longueur que l'original ({largo}), donc {sig} sera déplacée de l'autre côté. Ça marche mieux sur un point gris du chemin. Ponts en plus : {n} sur {max}.",
    "nueva": "nouvelle", "original": "originale", "cambiado": "modifié",
    "«Añadir» pone una casilla nueva entre esta y la siguiente ({n} de {max} usadas). Luego arrástrala donde quieras.": "« Ajouter » met une nouvelle case entre celle-ci et la suivante ({n} sur {max} utilisées). Ensuite, fais-la glisser où tu veux.",
    "Desde esta casilla no se puede añadir otra: elige una casilla normal que tenga un solo camino.": "Impossible d'ajouter une case après celle-ci : choisis une case normale avec un seul chemin.",
    "Esta casilla tiene un evento del juego ({eventos}). Su tipo no se puede cambiar, y si la mueves el evento podría fallar.": "Cette case a un événement du jeu ({eventos}). Son type ne peut pas changer, et si tu la déplaces, l'événement pourrait ne plus marcher.",
    "El tipo de esta casilla no se puede cambiar.": "Le type de cette case ne peut pas être changé.",
    "Es un punto de camino: los jugadores pasan por aquí sin contarlo como casilla.": "C'est un point de chemin : les joueurs passent par là sans le compter comme une case.",
    "Haz clic en la casilla de destino…": "Clique sur la case de destination…", "Cancelar": "Annuler", "Cambiar": "Changer",
    "Ninguna (final del recorrido).": "Aucune (fin du parcours).", "Guardando…": "Enregistrement…",
    "Esta casilla no se puede repartir (tiene un evento, es un punto gris o un cruce).": "Cette case ne peut pas être répartie (événement, point gris ou carrefour).",
    "No hay casillas que repartir aquí.": "Il n'y a pas de cases à répartir ici.",
    "Repartidas {n} casillas entre {a} y {b}: quedan a {d} de distancia": "{n} cases réparties entre {a} et {b} : elles sont à {d} de distance",
    "(en el juego suelen estar a {sep}: siguen algo juntas; aleja {b} o quita alguna casilla).": "(dans le jeu, elles sont souvent à {sep} : encore un peu serrées ; éloigne {b} ou retire une case).",
    "¿Borrar la casilla {c}? Las casillas que iban a ella pasarán a ir a la siguiente.": "Supprimer la case {c} ? Les cases qui y menaient mèneront à la suivante.",
    "↻ Actualizado con los cambios de la IA": "↻ Mis à jour avec les changements de l'IA",
    "⚠ La IA cambió el proyecto a la vez: se ha recargado (repite tu último cambio)": "⚠ L'IA a modifié le projet en même temps : rechargé (refais ton dernier changement)",
    "✔ Guardado": "✔ Enregistré",
    "{w} × {h} píxeles. Una imagen subida se ajusta a este tamaño.": "{w} × {h} pixels. Une image importée est ajustée à cette taille.",
    "Ya está cambiada.": "Déjà modifiée.", "✔ Cambiada. Se verá en el juego al crear el mod.": "✔ Modifiée. Visible dans le jeu une fois le mod créé.",
    "✔ Textura guardada": "✔ Texture enregistrée", "Colocar": "Placer", "Quitar del proyecto": "Retirer du projet", "Todavía ninguno.": "Aucun pour l'instant.",
    "Haz clic en el tablero donde quieras ponerlo.": "Clique sur le plateau à l'endroit voulu.",
    "¿Quitar {m} y todas sus copias del tablero?": "Retirer {m} et toutes ses copies du plateau ?",
    "({n} de {max})": "({n} sur {max})", "Ver": "Voir", "Ninguno.": "Aucun.", "Como mucho {max} modelos.": "{max} modèles au maximum.",
    "Elige el archivo en la ventana que se ha abierto (puede salir detrás)…": "Choisis le fichier dans la fenêtre qui s'est ouverte (elle peut être derrière)…",
    "✔ {m} importado. Pulsa «Colocar» para ponerlo en el tablero.": "✔ {m} importé. Appuie sur « Placer » pour le mettre sur le plateau.",
    "⚠ No se ha podido guardar el proyecto. Mira el aviso de arriba a la derecha.": "⚠ Le projet n'a pas pu être enregistré. Regarde le message en haut à droite.",
    "Creando… (puede tardar un par de minutos)": "Création… (ça peut prendre quelques minutes)",
    "✔ ¡Mod instalado! Dale a Jugar en PartyLauncher.": "✔ Mod installé ! Appuie sur Jouer dans PartyLauncher.",
    "⚠ No se ha podido completar.": "⚠ Impossible de terminer.", "⚠ El editor se ha cerrado mientras creaba el mod.": "⚠ L'éditeur s'est fermé pendant la création du mod.",
    "Modificado:": "Modifiée :", "elegido el {fecha}": "choisie le {fecha}", "<b>El original</b> del disco": "<b>L'originale</b> du disque",
    "⚠ Antes no se ha podido guardar el proyecto.": "⚠ Le projet n'a pas pu être enregistré avant.", "Leyendo el mapa…": "Lecture de la carte…",
    "<b>{nombre}</b> no encaja del todo con lo que ya tienes hecho:": "<b>{nombre}</b> ne correspond pas tout à fait à ce que tu as déjà fait :",
    "Si sigues, guardo una copia de eso (no se pierde nada) y lo quito para empezar limpio con este mapa.": "Si tu continues, j'en garde une copie (rien n'est perdu) et je le retire pour repartir de zéro avec cette carte.",
    "Usar este mapa": "Utiliser cette carte", "Cargando el mapa nuevo…": "Chargement de la nouvelle carte…",
    "elegido por ti": "choisi par toi", "el de PartyLauncher": "celui de PartyLauncher", "⚠ No encuentro tu disco: elígelo.": "⚠ Ton disque est introuvable : choisis-le.",
    "✔ Listo": "✔ Prêt",
    "⚠ El editor se ha cerrado: cierra esta ventana y vuelve a abrir Party Mod Editor.": "⚠ L'éditeur s'est fermé : ferme cette fenêtre et rouvre Party Mod Editor.",
    "Los cambios de forma que hagas en tablero.blend (Blender) también se incluyen al crear el mod. Esta vista muestra el tablero sin ellos.":
      "Les changements de forme faits dans tablero.blend (Blender) sont aussi inclus à la création du mod. Cette vue montre le plateau sans eux.",
    "Para cambiar la forma del tablero, usa Blender (ejecuta blender.py una vez).": "Pour changer la forme du plateau, utilise Blender (lance blender.py une fois).",
    "Cargando el tablero…": "Chargement du plateau…",
  },
};

/** Translate a Spanish source text. vars fills {placeholders}. */
function tr(texto, vars) {
  let r = (TEXTOS[IDIOMA] && TEXTOS[IDIOMA][texto]) ?? texto;
  if (vars) r = r.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
  return r;
}

/** Name of a space type in the current language (server names are Spanish). */
function nombreTipo(id) {
  return (TIPOS[IDIOMA] && TIPOS[IDIOMA][id]) ?? (typeof E !== "undefined" && E ? E.nombres[id] : String(id));
}

/** Translate the static HTML: text nodes, title/placeholder attributes and [data-t] blocks. */
function traducirPagina(raiz = document.body) {
  document.documentElement.lang = IDIOMA;
  if (IDIOMA === "es") return;
  const dic = TEXTOS[IDIOMA] || {};
  raiz.querySelectorAll("[data-t]").forEach(el => {
    const b = BLOQUES[el.dataset.t];
    if (b && b[IDIOMA]) el.innerHTML = b[IDIOMA];
  });
  const paseo = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT, {
    acceptNode: n => n.parentElement.closest("script,style,[data-t]") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT,
  });
  for (let n; (n = paseo.nextNode());) {
    const limpio = n.nodeValue.replace(/\s+/g, " ").trim();
    if (limpio && dic[limpio]) n.nodeValue = n.nodeValue.replace(/\S[\s\S]*\S|\S/, dic[limpio]);
  }
  raiz.querySelectorAll("[title],[placeholder]").forEach(el => {
    for (const a of ["title", "placeholder"]) {
      const v = el.getAttribute(a);
      if (v && dic[v]) el.setAttribute(a, dic[v]);
    }
  });
}

traducirPagina();
