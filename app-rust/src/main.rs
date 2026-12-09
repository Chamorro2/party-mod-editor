// Party Mod Editor: the desktop app.
// When it opens it asks for your Wii Party disc (ISO, RVZ, WBFS...) and checks it is the European one (SUPP01):
// the mod is built from your own disc, the app contains no game files.
// Then it starts the editor (editor.py, in the project folder) and shows it in this window.
// Errors go to the start page as short codes "code:detail" so it can show them in the user's language.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::fs::{self, File};
use std::io::Read;
use std::net::TcpStream;
use std::path::{Path, PathBuf};
use std::process::{Child, Command};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use serde_json::{json, Value};
use tauri::{Manager, RunEvent, State};
use tauri_plugin_dialog::DialogExt;

const PORT: u16 = 8765; // the one editor.py uses
const GAME: &str = "SUPP01"; // European Wii Party

struct Editor(Mutex<Option<Child>>);

/// %APPDATA%\party-mod-editor\config.json (the same one build_mod.py reads)
fn config_path() -> PathBuf {
    let base = std::env::var("APPDATA").unwrap_or_else(|_| ".".into());
    Path::new(&base).join("party-mod-editor").join("config.json")
}

fn read_config() -> Value {
    let new = config_path();
    let old = new.parent().and_then(Path::parent).map(|d| d.join("casillas-locas").join("config.json"));
    let path = if new.is_file() { Some(new) } else { old }; // the app's old name
    path.and_then(|p| fs::read_to_string(p).ok())
        .and_then(|t| serde_json::from_str(&t).ok())
        .unwrap_or_else(|| json!({}))
}

/// The game code of an ISO, WBFS, RVZ/WIA or CISO (the same as build_mod.disc_id)
fn disc_id(path: &Path) -> Result<String, String> {
    let mut header = Vec::new();
    File::open(path)
        .and_then(|f| f.take(0x8100).read_to_end(&mut header))
        .map_err(|e| format!("open:{e}"))?;
    let start = if header.starts_with(b"WBFS") {
        0x200
    } else if header.starts_with(b"RVZ") || header.starts_with(b"WIA") {
        0x58 // the disc header is copied inside the WIA/RVZ one
    } else if header.starts_with(b"CISO") {
        0x8000
    } else {
        0
    };
    header.get(start..start + 6)
        .map(|b| String::from_utf8_lossy(b).into_owned())
        .ok_or_else(|| "too_small:".into())
}

/// The project folder (the one with editor.py): PARTY_MOD_EDITOR or going up from the .exe
fn editor_folder() -> Option<PathBuf> {
    if let Ok(p) = std::env::var("PARTY_MOD_EDITOR") {
        return Some(PathBuf::from(p));
    }
    let exe = std::env::current_exe().ok()?;
    exe.ancestors().find(|d| d.join("editor.py").is_file()).map(Path::to_path_buf)
}

fn saved_disc() -> Option<String> {
    let config = read_config();
    let path = config.get("disc").or_else(|| config.get("disco"))?.as_str()?.to_string(); // ("disco": old key)
    Path::new(&path).is_file().then_some(path)
}

#[tauri::command]
fn status() -> Value {
    let disc = saved_disc();
    json!({
        "disc": disc.as_ref().map(|d| Path::new(d).file_name().unwrap_or_default().to_string_lossy().into_owned()),
        "editor": editor_folder().map(|c| c.to_string_lossy().into_owned()),
    })
}

#[tauri::command]
async fn choose_disc(app: tauri::AppHandle, title: String, filter: String) -> Result<String, String> {
    let Some(chosen) = app
        .dialog()
        .file()
        .set_title(title)
        .add_filter(filter, &["iso", "rvz", "wbfs", "wia", "ciso"])
        .blocking_pick_file()
    else {
        return Err(String::new()); // cancelled
    };
    let path = chosen.into_path().map_err(|e| e.to_string())?;
    let id = disc_id(&path)?;
    if id != GAME {
        return Err(format!("wrong_disc:{id}"));
    }
    let mut config = read_config();
    if let Some(map) = config.as_object_mut() {
        map.remove("disco");
    }
    config["disc"] = json!(path.to_string_lossy());
    let target = config_path();
    fs::create_dir_all(target.parent().unwrap()).map_err(|e| e.to_string())?;
    fs::write(&target, serde_json::to_string_pretty(&config).unwrap()).map_err(|e| e.to_string())?;
    Ok(path.file_name().unwrap_or_default().to_string_lossy().into_owned())
}

fn editor_answers() -> bool {
    TcpStream::connect_timeout(&([127, 0, 0, 1], PORT).into(), Duration::from_millis(300)).is_ok()
}

/// Starts editor.py (unless it is already running) and waits until it answers. Returns its address.
#[tauri::command]
async fn open_editor(editor: State<'_, Editor>) -> Result<String, String> {
    let disc = saved_disc().ok_or("no_disc:")?;
    if !editor_answers() {
        let folder = editor_folder().ok_or("no_editor:")?;
        let mut command = Command::new("pythonw");
        command
            .args(["-B", "editor.py", "--no-window"])
            .current_dir(&folder)
            .env("PARTY_MOD_DISC", &disc);
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command.creation_flags(0x0800_0000); // no black console window
        }
        let child = command.spawn().map_err(|e| format!("no_python:{e}"))?;
        *editor.0.lock().unwrap() = Some(child);
        // The first time it extracts the map and the textures from the disc: it can take a while
        let start = Instant::now();
        while !editor_answers() {
            if let Some(code) = editor.0.lock().unwrap().as_mut().and_then(|c| c.try_wait().ok().flatten()) {
                return Err(format!("editor_closed:{code}"));
            }
            if start.elapsed() > Duration::from_secs(300) {
                return Err("timeout:".into());
            }
            std::thread::sleep(Duration::from_millis(400));
        }
    }
    Ok(format!("http://127.0.0.1:{PORT}/"))
}

fn main() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(Editor(Mutex::new(None)))
        .invoke_handler(tauri::generate_handler![status, choose_disc, open_editor])
        .build(tauri::generate_context!())
        .expect("couldn't create the window");
    app.run(|app, event| {
        if let RunEvent::Exit = event {
            // closing the app also closes the editor we started
            if let Some(mut child) = app.state::<Editor>().0.lock().unwrap().take() {
                let _ = child.kill();
            }
        }
    });
}
