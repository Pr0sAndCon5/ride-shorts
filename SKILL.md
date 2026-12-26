---
name: ride-shorts
description: Turn raw Insta360 X-series motorcycle ride footage (.insv/.lrv; tested on the X4) into 10–60 s vertical Shorts and Reels mash-ups with music. Finds the best moments from the camera's motion data (corners, twisty sections), frames them from the 360 sphere, assembles them on the beat and makes separate YouTube and Meta (Instagram/Facebook) versions for the user to approve. Use whenever the user mentions a ride, their 360 or Insta360 footage, making a Short or Reel from a ride, or finding good moments in ride footage, even if they don't say "Short".
---

# ride-shorts

The user rides with an Insta360 X-series camera on a stick mounted to the bike. A ride is one or more long continuous recordings, so scene detection and transcripts find little; the motion data (1000 Hz gyro and accelerometer inside each file) and your own eyes on the 360 sphere are what find the moments. Your job is the editing they would otherwise do by hand: find the moments, frame them, cut a mash-up to music, and check in with them at the two points below.

**Status: draft.** Scoring, looking, rendering, assembly and captions (HyperFrames) have scripts or a worked example. Not built yet: beat detection on real songs (a steady click track stands in) and the per-platform export with credits and upload cards; do those by hand and say which parts were manual.

## 0. Before the first ride (every session)

1. **Config:** run `python3 scripts/rs_config.py` (Windows: `py`). It prints the config file's location and the effective settings. If `footage_dir` is unset, ask the user where their rides are and offer to write it. Key meanings: `references/config.md`.
2. **Setup:** if the config's `python` points outside `.venv/` or `.venv/` is missing, run `setup.py` from this folder (it installs reframe360 into `.venv/` and, on Linux, `bin/`, and checks ffmpeg). Below, `PY` means the config's `python`, `R360` its `reframe360` (version 0.5) and `R360PY` its `reframe360_py` (the older Python version, kept for `bike` mode and for computers without 0.5). If `R360 --version` fails, `R360` is the Python version too: use the `R360PY` commands.
3. **The user's preferences:** if `preferences_file` is set, read it now. It overrides every default in this file (style, captions, folders, upload copy). Write new taste notes there, with the user's OK.
4. **Camera:** the skill is tuned and tested on the **Insta360 X4**. If `camera` is anything else (X3, X5, ONE X2, a future model), read `references/cameras.md` before rendering: lens geometry, IMU timing and stabilization may need adjusting, and the guide says how to calibrate against Insta360 Studio exports.

All commands below run from this skill's folder; paths in them are examples.

## Ground rules (defaults; the user's preferences file wins)

- **Format:** two kinds, both 10–60 s.
  - **Mash-up:** several moments cut together on the beat.
  - **Story Short:** one continuous moment that tells a story, when a ride has one (another rider making room, a conversation at a light). Captions can carry the beats.
  Ask which the user wants if their preferences don't say.
