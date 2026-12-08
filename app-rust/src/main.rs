// Party Mod Editor: the desktop app.
// (Comments in this file are in Spanish, like the rest of the code. Errors go to the start page
// as short codes "code:detail" so it can show them in the user's language.)
// Al abrirse pide tu disco de Wii Party (ISO, RVZ, WBFS...) y comprueba que es el europeo (SUPP01):
// el mod se fabrica a partir de tu propio disco, la app no lleva archivos del juego.
// Despues arranca el editor (editor.py, en la carpeta del proyecto) y lo muestra en esta ventana.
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

const PUERTO: u16 = 8765; // el de editor.py
const JUEGO: &str = "SUPP01"; // Wii Party europeo

struct Editor(Mutex<Option<Child>>);

/// %APPDATA%\party-mod-editor\config.json (el mismo que lee hacer_mod.py)
fn ruta_config() -> PathBuf {
    let base = std::env::var("APPDATA").unwrap_or_else(|_| ".".into());
    Path::new(&base).join("party-mod-editor").join("config.json")
}

fn leer_config() -> Value {
    let nueva = ruta_config();
    let vieja = nueva.parent().and_then(Path::parent).map(|d| d.join("casillas-locas").join("config.json"));
    let ruta = if nueva.is_file() { Some(nueva) } else { vieja }; // nombre antiguo de la app
    ruta.and_then(|r| fs::read_to_string(r).ok())
        .and_then(|t| serde_json::from_str(&t).ok())
        .unwrap_or_else(|| json!({}))
}

/// El codigo del juego de una ISO, WBFS, RVZ/WIA o CISO (lo mismo que hacer_mod.id_disco)
fn id_disco(ruta: &Path) -> Result<String, String> {
    let mut cab = Vec::new();
    File::open(ruta)
        .and_then(|f| f.take(0x8100).read_to_end(&mut cab))
        .map_err(|e| format!("open:{e}"))?;
    let ini = if cab.starts_with(b"WBFS") {
        0x200
    } else if cab.starts_with(b"RVZ") || cab.starts_with(b"WIA") {
        0x58 // la cabecera del disco va copiada dentro de la de WIA/RVZ
    } else if cab.starts_with(b"CISO") {
        0x8000
    } else {
        0
    };
    cab.get(ini..ini + 6)
        .map(|b| String::from_utf8_lossy(b).into_owned())
        .ok_or_else(|| "too_small:".into())
}

/// La carpeta del proyecto (la que tiene editor.py): PARTY_MOD_EDITOR o subiendo desde el .exe
fn carpeta_editor() -> Option<PathBuf> {
    if let Ok(r) = std::env::var("PARTY_MOD_EDITOR") {
        return Some(PathBuf::from(r));
    }
    let exe = std::env::current_exe().ok()?;
    exe.ancestors().find(|d| d.join("editor.py").is_file()).map(Path::to_path_buf)
}

fn disco_guardado() -> Option<String> {
    let r = leer_config().get("disco")?.as_str()?.to_string();
    Path::new(&r).is_file().then_some(r)
}

#[tauri::command]
fn estado() -> Value {
    let disco = disco_guardado();
    json!({
        "disco": disco.as_ref().map(|d| Path::new(d).file_name().unwrap_or_default().to_string_lossy().into_owned()),
        "editor": carpeta_editor().map(|c| c.to_string_lossy().into_owned()),
    })
}

#[tauri::command]
async fn elegir_disco(app: tauri::AppHandle, titulo: String, filtro: String) -> Result<String, String> {
    let Some(elegido) = app
        .dialog()
        .file()
        .set_title(titulo)
        .add_filter(filtro, &["iso", "rvz", "wbfs", "wia", "ciso"])
        .blocking_pick_file()
    else {
        return Err(String::new()); // cancelado
    };
    let ruta = elegido.into_path().map_err(|e| e.to_string())?;
    let id = id_disco(&ruta)?;
    if id != JUEGO {
        return Err(format!("wrong_disc:{id}"));
    }
    let mut cfg = leer_config();
    cfg["disco"] = json!(ruta.to_string_lossy());
    let destino = ruta_config();
    fs::create_dir_all(destino.parent().unwrap()).map_err(|e| e.to_string())?;
    fs::write(&destino, serde_json::to_string_pretty(&cfg).unwrap()).map_err(|e| e.to_string())?;
    Ok(ruta.file_name().unwrap_or_default().to_string_lossy().into_owned())
}

fn editor_contesta() -> bool {
    TcpStream::connect_timeout(&([127, 0, 0, 1], PUERTO).into(), Duration::from_millis(300)).is_ok()
}

/// Arranca editor.py (si no estaba ya) y espera a que conteste. Devuelve su direccion.
#[tauri::command]
async fn abrir_editor(editor: State<'_, Editor>) -> Result<String, String> {
    let disco = disco_guardado().ok_or("no_disc:")?;
    if !editor_contesta() {
        let carpeta = carpeta_editor()
            .ok_or("no_editor:")?;
        let mut orden = Command::new("pythonw");
        orden
            .args(["-B", "editor.py", "--sin-ventana"])
            .current_dir(&carpeta)
            .env("PARTY_MOD_DISC", &disco);
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            orden.creation_flags(0x0800_0000); // sin ventana negra
        }
        let hijo = orden
            .spawn()
            .map_err(|e| format!("no_python:{e}"))?;
        *editor.0.lock().unwrap() = Some(hijo);
        // La primera vez saca el mapa y las texturas del disco: puede tardar un poco
        let inicio = Instant::now();
        while !editor_contesta() {
            if let Some(estado) = editor.0.lock().unwrap().as_mut().and_then(|h| h.try_wait().ok().flatten()) {
                return Err(format!("editor_closed:{estado}"));
            }
            if inicio.elapsed() > Duration::from_secs(300) {
                return Err("timeout:".into());
            }
            std::thread::sleep(Duration::from_millis(400));
        }
    }
    Ok(format!("http://127.0.0.1:{PUERTO}/"))
}

fn main() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(Editor(Mutex::new(None)))
        .invoke_handler(tauri::generate_handler![estado, elegir_disco, abrir_editor])
        .build(tauri::generate_context!())
        .expect("no se ha podido crear la ventana");
    app.run(|app, evento| {
        if let RunEvent::Exit = evento {
            // al cerrar la app se cierra tambien el editor que arrancamos
            if let Some(mut hijo) = app.state::<Editor>().0.lock().unwrap().take() {
                let _ = hijo.kill();
            }
        }
    });
}
