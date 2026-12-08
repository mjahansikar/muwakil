"""WorkLog AI recorder - runs all day on each Windows or Mac computer.

* Every second, reads the TEXT of the active window directly through Windows
  UI Automation (the same technology screen readers use), together with the
  app name and window title. NO screenshots or images are ever taken.
  Password fields are always skipped.
* Listens to the microphone (on by default) and turns speech into text locally
  with Whisper. Audio itself is never saved - only the text.
* Writes everything to <data_dir>/logs/<device>/<date>.jsonl for the daily report.

Hotkeys (see config.yaml):  Ctrl+Alt+M = mic on/off   Ctrl+Alt+P = pause all
"""
import ctypes
import difflib
import queue
import sys
import threading
import time

import numpy as np

from common import DayLog, load_config, now

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"


def beep(times=1):
    try:
        import winsound
        for _ in range(times):
            winsound.Beep(1000, 120)
            time.sleep(0.08)
    except Exception:
        if IS_MAC:
            import subprocess
            for _ in range(times):
                subprocess.Popen(["afplay", "/System/Library/Sounds/Tink.aiff"])
                time.sleep(0.25)
        else:
            print("\a", end="", flush=True)


# ---------------------------------------------------------------- window info
def active_window():
    """Return (process_name, window_title) of the foreground window."""
    if IS_MAC:
        return mac_active_window()
    if not IS_WIN:
        return "", ""
    import psutil
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try:
        app = psutil.Process(pid.value).name()
    except Exception:
        app = ""
    return app.lower(), buf.value


def idle_seconds():
    """Seconds since last keyboard/mouse input."""
    if IS_MAC:
        from Quartz import (CGEventSourceSecondsSinceLastEventType,
                            kCGAnyInputEventType, kCGEventSourceStateHIDSystemState)
        return int(CGEventSourceSecondsSinceLastEventType(kCGEventSourceStateHIDSystemState, kCGAnyInputEventType))
    if not IS_WIN:
        return 0

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii))
    return (ctypes.windll.kernel32.GetTickCount() - lii.dwTime) // 1000



# ------------------------------------------------------------- macOS (Accessibility API)
def _ax(el, attr):
    from ApplicationServices import AXUIElementCopyAttributeValue
    try:
        err, val = AXUIElementCopyAttributeValue(el, attr, None)
        return val if err == 0 else None
    except Exception:
        return None


_mac_ax_enabled = set()


def mac_focused():
    """Return (pid, app_name, app_element, focused_window) for the frontmost app."""
    from AppKit import NSRunningApplication
    from ApplicationServices import AXUIElementCreateApplication, AXUIElementCreateSystemWide, AXUIElementGetPid
    app_el = _ax(AXUIElementCreateSystemWide(), "AXFocusedApplication")
    if app_el is None:
        return None, "", None, None
    err, pid = AXUIElementGetPid(app_el, None)
    ra = NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
    name = str(ra.localizedName()) if ra else ""
    app_el = AXUIElementCreateApplication(pid)
    if pid not in _mac_ax_enabled:   # makes Chrome / Electron apps (Teams, VS Code, Slack) share their text
        _mac_ax_enabled.add(pid)
        try:
            from ApplicationServices import AXUIElementSetAttributeValue
            AXUIElementSetAttributeValue(app_el, "AXManualAccessibility", True)
        except Exception:
            pass
    return pid, name, app_el, _ax(app_el, "AXFocusedWindow")


def mac_active_window():
    try:
        pid, name, _, win = mac_focused()
        title = _ax(win, "AXTitle") if win is not None else ""
        return name.lower(), str(title or "")
    except Exception:
        return "", ""


def mac_read_window_text(max_seconds, max_chars):
    """Walk the focused window's accessibility tree and collect its text. No images. Skips passwords."""
    pid, name, app_el, win = mac_focused()
    root = win if win is not None else app_el
    if root is None:
        return ""
    out, seen, total, t0 = [], set(), 0, time.time()
    stack = [(root, 0)]
    while stack and time.time() - t0 < max_seconds and total < max_chars:
        el, depth = stack.pop()
        role = str(_ax(el, "AXRole") or "")
        if role == "AXSecureTextField":
            continue
        for attr in ("AXTitle", "AXValue", "AXDescription"):
            v = _ax(el, attr)
            if isinstance(v, str):
                v = " ".join(v.split())
                if v and v not in seen and len(v) < 5000:
                    seen.add(v)
                    out.append(v)
                    total += len(v)
        if depth < 40:
            kids = _ax(el, "AXChildren") or []
            stack.extend((k, depth + 1) for k in reversed(list(kids)))
    return "\n".join(out)[:max_chars]


