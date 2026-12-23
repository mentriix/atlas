use std::net::TcpStream;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use tauri::{AppHandle, Manager, RunEvent};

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

fn python_cmd() -> Command {
    if cfg!(windows) {
        let mut c = Command::new("py");
        c.args(["-3", "-m", "atlas", "serve", "--host", API_HOST, "--puerto", &API_PORT.to_string()]);
        c
    } else {
        let mut c = Command::new("python3");
        c.args(["-m", "atlas", "serve", "--host", API_HOST, "--puerto", &API_PORT.to_string()]);
        c
    }
}

fn spawn_sidecar() -> Option<Child> {
    if api_up() {
        return None;
    }
    let mut cmd = python_cmd();
    cmd.stdout(Stdio::null()).stderr(Stdio::null());
    match cmd.spawn() {
        Ok(child) => Some(child),
        Err(_) => {
            // segundo intento: el ejecutable `atlas` del PATH
            let mut fallback = Command::new("atlas");
            fallback
                .args(["serve", "--host", API_HOST, "--puerto", &API_PORT.to_string()])
                .stdout(Stdio::null())
                .stderr(Stdio::null());
            fallback.spawn().ok()
        }
    }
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
            let child = spawn_sidecar();
            if let Some(state) = app.try_state::<Sidecar>() {
                if let Ok(mut guard) = state.0.lock() {
                    *guard = child;
                }
            }
            let _ = wait_healthy(Duration::from_secs(20));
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
