# WorkLog AI – Beta Tester Guide (v0.3)

**WorkLog AI is your personal AI work diary.** It reads the *text* of the work on your screen and listens to work
conversations, then every night writes a report of what you did. Over the year this builds into your annual
achievement report, ready for appraisals.

🔒 **Privacy:** text only, no screenshots or images. Audio is never saved, only turned into text. Password
fields and personal apps (WhatsApp, banking, social media...) are never read. Personal activity is removed from reports.

---

## Before you start (5 minutes, once)
1. **OneDrive:** sign in to OneDrive on every device you want to use (PC, Mac, phone). WorkLog keeps your logs and reports in `OneDrive/WorkLog`.
2. **API key:** needed on **one** device only, the one that writes your reports.
   console.anthropic.com → sign up → add $5 credit → **Get API key** → *Somewhere else / Use an API key* → copy the key.
   Keep it private.

---

## 💻 Windows PC / laptop
1. Unzip **WorkLogAI-Windows.zip** to a permanent place, e.g. `C:\WorkLogAI`.
2. Double-click **WorkLogAI.exe**.
   If you see *"Windows protected your PC"*: click **More info → Run anyway** (beta apps aren't signed yet).
3. The **Settings** page opens in your browser:
   - Device name: `Office-PC`, `Home-Laptop`...
   - Main device only: tick **"This device builds the nightly report"** and paste your **API key**
   - **About my job**: describe your work in 3–4 lines, so the AI knows what counts as work
   - Click **Save**, then quit WorkLog (tray icon → Quit) and open it again.
4. The **WorkLog icon** sits near the clock (click **^** if hidden). **Red** = recording with mic ON, **green** = mic OFF, **grey** = paused.

## 🍎 Mac (Apple Silicon: M1/M2/M3/M4)
1. Unzip **WorkLogAI-Mac.zip** and drag **WorkLogAI.app** into **Applications**.
2. Open it. If macOS blocks it: **System Settings → Privacy & Security → scroll down → "Open Anyway"**.
3. Allow the permissions macOS asks for:
   - **Accessibility** → WorkLogAI ON (to read window text)
   - **Microphone** → Allow
   - **Input Monitoring** → WorkLogAI ON (for the hotkeys, optional)
   Then quit and reopen WorkLogAI.
4. Settings open in the browser, same as step 3 for Windows. The icon is in the **menu bar** at the top right.

**Hotkeys:** Windows `Ctrl+Alt+M` / Mac `Ctrl+Option+M` = mic on/off. `Ctrl+Alt+P` / `Ctrl+Option+P` = pause everything.

## 🤖 Android
1. Copy **WorkLogAI-Android.apk** to the phone and open it. Allow *Install unknown apps*.
2. Install **OneDrive** and **Autosync for OneDrive** (MetaCtrl) from the Play Store.
   In Autosync, pair the phone folder `Documents/WorkLog` with OneDrive `WorkLog` in **Upload only** mode.
3. Open **WorkLog AI** and tap steps 1 → 4 in order (folder, permissions, Accessibility ON, Start).
   - Android 13+: if Accessibility is greyed out, go to Settings → Apps → WorkLog AI → ⋮ → **Allow restricted settings**.
4. Settings → Apps → WorkLog AI → Battery → **Unrestricted**.
5. Set the speech language in the app (`en-US`, `en-IN`, `ar-AE`, `hi-IN`, `ur-PK`).

## 📱 iPhone (voice notes via Shortcuts)
Apple doesn't allow any app to read other apps' screens, so on iPhone you **speak short work notes**
and they go into your report automatically.

**Create the shortcut once:**
1. Install **OneDrive** on the iPhone and sign in.
2. Open the **Shortcuts** app → **+** → name it **"Work note"**.
3. Add these actions in order:
   1. **Dictate Text** (Language: your choice; Stop Listening: *After Pause*)
   2. **Text**: type `[` then insert the variable **Current Date** (format: *Short time*), type `] ` then insert the variable **Dictated Text**
   3. **Append to Text File**: file path `OneDrive/WorkLog/mobile_inbox/iphone.txt`
      (tap *Shortcuts* in the path, change the location to **OneDrive**, and turn **Make New Line** ON)
4. Make it one-tap:
   - **Back Tap:** Settings → Accessibility → Touch → Back Tap → Double Tap → *Work note*, **or**
   - **Action Button** (iPhone 15 Pro/16/17): Settings → Action Button → Shortcut → *Work note*, **or**
   - Say **"Hey Siri, Work note"**.

**Use it:** double-tap the back of the phone and say *"Replaced the IP phone in HR and reset the VPN for finance."* That's it.
Tonight's report includes the note. (Android users can also drop .txt notes or voice memos into `mobile_inbox`.)

---

## Your reports
- Open WorkLog (tray/menu-bar icon → **Open WorkLog**) → **Reports**: daily reports and your annual log.
- The report is built every night at 23:30, or anytime with **"Make today's report now"**.
- Files are also in `OneDrive/WorkLog/reports/`.

## Please send feedback 🙏
After 3–5 days, tell Mohammed:
1. Was the daily report **accurate**? What was missing or wrong?
2. Did any **personal** stuff get into the report?
3. Was your PC or phone **slower**, or did the battery drain faster?
4. Which apps' text did NOT get captured?
5. Would you **pay** for this? How much per month?

Problems: send the file `worklog_app.log`.
Windows: `%APPDATA%\WorkLogAI\` · Mac: `~/Library/Application Support/WorkLogAI/`
