"""Load the user's ride-shorts config (JSON). Every key is optional; missing keys fall back to defaults.

Where it lives (first match wins):
  1. the path in the RIDE_SHORTS_CONFIG environment variable
  2. Windows: %APPDATA%\\ride-shorts\\config.json
     macOS/Linux: $XDG_CONFIG_HOME/ride-shorts/config.json (default ~/.config/ride-shorts/config.json)

Start from config.example.json in the skill folder. Print the effective config with:
  python3 rs_config.py
"""
from __future__ import annotations

import json
import os
import sys

DEFAULTS: dict = {
    "camera": "Insta360 X4",
    "footage_dir": None,       # where raw rides live (folders of .insv/.lrv)
    "music_dir": None,         # optional music library
    "work_dir": None,          # work in progress; default: a "ride-shorts-work" folder in the home directory
    "drafts_dir": None,        # finished files ready to post
    "posted_dir": None,        # anything uploaded or scheduled
    "preferences_file": None,  # the user's own editing preferences (Markdown); overrides the skill's defaults
    "reframe360": None,        # path to the reframe360 0.5 command; default: the one setup.py installed
    "reframe360_py": None,     # path to the older Python reframe360 (bike mode); default: setup.py's venv
    "grade": None,             # color of rendered clips: "rec709", "none" or a .cube; default: assets/ride-look.cube
    "python": None,            # Python with reframe360, numpy, scipy, opencv; default: setup.py's venv
    "video_encoder": "libx264",  # e.g. h264_nvenc (NVIDIA), h264_videotoolbox (Mac), h264_qsv (Intel)
    "render_jobs": 2,          # clips rendered at once (~2.5 GB RAM each at 1080x1920 from .insv)
    "copy": {
        "require_everywhere": [],   # strings every post must contain, e.g. a website
        "require_meta": [],         # extra strings for Instagram/Facebook captions, e.g. a hashtag
        "meta_no_gear": False,      # flag camera and gear talk in Instagram/Facebook captions
    },
    "remote": None,  # optional: render on another computer over SSH; see config.example.json
}

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def config_path() -> str:
    if os.environ.get("RIDE_SHORTS_CONFIG"):
        return os.environ["RIDE_SHORTS_CONFIG"]
    if os.name == "nt":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    else:
        base = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    return os.path.join(base, "ride-shorts", "config.json")


def venv_bin(name: str) -> str:
    """Path of an executable inside the venv that setup.py makes (<skill>/.venv)."""
    sub, ext = ("Scripts", ".exe") if os.name == "nt" else ("bin", "")
    return os.path.join(SKILL_DIR, ".venv", sub, name + ext)


def load() -> dict:
    cfg = json.loads(json.dumps(DEFAULTS))
    path = config_path()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            user = json.load(fh)
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    for k in ("footage_dir", "music_dir", "work_dir", "drafts_dir", "posted_dir", "preferences_file"):
        if cfg.get(k):
            cfg[k] = os.path.expanduser(cfg[k])
    cfg["work_dir"] = cfg["work_dir"] or os.path.join(os.path.expanduser("~"), "ride-shorts-work")
    cfg["reframe360_py"] = cfg["reframe360_py"] or (venv_bin("reframe360") if os.path.exists(venv_bin("reframe360")) else "reframe360-py")
    v5 = os.path.join(SKILL_DIR, "bin", "reframe360")
    cfg["reframe360"] = cfg["reframe360"] or (v5 if os.path.exists(v5) else cfg["reframe360_py"])
    cfg["grade"] = os.path.expanduser(cfg["grade"] or os.path.join(SKILL_DIR, "assets", "ride-look.cube"))
    cfg["python"] = cfg["python"] or (venv_bin("python") if os.path.exists(venv_bin("python")) else sys.executable)
    cfg["_path"] = path
    cfg["_found"] = os.path.exists(path)
    return cfg


if __name__ == "__main__":
    c = load()
    print(f"config file: {c['_path']} ({'found' if c['_found'] else 'not found, using defaults'})")
    print(json.dumps({k: v for k, v in c.items() if not k.startswith("_")}, indent=2))
