"""Generate reframe360 keyframes for camera moves that are awkward to write by hand.

pendulum: the view swings from a center (usually the bike) out to one side and back. The
offset follows sin(pi * phase), and phase runs through a time-warp so the swing whips through
the center and then eases into a long, slow hang at the far point (--hang 0 = plain sine;
0.85 = about 60 % of the clip within 15 % of the apex). Chain clips with alternating --side and
the same --amp, --dur and --hang, and cut where each clip ends (back at center): the swing speed
matches across the cut, so consecutive clips read as one continuous pendulum. If the bike drifts
on the sphere during a clip, give --center-end and the center moves linearly between the two.

zoomcut: punch-in / pull-out for jump cuts. The clip opens tight on a subject (narrow FOV),
pulls out to a wide view, holds with a slow push, and closes tight again, so cutting between two
zoomcut clips reads as: zoom into the bike, cut, zoom out to the next scene. Eased both ways.

  python3 moves.py pendulum --start 615 --dur 3.0 --center 36 --amp 100 --side left --hang 0.85
  python3 moves.py zoomcut --start 131.7 --dur 2.0 --yaw 65 --pitch -14 --fov-tight 38 --fov-wide 100
  -> JSON list of keyframes (every 1/15 s); render with smooth_pan 0 so they're followed exactly.
"""
from __future__ import annotations

import argparse
import json
import math

STEP = 1 / 15


def _smooth(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * u * (u * (6 * u - 15) + 10)  # smootherstep: zero velocity and acceleration at both ends


def pendulum(start: float, dur: float, center: float, amp: float, side: str, hang: float = 0.85,
             center_end: float | None = None, pitch_center: float = -6.0, pitch_out: float = 0.0,
             fov_center: float = 95.0, fov_out: float = 110.0) -> list[dict]:
    sign = -1.0 if side == "left" else 1.0
    c1 = center if center_end is None else center_end
    n = max(2, int(round(dur / STEP)))
    kfs = []
    for i in range(n + 1):
        u = i / n
        phase = u + hang * math.sin(2 * math.pi * u) / (2 * math.pi)  # d(phase)/du = 1 + hang*cos(2πu)
        s = math.sin(math.pi * phase)  # 0 -> 1 -> 0
        kfs.append({
            "t": round(start + u * dur, 4),
            "yaw": round(center + (c1 - center) * u + sign * amp * s, 3),
            "pitch": round(pitch_center + (pitch_out - pitch_center) * s, 3),
            "fov": round(fov_center + (fov_out - fov_center) * s, 3),
        })
    return kfs


def zoomcut(start: float, dur: float, yaw: float, pitch: float, fov_tight: float = 38.0, fov_wide: float = 100.0,
            ramp: float = 0.45, push: float = 8.0, yaw_end: float | None = None, pitch_wide: float | None = None,
            tight_in: bool = True, tight_out: bool = True) -> list[dict]:
    """Tight on (yaw, pitch) -> wide -> tight. The wide part can sit at pitch_wide (e.g. lifted to show the
    road and horizon) and drift to yaw_end. tight_in/tight_out switch off either end (first/last clip)."""
    y1 = yaw if yaw_end is None else yaw_end
    pw = pitch if pitch_wide is None else pitch_wide
    n = max(2, int(round(dur / STEP)))
    kfs = []
    for i in range(n + 1):
        t = i / n * dur
        a = _smooth(t / ramp) if tight_in else 1.0          # 0 tight -> 1 wide
        b = _smooth((dur - t) / ramp) if tight_out else 1.0  # 1 wide -> 0 tight at the end
        w = min(a, b)
        fov = fov_tight + (fov_wide - push * t / dur - fov_tight) * w
        kfs.append({"t": round(start + t, 4), "yaw": round(yaw + (y1 - yaw) * t / dur, 3),
                    "pitch": round(pitch + (pw - pitch) * w, 3), "fov": round(fov, 3)})
    return kfs


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="move", required=True)
    p = sub.add_parser("pendulum")
    p.add_argument("--start", type=float, required=True, help="clip start, seconds in the source file")
    p.add_argument("--dur", type=float, required=True, help="seconds; use whole beats, e.g. 6 beats at 120 BPM = 3.0")
    p.add_argument("--center", type=float, required=True, help="yaw of the bike at the start (from a contact sheet)")
    p.add_argument("--center-end", type=float, help="yaw of the bike at the end, if it drifts")
    p.add_argument("--amp", type=float, default=100.0, help="degrees out from center")
    p.add_argument("--side", choices=["left", "right"], required=True)
    p.add_argument("--hang", type=float, default=0.85, help="0 = plain sine, up to ~0.9 = long hang at the apex")
    p.add_argument("--pitch-center", type=float, default=-6.0)
    p.add_argument("--pitch-out", type=float, default=0.0)
    p.add_argument("--fov-center", type=float, default=95.0)
    p.add_argument("--fov-out", type=float, default=110.0)
    z = sub.add_parser("zoomcut")
    z.add_argument("--start", type=float, required=True)
    z.add_argument("--dur", type=float, required=True)
    z.add_argument("--yaw", type=float, required=True, help="subject (bike) yaw")
    z.add_argument("--pitch", type=float, required=True, help="subject pitch")
    z.add_argument("--yaw-end", type=float)
    z.add_argument("--pitch-wide", type=float)
    z.add_argument("--fov-tight", type=float, default=38.0)
    z.add_argument("--fov-wide", type=float, default=100.0)
    z.add_argument("--ramp", type=float, default=0.45, help="seconds for each zoom")
    z.add_argument("--no-tight-in", action="store_true")
    z.add_argument("--no-tight-out", action="store_true")
    a = ap.parse_args(argv)
    if a.move == "pendulum":
        out = pendulum(a.start, a.dur, a.center, a.amp, a.side, a.hang, a.center_end, a.pitch_center, a.pitch_out,
                       a.fov_center, a.fov_out)
    else:
        out = zoomcut(a.start, a.dur, a.yaw, a.pitch, a.fov_tight, a.fov_wide, a.ramp, yaw_end=a.yaw_end,
                      pitch_wide=a.pitch_wide, tight_in=not a.no_tight_in, tight_out=not a.no_tight_out)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
