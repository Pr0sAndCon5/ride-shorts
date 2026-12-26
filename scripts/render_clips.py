"""Render a list of reframe360 clips in parallel, on this computer or on another one over SSH.

Plan file (JSON):
  {"width": 1080, "height": 1920,
   "clips": [{"name": "c01", "file": "<footage_dir>/<ride>/<folder>/VID_..._040.insv",
              "start": 615, "end": 617, "mode": "follow", "keyframes": [...],
              "smooth_pan": 0}, ...]}
Optional per clip: "shutter_angle" (default 0 = no motion blur on camera moves; 180 = film-like),
"grade" ("rec709", "none" or a .cube file; default: the config's "grade") and "extra" (any other
reframe360 flags). Files ending in .lrv render as quick drafts, at most 640 px on the long side.
"mode": "bike" is rendered by reframe360-py (the older Python version), and so is everything when
reframe360 0.5 isn't installed. Those also take "smooth_pan" (default 0.35), "seam_blend_deg" (8) and
"blend_levels" (5), and ignore "shutter_angle" and "grade".

This computer:   python3 render_clips.py plan.json OUTDIR [--jobs N]
Remote computer: python3 render_clips.py plan.json OUTDIR --remote [--jobs N]
  Optional, for anyone with a faster second computer. Set "remote" in config.json (see
  config.example.json): SSH host, how to run a shell there, and where footage and jobs go. The remote
  needs ssh/scp access with a key (no password prompt) and its own setup.py install. Wake or start
  it yourself first. Source files it doesn't have yet are copied over (once; checked by size), the
  clips render there, and come back into OUTDIR.

Memory: a full-res (1080x1920 from .insv) render uses about 1 GB (2.5 GB in reframe360-py), so pick --jobs to fit (default:
"render_jobs" in the config, or the remote's "jobs"). Clips already rendered in OUTDIR with the same
settings are skipped, so a failed run can simply be rerun.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rs_config  # noqa: E402

SSH = ["ssh", "-o", "BatchMode=yes", "-o", "LogLevel=ERROR"]
SCP = ["scp", "-q", "-o", "BatchMode=yes", "-o", "LogLevel=ERROR"]


def is_v5(binary: str) -> bool:
    """reframe360 0.5+ (the Python version has no --version and exits with an error)."""
    try:
        return subprocess.run([binary, "--version"], capture_output=True).returncode == 0
    except OSError:
        return False


def v5_keyframes(clip: dict) -> list[dict]:
    """0.5 renders from the first keyframe to the last, so hold them out to the clip's start and end."""
    kfs = [{k: v for k, v in kf.items() if k != "ease" or v == "linear"} for kf in clip["keyframes"]]
    start, end = clip["start"], clip["end"]
    if kfs[0]["t"] < start - 0.02 or kfs[-1]["t"] > end + 0.02:
        raise ValueError(f"{clip['name']}: keyframes run outside start-end ({start}-{end})")
    if kfs[0]["t"] > start + 0.02:
        kfs.insert(0, {**kfs[0], "t": start})
    if kfs[-1]["t"] < end - 0.02:
        kfs.append({**kfs[-1], "t": end})
    return kfs


def v5_cmd(binary: str, clip: dict, src: str, out: str, w: int, h: int, grade: str) -> list[str]:
    cmd = [binary, "reframe-clip", src, "-o", out, "--keyframes", json.dumps(v5_keyframes(clip)),
           "--width", str(w), "--height", str(h), "--mode", clip.get("mode", "follow"),
           "--grade", clip.get("grade", grade), "--shutter-angle", str(clip.get("shutter_angle", 0))]
    if src.lower().endswith(".lrv"):
        cmd.append("--draft")  # otherwise it renders from the .insv beside it
    return cmd + [str(x) for x in clip.get("extra", [])]


