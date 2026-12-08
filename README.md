# WorkLog AI - text-only daily & annual work report

Reads the **text** of whatever work you do on your **Windows PC, Mac and Android phone**, turns speech into text,
and every night writes a **daily report of job-related work only** and adds it to your **annual report**.

**Text only:** no screenshots, no screen recording, no images. Audio is turned into text and never saved.
Password fields are never read.

```
PC / Mac   ─┐ window text + speech text (JSONL)
Laptop     ─┼──> OneDrive/WorkLog/logs ──> AI (23:30) ──> reports/daily/2026-12-06.md
Android    ─┘                                         └─> reports/annual/2026.md (+ 2026-summary.md)
```

| Folder | What it is |
|---|---|
| `pc/` | Recorder for Windows **and Mac**, plus the nightly report builder (Python) |
| `android/` | Android app source code (Kotlin) |
| `.github/workflows/` | Builds **WorkLogAI.exe (Windows), WorkLogAI.app (Mac) and the Android APK** on GitHub, free |
| `TESTERS_GUIDE.md` | Simple install guide to send your friends (Windows, Mac, Android, iPhone) |

---

## ⭐ 0. Installable apps for you and your testers (recommended)
No Python or command line needed. One GitHub upload builds all three apps:

1. github.com → sign up (free) → **New repository** → name `worklog-ai` → **Private** → Create.
2. **uploading an existing file** → drag in everything inside this folder (`pc`, `android`, `.github`, `README.md`, `TESTERS_GUIDE.md`) → **Commit**.
   - If `.github` is skipped: **Add file → Create new file**, type the name `.github/workflows/build-all.yml`, paste in that file's contents, then Commit.
3. Open the **Actions** tab → *Build WorkLog AI apps* → wait about 10–15 minutes until it shows ✅ → at the bottom, download:
   - **WorkLogAI-Windows** → zip with `WorkLogAI.exe`
   - **WorkLogAI-Mac** → zip with `WorkLogAI.app` (Apple Silicon M1–M4)
   - **WorkLogAI-Android** → zip with the APK
4. Share those zips with friends (Google Drive / OneDrive / WhatsApp), together with **TESTERS_GUIDE.md**. It also covers the iPhone voice-note setup.
5. Each time you change the code and commit, GitHub builds new versions automatically.

If a build shows ❌, open it, copy the red error text and send it to Claude to fix.

