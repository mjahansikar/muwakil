"""WorkLog AI - desktop app (Windows & Mac).

One program that:
  * records window TEXT + speech-to-text in the background (no screenshots)
  * shows a tray / menu-bar icon: Mic on/off, Pause, Open WorkLog, Make report now, Quit
  * serves a local page at http://127.0.0.1:47321 for Settings and to read your reports
  * builds the nightly report itself (on the one device where that is switched on)
  * starts automatically when you log in

Run from source:  python app.py          (add --no-tray to run without the icon)
"""
import datetime as dt
import html
import os
import secrets
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import common
import recorder
import reporter

VERSION = "0.3-beta"
IS_WIN, IS_MAC = sys.platform == "win32", sys.platform == "darwin"


# ===================================================================== engine
class Engine:
    def __init__(self):
        self.cfg = common.load_config()
        self.log = common.DayLog(self.cfg)
        self.state = {"stop": threading.Event(), "paused": threading.Event()}
        self.audio = recorder.AudioListener(self.cfg, self.log, self.state)
        self.report_status = "No report built yet in this session."
        self.on_change = lambda: None          # tray refresh hook

    # --- recording
    def start(self):
        if IS_MAC:
            mac_ask_accessibility()
        if self.cfg["screen_text"]["enabled"]:
            recorder.ScreenTextWatcher(self.cfg, self.log, self.state).start()
        self.audio.start()
        self.start_hotkeys()
        threading.Thread(target=self.nightly_loop, daemon=True).start()
        self.log.write({"type": "status", "text": f"app {VERSION} started"})

    def start_hotkeys(self):
        try:
            from pynput import keyboard
            keyboard.GlobalHotKeys({self.cfg["hotkeys"]["toggle_mic"]: self.toggle_mic,
                                    self.cfg["hotkeys"]["pause_all"]: self.toggle_pause}).start()
        except Exception as e:  # e.g. Mac without Input Monitoring permission
            print("hotkeys not available:", e)

    @property
    def mic_on(self):
        return self.audio.mic_on.is_set()

    @property
    def paused(self):
        return self.state["paused"].is_set()

    def toggle_mic(self, *_):
        if self.mic_on:
            self.audio.mic_on.clear(); recorder.beep(2)
        else:
            self.audio.mic_on.set(); recorder.beep(1)
        self.log.write({"type": "status", "text": "mic " + ("on" if self.mic_on else "off")})
        self.on_change()

    def toggle_pause(self, *_):
        if self.paused:
            self.state["paused"].clear(); recorder.beep(1)
        else:
            self.state["paused"].set(); recorder.beep(3)
        self.log.write({"type": "status", "text": "paused" if self.paused else "resumed"})
        self.on_change()

    # --- reports
    def build_report_now(self, *_):
        threading.Thread(target=self._build, daemon=True).start()

    def _build(self):
        self.report_status = f"Building report… started {dt.datetime.now():%H:%M}"
        try:
            cfg = common.load_config()
            if not (os.environ.get("ANTHROPIC_API_KEY") or cfg["report"].get("api_key")):
                self.report_status = "❌ No API key. Add it in Settings first."
                return
            reporter.run_all(cfg)
            self.report_status = f"✅ Report built at {dt.datetime.now():%H:%M}"
        except Exception as e:
            traceback.print_exc()
            self.report_status = f"❌ Report failed: {e}"

    def nightly_loop(self):
        last_run_day = None
        while not self.state["stop"].is_set():
            time.sleep(30)
            cfg = common.load_config()
            if not cfg["report"].get("build_reports_here"):
                continue
            hh, mm = (int(x) for x in str(cfg["report"].get("time", "23:30")).split(":"))
            n = dt.datetime.now()
            if (n.hour, n.minute) >= (hh, mm) and last_run_day != n.date():
                last_run_day = n.date()
                self._build()

    def quit(self, *_):
        self.log.write({"type": "status", "text": "app stopped"})
        self.state["stop"].set()


def mac_ask_accessibility():
    """Show macOS's own 'allow Accessibility' prompt the first time."""
    try:
        from ApplicationServices import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt
        AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True})
    except Exception:
        pass