def py_cmd(binary: str, clip: dict, src: str, out: str, w: int, h: int) -> list[str]:
    cmd = [binary, "reframe", src, out, "--keyframes", json.dumps(clip["keyframes"]),
           "--start", str(clip["start"]), "--end", str(clip["end"]), "--width", str(w), "--height", str(h),
           "--mode", clip.get("mode", "follow"), "--smooth-pan", str(clip.get("smooth_pan", 0.35))]
    cmd += ["--seam-blend-deg", str(clip.get("seam_blend_deg", 8)), "--blend-levels", str(clip.get("blend_levels", 5))]
    if "imu_offset_ms" in clip:
        cmd += ["--imu-offset-ms", str(clip["imu_offset_ms"])]
    cmd += [str(x) for x in clip.get("extra", [])]  # any other reframe360 flags, e.g. ["--no-rs"]
    return cmd


def render_local(plan: dict, outdir: str, jobs: int, binary: str, py_binary: str, grade: str) -> None:
    os.makedirs(outdir, exist_ok=True)
    w, h = plan.get("width", 1080), plan.get("height", 1920)
    v5 = is_v5(binary)

    def one(clip):
        t = time.time()
        out = os.path.join(outdir, clip["name"] + ".mp4")
        if v5 and clip.get("mode") != "bike":
            cmd = v5_cmd(binary, clip, clip["file"], out, w, h, grade)
        else:
            cmd = py_cmd(py_binary, clip, clip["file"], out, w, h)
        # Sidecar written only after success: a killed render or a changed plan/size re-renders.
        sidecar = out + ".cmd"
        if os.path.exists(out) and os.path.exists(sidecar):
            with open(sidecar) as fh:
                if fh.read() == json.dumps(cmd):
                    print(f"{clip['name']}: already rendered, skipped", flush=True)
                    return True
        r = subprocess.run(cmd, capture_output=True, text=True)
        ok = r.returncode == 0 and os.path.exists(out)
        if ok:
            with open(sidecar, "w") as fh:
                fh.write(json.dumps(cmd))
        print(f"{clip['name']}: {'ok' if ok else 'FAILED'} in {time.time() - t:.0f} s", flush=True)
        if not ok:
            print(r.stderr[-800:], file=sys.stderr)
        return ok

    with ThreadPoolExecutor(jobs) as ex:
        results = list(ex.map(one, plan["clips"]))
    if not all(results):
        sys.exit(1)


class Remote:
    """config["remote"]: {"host": "user@host", "shell": "bash -lc {cmd}", "quote": "single",
    "root": "/home/user/ride-shorts", "copy_root": null, "reframe360": "reframe360", "reframe360_py": "reframe360-py",
    "python": "python3", "jobs": 4}"""

    def __init__(self, cfg: dict):
        self.host = cfg["host"]
        self.shell = cfg.get("shell", "bash -lc {cmd}")
        self.quote = cfg.get("quote", "single")  # "double" when the remote's login shell is Windows cmd.exe
        self.root = cfg["root"].rstrip("/")                          # as the remote shell sees it
        self.copy_root = (cfg.get("copy_root") or cfg["root"]).rstrip("/")  # as scp sees it
        self.reframe360 = cfg.get("reframe360", "reframe360")
        self.reframe360_py = cfg.get("reframe360_py", "reframe360-py")
        self.python = cfg.get("python", "python3")
        self.jobs = cfg.get("jobs")

    def wrap(self, cmd: str) -> str:
        q = '"' + cmd.replace('"', '\\"') + '"' if self.quote == "double" else shlex.quote(cmd)
        return self.shell.format(cmd=q)

    def run(self, cmd: str, check: bool = False) -> subprocess.CompletedProcess:
        r = subprocess.run(SSH + [self.host, self.wrap(cmd)], capture_output=True, text=True)
        if check and r.returncode:
            sys.exit(f"remote command failed: {cmd}\n{r.stderr.replace(chr(0), '')[-1500:]}")
        return r


def remote_rel(path: str, footage_dir: str | None) -> str:
    """Source path -> path under the remote root: raw/<ride folder>/<file name>."""
    if footage_dir and os.path.abspath(path).startswith(os.path.abspath(footage_dir) + os.sep):
        ride = os.path.relpath(path, footage_dir).split(os.sep)[0]
    else:
        ride = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(path))))
    return f"raw/{ride}/{os.path.basename(path)}"


