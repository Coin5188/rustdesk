"""Apply only in the CoinHost runner, after restoring the generated bridge."""
from pathlib import Path
import subprocess

def edit(path, old, new):
    path = Path(path)
    src = path.read_text(encoding="utf8")
    if src.count(old) != 1:
        raise RuntimeError(f"Unexpected upstream source in {path}: {old}")
    path.write_text(src.replace(old, new), encoding="utf8")

if subprocess.check_output(["git", "-C", "libs/hbb_common", "rev-parse", "HEAD"], text=True).strip() != "4aa4ed26519b15ede45ca3fa5b955c687b4cd3ae":
    raise RuntimeError("Review the new hbb_common revision first")

cfg = "libs/hbb_common/src/config.rs"
edit(cfg, 'RwLock::new("RustDesk".to_owned())', 'RwLock::new("CoinHost".to_owned())')
settings = {
    "HARD_SETTINGS": {"conn-type":"incoming", "disable-ab":"Y", "disable-account":"Y"},
    "BUILTIN_SETTINGS": {"disable-change-id":"Y"},
    "DEFAULT_SETTINGS": {"verification-method":"use-permanent-password"},
    "OVERWRITE_LOCAL_SETTINGS": {"enable-check-update":"N"},
    "OVERWRITE_SETTINGS": {"disable-auto-update":"Y", "disable-change-id":"Y",
                           "allow-auto-update":"N", "allow-hide-cm":"N"},
}
for name, options in settings.items():
    decl = f"pub static ref {name}: RwLock<HashMap<String, String>> = "
    pairs = "".join(f'\n        ("{key}".to_owned(), "{value}".to_owned()),' for key,value in options.items())
    edit(cfg, decl+"Default::default();", decl+"RwLock::new(HashMap::from(["+pairs+"\n    ]));")

# No public fallback. An empty configuration waits for operator input.
edit(cfg, '&["rs-ny.rustdesk.com"]', '&[]')
edit("src/client.rs", "if config::is_incoming_only() && !is_switch_sides_back(conn_type, &interface).await {",
     "if config::is_incoming_only() {")
edit("src/client.rs", "check_port(RENDEZVOUS_SERVERS[0], RENDEZVOUS_PORT)",
     'check_port(*RENDEZVOUS_SERVERS.first().context("No public server configured")?, RENDEZVOUS_PORT)')
# Keep the policy independent of third-party custom.txt branding.
edit("src/common.rs", "pub fn load_custom_client() {", """pub fn load_custom_client() {}

#[allow(dead_code)]
fn upstream_load_custom_client() {""")
edit("src/core_main.rs", "_is_flutter_invoke_new_connection = true;", "return None;")
edit("libs/portable/src/main.rs", 'args.is_empty() && arg_exe.to_lowercase().ends_with("install.exe")', 'args.is_empty()')
edit("src/tray.rs", "if event.id == quit_i.id() {", r'''if event.id == quit_i.id() {
                    #[cfg(windows)]
                    {
                        use winapi::um::winuser::{MessageBoxW, MB_YESNO, MB_ICONWARNING, MB_DEFBUTTON2, IDYES};
                        let msg: Vec<u16> = "停止 CoinHost 服务将断开远程连接。确定停止吗？\nStop CoinHost and disconnect remote sessions?\0".encode_utf16().collect();
                        let title: Vec<u16> = "CoinHost\0".encode_utf16().collect();
                        let choice = unsafe { MessageBoxW(std::ptr::null_mut(), msg.as_ptr(), title.as_ptr(),
                            MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2) };
                        if choice != IDYES {
                            return;
                        }
                    }''')
page = "flutter/lib/desktop/pages/desktop_setting_page.dart"
edit(page, "if (showAutoUpdate)", "if (showAutoUpdate && !bind.isCustomClient())")
edit(page, "            await start_service(serviceStop.value);", """            final start = serviceStop.value;
            if (!start) {
              final confirmed = await showDialog<bool>(
                context: context,
                builder: (ctx) => AlertDialog(
                  title: Text(translate('Stop service')),
                  content: const Text('停止 CoinHost 服务将断开远程连接。确定停止吗？\\\\nStop CoinHost and disconnect remote sessions?'),
                  actions: [
                    TextButton(autofocus: true, onPressed: () => Navigator.pop(ctx, false),
                        child: Text(translate('Cancel'))),
                    TextButton(onPressed: () => Navigator.pop(ctx, true),
                        child: Text(translate('Stop'))),
                  ],
                ),
              );
              if (confirmed != true || serviceStop.value != start) {
                serviceBtnEnabled.value = true;
                return;
              }
            }
            await start_service(start);""")
edit(page, 'final enableHideCm = model.approveMode', 'final enableHideCm = !bind.isIncomingOnly() && model.approveMode')
