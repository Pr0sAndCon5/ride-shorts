---
name: ride-shorts
description: Turn raw Insta360 X-series motorcycle ride footage (.insv/.lrv; tested on the X4) into 10–60 s vertical Shorts and Reels mash-ups with music. Finds the best moments from the camera's motion data (corners, twisty sections), frames them from the 360 sphere, assembles them on the beat and makes separate YouTube and Meta (Instagram/Facebook) versions for the user to approve. Use whenever the user mentions a ride, their 360 or Insta360 footage, making a Short or Reel from a ride, or finding good moments in ride footage, even if they don't say "Short".
---

# ride-shorts

The user rides with an Insta360 X-series camera on a stick mounted to the bike. A ride is one or more long continuous recordings, so scene detection and transcripts find little; the motion data (1000 Hz gyro and accelerometer inside each file) and your own eyes on the 360 sphere are what find the moments. Your job is the editing they would otherwise do by hand: find the moments, frame them, cut a mash-up to music, and check in with them at the two points below.

**Status: draft.** Scoring, looking, rendering, assembly and captions (HyperFrames) have scripts or a worked example. Not built yet: beat detection on real songs (a steady click track stands in) and the per-platform export with credits and upload cards; do those by hand and say which parts were manual.

## 0. Before the first ride (every session)

1. **Config:** run `python3 scripts/rs_config.py` (Windows: `py`). It prints the config file's location and the effective settings. If `footage_dir` is unset, ask the user where their rides are and offer to write it. Key meanings: `references/config.md`.
2. **Setup:** if the config's `python` points outside `.venv/` or `.venv/` is missing, run `setup.py` from this folder (it installs reframe360 into `.venv/` and checks ffmpeg). Below, `PY` means the config's `python` and `R360` its `reframe360`.
3. **The user's preferences:** if `preferences_file` is set, read it now. It overrides every default in this file (style, captions, folders, upload copy). Write new taste notes there, with the user's OK.
4. **Camera:** the skill is tuned and tested on the **Insta360 X4**. If `camera` is anything else (X3, X5, ONE X2, a future model), read `references/cameras.md` before rendering: lens geometry, IMU timing and stabilization may need adjusting, and the guide says how to calibrate against Insta360 Studio exports.

All commands below run from this skill's folder; paths in them are examples.

## Ground rules (defaults; the user's preferences file wins)

- **Format:** two kinds, both 10–60 s.
  - **Mash-up** (the default): several moments cut together on the beat. High-energy, movie-shot feel: fast camera swings, low angles, quick cuts.
  - **Story Short:** one continuous moment that tells a story, when a ride has one (another rider making room, a conversation at a light). Captions can carry the beats. These often do best.