The installed app has a tray/menu-bar icon, a **Settings + Reports page in the browser** (http://127.0.0.1:47321),
a built-in nightly report (no Task Scheduler needed) and auto-start at login.
Sections A and A2 below are the older manual setup with scripts. You only need them if you don't use the installers.

---

## A. PC and laptop (Windows)
1. Install **Python 3.11 or 3.12** from python.org (tick *Add Python to PATH*).
2. Copy the `pc` folder to each machine, e.g. `C:\WorkLog-AI`.
3. Edit `config.yaml`:
   - `device_name`: `Office-PC` on one machine, `Laptop` on the other
   - `data_dir`: a folder **OneDrive syncs** (default `OneDrive\WorkLog`), the same on both machines
4. Double-click `1_install.bat`.
5. Once, in Command Prompt: `setx ANTHROPIC_API_KEY "sk-ant-..."` (key from console.anthropic.com). You only need this on the machine that builds the reports.
6. Double-click `2_start_recorder.bat` to start now, and `3_autostart_recorder.bat` to start at every login.
7. On **ONE** machine only (the office PC), double-click `4_schedule_daily_report.bat`. It runs every night at 23:30 and catches up on any days it missed.

**How the PC reads text:** Windows *UI Automation*, the same technology screen readers use. It reads the
names, values and document text of the active window directly: Outlook, Word, Excel, Edge, Chrome, Teams, PuTTY,
FortiGate/Palo Alto web consoles and so on. No image is ever created.

**Hotkeys:** `Ctrl+Alt+M` turns the mic on/off (1 beep = ON, 2 beeps = OFF). `Ctrl+Alt+P` pauses or resumes everything.

Tips:
- **Chrome** sometimes shares little text. If reports from Chrome are thin, add `--force-renderer-accessibility` to the end of the Chrome shortcut's *Target* field. Edge works without this.
- **Remote Desktop / Citrix / VNC** windows show as one picture to Windows, so their inner text can't be read (no OCR by design).
- Slow PC? Set `read_every_seconds: 2` and `whisper_model: base`.

---

## A2. Mac (MacBook, iMac, Mac mini)
Mac uses the same `pc` folder. Text is read through the **macOS Accessibility API**, the same technology VoiceOver uses. No screenshots.

1. Install **Python 3.12** from python.org (macOS installer).
2. Copy the `pc` folder to the Mac, e.g. `Documents/WorkLog-AI`.
3. In **OneDrive for Mac**, sign in with the same account as the PC. `data_dir: "AUTO"` finds the OneDrive folder by itself.
4. In `config.yaml`, set `device_name: "MacBook"` (or `iMac`, and so on).
5. Double-click **`mac_1_install.command`**.
   (If macOS says it "cannot be opened": right-click → **Open** → Open.)
6. **System Settings → Privacy & Security**, turn **Terminal** ON in:
   - **Accessibility** (to read window text)
   - **Input Monitoring** (for the hotkeys)
   - **Microphone** (asked automatically the first time)
7. Double-click **`mac_2_start_recorder.command`**. A Terminal window opens; keep it open, minimised is fine.
8. **Auto-start:** System Settings → General → **Login Items** → **+** → choose `mac_2_start_recorder.command`.
9. **Nightly report:** if this Mac is the machine that builds reports (instead of the Windows PC), double-click **`mac_4_schedule_daily_report.command`** and paste your API key. Don't do this on more than one machine.
   To test right away: `mac_3_run_report_now.command`

**Hotkeys on Mac:** `Ctrl+Option+M` = mic on/off, `Ctrl+Option+P` = pause all.

Mac notes:
- Safari, Mail, Notes, Pages, Word, Excel and Outlook share their text well. Chrome, Teams, Slack and VS Code are switched to "share text" mode automatically.
- If the nightly report on the Mac can't open the OneDrive folder, give `python3` **Full Disk Access** (Privacy & Security), or let the Windows PC build the reports.

---

## B. Android phone

### 1) Get the APK
Build it with GitHub as described in **section 0**, then download **WorkLogAI-Android**. Copy the APK to the phone and open it, allowing *Install unknown apps*.
(Or open the `android` folder in Android Studio and press **Run**.)

### 2) Set up the app (one time)
1. Install **OneDrive** and **Autosync for OneDrive** (by MetaCtrl) from the Play Store.
2. Create a folder on the phone, e.g. `Documents/WorkLog`.
3. In **Autosync**, pair the phone folder `Documents/WorkLog` with OneDrive `WorkLog` using **Upload only** mode.
4. Open **WorkLog AI** and tap the buttons in order:
   1. *Choose WorkLog folder* → pick `Documents/WorkLog`
   2. *Allow microphone & notifications*
   3. *Turn ON screen-text reading* → Accessibility → **WorkLog AI** → ON
      (on Android 13+, if it is greyed out: Settings → Apps → WorkLog AI → ⋮ → **Allow restricted settings**, then try again)
   4. *START WorkLog*
5. Set **Battery → Unrestricted** for WorkLog AI (Settings → Apps → WorkLog AI → Battery). Otherwise the phone may stop it.

### 3) Daily use
- The notification shows **Mic ON/OFF** and **Pause/Resume** buttons.
- Phone logs go to `logs/<device name>/<date>.jsonl`, the same format as the PC, so the nightly report includes the phone automatically.
- **Speech language:** set it in the app (`en-US`, `en-IN`, `ar-AE`, `hi-IN`, `ur-PK`). Android recognises one language at a time.
- **Phone calls:** Android does not allow apps to record call audio, so calls are not transcribed.
- Some phones make a small beep each time listening restarts. Android 13+ with offline speech (Google app → Settings → Voice → Offline speech recognition) is usually quiet and works without internet.
- **Never-read apps:** WhatsApp, Telegram, Instagram, Facebook, YouTube, Photos, notifications and any app with "bank" or "wallet" in its name. You can edit this list in the app.

---

## C. Reports
- `reports/daily/YYYY-MM-DD.md`: summary, work completed, meetings and conversations, problems solved, action items, time breakdown, annual highlights
- `reports/annual/YYYY.md`: each day's summary and highlights, added every night
- `python reporter.py --annual 2026` writes a polished annual review to `reports/annual/2026-summary.md`
- `python reporter.py --date 2026-12-06` rebuilds a specific day

## D. Privacy
- Only **text** is ever stored. Raw text logs are deleted after 14 days (`keep_raw_logs_days`); reports are kept.
- Personal apps are never read (exclude lists). Anything else personal is removed by the AI when it writes the report.
- Each night the day's text is sent to the Claude API to write the report.
- Follow your workplace IT policy, and only record conversations when the people involved have agreed.
