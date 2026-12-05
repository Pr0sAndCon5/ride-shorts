"""Assemble rendered clips into a finished Short: beat-length cuts, transitions, VFX, text, audio.

Edit file (JSON):
{
  "width": 1080, "height": 1920, "fps": 30,
  "bpm": 120,                      # click track when there's no music (tempo placeholder)
  "music": null,                   # or {"path": ".../track.mp3", "start": 12.0, "gain_db": 0}
  "click": true,                   # with no music: true = click track at "bpm" (for reviewing the cuts),
                                   # false = ride audio only (music-ready: add the song in an editor or app)
  "engine_gain_db": -6,            # the clips' own audio (engine, wind) under the music
  "grade": {"contrast": 1.08, "saturation": 1.18, "vignette": true},
  "clips": [
    {"path": "c01.mp4", "in": 0.0, "out": 2.0,     # seconds within the rendered clip
     "speed": 1.0,                               # 0.5 = half-speed slow motion (motion-interpolated)
     "fx": ["flash", "punch"],                   # at this clip's first frame: white flash, zoom punch
     "flare": [0.2, 1.6],                        # optional: a lens flare sweeps across between these clip times
     "lean": {"csv": "sig/LRV_..._040.csv", "src_start": 933.4}}   # optional live lean readout:
  ],                                             # src_start = source-file time of the clip's frame 0
  "texts": [{"text": "HOW LOW?", "start": 0.0, "end": 1.5, "style": "title"}]   # styles: title, caption
  "lean_readout": "ass"   # or "json": skip the burned-in readout, write <out>.lean.json for a caption layer
}
Lean CSVs come from score_ride.py --signals. Times in "texts" are output-video seconds.

  <ride-shorts python> assemble.py edit.json out.mp4 [--encoder h264_nvenc]   (default encoder: video_encoder in the config)
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rs_config  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "..", "assets", "fonts")
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg failed: {' '.join(cmd[:6])} ...\n{r.stderr[-2000:]}")


def venc(enc: str) -> list[str]:
    """ffmpeg video-encoder flags. libx264 works everywhere; the hardware encoders are much faster."""
    if enc == "h264_nvenc":  # NVIDIA
        return ["-c:v", "h264_nvenc", "-preset", "p6", "-cq", "18", "-pix_fmt", "yuv420p"]
    if enc == "h264_videotoolbox":  # Mac
        return ["-c:v", "h264_videotoolbox", "-q:v", "65", "-pix_fmt", "yuv420p"]
    if enc == "h264_qsv":  # Intel Quick Sync
        return ["-c:v", "h264_qsv", "-global_quality", "18", "-pix_fmt", "nv12"]
    if enc != "libx264":
        return ["-c:v", enc, "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p"]


def ff_path(p: str) -> str:
    """A file path made safe inside an ffmpeg filter argument (Windows drive colons and backslashes)."""
    return os.path.abspath(p).replace("\\", "/").replace(":", "\\:")


def prep_clip(c: dict, i: int, ed: dict, tmp: str, enc: str) -> tuple[str, float]:
    w, h, fps = ed.get("width", 1080), ed.get("height", 1920), ed.get("fps", 30)
    speed = float(c.get("speed", 1.0))
    src_dur = c["out"] - c["in"]
    vf = [f"scale={w}:{h}:flags=lanczos", f"fps={fps}"]
    af = []
    if speed != 1.0:
        vf += [f"minterpolate=fps={fps / speed:g}:mi_mode=mci:mc_mode=aobmc:vsbmc=1", f"setpts=PTS/{speed:g}", f"fps={fps}"]
        af += [f"atempo={max(speed, 0.5):g}"] + ([f"atempo={speed / 0.5:g}"] if speed < 0.5 else [])
    if "punch" in c.get("fx", []):
        z = "(1+0.14*max(0\\,1-t/0.3)*max(0\\,1-t/0.3))"
        vf += [f"scale=w='trunc(iw*{z}/2)*2':h='trunc(ih*{z}/2)*2':eval=frame", f"crop={w}:{h}"]
    out = os.path.join(tmp, f"clip{i:02d}.mp4")
    dur = src_dur / speed
    run([FFMPEG, "-v", "error", "-y", "-ss", str(c["in"]), "-t", str(src_dur), "-i", c["path"],
         "-vf", ",".join(vf), "-af", ",".join(af + ["aresample=48000"]) if af else "aresample=48000",
         "-t", f"{dur:.3f}", *venc(enc), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", out])
    return out, dur


def make_flare(path: str, size: int = 1400) -> None:
    """Warm lens flare on black: core, glow, anamorphic streak, a few ghosts."""
    import cv2  # available in the reframe360 venv

    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = cy = size / 2
    r = np.hypot(x - cx, y - cy)
    img = np.zeros((size, size, 3), np.float32)
    warm = np.array([0.75, 0.9, 1.0])  # BGR
    img += np.exp(-(r / 22) ** 2)[..., None] * 1.4
    img += np.exp(-(r / 140) ** 2)[..., None] * warm * 0.55
    img += np.exp(-(r / 420) ** 2)[..., None] * warm * 0.18
    streak = np.exp(-((y - cy) / 5) ** 2) * np.exp(-np.abs(x - cx) / 330)
    img += streak[..., None] * np.array([1.0, 0.8, 0.55]) * 0.9
    for k, (dx, rad, col) in enumerate([(-260, 40, (1.0, 0.6, 0.4)), (-420, 70, (0.5, 0.9, 0.6)), (-560, 26, (0.4, 0.5, 1.0))]):
        rr = np.hypot(x - (cx + dx), y - (cy + dx * 0.35))
        img += (np.exp(-((rr - rad) / 6) ** 2) * 0.12 + (rr < rad) * 0.05)[..., None] * np.array(col)
    cv2.imwrite(path, np.clip(img * 255, 0, 255).astype(np.uint8))


def lean_at(csv: str, times: np.ndarray, cache: dict) -> np.ndarray:
    if csv not in cache:
        cache[csv] = np.loadtxt(csv, delimiter=",", skiprows=1)
    d = cache[csv]
    return np.interp(times, d[:, 0], d[:, 1])


def seg_lean(s: dict, cache: dict) -> tuple[np.ndarray, np.ndarray]:
    """Output times (0.1 s steps from the segment start) and the lean at each."""
    lean, c = s["clip"]["lean"], s["clip"]
    ts = np.arange(0, s["dur"], 0.1)
    return ts, lean_at(lean["csv"], lean["src_start"] + c["in"] + ts * c.get("speed", 1.0), cache)


def ass_time(t: float) -> str:
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def write_ass(ed: dict, segs: list[dict], path: str) -> None:
    w, h = ed.get("width", 1080), ed.get("height", 1920)
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: title,Anton,150,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,2,0,1,6,4,8,60,60,330,1",
        "Style: caption,Anton,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,5,3,8,60,60,250,1",
        "Style: lean,Anton,170,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,6,3,1,70,70,260,1",
        "Style: leanlabel,Anton,56,&H0000C8FF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,4,0,1,4,2,1,76,70,450,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for t in ed.get("texts", []):
        fade = "{\\fad(120,150)}" if t.get("style", "caption") == "caption" else "{\\fad(80,200)\\t(0,250,\\fscx106\\fscy106)}"
        lines.append(f"Dialogue: 2,{ass_time(t['start'])},{ass_time(t['end'])},{t.get('style', 'caption')},,0,0,0,,{fade}{t['text']}")
    cache: dict = {}
    for s in segs if ed.get("lean_readout", "ass") == "ass" else []:
        if not s["clip"].get("lean"):
            continue
        ts, vals = seg_lean(s, cache)
        for t, v in zip(ts, vals):
            a, b = s["start"] + t, s["start"] + min(t + 0.1, s["dur"])
            lines.append(f"Dialogue: 1,{ass_time(a)},{ass_time(b)},lean,,0,0,0,,{v:.0f}°")
        lines.append(f"Dialogue: 1,{ass_time(s['start'])},{ass_time(s['start'] + s['dur'])},leanlabel,,0,0,0,,LEAN ANGLE")
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


def click_track(bpm: float, dur: float, path: str, sr: int = 48000) -> None:
    n = int(dur * sr)
    y = np.zeros(n, np.float32)
    beat = 60.0 / bpm
    k = 0
    while k * beat < dur:
        i0 = int(k * beat * sr)
        m = min(n - i0, int(0.05 * sr))
        tt = np.arange(m) / sr
        f, amp = (1500, 0.6) if k % 4 == 0 else (1000, 0.35)
        y[i0:i0 + m] += amp * np.sin(2 * np.pi * f * tt) * np.exp(-tt * 70)
        k += 1
    pcm = (np.clip(y, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("edit")
    ap.add_argument("out")
    ap.add_argument("--encoder", default=None, help="ffmpeg video encoder (default: video_encoder in the config)")
    ap.add_argument("--nvenc", action="store_true", help="same as --encoder h264_nvenc")
    ap.add_argument("--keep", help="keep intermediate files in this folder")
    a = ap.parse_args(argv)
    a.encoder = "h264_nvenc" if a.nvenc else (a.encoder or rs_config.load()["video_encoder"])
    with open(a.edit) as fh:
        ed = json.load(fh)
    base = os.path.dirname(os.path.abspath(a.edit))

    def p(x):
        return x if os.path.isabs(x) else os.path.join(base, x)

    tmp = os.path.abspath(a.keep) if a.keep else tempfile.mkdtemp(prefix="assemble_")
    os.makedirs(tmp, exist_ok=True)
    try:
        w, h = ed.get("width", 1080), ed.get("height", 1920)

        segs, t = [], 0.0
        for i, c in enumerate(ed["clips"]):
            c = {**c, "path": p(c["path"])}
            if c.get("lean"):
                c["lean"] = {**c["lean"], "csv": p(c["lean"]["csv"])}
            path, dur = prep_clip(c, i, ed, tmp, a.encoder)
            segs.append({"clip": c, "path": path, "start": t, "dur": dur})
            print(f"clip {i + 1}: {dur:.2f} s at {t:.2f} s", flush=True)
            t += dur
        total = t

        lst = os.path.join(tmp, "list.txt")
        with open(lst, "w") as fh:
            fh.writelines("file '" + s['path'].replace(chr(92), '/') + "'\n" for s in segs)
        body = os.path.join(tmp, "body.mp4")
        run([FFMPEG, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", body])

        ass = os.path.join(tmp, "text.ass")
        write_ass(ed, segs, ass)
        flare_png = os.path.join(tmp, "flare.png")
        make_flare(flare_png)

        # Video: grade, cut flashes, flares, text.
        g = ed.get("grade", {})
        flashes = [s["start"] for s in segs if "flash" in s["clip"].get("fx", [])]
        bright = "+".join(f"0.55*between(t\\,{c:.3f}\\,{c + 0.16:.3f})*(1-(t-{c:.3f})/0.16)" for c in flashes) or "0"
        chain = [f"[0:v]eq=contrast={g.get('contrast', 1.08)}:saturation={g.get('saturation', 1.18)}:brightness='{bright}':eval=frame"]
        if g.get("vignette", True):
            chain[-1] += ",vignette=PI/5"
        chain[-1] += "[v0]"
        inputs = ["-i", body]
        cur = "v0"
        for k, s in enumerate(seg for seg in segs if seg["clip"].get("flare")):
            a0, a1 = s["start"] + s["clip"]["flare"][0], s["start"] + s["clip"]["flare"][1]
            inputs += ["-loop", "1", "-framerate", str(ed.get("fps", 30)), "-t", f"{total:.3f}", "-i", flare_png]
            n_in = sum(1 for x in inputs if x == "-i") - 1
            chain.append(f"color=black:s={w}x{h}:r={ed.get('fps', 30)}:d={total:.3f}[bk{k}]")
            chain.append(f"[bk{k}][{n_in}:v]overlay=x='-700+(t-{a0:.3f})/{a1 - a0:.3f}*{w + 200}':y='{h * 0.18:.0f}-700':eval=frame:shortest=1[fl{k}]")
            chain.append(f"[fl{k}]format=gbrp[flr{k}];[{cur}]format=gbrp[cur{k}];"
                         f"[cur{k}][flr{k}]blend=all_mode=screen:enable='between(t,{a0:.3f},{a1:.3f})',format=yuv420p[v{k + 1}]")
            cur = f"v{k + 1}"
        chain.append(f"[{cur}]ass={ff_path(ass)}:fontsdir={ff_path(FONT_DIR)}[vout]")

        # Audio: clip audio under music or a click track, normalized to about -14 LUFS.
        music = ed.get("music")
        if not music and not ed.get("click", True):
            # Ride audio alone sits lower (about -20 LUFS) so a song added later can go on top.
            chain.append(f"[0:a]loudnorm=I={ed.get('ride_loudness', -20)}:TP=-1.5:LRA=11[aout]")
        elif music:
            inputs += ["-ss", str(music.get("start", 0)), "-t", f"{total:.3f}", "-i", p(music["path"])]
            mgain = music.get("gain_db", 0)
        if not music and ed.get("click", True):
            click = os.path.join(tmp, "click.wav")
            click_track(ed.get("bpm", 120), total, click)
            inputs += ["-i", click]
            mgain = -4
        if music or ed.get("click", True):
            m_in = sum(1 for x in inputs if x == "-i") - 1
            chain.append(f"[0:a]volume={ed.get('engine_gain_db', -6)}dB[ea];[{m_in}:a]volume={mgain}dB,aresample=48000,"
                     f"aformat=channel_layouts=stereo[ma];[ea][ma]amix=inputs=2:normalize=0:duration=first,"
                     f"loudnorm=I=-14:TP=-1.5:LRA=11[aout]")

        run([FFMPEG, "-v", "error", "-y", *inputs, "-filter_complex", ";".join(chain), "-map", "[vout]", "-map", "[aout]",
             "-t", f"{total:.3f}", *venc(a.encoder), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", a.out])
        with open(os.path.splitext(a.out)[0] + ".cuts.txt", "w") as fh:
            fh.write(f"# {os.path.basename(a.out)}: {total:.2f} s, cut grid {ed.get('bpm', 120)} BPM\n# cut times (s):\n")
            fh.writelines(f"{s['start']:.3f}\n" for s in segs[1:])
        if ed.get("lean_readout") == "json":
            # Lean values for an external caption layer (HyperFrames): one list per clip, 0.1 s steps.
            cache: dict = {}
            out = []
            for s in segs:
                if s["clip"].get("lean"):
                    out.append({"start": round(s["start"], 3), "dur": round(s["dur"], 3),
                                "vals": [round(float(v), 1) for v in seg_lean(s, cache)[1]]})
            with open(os.path.splitext(a.out)[0] + ".lean.json", "w") as fh:
                json.dump(out, fh)
        print(f"wrote {a.out} ({total:.1f} s)")
    finally:
        if not a.keep:  # also on an ffmpeg failure (run() exits)
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