def mac_has_permission():
    from ApplicationServices import AXIsProcessTrusted
    return bool(AXIsProcessTrusted())


# ------------------------------------------------------- read window text (no images)
def read_window_text(auto, max_seconds, max_chars):
    """Walk the active window's UI Automation tree and collect its visible text.

    Uses element names/values and, for documents (browser pages, Word, Outlook
    reading pane), the TextPattern. Never takes a screenshot. Skips passwords.
    """
    top = auto.GetForegroundControl()
    if top is None:
        return ""
    try:
        top = top.GetTopLevelControl() or top
    except Exception:
        pass
    out, seen, total, t0 = [], set(), 0, time.time()
    stack = [(top, 0)]
    CT = auto.ControlType
    while stack and time.time() - t0 < max_seconds and total < max_chars:
        ctrl, depth = stack.pop()
        try:
            if ctrl.IsPassword:
                continue
            ct = ctrl.ControlType
            parts = []
            if ct == CT.DocumentControl:
                tp = ctrl.GetPattern(auto.PatternId.TextPattern)
                if tp:
                    doc = tp.DocumentRange.GetText(max_chars)
                    if doc and doc.strip():
                        parts.append(doc)
                        stack_children = False
                    else:
                        stack_children = True
                else:
                    stack_children = True
            else:
                stack_children = True
                if ct not in (CT.WindowControl, CT.PaneControl, CT.GroupControl):
                    parts.append(ctrl.Name or "")
                if ct in (CT.EditControl, CT.ComboBoxControl):
                    vp = ctrl.GetPattern(auto.PatternId.ValuePattern)
                    if vp:
                        parts.append(vp.Value or "")
            for p in parts:
                p = " ".join(p.split())
                if p and p not in seen:
                    seen.add(p)
                    out.append(p)
                    total += len(p)
            if stack_children and depth < 30:
                kids = ctrl.GetChildren()
                stack.extend((k, depth + 1) for k in reversed(kids))
        except Exception:
            continue
    return "\n".join(out)[:max_chars]


# ---------------------------------------------------------------- screen text
class ScreenTextWatcher(threading.Thread):
    def __init__(self, cfg, log, state):
        super().__init__(daemon=True)
        self.c, self.log, self.state = cfg["screen_text"], log, state
        self.priv = cfg["privacy"]

    def excluded(self, app, title):
        t = title.lower()
        return app in [a.lower() for a in self.priv["exclude_apps"]] or any(
            k.lower() in t for k in self.priv["exclude_title_keywords"])

    def run(self):
        if IS_MAC:
            if not mac_has_permission():
                print("! Give Accessibility permission: System Settings > Privacy & Security > "
                      "Accessibility > turn ON Terminal, then restart WorkLog.")
            self._loop(lambda: mac_read_window_text(self.c["max_seconds_per_read"], self.c["max_chars"]))
            return
        if not IS_WIN:
            print("! Screen-text reading needs Windows or macOS.")
            return
        import uiautomation as auto
        with auto.UIAutomationInitializerInThread():
            self._loop(lambda: read_window_text(auto, self.c["max_seconds_per_read"], self.c["max_chars"]))

    def _loop(self, read_text):
        if True:
            last_text, last_title, last_beat = "", None, 0.0
            while not self.state["stop"].is_set():
                time.sleep(self.c["read_every_seconds"])
                if self.state["paused"].is_set():
                    continue
                try:
                    app, title = active_window()
                    t = time.time()
                    if t - last_beat >= 60:  # once a minute: what is in front + idle time
                        last_beat = t
                        self.log.write({"type": "heartbeat", "app": app,
                                        "title": "" if self.excluded(app, title) else title,
                                        "idle_s": idle_seconds()})
                    if self.excluded(app, title) or not app:
                        continue
                    text = read_text()
                    if text == last_text and title == last_title:
                        continue
                    similar = difflib.SequenceMatcher(None, last_text, text).quick_ratio()
                    if title != last_title or (1 - similar) >= self.c["min_text_change"]:
                        self.log.write({"type": "screen", "app": app, "title": title, "text": text})
                        last_text, last_title = text, title
                except Exception as e:
                    print("screen-text error:", e)
                    time.sleep(2)


