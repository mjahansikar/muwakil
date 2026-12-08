"""Shared helpers for WorkLog AI."""
import datetime as dt
import json
import os
import shutil
import socket
import sys
import threading
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
BUNDLE = Path(getattr(sys, "_MEIPASS", HERE))          # where config.yaml lives inside the installer


def user_dir():
    """Per-user settings folder used by the installed app."""
    if sys.platform == "win32":
        d = Path(os.environ.get("APPDATA", Path.home())) / "WorkLogAI"
    elif sys.platform == "darwin":
        d = Path.home() / "Library" / "Application Support" / "WorkLogAI"
    else:
        d = Path.home() / ".worklogai"
    return d


def config_path():
    """Installed app -> user settings folder.  Scripts -> config.yaml next to them."""
    if os.environ.get("WORKLOG_CONFIG"):
        return Path(os.environ["WORKLOG_CONFIG"])
    user_cfg = user_dir() / "config.yaml"
    if getattr(sys, "frozen", False) or user_cfg.exists():
        if not user_cfg.exists():
            user_cfg.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(BUNDLE / "config.yaml", user_cfg)
        return user_cfg
    return HERE / "config.yaml"


def read_raw_config():
    with open(config_path(), encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_raw_config(raw):
    p = config_path()
    tmp = p.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        yaml.safe_dump(raw, f, allow_unicode=True, sort_keys=False)
    os.replace(tmp, p)


def load_config():
    cfg = read_raw_config()
    raw = str(cfg.get("data_dir") or "AUTO")
    if raw.upper() == "AUTO":
        cfg["data_dir"] = find_onedrive() / "WorkLog"
    else:
        raw = raw.replace("%USERPROFILE%", os.path.expanduser("~"))
        cfg["data_dir"] = Path(os.path.expandvars(os.path.expanduser(raw)))
    cfg["device_name"] = (cfg.get("device_name") or socket.gethostname()).strip()
    for sub in ("logs", "reports/daily", "reports/annual", "mobile_inbox/processed"):
        (cfg["data_dir"] / sub).mkdir(parents=True, exist_ok=True)
    return cfg


def find_onedrive():
    """OneDrive folder on Windows or Mac (falls back to the home folder)."""
    home = Path.home()
    for env in ("OneDriveCommercial", "OneDrive"):
        if os.environ.get(env) and Path(os.environ[env]).is_dir():
            return Path(os.environ[env])
    mac = sorted((home / "Library" / "CloudStorage").glob("OneDrive*"))
    if mac:
        return mac[0]
    if (home / "OneDrive").is_dir():
        return home / "OneDrive"
    return home


def now():
    return dt.datetime.now().replace(microsecond=0)


class DayLog:
    """Append-only JSON-lines log, one file per device per day."""

    def __init__(self, cfg):
        self.dir = cfg["data_dir"] / "logs" / cfg["device_name"]
        self.dir.mkdir(parents=True, exist_ok=True)
        self.device = cfg["device_name"]
        self.lock = threading.Lock()

    def write(self, event: dict):
        t = event.get("ts") or now().isoformat()
        event = {"ts": t, "device": self.device, **{k: v for k, v in event.items() if k != "ts"}}
        path = self.dir / f"{t[:10]}.jsonl"
        with self.lock, open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
