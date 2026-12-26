#!/usr/bin/env python3
"""One-time setup for ride-shorts. Works on Windows, macOS and Linux.

  python3 setup.py            (Windows: py setup.py)

What it does:
  1. Makes a private Python environment in .venv/ inside this folder.
  2. Installs the Python reframe360 (pinned below) with numpy, scipy and OpenCV into it.
  3. On Linux x86_64, puts the faster reframe360 0.5 (pinned below) into bin/. Elsewhere the Python one renders.
  4. Checks that ffmpeg and ffprobe are installed, and says how to get them if not.
  5. Copies config.example.json to your config location if you don't have a config yet.
Safe to run again (for example after the pin below changes).
"""
from __future__ import annotations

import hashlib
import io
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import venv

# reframe360 does the 360 reframing and reads the camera's motion data. This is Pr0sAndCon5's fork of
# joshp123/reframe360 (MIT) with Insta360 X4 support; see NOTICE.md. Change a pin only after testing a ride, and
# raise the Python version number with it (pip skips a reinstall when the number is the same).
REFRAME360 = "https://github.com/Pr0sAndCon5/reframe360/archive/2e2779ab023184026d6af225bddb26a8ff1bd0a9.zip"
REFRAME360_V5 = "https://github.com/Pr0sAndCon5/reframe360/releases/download/moto-v0.5.0/reframe360-linux-x86_64.tar.gz"
REFRAME360_V5_SHA256 = "223a7b35dd180240a58070e7496a681571f1da21a984ae13d50c33b16e4be20b"

HERE = os.path.dirname(os.path.abspath(__file__))
VENV = os.path.join(HERE, ".venv")
sys.path.insert(0, os.path.join(HERE, "scripts"))
import rs_config  # noqa: E402

FFMPEG_HELP = {
    "Windows": "winget install Gyan.FFmpeg   (or download from https://www.gyan.dev/ffmpeg/builds/), then open a new terminal",
    "Darwin": "brew install ffmpeg   (Homebrew: https://brew.sh)",
    "Linux": "sudo apt install ffmpeg   (or your distribution's package manager)",
}


def step(msg: str) -> None:
    print(f"\n== {msg}", flush=True)


def install_v5() -> None:
    """Put reframe360 0.5 in bin/. If that fails, the Python version renders instead."""
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        print("Linux x86_64 only for now; the Python version renders here (slower).")
        return
    dest = os.path.join(HERE, "bin", "reframe360")
    try:
        with urllib.request.urlopen(REFRAME360_V5, timeout=60) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != REFRAME360_V5_SHA256:
            raise OSError("the download's checksum doesn't match the pin")
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            binary = tar.extractfile("reframe360").read()
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest + ".new", "wb") as fh:
            fh.write(binary)
        os.chmod(dest + ".new", 0o755)
        subprocess.run([dest + ".new", "--version"], check=True)
        os.replace(dest + ".new", dest)
        print(dest)
    except (OSError, subprocess.CalledProcessError) as e:
        print(f"Not installed ({e}). " + ("Keeping the one in bin/." if os.path.exists(dest) else "The Python version renders instead (slower)."))


def main() -> int:
    if sys.version_info < (3, 10):
        print(f"Python 3.10 or newer is needed (this is {platform.python_version()}).")
        return 1

    step("Python environment (.venv)")
    py = rs_config.venv_bin("python")
    if not os.path.exists(py):
        venv.create(VENV, with_pip=True)
    print(py)

    step("Installing reframe360 and its libraries (a few minutes the first time)")
    r = subprocess.run([py, "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
    r = subprocess.run([py, "-m", "pip", "install", "--quiet", "--upgrade", REFRAME360])
    if r.returncode:
        print("pip install failed; see the messages above.")
        return 1
    subprocess.run([py, "-c", "import reframe360.core, numpy, scipy, cv2; print('reframe360 OK')"], check=True)

    step("Installing reframe360 0.5 (the fast renderer)")
    install_v5()

    step("ffmpeg and ffprobe")
    missing = [b for b in ("ffmpeg", "ffprobe") if not shutil.which(b)]
    if missing:
        print("Not found: " + ", ".join(missing))
        print("Install: " + FFMPEG_HELP.get(platform.system(), "see https://ffmpeg.org/download.html"))
    else:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
        hw = [e for e in ("h264_nvenc", "h264_videotoolbox", "h264_qsv") if e in out]
        print("found" + (f"; hardware encoders built in: {', '.join(hw)} (each needs matching hardware: NVIDIA, Mac, Intel; test one before setting video_encoder)" if hw else ""))

    step("Your config")
    path = rs_config.config_path()
    if os.path.exists(path):
        print(f"{path} (kept as is)")
    else:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        shutil.copy(os.path.join(HERE, "config.example.json"), path)
        print(f"Created {path} from config.example.json. Edit it: at least footage_dir.")

    print("\nDone. Ask Claude to make a Short from a ride; it will check the setup on first use.")
    if missing:
        print("(Install ffmpeg first.)")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