- **Framing is free in both horizon modes.** Pick whatever view is most interesting for each moment: any yaw, pitch, FOV, and moves within a clip using keyframes (pans, push-ins, a swing from the road ahead to the rider, transitions between views). The horizon mode is the only other choice per clip, and it changes one thing: whether the frame rolls with the bike.
  - **horizon-level** (`--mode follow` or `world`): the frame doesn't roll with the bike; the horizon stays fixed relative to the landscape, so the bike visibly leans through corners. `follow` lets the view's heading glide along as the bike turns (keyframe yaw is relative to the bike's smoothed heading); `world` locks heading to the landscape (keyframe yaw is a fixed compass direction).
  - **bike-fixed** (`--mode bike`): the frame rolls with the bike, so the horizon tilts with the lean, like a helmet camera.
- **Two versions per ride:** a YouTube Short and a Meta Reel (same file for Instagram and Facebook), slightly different: different song, different opening shot or clip order, different hook text. Never another app's logo or watermark in either.
- **Camera angles change between sessions.** Never carry a view direction from one ride to the next; work it out from each ride's contact sheets.
- **Music:** baked in from the user's music library (`music_dir`) when there is one, cut on the beat, a different song per version. Without one, deliver music-ready (below).
- **Keep the bottom quarter clear:** no text, readouts, flares or other effects in the bottom 25% of the frame (below y = 1440 on 1080×1920). YouTube and Instagram put the channel name, caption and buttons there. The like/comment/share buttons also run down the right edge (about the right 140 px, from mid-frame down). Check a frame of every Short with this in mind before sending a preview.
- **Render at 1080×1920.** YouTube Shorts doesn't support 4K; revisit if it does.
- **Folders:** `work_dir/<short-name>/` holds work in progress (rendered clips, edit files, caption builds; keep renders here, not in a scratch or temp folder, which may be small); `drafts_dir` holds finished files ready to upload; `posted_dir` holds anything uploaded or scheduled. Move a Short to `posted_dir` as soon as the user says it is up. Once a final is approved, delete superseded versions and side files from the work folder. Never write into the raw footage folders.
- **Ask before adding text.** Propose any caption or title (wording, where it appears, style) and get the user's OK before burning it in. Data overlays like the live lean-angle readout are fine without asking. Avoid generic filler captions ("LEFT AND RIGHT"); text should add something the picture doesn't.
- **The user approves** the moment picks and the preview before anything is final.

## Tools

| What | Where |
|---|---|
| Raw rides | `footage_dir`: one folder per ride or trip, holding the camera's recording folders with `VID_*.insv` (full res; on the X4 both lenses in one file) and `LRV_*.lrv` (low-res proxy, same motion data). A long recording is split into consecutive ~30-min files (`_034`, `_035`); times restart at 0 in each file. |
| reframe360 | `R360` (installed by `setup.py`, pinned in it). Renders flat views from the sphere with IMU horizon lock. |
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
R360 inspect-sphere <file.lrv> sheet.jpg --times 141,143,145 --mode follow
```
Look actively for the things the motion data can't find:
- **Landscapes:** canyons, red rock, cliffs, water, big views, dramatic light or sky. A great landscape is worth a clip even on a straight road; consider a wide FOV or a slow pan across it.
- **People moments:** interactions are often the strongest material. Check every stop the scorer lists for other riders or people nearby: conversations at a red light, a wave, someone admiring the bike. The camera's own audio is mostly wind, so a conversation needs caption quote boxes unless the user records with external mics.
- **Other riders doing something interesting:** a rider close behind or alongside, someone leaning hard through the same corner, passing, waving, a group strung out through switchbacks. Track them with keyframes if they move across the sphere.

To find these, sample contact sheets across the long riding stretches the scorer skipped (pass `--times` a list every 15–30 s across a stretch; batch 6–9 views per sheet), not only at scored corners, then look closer at anything promising.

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
Keyframes take `t` (seconds in the source file), `yaw`, `pitch`, `roll`, `fov`. Two keyframes ease smoothly (good for a push-in: fov 100 → 84); three or more follow a curve smoothed by `smooth_pan` seconds (set 0 for generated moves so they're followed exactly). `moves.py pendulum` writes the keyframes for a pendulum swing.

Before rendering, check aim cheaply: render a 0.2 s, 270×480 frame at each clip's first keyframe (a plan of tiny clips) and look at them as one grid.

Preview first: render the plan at 360×640 from the `.lrv` files and check framing on start/middle/end frames before the full-res render. Full res from the `.insv` is slow (reframe360 runs on the CPU; 3 s of 1080×1920 took about 2–4 minutes on test machines), and each full-res job needs about 2.5 GB of memory, so set `--jobs` (or `render_jobs`) to fit. Leave a little handle (0.5 s) at each end for beat-snapping.

`render_clips.py` sets a soft lens-seam blend (8°, 5 levels; reframe360's own 3.5° default leaves a sharp visible line). On the X4, don't set `imu_offset_ms`: the pinned reframe360 defaults the X4 to −167 ms with 32 rolling-shutter bands, which keeps distant scenery from bouncing. Other cameras: `references/cameras.md`.

### 5. Assemble on the beat
Pick a song per version from `music_dir` that fits the mood and length (*not built*: beat detection; until then use a steady tempo, `"bpm"` in the edit, which lays down a click track). Make each clip a whole number of beats (at 120 BPM: 2 s = 4 beats), put the strongest moment first (the hook, first 1–2 s), and keep each clip 1.5–5 s. Then:
```bash
PY -I scripts/assemble.py edit.json short.mp4
```
The edit file (format in `assemble.py`) lists clips with in/out points, `speed` (0.5 = motion-interpolated slow motion), transitions at the start of a clip (`flash`, `punch` zoom), an optional lens `flare` sweep, and an optional live **lean-angle readout** (from `score_ride.py --signals`). For finished Shorts leave `texts` empty and set `"lean_readout": "json"`: captions and the readout go on in step 5b (the built-in text is only for quick drafts). It grades lightly, mixes the engine audio under the music, and normalizes to about −14 LUFS. Make the YouTube and Meta versions differ as described above.

### 5b. Captions and titles (HyperFrames)
1. **Ask first** (ground rules): propose the wording, timing and style of every caption or title.
2. **Preview before the real render:** build a short composition of just the captions over a few seconds of the actual clips and send it to the user. Re-render the Short only after they approve the look.
3. Build `index.html` with the assembled Short as a muted background `<video class="clip">` and one `class="clip"` layer per caption (`data-start`, `data-duration`, `data-track-index`), a paused GSAP timeline registered as `window.__timelines["main"]`. HyperFrames lint rejects `letterSpacing` tweens and CSS transforms on elements GSAP animates (use `scaleX`, `x`, `y`, `clipPath`). A live number is a run of `tl.set(el, {textContent: ...}, t)` from the `.lean.json` that `assemble.py` writes.
4. `hyperframes lint . && hyperframes render . -o out.mp4 --quiet`, then put the Short's audio back on with ffmpeg (`-map 0:v -map 1:a -c copy`). Fonts are fetched from Google Fonts at render time.

**Default look** (tested and approved on real Shorts; the user's preferences may replace it): mature and understated, never word-arty or flashy. Warm off-white (`#f3e6d6`) taken from the footage, blocky type, **hard unblurred drop shadows**, a soft dark radial scrim behind text, left-to-right clip-path wipes and hairline rules that draw outward.
- **Hook line:** Inter 400 uppercase, letter-spacing 0.3em, between two hairline rules, `text-shadow: 3px 4px 0 rgba(0,0,0,.65)` ("How low can we go?").
- **Figures:** Barlow Condensed 600, large, `5px 6px 0` shadow, under a small spaced-caps label ("Deepest lean of the trip" / 32°; also the live lean readout: "Lean angle" label + figure, left side just above the bottom quarter).
- **Titles:** Barlow Condensed 600 uppercase, 220 px, with a Barlow Semi Condensed 600 spaced-caps subtitle under a rule ("ST. GEORGE" / "Southern Utah").
- **Place captions:** Barlow Semi Condensed 600 spaced caps over a rule; when the place changes, the old name slides and wipes out right on the cut and the new one wipes in.
Worked example: `examples/captions_st_george_v3.py` builds two finished caption layers (title, place swap on a cut, hook, live readout, running-peak figure); copy its CSS and timing patterns.

### 6. Preview, approve, export (*not built*: export script)
Show the user both previews. After approval, export each for its platform (1080×1920, H.264, AAC, loudness about −14 LUFS) and give them, per version:
- the file
- the music credit for the description (from the track's license or credit file, when the license requires one)
- for a Meta version where they want a trending in-app song instead: export without music and give an upload card (song BPM and mood to match, where the song should start, music vs original-audio volume).
- the upload copy: a YouTube title, description and tags, and one Reel caption shared by Instagram and Facebook, following the user's copy rules (preferences file and the config's `copy` section). Check every piece with `scripts/check_copy.py` (`--description` for the YouTube description, `--meta` for the Reel caption, no flag for titles and tags); it flags three-item lists, staccato fragment triads, em dashes, hype words and the user's required links or hashtags.

## Styles
Propose something fresh for each Short (different caption looks, pacing, transitions, framing ideas) and say what you're trying, unless the user's preferences say otherwise. Patterns that worked:
- **Trends and meme formats:** e.g. "How it looks vs how it feels": ordinary-looking POV riding labeled "How It Looks", then a hard cut to something dramatic labeled "How It Feels". Before proposing one, check what's trending now (search recent motorcycle Shorts) and say where the idea came from.
- **Pendulum mash-up:** the view starts centered on the bike, swings out to scenery on one side, swings back through the bike, and the cut lands exactly when the bike is centered; the next clip continues the swing out the other side to different scenery, and so on. Timing that works: **a rapid, smooth whip through the bike and a long, slow hang on the landscape** (about 2 s on the landscape, a split second on the bike). `moves.py pendulum --hang 0.85` over 3 s (6 beats at 120 BPM) gives about 1.8 s near the apex and about 0.25 s near the bike. Keep `--amp`, `--dur` and `--hang` the same for every clip so the swing speed matches across cuts, take the center from `bike_track.py` at the clip's start and end (`--center`, `--center-end`), and put the apex (mid-clip) on the scenery. Put the cuts on beats.
- **Zoom jump cuts:** each clip closes in tight on the bike and rider, cut, and the next opens tight and pulls out wide to the action. Do it as a real reframe (FOV about 55 → 100 → 55 over the clip; 40 is too dramatic), eased, aimed with `bike_track.py`, pitched up a little when tight so the rider is in it, not a digital scale. A short white flash on the cut is fine.
- **Lens flares:** use sparingly, if at all.

## Music-ready output
Until a song is chosen, deliver the Short **music-ready**: cut on a steady tempo grid (`"bpm"`), with ride audio only (`"click": false`, ride audio at about −20 LUFS so a song fits on top), plus the `.cuts.txt` that `assemble.py` writes (cut times and BPM), so a song at that tempo can be laid in an editor or an app's music picker and land on the cuts. Use `"click": true` for a review copy where the cuts are audible.

## Known limits
- No acceleration or braking detection: without GPS the accelerometer can't separate them from pitch.
- Suspension bounce (up-and-down camera movement) isn't removed; only rotation is stabilized.
- `score_ride.py` uses reframe360 internals (`_flowstate_for_mode`, `_lowpass`); if the reframe360 pin in `setup.py` changes, rerun it on a known ride to check it still works.
- Tested only on the X4. Other cameras: `references/cameras.md`.

## Problems and changes
This skill comes from a public repo, [Pr0sAndCon5/ride-shorts](https://github.com/Pr0sAndCon5/ride-shorts). Keep it general: no one's machines, network addresses, folder layout, channel names or personal taste go in here (those belong in the user's config and preferences file).

**When something breaks or looks wrong** (a script error, a render that doesn't match Insta360 Studio, a step in this file that's wrong or unclear), offer to report it as an issue on that repo, so it gets fixed for everyone:
- Draft it and show the user before posting: what you ran, what happened (the error text, trimmed), what you expected, and the camera model and firmware, OS, Python and ffmpeg versions, and the skill's commit (`git rev-parse --short HEAD` in this folder).
- Leave out anything personal: file paths beyond the file name, usernames, hostnames, addresses, footage links.
- Post with `gh issue create --repo Pr0sAndCon5/ride-shorts --title "..." --body "..."` if the GitHub CLI is set up, or give the user the text and the link `https://github.com/Pr0sAndCon5/ride-shorts/issues/new`.
- If you fixed it locally, include the diff in the issue. A fix the user wants to share can also go in as a pull request from their fork.