- **Framing is free in both horizon modes.** Pick whatever view is most interesting for each moment: any yaw, pitch, FOV, and moves within a clip using keyframes (pans, push-ins, a swing from the road ahead to the rider, transitions between views). The horizon mode is the only other choice per clip, and it changes one thing: whether the frame rolls with the bike.
  - **horizon-level** (`--mode follow` or `world`): the frame doesn't roll with the bike; the horizon stays fixed relative to the landscape, so the bike visibly leans through corners. `follow` lets the view's heading glide along as the bike turns (keyframe yaw is relative to the bike's smoothed heading); `world` locks heading to the landscape (keyframe yaw is a fixed compass direction).
  - **bike-fixed** (`--mode bike`): the frame rolls with the bike, so the horizon tilts with the lean, like a helmet camera. Rendered by `R360PY`, so it is about 6 times slower.
- **Platforms:** ask which platforms the Short is for (YouTube Shorts, Instagram/Facebook Reels, TikTok) and whether each gets its own version. Never another app's logo or watermark in any of them.
- **Camera angles change between sessions.** Never carry a view direction from one ride to the next; work it out from each ride's contact sheets.
- **Music:** from the user's music library (`music_dir`) cut on the beat, or music-ready (below) for a song added later in an editor or the platform's app; ask if the preferences don't say.
- **Keep the bottom quarter clear:** no text, readouts, flares or other effects in the bottom 25% of the frame (below y = 1440 on 1080×1920). YouTube and Instagram put the channel name, caption and buttons there. The like/comment/share buttons also run down the right edge (about the right 140 px, from mid-frame down). Check a frame of every Short with this in mind before sending a preview.
- **Render at 1080×1920.** YouTube Shorts doesn't support 4K; revisit if it does.
- **Folders:** `work_dir/<short-name>/` holds work in progress (rendered clips, edit files, caption builds; keep renders here, not in a scratch or temp folder, which may be small); `drafts_dir` holds finished files ready to upload; `posted_dir` holds anything uploaded or scheduled. Move a Short to `posted_dir` as soon as the user says it is up. Once a final is approved, delete superseded versions and side files from the work folder. Never write into the raw footage folders.
- **Ask before adding text.** Propose any caption or title (wording, where it appears, style) and get the user's OK before burning it in. Text should add something the picture doesn't.
- **The user approves** the moment picks and the preview before anything is final.

## Tools

| What | Where |
|---|---|
| Raw rides | `footage_dir`: one folder per ride or trip, holding the camera's recording folders with `VID_*.insv` (full res; on the X4 both lenses in one file) and `LRV_*.lrv` (low-res proxy, same motion data). A long recording is split into consecutive ~30-min files (`_034`, `_035`); times restart at 0 in each file. |
| reframe360 | `R360` renders flat views and contact sheets from the sphere with IMU horizon lock. `R360PY` renders `bike` mode, and `PY` imports it to read motion data. |
| ffmpeg | on PATH. `assemble.py` encodes with `video_encoder` (libx264 everywhere; `h264_nvenc`, `h264_videotoolbox` or `h264_qsv` are much faster where available). |
| HyperFrames (optional) | [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes): renders HTML/GSAP compositions to video, for captions and titles (step 5b). Needs Node 22+ and Chrome; tested with 0.10.10. |
| Scripts here | `score_ride.py` (moments), `bike_track.py` (where the bike is on the sphere at any time), `moves.py` (keyframes for the pendulum and zoom-cut moves), `render_clips.py` (parallel renders, here or `--remote`), `assemble.py` (cuts, transitions, VFX, text, audio), `check_copy.py` (upload copy). Run the ones that import numpy/cv2 with `PY`. |

## Workflow

### 1. Score the ride (motion data)
```bash
PY -I scripts/score_ride.py <footage_dir>/<ride>/*/LRV_*.lrv -o moments.json
```
About 20 s per 30-min file on a modest mini PC. Use the `.lrv` files: same data, much faster to open. Output per file: `corners` (peak time, start/end, max lean, how far it turned), `twisty_sections` (3+ corners close together), `stops`, and riding time. Lean is the bike's tilt from vertical (street corners 15–30°; above 45° is filtered out as the camera being handled).

The scores only know about leaning and turning. They can't see scenery, other riders, wildlife or a great straight road, so treat them as a starting list, not the answer, and sample the long straight stretches visually too (step 2).

### 2. Look at the candidates
For each promising corner or section, and a few samples across long riding stretches, render a horizon-leveled 360 contact sheet and look at it:
```bash
R360 inspect-sphere <file.lrv> -o sheet.jpg -t 141,143,145 --mode follow
# for bike mode: R360PY inspect-sphere <file.lrv> sheet.jpg --times 141,143,145 --mode bike
```
Look actively for the things the motion data can't find:
- **Landscapes:** canyons, red rock, cliffs, water, big views, dramatic light or sky. A great landscape is worth a clip even on a straight road; consider a wide FOV or a slow pan across it.
- **People moments:** interactions are often the strongest material. Check every stop the scorer lists for other riders or people nearby: conversations at a red light, a wave, someone admiring the bike. The camera's own audio is mostly wind, so a conversation needs caption quote boxes unless the user records with external mics.
- **Other riders doing something interesting:** a rider close behind or alongside, someone leaning hard through the same corner, passing, waving, a group strung out through switchbacks. Track them with keyframes if they move across the sphere.

To find these, sample contact sheets across the long riding stretches the scorer skipped (pass `-t` a list every 15–30 s across a stretch; batch 6–9 views per sheet, 18 at most), not only at scored corners, then look closer at anything promising.

The sheet shows the full sphere with a yaw/pitch grid and the lens seam. Don't assume yaw 0 is the road ahead: it depends on how the camera sat on the stick that day (on the X4 test rides the rider faced the camera around yaw +30 to +60), so read directions off the grid. To check a framing idea, pass `--keyframes '[{"t":143,"yaw":20,"pitch":-10,"fov":100}]'` to draw the crop box.

**Lean direction:** in `moments.json` a corner's `turn_deg` sign says which way it went. On the test rides positive = a left-hand lean (away from the camera) and negative = right-hand (toward it); confirm on a sheet for each new mount. Mix both in a lean edit: leans toward the camera dominate the top of the list, and an edit of only those looks one-sided.

**Aiming at the bike:** don't eyeball the bike's position for every clip. Read it once per ride off a contact sheet (yaw and pitch of the bike's center, in the mode you'll render), then `bike_track.py` predicts it at any time from the motion data (one sighting held within a few degrees across a 30-minute file). Use it for tight shots and pendulum centers. Re-reference after a stop if the camera may have been touched. `BikeTracker.at()` smooths the path (0.4 s) so the aim doesn't carry the camera's own shake back in; keep that on. The lens seam runs left-right through the sides of the bike; it hides best on plain ground or sky, so avoid framing a nearby rider right across it.

### 3. Pick with the user
Show a table, one row per proposed moment: file and time (m:ss), length, why it's good, proposed framing (horizon mode, start view, any move), plus a thumbnail or contact sheet. Propose more than you need (8–12 for a 30–45 s Short). Let them pick, cut and add notes, and offer to add new taste notes to their preferences file.

### 4. Render the clips
Write a plan (one entry per clip: source file, start/end, mode, keyframes; format in `render_clips.py`) and render it:
```bash
python3 scripts/render_clips.py plan.json clips/               # this computer
python3 scripts/render_clips.py plan.json clips/ --remote      # a second computer set up in the config (optional)
```
Keyframes take `t` (seconds in the source file), `yaw`, `pitch`, `roll`, `fov`. Moves ease smoothly between keyframes and pass exactly through each one (good for a push-in: fov 100 → 84). Keyframes must stay within the clip's start and end. `moves.py pendulum` writes the keyframes for a pendulum swing.

Before rendering, check aim cheaply: render a 0.2 s, 270×480 frame at each clip's first keyframe (a plan of tiny clips) and look at them as one grid.

Preview first: render the plan at 360×640 from the `.lrv` files and check framing on start/middle/end frames before the full-res render. Full res from the `.insv` runs on the CPU: 3 s of 1080×1920 took about 30–40 s on a 4-core mini PC and about 1 GB of memory per job (`bike` mode: 4 minutes and 2.5 GB), so set `--jobs` (or `render_jobs`) to fit. Leave a little handle (0.5 s) at each end for beat-snapping.

`render_clips.py` colors clips with `assets/ride-look.cube` (more contrast and saturation than the camera; set `grade` in the config or per clip to `rec709` for the camera's own color) and adds no motion blur to camera moves (`"shutter_angle": 180` per clip for a film-like blur on fast swings). Lens seam, timing and rolling shutter come from the file; there is nothing to tune on the X4. Other cameras: `references/cameras.md`.

### 5. Assemble on the beat
Pick a song per version from `music_dir` that fits the mood and length (*not built*: beat detection; until then use a steady tempo, `"bpm"` in the edit, which lays down a click track). Make each clip a whole number of beats (at 120 BPM: 2 s = 4 beats), put the strongest moment first (the hook, first 1–2 s), and keep each clip 1.5–5 s. Then:
```bash
PY -I scripts/assemble.py edit.json short.mp4
```
The edit file (format in `assemble.py`) lists clips with in/out points, `speed` (0.5 = motion-interpolated slow motion), transitions at the start of a clip (`flash`, `punch` zoom), an optional lens `flare` sweep, and an optional live **lean-angle readout** (from `score_ride.py --signals`). For finished Shorts leave `texts` empty and set `"lean_readout": "json"`: captions and the readout go on in step 5b (the built-in text is only for quick drafts). It grades lightly, mixes the engine audio under the music, and normalizes to about −14 LUFS. If there are several versions, make them differ the way the user wants.

### 5b. Captions and titles (HyperFrames)
1. **Ask first** (ground rules): propose the wording, timing and style of every caption or title.
2. **Preview before the real render:** build a short composition of just the captions over a few seconds of the actual clips and send it to the user. Re-render the Short only after they approve the look.
3. Build `index.html` with the assembled Short as a muted background `<video class="clip">` and one `class="clip"` layer per caption (`data-start`, `data-duration`, `data-track-index`), a paused GSAP timeline registered as `window.__timelines["main"]`. HyperFrames lint rejects `letterSpacing` tweens and CSS transforms on elements GSAP animates (use `scaleX`, `x`, `y`, `clipPath`). A live number is a run of `tl.set(el, {textContent: ...}, t)` from the `.lean.json` that `assemble.py` writes.
4. `hyperframes lint . && hyperframes render . -o out.mp4 --quiet`, then put the Short's audio back on with ffmpeg (`-map 0:v -map 1:a -c copy`). Fonts are fetched from Google Fonts at render time.

**Look:** follow the user's preferences file. With none, propose two or three distinct looks on a short preview first, and write the one they pick into their preferences file.
Worked example: `examples/captions_st_george_v3.py` builds two finished caption layers (title, place swap on a cut, hook, live readout, running-peak figure); reuse its structure and timing techniques, not its look.

### 6. Preview, approve, export (*not built*: export script)
Show the user the previews. After approval, export each for its platform (1080×1920, H.264, AAC, loudness about −14 LUFS) and give them, per version:
- the file
- the music credit for the description (from the track's license or credit file, when the license requires one)
- for a Meta version where they want a trending in-app song instead: export without music and give an upload card (song BPM and mood to match, where the song should start, music vs original-audio volume).
- the upload copy per platform (e.g. a YouTube title, description and tags; a Reel caption), following the user's copy rules (preferences file and the config's `copy` section). Check every piece with `scripts/check_copy.py` (`--description` for the YouTube description, `--meta` for the Reel caption, no flag for titles and tags); it flags three-item lists, staccato fragment triads, em dashes, hype words and the user's required links or hashtags.

## Styles
Follow the user's preferences file. Otherwise propose something for each Short (caption looks, pacing, transitions, framing ideas), say what you're trying, and offer to save what they like. Techniques the scripts support:
- **Trends and meme formats:** check what's trending in motorcycle Shorts before proposing one, and say where the idea came from.
- **Pendulum mash-up:** the view starts centered on the bike, swings out to scenery on one side and back through the bike, and the cut lands when the bike is centered; the next clip swings out the other side. `moves.py pendulum` writes the keyframes; `--hang` sets how long the view lingers at the far point versus whipping through the center. Keep `--amp`, `--dur` and `--hang` the same for every clip so the swing speed matches across cuts, take the center from `bike_track.py` at the clip's start and end (`--center`, `--center-end`), put the apex (mid-clip) on the scenery and the cuts on beats.
- **Zoom jump cuts:** each clip closes in tight on the bike, cut, and the next opens tight and pulls out wide. `moves.py zoomcut` does it as a real reframe (FOV keyframes, eased), aimed with `bike_track.py`, not a digital scale.
- **Lens flares and flashes:** `assemble.py` `flare` and `fx` options.

## Music-ready output
Until a song is chosen, deliver the Short **music-ready**: cut on a steady tempo grid (`"bpm"`), with ride audio only (`"click": false`, ride audio at about −20 LUFS so a song fits on top), plus the `.cuts.txt` that `assemble.py` writes (cut times and BPM), so a song at that tempo can be laid in an editor or an app's music picker and land on the cuts. Use `"click": true` for a review copy where the cuts are audible.

## Known limits
- No acceleration or braking detection: without GPS the accelerometer can't separate them from pitch.
- Suspension bounce (up-and-down camera movement) isn't removed; only rotation is stabilized.
- `score_ride.py` uses reframe360 internals (`_flowstate_for_mode`, `_lowpass`); if the Python reframe360 pin (`REFRAME360`) in `setup.py` changes, rerun it on a known ride to check it still works.
- Tested only on the X4. Other cameras: `references/cameras.md`.

## Problems and changes
This skill comes from a public repo, [Pr0sAndCon5/ride-shorts](https://github.com/Pr0sAndCon5/ride-shorts). Keep it general: no one's machines, network addresses, folder layout, channel names or personal taste go in here (those belong in the user's config and preferences file).

**When something breaks or looks wrong** (a script error, a render that doesn't match Insta360 Studio, a step in this file that's wrong or unclear), offer to report it as an issue on that repo, so it gets fixed for everyone:
- Draft it and show the user before posting: what you ran, what happened (the error text, trimmed), what you expected, and the camera model and firmware, OS, Python and ffmpeg versions, and the skill's commit (`git rev-parse --short HEAD` in this folder).
- Leave out anything personal: file paths beyond the file name, usernames, hostnames, addresses, footage links.
- Post with `gh issue create --repo Pr0sAndCon5/ride-shorts --title "..." --body "..."` if the GitHub CLI is set up, or give the user the text and the link `https://github.com/Pr0sAndCon5/ride-shorts/issues/new`.
- If you fixed it locally, include the diff in the issue. A fix the user wants to share can also go in as a pull request from their fork.
