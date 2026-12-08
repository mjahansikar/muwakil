"""WorkLog AI reporter - builds the daily report and updates the annual report.

Run on ONE machine (e.g. the office PC) at the end of the day:
    python reporter.py                 # today + any earlier days that have logs but no report
    python reporter.py --date 2026-12-06   # (re)build one specific day
    python reporter.py --annual 2026       # write the polished annual summary

Output (in <data_dir>/reports):
    daily/YYYY-MM-DD.md       full daily report
    annual/YYYY.md            running list of highlights, one block per day
    annual/YYYY-summary.md    polished annual report (with --annual)
"""
import argparse
import collections
import datetime as dt
import json
import re
import shutil

from common import load_config

AUDIO_EXT = {".m4a", ".mp3", ".wav", ".aac", ".ogg", ".opus", ".flac", ".mp4"}
TEXT_EXT = {".txt", ".md"}
HIGHLIGHTS = "## Annual report highlights"


# ------------------------------------------------------------- gather events
def read_logs(cfg, day):
    events = []
    for f in sorted((cfg["data_dir"] / "logs").glob(f"*/{day}.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return events


def read_mobile_inbox(cfg, day):
    """Notes / voice memos you drop from your phone into <data_dir>/mobile_inbox."""
    inbox = cfg["data_dir"] / "mobile_inbox"
    done = inbox / "processed" / day
    events, model = [], None
    for p in sorted(inbox.iterdir()):
        if not p.is_file():
            continue
        ts = dt.datetime.fromtimestamp(p.stat().st_mtime).replace(microsecond=0).isoformat()
        ext = p.suffix.lower()
        try:
            if ext in TEXT_EXT:
                text = p.read_text(encoding="utf-8", errors="ignore").strip()
            elif ext in AUDIO_EXT:
                if model is None:
                    from faster_whisper import WhisperModel
                    model = WhisperModel(cfg["audio"]["whisper_model"], device="cpu", compute_type="int8")
                segs, _ = model.transcribe(str(p), language=cfg["audio"].get("language"), vad_filter=True)
                text = " ".join(s.text.strip() for s in segs).strip()
            else:
                continue
        except Exception as e:
            print(f"! could not read {p.name}: {e}")
            continue
        if text:
            events.append({"ts": ts, "device": "Mobile", "type": "mobile", "title": p.name, "text": text})
        done.mkdir(parents=True, exist_ok=True)
        shutil.move(str(p), str(done / p.name))
    return events


# ---------------------------------------------------------- compress the day
def build_digest(events, max_chars):
    events.sort(key=lambda e: e.get("ts", ""))
    minutes = collections.Counter()
    first = last = None
    for e in events:
        if e["type"] == "heartbeat" and e.get("idle_s", 0) < 300:
            minutes[(e["device"], e.get("app") or "?")] += 1
            first = first or e["ts"][11:16]
            last = e["ts"][11:16]

    lines = []
    if minutes:
        lines.append(f"ACTIVE TIME (approx.): first activity {first}, last activity {last}")
        for (dev, app), m in minutes.most_common(25):
            lines.append(f"  {dev} / {app}: {m} min")
        lines.append("")

    detail = [e for e in events if e["type"] in ("screen", "audio", "mobile", "status")]
    # Shrink the per-event text until the whole digest fits the limit.
    cap = 1200
    while True:
        body = []
        for e in detail:
            t = e["ts"][11:16]
            txt = (e.get("text") or "")[:cap]
            if e["type"] == "screen":
                body.append(f"[{t}] SCREEN ({e['device']}) {e.get('app','')} | {e.get('title','')} :: {txt}")
            elif e["type"] == "audio":
                body.append(f"[{t}] SPEECH ({e['device']}): {txt}")
            elif e["type"] == "mobile":
                body.append(f"[{t}] PHONE NOTE ({e.get('title','')}): {txt}")
            else:
                body.append(f"[{t}] status ({e['device']}): {txt}")
        digest = "\n".join(lines + body)
        if len(digest) <= max_chars or cap <= 80:
            return digest[:max_chars]
        cap = int(cap * 0.7)


# --------------------------------------------------------------- Claude call
def ask_claude(cfg, system, user, max_tokens=4000):
    import os
    from pathlib import Path
    import anthropic
    key = os.environ.get("ANTHROPIC_API_KEY") or (cfg["report"].get("api_key") or "").strip()
    keyfile = Path.home() / ".worklog_api_key"          # used on Mac (see mac_4_schedule_daily_report)
    if not key and keyfile.exists():
        key = keyfile.read_text().strip()
    client = anthropic.Anthropic(api_key=key)
    msg = client.messages.create(model=cfg["report"]["model"], max_tokens=max_tokens,
                                 system=system, messages=[{"role": "user", "content": user}])
    return "".join(b.text for b in msg.content if b.type == "text").strip()


DAILY_SYSTEM = """You turn a raw activity log into a professional daily work report.

About the person:
{role}

The log contains: text read directly from their app windows on PC, laptop and Android phone (with app and window title), transcripts of
speech picked up by their microphone, notes from their phone, and minutes spent per app.
Window text and speech text can be noisy - interpret sensibly.

Rules:
- Include ONLY job-related work. Silently leave out anything personal (family/private chats,
  shopping, personal finance, entertainment, social media, side businesses). Do not mention
  that you removed it.
- Never invent work. If something is unclear, describe it briefly or leave it out.
- Do not copy passwords, personal phone numbers, or other secrets into the report.
- Be concise and specific: name systems, users/departments, tickets, devices and outcomes.

Write Markdown with exactly these sections:
# Daily Work Report - {date}
## Summary            (3-4 sentences)
## Work completed     (bullets, grouped by theme, with approx. times)
## Meetings & conversations   (key points, decisions, who asked for what)
## Problems solved / issues raised
## Action items & follow-ups  (checkbox list "- [ ]")
## Time breakdown     (small table: activity | approx. time, work only)
{highlights}          (1-5 bullets of achievements worth putting in an annual
                       performance review, with numbers where possible; write
                       "- None today" if nothing qualifies)
"""


def make_daily(cfg, day):
    events = read_logs(cfg, day)
    if day == dt.date.today().isoformat():  # phone notes/voice memos go into today's report
        events += read_mobile_inbox(cfg, day)
    if not any(e["type"] in ("screen", "audio", "mobile") for e in events):
        print(f"{day}: nothing recorded - skipped.")
        return
    digest = build_digest(events, cfg["report"]["max_input_chars"])
    system = DAILY_SYSTEM.format(role=cfg["report"]["my_role"], date=day, highlights=HIGHLIGHTS)
    report = ask_claude(cfg, system, f"Activity log for {day}:\n\n{digest}")
    out = cfg["data_dir"] / "reports/daily" / f"{day}.md"
    out.write_text(report + "\n", encoding="utf-8")
    update_annual(cfg, day, report)
    print(f"{day}: report written -> {out}")


def update_annual(cfg, day, report):
    hl = report.split(HIGHLIGHTS, 1)[1].strip() if HIGHLIGHTS in report else ""
    summary = re.search(r"## Summary\s*\n(.*?)(\n## |\Z)", report, re.S)
    summary = summary.group(1).strip() if summary else ""
    path = cfg["data_dir"] / "reports/annual" / f"{day[:4]}.md"
    text = path.read_text(encoding="utf-8") if path.exists() else f"# Annual Work Log - {day[:4]}\n"
    text = re.sub(rf"\n### {day}\n.*?(?=\n### |\Z)", "", text, flags=re.S)  # replace if re-run
    block = f"\n### {day}\n{summary}\n\n**Highlights**\n{hl or '- None today'}\n"
    blocks = re.split(r"(?=\n### \d{4}-\d{2}-\d{2}\n)", text)
    head, days = blocks[0], blocks[1:] + [block]
    days.sort(key=lambda b: b.strip()[4:14])
    path.write_text(head.rstrip() + "\n" + "".join(days), encoding="utf-8")


def make_annual(cfg, year):
    path = cfg["data_dir"] / "reports/annual" / f"{year}.md"
    if not path.exists():
        print("No annual log yet for", year)
        return
    system = f"""You write an annual performance / achievement report from a year of daily work highlights.
About the person:\n{cfg['report']['my_role']}
Only use facts in the log. Structure: Executive summary; Key achievements (quantified);
Projects delivered; Support & operations (volumes, recurring issues fixed); Network & security work;
Skills and certifications progress; Challenges; Goals for next year. Markdown."""
    out = ask_claude(cfg, system, path.read_text(encoding="utf-8")[-cfg["report"]["max_input_chars"]:], 6000)
    dest = path.with_name(f"{year}-summary.md")
    dest.write_text(out + "\n", encoding="utf-8")
    print("Annual summary written ->", dest)


def cleanup(cfg):
    cutoff = dt.date.today() - dt.timedelta(days=cfg["privacy"]["keep_raw_logs_days"])
    for f in (cfg["data_dir"] / "logs").glob("*/*.jsonl"):
        try:
            if dt.date.fromisoformat(f.stem) < cutoff:
                f.unlink()
        except ValueError:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="build report for this day (YYYY-MM-DD)")
    ap.add_argument("--annual", help="write the polished annual summary for this year")
    a = ap.parse_args()
    cfg = load_config()
    if a.annual:
        make_annual(cfg, a.annual)
        return
    if a.date:
        make_daily(cfg, a.date)
        cleanup(cfg)
    else:
        run_all(cfg)


def run_all(cfg):
    """Today's report + any earlier days that have logs but no report, then clean old raw logs."""
    today = dt.date.today().isoformat()
    logged = {f.stem for f in (cfg["data_dir"] / "logs").glob("*/*.jsonl")}
    done = {f.stem for f in (cfg["data_dir"] / "reports/daily").glob("*.md")}
    for day in sorted(d for d in logged - done if d < today):  # catch up missed days
        make_daily(cfg, day)
    make_daily(cfg, today)
    cleanup(cfg)


if __name__ == "__main__":
    main()
