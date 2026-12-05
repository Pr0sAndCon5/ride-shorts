"""Where is the bike on the sphere? Predict its yaw/pitch at any time from the motion data.

The camera is rigidly mounted, so the bike sits at a fixed direction in the camera's own frame.
Give one reference sighting read off a contact sheet (time, yaw, pitch of the bike's center, in the
same --mode you'll render with) and this rotates that direction through reframe360's orientation
to every other time. Use it to aim tight shots and pendulum centers without eyeballing each clip.
The camera mustn't have moved on the stick between the reference and the clip (re-reference
after any stop where it might have been touched).

  python -I bike_track.py RIDE.lrv --mode follow --ref 133.2,62,-14 --times 131.7,133.2,135.0
  -> one line per time: t yaw pitch
Run with the reframe360 venv's Python.
"""
from __future__ import annotations

import argparse
import math

import numpy as np

import reframe360.core as C


def _dir(yaw: float, pitch: float) -> np.ndarray:
    y, p = math.radians(yaw), math.radians(pitch)
    return np.array([math.cos(p) * math.sin(y), -math.sin(p), math.cos(p) * math.cos(y)])


def _angles(v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    yaw = np.degrees(np.arctan2(v[..., 0], v[..., 2]))
    pitch = np.degrees(np.arcsin(np.clip(-v[..., 1], -1, 1)))
    return yaw, pitch


class BikeTracker:
    def __init__(self, path: str, mode: str = "follow"):
        meta, fps, n, *_ = C.open_insta360_reader(path)
        self.fs = C._flowstate_for_mode(meta, fps, n, mode, 1.2, False, None)
        self.t0 = float(self.fs["exp0_ts"][0])  # video time 0 on the IMU clock
        self.d_cam = None

    def _R(self, tv):
        ta = np.clip(np.asarray(tv, float) + self.t0, self.fs["t_min"], self.fs["t_max"])
        return self.fs["slerp"](ta)

    def set_ref(self, t: float, yaw: float, pitch: float) -> None:
        self.d_cam = self._R(t).inv().apply(_dir(yaw, pitch))

    def add_refs(self, refs: list[tuple[float, float, float]]) -> None:
        """Average several sightings (reduces reading error)."""
        v = sum(self._R(t).inv().apply(_dir(y, p)) for t, y, p in refs)
        self.d_cam = v / np.linalg.norm(v)

    def at(self, times, smooth_s: float = 0.4) -> tuple[np.ndarray, np.ndarray]:
        """Bike yaw/pitch at these times. The bike is bolted to the camera, so its raw direction carries
        all the camera's vibration; aiming a shot at it unsmoothed puts that shake back into the view
        (the bike holds still and the background shakes). smooth_s (Gaussian sigma, seconds) keeps the
        slow path and drops the shake; 0 = raw."""
        times = np.atleast_1d(np.asarray(times, float))
        if smooth_s <= 0:
            return _angles(self._R(times).apply(self.d_cam))
        pad = 3 * smooth_s
        grid = np.arange(times.min() - pad, times.max() + pad + 1 / 60, 1 / 60)
        v = self._R(grid).apply(self.d_cam)
        from scipy.ndimage import gaussian_filter1d
        v = gaussian_filter1d(v, smooth_s * 60, axis=0, mode="nearest")
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        vt = np.stack([np.interp(times, grid, v[:, k]) for k in range(3)], 1)
        return _angles(vt)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("file")
    ap.add_argument("--mode", default="follow", choices=["world", "follow", "bike"])
    ap.add_argument("--ref", action="append", required=True, help="t,yaw,pitch of the bike on a contact sheet (repeatable)")
    ap.add_argument("--times", required=True, help="comma-separated video times")
    a = ap.parse_args(argv)
    bt = BikeTracker(a.file, a.mode)
    bt.add_refs([tuple(float(x) for x in r.split(",")) for r in a.ref])
    ts = [float(x) for x in a.times.split(",")]
    yaw, pitch = bt.at(ts)
    for t, y, p in zip(ts, np.atleast_1d(yaw), np.atleast_1d(pitch)):
        print(f"{t:.2f} {y:.1f} {p:.1f}")


if __name__ == "__main__":
    main()
