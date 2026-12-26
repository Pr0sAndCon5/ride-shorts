# Adapting ride-shorts to another Insta360 X-series camera

ride-shorts is tuned and tested on the **Insta360 X4** (firmware v1.9.21). Other X-series cameras (X3, X5, ONE X2, newer models) record the same kind of files, dual fisheye video plus 1000 Hz gyro and accelerometer data, so most of the pipeline carries over. But the numbers that make the picture look right are measured per camera, and a camera that isn't in the tables below falls back to generic defaults. Expect to spend one session calibrating with your agent before the results look as good as Insta360 Studio.

This guide is for the agent doing that work, and for the rider sitting next to it.

## reframe360 0.5 (the default renderer)

It reads the lens window, lens guard, track order, frame timing and sensor readout from each file, so it has no per-camera table. It is tested by its author on the X4, X4 Air, X5 and X6; X3 and older don't work. If a render from it looks wrong, there is nothing to calibrate: report it (compare it with Studio as below first).

Everything below is about **reframe360-py**, the older Python version, which still does `bike` mode, scoring and bike tracking.

## What's camera-specific in reframe360-py

All of these live in reframe360's `src/reframe360/core.py` (the version `setup.py` pins). The camera model is read from each file's metadata, so per-camera values are keyed by the model name the file reports (`"Insta360 X4"`).

| What | Where in reframe360 | X4 value | Symptom when wrong |
|---|---|---|---|
| **Which video track is which lens** (files that hold both lenses as two tracks) | `DUAL_TRACK_ORDER` | `(1, 0)`, swapped | Front and back of the sphere swapped or mirrored; the view points the wrong way; horizon leveling fights the picture. |
| **IMU-to-video time offset** | `DEFAULT_IMU_OFFSET_MS`, or `--imu-offset-ms` per render | 0 (the old −167 ms was 5 exposures logged before the first video frame, now skipped) | Distant scenery bounces or wobbles after every bump; corrections arrive late or early. |
| **Rolling-shutter bands** | `RS_BANDS` (`--no-rs` turns it off) | 32 | Stair-step wobble in distant scenery under vibration. |
| **Lens focal correction** | `FOCAL_SCALE_BY_REF`, keyed by the calibration reference size | 1.08 for the X4's 16000×6000 with its lens guard on (6000/5632 for the recorded window × 1.015 for the guard; without a guard about 1.065) | A strip of the scene missing or doubled at the lens seam; straight lines kink crossing the seam. |
| **Usable image circle** | `R_MAX_FRAC_BY_REF` | 0.499 | Black or smeared edges near the seam. |
| **Seam blend** | `--seam-blend-deg`, `--blend-levels` (ride-shorts sets 8° and 5) | same | A hard line, or a color/brightness step, where the lenses meet. |
| **File layout** | how `.insv` / `.lrv` are read | one `.insv` with both lenses as two 2880×2880 tracks, plus an `.lrv` showing both fisheyes side by side | Files fail to open, or only one lens shows. Some older models store each lens in its own file; check yours. |
| **Lean and turn signs** | `score_ride.py` (from the leveled orientation) | positive `turn_deg` = left-hand lean on the test mount | Corners labeled the wrong way round. Depends on mount as much as camera; always check on a contact sheet. |

What doesn't usually need changing: the scoring thresholds in `score_ride.py` (they're about the bike, not the camera), the moves, assembly and captions.

## Before you start

1. Run `setup.py` and the config check as usual; set `"camera"` in the config to your model.
2. Find out what the files report: `PY -c "import reframe360.core as C, sys; print(C.inspect_clip_metadata(sys.argv[1]))" <file.insv>` (function names can change between reframe360 versions; read `core.py` if this one is gone). Note the model string, the calibration reference size, the frame rate and the rolling-shutter readout.
3. Try it as is: score one ride, render a contact sheet and one 10 s clip. Plenty may already be fine. Only calibrate what looks wrong.

## Calibrate against Insta360 Studio (side-by-side footage)

The single most useful thing the rider can give the agent is **the same moment exported from Insta360 Studio**, so the agent can compare its own render with the camera maker's, frame by frame. On the X4 this is how the results got to about a 98% match with Studio; without a reference the agent is guessing at what "right" looks like.

**The rider:**
1. Pick one recording with: a few corners, a bumpy stretch, distant scenery (mountains, a skyline, power lines), and something with straight lines crossing the side of the bike, where the lens seam is.
2. In Insta360 Studio, export 20–30 s of it as a flat (reframed) MP4: one fixed view direction with no keyframed moves, FlowState stabilization and Horizon Lock on, 1080×1920 or 1920×1080. Note the start time in the original file to the second, and the view direction (yaw/pitch/FOV) as Studio shows it.
3. If you can, also export a second short clip pointing straight at the seam (the side of the bike), and one looking back at the rider.
4. Give the agent the exported files, the original `.insv`/`.lrv`, and the start times and view settings.

**The agent:**
1. Render the same window with `R360 reframe` at the same direction, FOV and size. Match timing first: line up a sharp event (a bump, a hand wave) and work out the offset between the two files.
2. Put them side by side and look:
   ```bash
   ffmpeg -i studio.mp4 -i ours.mp4 -filter_complex "[0:v][1:v]hstack=inputs=2" -t 20 side_by_side.mp4
   ffmpeg -i side_by_side.mp4 -vf fps=2 frames/%03d.jpg
   ```
   Compare the frames in pairs: horizon angle, how still distant scenery stays over bumps, the seam (gap, doubling, hard line), field of view and edge distortion, color.
3. Fix one thing at a time, in this order, re-rendering the same window each time:
   1. **Lens order and orientation** (`DUAL_TRACK_ORDER`): the picture must point the same way as Studio's before anything else means anything.
   2. **IMU offset** (`--imu-offset-ms`, then `DEFAULT_IMU_OFFSET_MS`): sweep in steps (e.g. −100 to +100 ms by 25, then by 5 around the best) and pick the value where distant scenery holds stillest over bumps. Measure it, don't eyeball it: track a few distant features and minimize their frame-to-frame jitter.
   3. **Rolling shutter** (`RS_BANDS`, `--no-rs` to compare): needs the sensor readout time from the file's metadata.
   4. **Focal correction and image circle** (`FOCAL_SCALE_BY_REF`, `R_MAX_FRAC_BY_REF`): match what Studio shows at the seam; edge correlation across the lens overlap is a good objective measure.
   5. **Seam blend**: only after the geometry is right.
4. Confirm on a second ride with a different mount or light, so the values aren't fitted to one clip.
5. Write down what you changed, the values, how you measured them and the firmware version, in the same style as the X4 comments in `core.py`.

## Sharing the result

Per-camera values belong in reframe360, keyed by model, so every rider with that camera gets them:
- Make the change on a branch of the reframe360 fork that `setup.py` pins, test it on your rides, and open a pull request (or send the diff to whoever maintains this skill).
- Once merged, update the pin in `setup.py` and add a row to the table below.
- Anything about the skill itself (a scoring tweak, a new note in this guide) goes in a pull request to this repo.

## Cameras tested

| Camera | Firmware | Status | Notes |
|---|---|---|---|
| Insta360 X4 | v1.9.21 | Tuned and in use | Values above. |