# ================================================================== autostart
def set_autostart(enabled):
    if not getattr(sys, "frozen", False):
        return  # only for the installed app
    try:
        if IS_WIN:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
            if enabled:
                winreg.SetValueEx(key, "WorkLogAI", 0, winreg.REG_SZ, f'"{sys.executable}"')
            else:
                try:
                    winreg.DeleteValue(key, "WorkLogAI")
                except FileNotFoundError:
                    pass
        elif IS_MAC:
            from pathlib import Path
            app_bundle = Path(sys.executable).resolve().parents[2]       # …/WorkLogAI.app
            plist = Path.home() / "Library/LaunchAgents/com.worklog.ai.plist"
            if enabled:
                plist.parent.mkdir(parents=True, exist_ok=True)
                plist.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.worklog.ai</string>
<key>ProgramArguments</key><array><string>/usr/bin/open</string><string>-a</string><string>{app_bundle}</string></array>
<key>RunAtLoad</key><true/>
</dict></plist>
""")
            elif plist.exists():
                plist.unlink()
    except Exception as e:
        print("autostart:", e)


# ============================================================ local web page
CSS = """
body{font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:880px;margin:24px auto;padding:0 16px;color:#1f2328;background:#fafafa}
h1{font-size:24px;margin:0}nav a{margin-right:14px;color:#0b5cad;text-decoration:none;font-weight:600}
.card{background:#fff;border:1px solid #e3e3e3;border-radius:10px;padding:16px 20px;margin:14px 0}
label{display:block;font-weight:600;margin-top:12px}input,select{width:100%;padding:8px;border:1px solid #ccc;border-radius:6px;box-sizing:border-box}
input[type=checkbox]{width:auto}button{background:#0b5cad;color:#fff;border:0;border-radius:6px;padding:9px 16px;font-size:14px;cursor:pointer;margin:4px 6px 4px 0}
.muted{color:#666;font-size:13px}.pill{display:inline-block;padding:3px 10px;border-radius:20px;background:#eef;margin-right:6px;font-size:13px}
table{border-collapse:collapse}td,th{border:1px solid #ddd;padding:4px 8px}ul.list li{margin:4px 0}
"""


def md_to_html(text):
    try:
        import markdown
        return markdown.markdown(text, extensions=["tables"])
    except Exception:
        return "<pre>" + html.escape(text) + "</pre>"


def make_handler(engine, token):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send_page(self, body, code=200):
            data = f"""<!doctype html><html><head><meta charset="utf-8"><title>WorkLog AI</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>{CSS}</style></head><body>
<h1>📝 WorkLog AI <span class="muted">v{VERSION}</span></h1>
<nav><a href="/">Home</a><a href="/reports">Reports</a><a href="/settings">Settings</a></nav>{body}</body></html>"""
            b = data.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def redirect(self, to):
            self.send_response(303)
            self.send_header("Location", to)
            self.end_headers()

        # ---------------------------------------------------------- GET
        def do_GET(self):
            u = urlparse(self.path)
            cfg = common.load_config()
            if u.path == "/":
                return self.home(cfg)
            if u.path == "/reports":
                return self.reports(cfg, parse_qs(u.query).get("d", [None])[0])
            if u.path == "/settings":
                return self.settings(parse_qs(u.query).get("saved", [""])[0])
            self.send_page("<p>Not found</p>", 404)

        def form(self, action, label):
            return (f'<form method="post" action="{action}" style="display:inline">'
                    f'<input type="hidden" name="t" value="{token}"><button>{label}</button></form>')

        def home(self, cfg):
            st = "⏸ Paused" if engine.paused else "● Recording"
            mic = "🎤 Mic ON" if engine.mic_on else "🔇 Mic OFF"
            today = dt.date.today().isoformat()
            log = cfg["data_dir"] / "logs" / cfg["device_name"] / f"{today}.jsonl"
            n = sum(1 for _ in open(log, encoding="utf-8")) if log.exists() else 0
            key_ok = bool(os.environ.get("ANTHROPIC_API_KEY") or cfg["report"].get("api_key"))
            builds = cfg["report"].get("build_reports_here")
            self.send_page(f"""
<div class="card"><span class="pill">{st}</span><span class="pill">{mic}</span>
<span class="pill">Device: {html.escape(cfg['device_name'])}</span>
<p>{self.form('/toggle_mic', 'Mic ON / OFF')}{self.form('/toggle_pause', 'Pause / Resume')}
{self.form('/build', "Make today's report now")}</p>
<p class="muted">{n} text entries recorded today on this device. {html.escape(engine.report_status)}</p></div>
<div class="card"><b>Setup check</b><ul class="list">
<li>{'✅' if key_ok else '⚠️'} API key {'saved' if key_ok else 'missing - needed only on the device that builds reports'}</li>
<li>{'✅ This device builds the nightly report at ' + str(cfg['report'].get('time')) if builds else 'ℹ️ This device only records (another device builds reports)'}</li>
<li>📁 Data folder: <code>{html.escape(str(cfg['data_dir']))}</code></li>
<li>⌨️ Hotkeys: {html.escape(cfg['hotkeys']['toggle_mic'])} = mic, {html.escape(cfg['hotkeys']['pause_all'])} = pause</li>
</ul></div>""")

        def reports(self, cfg, day):
            rdir = cfg["data_dir"] / "reports"
            if day:
                if day.startswith("annual-"):
                    f = rdir / "annual" / f"{day[7:]}.md"
                else:
                    f = rdir / "daily" / f"{day}.md"
                if f.resolve().parent.parent != rdir.resolve() or not f.exists():
                    return self.send_page("<p>Report not found.</p>", 404)
                return self.send_page('<div class="card">' + md_to_html(f.read_text(encoding="utf-8")) + "</div>")
            daily = sorted((rdir / "daily").glob("*.md"), reverse=True)
            annual = sorted((rdir / "annual").glob("*.md"), reverse=True)
            items = "".join(f'<li><a href="/reports?d={f.stem}">{f.stem}</a></li>' for f in daily) or "<li>No reports yet.</li>"
            ann = "".join(f'<li><a href="/reports?d=annual-{f.stem}">{f.stem}</a></li>' for f in annual) or "<li>None yet.</li>"
            self.send_page(f"""<div class="card"><b>Annual</b><ul class="list">{ann}</ul></div>
<div class="card"><b>Daily reports</b><ul class="list">{items}</ul></div>""")

        def settings(self, saved):
            raw = common.read_raw_config()
            r, a = raw["report"], raw["audio"]
            def sel(name, options, cur):
                o = "".join(f'<option value="{v}" {"selected" if str(cur) == v else ""}>{t}</option>' for v, t in options)
                return f'<select name="{name}">{o}</select>'
            langs = [("auto", "Auto-detect"), ("en", "English"), ("ar", "Arabic"), ("hi", "Hindi"), ("ur", "Urdu")]
            models = [("tiny", "tiny - fastest"), ("base", "base - recommended"), ("small", "small - better, slower"), ("medium", "medium - best, needs strong PC")]
            msg = '<p class="pill">✅ Saved. Quit and reopen WorkLog AI to apply recording changes.</p>' if saved else ""
            excl = ", ".join(raw["privacy"]["exclude_apps"])
            kw = ", ".join(raw["privacy"]["exclude_title_keywords"])
            self.send_page(f"""{msg}<form method="post" action="/settings" class="card">
<input type="hidden" name="t" value="{token}">
<label>Device name</label><input name="device_name" value="{html.escape(str(raw.get('device_name') or ''))}" placeholder="e.g. Office-PC, MacBook">
<label>Data folder (same OneDrive folder on all your devices)</label><input name="data_dir" value="{html.escape(str(raw.get('data_dir') or 'AUTO'))}">
<p class="muted">AUTO = OneDrive/WorkLog is found automatically.</p>
<label>Speech language</label>{sel('language', langs, a.get('language') or 'auto')}
<label>Speech model</label>{sel('whisper_model', models, a.get('whisper_model'))}
<label><input type="checkbox" name="mic_start" {'checked' if a.get('enabled_on_start') else ''}> Mic ON when WorkLog starts</label>
<label><input type="checkbox" name="autostart" {'checked' if raw.get('app', {}).get('autostart', True) else ''}> Start WorkLog AI when I log in</label>
<hr><label><input type="checkbox" name="build_here" {'checked' if r.get('build_reports_here') else ''}> This device builds the nightly report (turn ON on ONE device only)</label>
<label>Report time (24h)</label><input name="time" value="{html.escape(str(r.get('time', '23:30')))}">
<label>Anthropic API key {'(saved ✓ - leave empty to keep)' if r.get('api_key') else ''}</label><input name="api_key" type="password" placeholder="sk-ant-...">
<label>About my job (the AI keeps only this kind of work in reports)</label>
<textarea name="my_role" rows="6" style="width:100%">{html.escape(r.get('my_role', ''))}</textarea>
<hr><label>Never read these apps</label><input name="exclude_apps" value="{html.escape(excl)}">
<label>Never read windows whose title contains</label><input name="exclude_kw" value="{html.escape(kw)}">
<p><button>Save settings</button></p></form>""")

        # --------------------------------------------------------- POST
        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            data = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode("utf-8"), keep_blank_values=True).items()}
            if data.get("t") != token:          # blocks other websites from changing your settings
                return self.send_page("<p>Session expired - reload the page.</p>", 403)
            p = urlparse(self.path).path
            if p == "/toggle_mic":
                engine.toggle_mic()
            elif p == "/toggle_pause":
                engine.toggle_pause()
            elif p == "/build":
                engine.build_report_now()
            elif p == "/settings":
                self.save_settings(data)
                return self.redirect("/settings?saved=1")
            self.redirect("/")

        def save_settings(self, d):
            raw = common.read_raw_config()
            raw["device_name"] = d.get("device_name", "").strip()
            raw["data_dir"] = d.get("data_dir", "").strip() or "AUTO"
            raw["audio"]["language"] = None if d.get("language") in ("", "auto") else d["language"]
            raw["audio"]["whisper_model"] = d.get("whisper_model", "base")
            raw["audio"]["enabled_on_start"] = "mic_start" in d
            raw.setdefault("app", {})["autostart"] = "autostart" in d
            raw["report"]["build_reports_here"] = "build_here" in d
            raw["report"]["time"] = d.get("time", "23:30").strip() or "23:30"
            if d.get("api_key", "").strip():
                raw["report"]["api_key"] = d["api_key"].strip()
            raw["report"]["my_role"] = d.get("my_role", raw["report"].get("my_role", ""))
            split = lambda s: [x.strip() for x in s.split(",") if x.strip()]
            raw["privacy"]["exclude_apps"] = split(d.get("exclude_apps", ""))
            raw["privacy"]["exclude_title_keywords"] = split(d.get("exclude_kw", ""))
            common.save_raw_config(raw)
            set_autostart(raw["app"]["autostart"])

    return H


def start_server(engine):
    token = secrets.token_urlsafe(16)
    port = int(engine.cfg.get("app", {}).get("port", 47321))
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(engine, token))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{port}/"


# ======================================================================= tray
def run_tray(engine, url):
    import pystray
    from PIL import Image, ImageDraw

    def icon_img():
        color = (150, 150, 150) if engine.paused else ((220, 50, 50) if engine.mic_on else (40, 160, 80))
        im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((6, 6, 58, 58), 12, fill=color)
        d.rectangle((18, 20, 46, 24), fill="white"); d.rectangle((18, 30, 46, 34), fill="white")
        d.rectangle((18, 40, 36, 44), fill="white")
        return im

    def title():
        return f"WorkLog AI - {'Paused' if engine.paused else 'Recording'}, mic {'ON' if engine.mic_on else 'OFF'}"

    def quit_(icon, _):
        engine.quit()
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem("Open WorkLog", lambda *_: webbrowser.open(url), default=True),
        pystray.MenuItem(lambda _: "Mic: ON (click to turn off)" if engine.mic_on else "Mic: OFF (click to turn on)",
                         engine.toggle_mic),
        pystray.MenuItem(lambda _: "Resume recording" if engine.paused else "Pause recording", engine.toggle_pause),
        pystray.MenuItem("Make today's report now", engine.build_report_now),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit WorkLog AI", quit_),
    )
    icon = pystray.Icon("WorkLogAI", icon_img(), title(), menu)

    def refresh():
        icon.icon = icon_img()
        icon.title = title()
        try:
            icon.update_menu()
        except Exception:
            pass
    engine.on_change = refresh
    icon.run()


def first_run_flag():
    f = common.user_dir() / ".welcomed"
    if f.exists():
        return False
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("1")
    return True


def setup_logging():
    """The installed app has no console - send output to a log file (needed for troubleshooting)."""
    if sys.stdout is None or sys.stderr is None or getattr(sys, "frozen", False):
        d = common.user_dir()
        d.mkdir(parents=True, exist_ok=True)
        f = open(d / "worklog_app.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = f
        print(f"\n===== {dt.datetime.now():%Y-%m-%d %H:%M} WorkLog AI {VERSION} on {sys.platform} =====")


def main():
    setup_logging()
    engine = Engine()
    url = start_server(engine)
    engine.start()
    set_autostart(engine.cfg.get("app", {}).get("autostart", True))
    print(f"WorkLog AI {VERSION} running. Open {url}")
    if first_run_flag():
        webbrowser.open(url + "settings")
    if "--no-tray" in sys.argv:
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            engine.quit()
    else:
        run_tray(engine, url)


if __name__ == "__main__":
    main()
