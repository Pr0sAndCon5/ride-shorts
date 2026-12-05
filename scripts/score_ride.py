"""Score a raw Insta360 X4 ride from its motion data and list candidate moments.

Reads the 1000 Hz IMU embedded in an .lrv (fast) or .insv and writes JSON with:
  - riding / stopped segments (stopped = no steering activity for 5+ s)
  - corners: lean angle (bike tilt from vertical) while actually turning
  - twisty sections: runs of corners close together, good raw material for a mash-up

Times are video seconds from the start of that file (what reframe360 --start/--end take).
Run with the reframe360 venv's Python (it imports reframe360 for the IMU reader and the
horizon-leveled orientation; the version setup.py pins):

  <ride-shorts python> -I score_ride.py RIDE.lrv [RIDE2.lrv ...] -o moments.json

Not detected yet: acceleration and braking (without GPS the accelerometer can't separate
them from pitch), scenery, other riders, traffic. The agent judges those by looking.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
from scipy.ndimage import binary_closing, binary_dilation, binary_opening, gaussian_filter1d, uniform_filter1d
from scipy.signal import butter, sosfiltfilt

import reframe360.core as C

DT = 0.1  # analysis step, s
STEER_STILL_DPS = 1.5  # steering activity below this = stopped (bimodal on the St George rides)
CORNER_YAW_DPS = 8.0  # a corner must actually turn, not just tilt
CORNER_MIN_LEAN = 12.0
CORNER_MAX_LEAN = 45.0  # above this it was the camera being moved (parking), not riding
CORNER_SPACING_S = 8.0
TWISTY_GAP_S = 25.0
TWISTY_MIN_CORNERS = 3


def _segments(mask: np.ndarray, t: np.ndarray) -> list[tuple[float, float]]:
    edges = np.diff(np.concatenate([[0], mask.astype(int), [0]]))
    starts, ends = np.where(edges == 1)[0], np.where(edges == -1)[0] - 1
    return [(float(t[a]), float(t[b])) for a, b in zip(starts, ends)]


def signals(path: str) -> dict:
    meta, fps, n, *_ = C.open_insta360_reader(path)
    fs = C._flowstate_for_mode(meta, fps, n, "world", 1.2, False, None)
    vid0 = float(fs["exp0_ts"][0])
    t = np.arange(max(fs["t_min"], vid0), min(fs["t_max"], vid0 + n / fps), DT)

    # Lean: tilt of the mount's up axis away from world vertical, in the horizon-leveled frame.
    acc = meta.imu_accel
    up_cam = -np.median(C._lowpass(acc, 1000.0, 0.5), axis=0)
    up_cam /= np.linalg.norm(up_cam)
    R = fs["slerp"](t)
    up_w = R.apply(up_cam)
    vert = np.median(up_w, axis=0)
    vert /= np.linalg.norm(vert)
    lean = gaussian_filter1d(np.degrees(np.arccos(np.clip(up_w @ vert, -1, 1))), 5)
    lean = np.clip(lean - np.percentile(lean, 5), 0, None)  # remove the mount's resting tilt

    # Yaw rate about world vertical, from the heading of the camera's forward axis.
    e1 = np.cross(vert, [1.0, 0, 0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(vert, e1)
    fwd = R.apply(np.array([0, 0, 1.0]))
    heading = np.unwrap(np.arctan2(fwd @ e2, fwd @ e1))
    yaw_rate = gaussian_filter1d(np.degrees(np.gradient(heading, DT)), 5)

    # Steering activity: 0.2-3 Hz body rotation. Riding always has small corrections;
    # stopped (engine on or off) is near zero.
    ts = meta.imu_ts_abs + C.default_imu_offset_ms(meta.camera) / 1000.0
    keep = np.concatenate([[True], np.diff(ts) > 0])
    g = C._lowpass(meta.imu_gyro[keep], 1000.0, 3.0)
    G = np.stack([np.interp(t, ts[keep], g[:, k]) for k in range(3)], 1)
    hp = butter(2, 0.2, btype="high", fs=1 / DT, output="sos")
    steer = np.degrees(np.sqrt(uniform_filter1d(np.sum(sosfiltfilt(hp, G, axis=0) ** 2, 1), 30)))
    stopped = binary_opening(binary_closing(steer < STEER_STILL_DPS, np.ones(20)), np.ones(50))

    return {"t": t - vid0, "lean": lean, "yaw_rate": yaw_rate, "stopped": stopped,
            "camera": meta.camera, "fps": fps, "duration": n / fps}


def find_moments(sig: dict) -> dict:
    t, lean, yaw, stopped = sig["t"], sig["lean"], sig["yaw_rate"], sig["stopped"]
    handled = binary_dilation(lean > CORNER_MAX_LEAN, np.ones(int(10 / DT)))  # +-5 s around it
    score = np.where((np.abs(yaw) > CORNER_YAW_DPS) & ~stopped & ~handled, lean, 0.0)
    corners = []
    for i in np.argsort(-score):
        if score[i] < CORNER_MIN_LEAN:
            break
        if any(abs(t[i] - c["peak_t"]) < CORNER_SPACING_S for c in corners):
            continue
        # Extent: while still turning, around the peak.
        turning = np.abs(yaw) > CORNER_YAW_DPS / 2
        a = i
        while a > 0 and turning[a - 1] and t[i] - t[a] < 6:
            a -= 1
        b = i
        while b < len(t) - 1 and turning[b + 1] and t[b] - t[i] < 6:
            b += 1
        corners.append({
            "kind": "corner",
            "peak_t": round(float(t[i]), 1),
            "start": round(max(0.0, float(t[a]) - 1.0), 1),
            "end": round(min(float(t[-1]), float(t[b]) + 1.0), 1),
            "max_lean_deg": round(float(lean[i]), 1),
            "yaw_rate_dps": round(float(yaw[i]), 1),
            "turn_deg": round(float(np.sum(yaw[a:b + 1]) * DT), 0),
        })
    corners.sort(key=lambda c: c["peak_t"])

    twisty, run = [], []
    for c in corners + [None]:
        if c is not None and run and c["peak_t"] - run[-1]["peak_t"] <= TWISTY_GAP_S:
            run.append(c)
            continue
        if len(run) >= TWISTY_MIN_CORNERS:
            twisty.append({
                "kind": "twisty",
                "start": run[0]["start"], "end": run[-1]["end"],
                "corners": len(run),
                "max_lean_deg": max(r["max_lean_deg"] for r in run),
                "mean_lean_deg": round(float(np.mean([r["max_lean_deg"] for r in run])), 1),
            })
        run = [c] if c is not None else []

    stops = [{"start": round(a, 1), "end": round(b, 1)} for a, b in _segments(stopped, t)]
    riding_s = float((~stopped).sum() * DT)
    return {"corners": corners, "twisty_sections": twisty, "stops": stops, "riding_s": round(riding_s, 0)}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="+", help=".lrv (preferred, faster) or .insv files")
    ap.add_argument("-o", "--out", help="write JSON here (default: print a summary only)")
    ap.add_argument("--top", type=int, default=10, help="corners to list in the summary")
    ap.add_argument("--signals", metavar="DIR", help="also write <file>.csv per file (t, lean_deg, yaw_rate_dps, stopped) at 10 Hz, e.g. for a lean-angle overlay")
    args = ap.parse_args(argv)

    report = []
    for f in args.files:
        sig = signals(f)
        m = find_moments(sig)
        if args.signals:
            os.makedirs(args.signals, exist_ok=True)
            arr = np.stack([sig["t"], sig["lean"], sig["yaw_rate"], sig["stopped"].astype(float)], 1)
            np.savetxt(os.path.join(args.signals, os.path.splitext(os.path.basename(f))[0] + ".csv"), arr,
                       fmt=["%.1f", "%.2f", "%.2f", "%d"], delimiter=",", header="t,lean_deg,yaw_rate_dps,stopped", comments="")
        entry = {"file": os.path.abspath(f), "camera": sig["camera"], "duration_s": round(sig["duration"], 1), **m}
        report.append(entry)
        top = sorted(m["corners"], key=lambda c: -c["max_lean_deg"])[: args.top]
        print(f"{os.path.basename(f)}: {sig['duration'] / 60:.1f} min, riding {m['riding_s'] / 60:.1f} min, "
              f"{len(m['corners'])} corners, {len(m['twisty_sections'])} twisty sections, {len(m['stops'])} stops")
        for c in sorted(top, key=lambda c: c["peak_t"]):
            p = c["peak_t"]
            print(f"  corner {int(p // 60)}:{p % 60:04.1f}  lean {c['max_lean_deg']:4.1f} deg  turn {c['turn_deg']:+5.0f} deg  "
                  f"[{c['start']}-{c['end']} s]")
        for s in m["twisty_sections"]:
            print(f"  twisty {s['start']:.0f}-{s['end']:.0f} s: {s['corners']} corners, max lean {s['max_lean_deg']} deg")
    if args.out:
        with open(args.out, "w") as fh:
            json.dump(report, fh, indent=1)
        print(f"wrote {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
