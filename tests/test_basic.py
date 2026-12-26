"""Run with the ride-shorts python (score_ride imports reframe360): python -m pytest tests, or directly."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import check_copy  # noqa: E402
import render_clips  # noqa: E402
import score_ride  # noqa: E402


def test_find_moments():
    t = np.arange(0, 40, 0.1)
    bumps = sum(np.exp(-((t - c) / 1.0) ** 2) for c in (10, 20, 30))
    sig = {"t": t, "lean": 20 * bumps, "yaw_rate": 20 * bumps, "stopped": np.zeros(len(t), bool)}
    m = score_ride.find_moments(sig)
    assert len(m["corners"]) == 3
    assert len(m["twisty_sections"]) == 1


def test_check_copy_triad():
    rules = {"require_everywhere": [], "require_meta": [], "meta_no_gear": False}
    assert any("three-item list" in x for x in check_copy.check("Red rock, tight bends and big skies", rules=rules))


def test_v5_keyframes_cover_the_clip():
    clip = {"name": "c", "start": 10, "end": 14, "keyframes": [{"t": 11, "yaw": 5, "ease": "cubic"}]}
    assert render_clips.v5_keyframes(clip) == [{"t": 10, "yaw": 5}, {"t": 11, "yaw": 5}, {"t": 14, "yaw": 5}]
    clip["keyframes"] = [{"t": 9, "yaw": 0}, {"t": 14, "yaw": 5}]
    try:
        render_clips.v5_keyframes(clip)
    except ValueError:
        return
    raise AssertionError("keyframes outside the clip must fail")


if __name__ == "__main__":
    test_v5_keyframes_cover_the_clip()
    test_find_moments()
    test_check_copy_triad()
    print("ok")