# ---------------------------------------------------------------------- audio
class AudioListener:
    SR = 16000

    def __init__(self, cfg, log, state):
        self.c, self.log, self.state = cfg["audio"], log, state
        self.mic_on = threading.Event()
        if self.c["enabled_on_start"]:
            self.mic_on.set()
        self.q = queue.Queue()

    def active(self):
        return self.mic_on.is_set() and not self.state["paused"].is_set() and not self.state["stop"].is_set()

    def start(self):
        threading.Thread(target=self._capture, daemon=True).start()
        threading.Thread(target=self._transcribe, daemon=True).start()

    def _capture(self):
        import sounddevice as sd
        need = self.c["chunk_seconds"] * self.SR
        while not self.state["stop"].is_set():
            if not self.active():
                time.sleep(0.3)
                continue
            buf, n, start = [], 0, now()
            try:
                # The stream is only open while the mic is ON, so Windows' mic light goes off too.
                with sd.InputStream(samplerate=self.SR, channels=1, dtype="float32") as st:
                    while self.active():
                        data, _ = st.read(self.SR // 2)
                        buf.append(data[:, 0].copy())
                        n += len(data)
                        if n >= need:
                            self.q.put((start, np.concatenate(buf)))
                            buf, n, start = [], 0, now()
                if n > self.SR * 3:
                    self.q.put((start, np.concatenate(buf)))
            except Exception as e:
                print("mic error:", e)
                time.sleep(5)

    def _transcribe(self):
        from faster_whisper import WhisperModel
        print(f"Loading speech model '{self.c['whisper_model']}' (first run downloads it)...")
        model = WhisperModel(self.c["whisper_model"], device="cpu", compute_type="int8")
        print("Speech model ready.")
        while not self.state["stop"].is_set():
            try:
                start, audio = self.q.get(timeout=1)
            except queue.Empty:
                continue
            if float(np.sqrt(np.mean(audio ** 2))) < self.c["silence_threshold"]:
                continue
            try:
                segs, info = model.transcribe(audio, language=self.c.get("language"), vad_filter=True)
                text = " ".join(s.text.strip() for s in segs).strip()
                if text:
                    self.log.write({"ts": start.isoformat(), "type": "audio",
                                    "lang": info.language, "text": text})
            except Exception as e:
                print("transcribe error:", e)


# ----------------------------------------------------------------------- main
def main():
    cfg = load_config()
    log = DayLog(cfg)
    state = {"stop": threading.Event(), "paused": threading.Event()}
    audio = AudioListener(cfg, log, state)

    def toggle_mic():
        if audio.mic_on.is_set():
            audio.mic_on.clear(); beep(2); print(f"[{now():%H:%M}] Mic OFF")
        else:
            audio.mic_on.set(); beep(1); print(f"[{now():%H:%M}] Mic ON")
        log.write({"type": "status", "text": "mic " + ("on" if audio.mic_on.is_set() else "off")})

    def toggle_pause():
        if state["paused"].is_set():
            state["paused"].clear(); beep(1); print(f"[{now():%H:%M}] Recording RESUMED")
        else:
            state["paused"].set(); beep(3); print(f"[{now():%H:%M}] Recording PAUSED")
        log.write({"type": "status", "text": "paused" if state["paused"].is_set() else "resumed"})

    from pynput import keyboard
    hk = keyboard.GlobalHotKeys({cfg["hotkeys"]["toggle_mic"]: toggle_mic,
                                 cfg["hotkeys"]["pause_all"]: toggle_pause})
    hk.start()

    if cfg["screen_text"]["enabled"]:
        ScreenTextWatcher(cfg, log, state).start()
    audio.start()
    log.write({"type": "status", "text": "recorder started"})
    print(f"WorkLog AI running on '{cfg['device_name']}'. Logs -> {cfg['data_dir']}")
    print(f"Mic is {'ON' if audio.mic_on.is_set() else 'OFF'}.  "
          f"{cfg['hotkeys']['toggle_mic']} = mic on/off,  {cfg['hotkeys']['pause_all']} = pause all.  Ctrl+C to quit.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        state["stop"].set()
        log.write({"type": "status", "text": "recorder stopped"})
        print("Stopped.")


if __name__ == "__main__":
    main()
