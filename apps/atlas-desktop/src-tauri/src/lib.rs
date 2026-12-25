use std::net::TcpStream;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use tauri::{AppHandle, Manager, RunEvent};

#[cfg(windows)]
use std::os::windows::process::CommandExt;

#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x08000000;

const API_HOST: &str = "127.0.0.1";
const API_PORT: u16 = 8765;

struct Sidecar(Mutex<Option<Child>>);

fn api_up() -> bool {
    TcpStream::connect_timeout(
        &format!("{API_HOST}:{API_PORT}").parse().expect("addr"),
        Duration::from_millis(250),
    )
    .is_ok()
}

fn preparar_comando(cmd: &mut Command) {
    cmd.stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);
}

fn comando_atlas(programa: &str, args: &[&str]) -> Command {
    let mut cmd = Command::new(programa);
    cmd.args(args);
    preparar_comando(&mut cmd);
    cmd
}

fn aplicar_data_dir(cmd: &mut Command) {
    if std::env::var_os("ATLAS_DATA_DIR").is_some() {
        return;
    }
    if std::path::Path::new("data").exists() {
        return;
    }
    #[cfg(windows)]
    if let Some(perfil) = std::env::var_os("USERPROFILE") {
        let candidato = std::path::PathBuf::from(perfil)
            .join("Desktop")
            .join("Proyectos")
            .join("ATLAS")
            .join("data");
        if candidato.exists() {
            cmd.env("ATLAS_DATA_DIR", candidato);
        }
    }
    #[cfg(not(windows))]
    let _ = cmd;
}

fn spawn_python_module(programa: &str, prefijo: &[&str]) -> Option<Child> {
    let puerto = API_PORT.to_string();
    let mut args: Vec<&str> = prefijo.to_vec();
    args.extend(["-m", "atlas", "serve", "--host", API_HOST, "--puerto", &puerto]);
    let mut cmd = comando_atlas(programa, &args);
    aplicar_data_dir(&mut cmd);
    cmd.spawn().ok()
}

fn spawn_sidecar() -> Option<Child> {
    if api_up() {
        return None;
    }
    #[cfg(windows)]
    {
        if let Some(child) = spawn_python_module("python", &[]) {
            return Some(child);
        }
        if let Some(child) = spawn_python_module("py", &["-3"]) {
            return Some(child);
        }
    }
    #[cfg(not(windows))]
    if let Some(child) = spawn_python_module("python3", &[]) {
        return Some(child);
    }
    let puerto = API_PORT.to_string();
    let mut cmd = comando_atlas("atlas", &["serve", "--host", API_HOST, "--puerto", &puerto]);
    aplicar_data_dir(&mut cmd);
    cmd.spawn().ok()
}

fn wait_healthy(timeout: Duration) -> bool {
    let start = Instant::now();
    while start.elapsed() < timeout {
        if api_up() {
            if let Ok(resp) = ureq::get(&format!("http://{API_HOST}:{API_PORT}/api/health"))
                .timeout(Duration::from_secs(2))
                .call()
            {
                if resp.status() == 200 {
                    return true;
                }
            }
        }
        thread::sleep(Duration::from_millis(200));
    }
    api_up()
}

fn shutdown(app: &AppHandle) {
    if let Some(state) = app.try_state::<Sidecar>() {
        if let Ok(mut guard) = state.0.lock() {
            if let Some(mut child) = guard.take() {
                #[cfg(windows)]
                {
                    let pid = child.id().to_string();
                    let _ = comando_atlas("taskkill", &["/PID", &pid, "/T", "/F"]).status();
                }
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}

#[tauri::command]
fn api_base() -> String {
    format!("http://{API_HOST}:{API_PORT}")
}

#[tauri::command]
fn api_health() -> Result<serde_json::Value, String> {
    ureq::get(&format!("http://{API_HOST}:{API_PORT}/api/health"))
        .timeout(Duration::from_secs(3))
        .call()
        .map_err(|e| e.to_string())?
        .into_json()
        .map_err(|e| e.to_string())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .manage(Sidecar(Mutex::new(None)))
        .invoke_handler(tauri::generate_handler![api_base, api_health])
        .setup(|app| {
            let handle = app.handle().clone();
            thread::spawn(move || {
                let child = spawn_sidecar();
                if let Some(state) = handle.try_state::<Sidecar>() {
                    if let Ok(mut guard) = state.0.lock() {
                        *guard = child;
                    }
                }
                let _ = wait_healthy(Duration::from_secs(20));
            });
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error al construir atlas")
        .run(|app, event| {
            if matches!(event, RunEvent::Exit | RunEvent::ExitRequested { .. }) {
                shutdown(app);
            }
        });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn api_port_is_local() {
        assert_eq!(API_PORT, 8765);
        assert_eq!(API_HOST, "127.0.0.1");
    }
}