def render_remote(plan: dict, outdir: str, jobs: int, cfg: dict) -> None:
    rm = Remote(cfg["remote"])
    os.makedirs(outdir, exist_ok=True)
    have = rm.run(f"mkdir -p {shlex.quote(rm.root + '/raw')} && cd {shlex.quote(rm.root)} && find raw -type f -printf '%p %s\\n'").stdout.replace("\0", "")
    sizes = dict(line.rsplit(" ", 1) for line in have.split("\n") if " " in line)
    for src in sorted({c["file"] for c in plan["clips"]}):
        rel = remote_rel(src, cfg.get("footage_dir"))
        if sizes.get(rel) == str(os.path.getsize(src)):
            continue
        print(f"copying {os.path.basename(src)} to {rm.host} ({os.path.getsize(src) / 1e9:.1f} GB)", flush=True)
        rm.run(f"mkdir -p {shlex.quote(rm.root + '/' + os.path.dirname(rel))}", check=True)
        subprocess.run(SCP + [src, f"{rm.host}:{rm.copy_root}/{rel}"], check=True)

    od = os.path.abspath(outdir)
    job = f"{os.path.basename(os.path.dirname(od))}-{os.path.basename(od)}"  # e.g. demo2-full, unique per project
    remote_plan = {**plan, "clips": [{**c, "file": f"{rm.root}/{remote_rel(c['file'], cfg.get('footage_dir'))}"}
                                     for c in plan["clips"]]}
    grades = {g for g in [cfg["grade"], *(c.get("grade") for c in plan["clips"])] if g and g.endswith(".cube")}
    for c in remote_plan["clips"]:  # .cube files travel with the job
        if c.get("grade") in grades:
            c["grade"] = os.path.basename(c["grade"])
    tmp = os.path.join(outdir, "_remote_plan.json")
    with open(tmp, "w") as fh:
        json.dump(remote_plan, fh)
    rm.run(f"mkdir -p {shlex.quote(f'{rm.root}/jobs/{job}')}", check=True)
    subprocess.run(SCP + [tmp, os.path.abspath(__file__), os.path.join(os.path.dirname(os.path.abspath(__file__)), "rs_config.py"), *sorted(grades), f"{rm.host}:{rm.copy_root}/jobs/{job}/"], check=True)
    t = time.time()
    r = rm.run(f"cd {shlex.quote(f'{rm.root}/jobs/{job}')} && {rm.python} render_clips.py _remote_plan.json out --jobs {jobs} "
               f"--binary {rm.reframe360} --py-binary {rm.reframe360_py} "
               f"--grade {shlex.quote(os.path.basename(cfg['grade']))}")
    print(r.stdout.replace("\0", ""), end="")
    if r.returncode:
        print(r.stderr.replace("\0", "")[-1500:], file=sys.stderr)
        sys.exit(1)
    print(f"remote render: {time.time() - t:.0f} s", flush=True)
    subprocess.run(SCP + [f"{rm.host}:{rm.copy_root}/jobs/{job}/out/*.mp4", outdir + "/"], check=True)
    os.remove(tmp)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("plan")
    ap.add_argument("outdir")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--remote", action="store_true", help="render on the computer set in config.json \"remote\"")
    ap.add_argument("--binary", default=None, help="reframe360 command (default: from the config)")
    ap.add_argument("--py-binary", default="reframe360-py", help="reframe360-py command, used with --binary")
    ap.add_argument("--grade", default="rec709", help="default grade, used with --binary")
    a = ap.parse_args(argv)
    with open(a.plan) as fh:
        plan = json.load(fh)
    if a.remote:
        cfg = rs_config.load()
        if not cfg.get("remote"):
            sys.exit(f"--remote needs a \"remote\" section in {cfg['_path']} (see config.example.json)")
        render_remote(plan, a.outdir, a.jobs or cfg["remote"].get("jobs") or 4, cfg)
    elif a.binary:  # called on a remote by render_remote, or by hand: no config needed
        render_local(plan, a.outdir, a.jobs or 2, a.binary, a.py_binary, a.grade)
    else:
        cfg = rs_config.load()
        render_local(plan, a.outdir, a.jobs or cfg["render_jobs"], cfg["reframe360"], cfg["reframe360_py"], cfg["grade"])


if __name__ == "__main__":
    main()
