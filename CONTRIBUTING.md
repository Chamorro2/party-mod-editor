# Contributing to Party Mod Editor

Thanks for helping! This project exists so that anyone can make Wii Party mods, and it gets better with every contribution — big or small.

## Ground rules

- **Never commit game files.** No maps, textures, models, sounds, code or disc images from Wii Party, and no screenshots that are mostly game assets in issues. Everything game-derived is generated locally from the user's own disc into ignored folders (`cache/`, `files/`, `build/`, `texturas/originales/`…). Check `git status` before committing.
- **No personal data.** Don't commit your `proyecto.json`, `.mcp.json`, logs or paths with your user name.
- Be kind. Many people here are making their first mod or their first pull request.

## Ways to help

- 🌍 **Translations** — add a language or improve an existing one (see below).
- 🐛 **Bug reports** — open an issue with what you did, what you expected and `cache\editor.log`.
- 🗺️ **Other boards and regions** — only the PAL Island Tour board (`SUPP01`, `mr001`) is supported. NTSC-U/J support or other boards would be great.
- 🧩 **New events** — more of the game's challenges as placeable events (see `eventos.py`).
- 🗣️ **Backend messages** — error messages from the Python side are still Spanish-only.
- 📖 **Docs** — tutorials, screenshots of the editor UI, videos.

## Development setup

1. Follow the [installation steps in the README](README.md#installation).
2. Run the editor with `python editor.py` (or `python editor.py --sin-ventana` and open `http://127.0.0.1:8765` in any browser).
3. The UI is a single file, `app/index.html`. Reload the page to see changes; restart `editor.py` after changing Python files.
4. Desktop app: `cd app-rust && cargo build --release`.

The code uses Spanish identifiers and comments (the project began in Spanish). You can write new code and comments in English or Spanish; keep the style of the file you're editing.

## Translations

UI translations live in **`app/i18n.js`**:

- The **Spanish text in `index.html` is the key**. `TEXTOS.en["Guardando…"] = "Saving…"`.
- In JavaScript, user-facing text goes through `tr("Spanish text {var}", {var: value})`.
- Static HTML is translated automatically (text nodes, `title`, `placeholder`). Paragraphs with markup inside use `data-t="key"` and the `BLOQUES` table.
- Space type names are in `TIPOS`.
- Missing keys fall back to Spanish, so partial translations are fine.

To **add a language** (e.g. Italian):

1. Copy the `en` block of `TEXTOS` to `it`, and translate the values. Keep `{placeholders}` and emoji.
2. Add `it` to `TIPOS` and to each entry of `BLOQUES`.
3. Add `"it"` to `IDIOMAS` and `<option value="it">IT</option>` to `#idioma` in `app/index.html`.
4. Add the language to `TEXTOS` in `app-rust/inicio/index.html` (the desktop start screen) and its `<select>`.

To **add a new UI string**: write it in Spanish wrapped in `tr("…")`, then add it to every language in `i18n.js`.

## Pull requests

1. Fork the repository and create a branch: `git checkout -b my-change`.
2. Keep changes focused; one topic per pull request.
3. Test the editor by hand: open it, edit a space, build the mod if your change touches the build.
4. Describe what you changed and how you tested it. Screenshots of the UI help.

## Reporting issues

Please include:

- Your Windows version, Python version and whether you use the `.bat` or the desktop app.
- Steps to reproduce.
- `cache\editor.log` (remove any personal paths if you like).

## License

By contributing you agree that your contributions are licensed under the [MIT License](LICENSE).
