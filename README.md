# ride-shorts

A [Claude Code](https://claude.com/claude-code) skill that turns raw **Insta360 X-series** motorcycle ride footage into vertical Shorts and Reels: it finds the best moments from the camera's own motion data (corners, lean angle, twisty sections), frames them from the 360° sphere, cuts a mash-up on the beat and makes separate YouTube and Instagram/Facebook versions for you to approve. You describe the video you want; you never scrub through hours of footage.

> **Tested on the Insta360 X4.** Other X-series cameras record the same kind of files, but lens geometry, motion-data timing and stabilization are measured per camera, so your agent may need to adjust a few values first. [`references/cameras.md`](references/cameras.md) walks it through that, using a clip you export side by side from Insta360 Studio as the reference.

## What you need
- Claude Code
- Python 3.10 or newer, and FFmpeg
- Your rides copied to a folder on your computer (the original `.insv` and `.lrv` files, not exports)
- Optional: [HyperFrames](https://github.com/heygen-com/hyperframes) for polished captions and titles

Works on Windows, macOS and Linux. Rendering runs on the CPU and is slow at full resolution (a few minutes per few seconds of 1080×1920), so a faster computer helps; see `remote` in [`references/config.md`](references/config.md) if you want renders done on a second machine.

## Install
1. Clone into your Claude Code skills folder:
   ```bash
   git clone https://github.com/Pr0sAndCon5/ride-shorts.git ~/.claude/skills/ride-shorts
   ```
   (Windows: `%USERPROFILE%\.claude\skills\ride-shorts`.)
2. Run setup from that folder: `python3 setup.py` (Windows: `py setup.py`). It installs the 360 renderer inside this folder (on Linux a version about 6 times faster; Windows users get it by running the skill in WSL), checks FFmpeg and creates your config file.
3. Edit your config (setup prints where it is): set `footage_dir` to where your rides are, and `camera` if yours isn't an X4. Optionally copy [`references/preferences-template.md`](references/preferences-template.md) somewhere, fill it in and point `preferences_file` at it.
4. In Claude Code: "make a Short from Saturday's ride".

To update: `git pull` in the skill folder, then run `setup.py` again if it changed.

## How it works
1. **Score** the ride from the 1000 Hz gyro and accelerometer: corners, lean angle, twisty sections, stops.
2. **Look:** the agent renders contact sheets of the sphere to find what motion data can't (scenery, other riders, people moments).
3. **Pick** the moments with you.
4. **Render** each clip from the sphere with horizon lock, keyframed camera moves (pans, push-ins, pendulum swings, zoom cuts) and a soft lens-seam blend.
5. **Assemble** on a beat grid with transitions, a light grade, an optional live lean-angle readout and music.
6. **Captions** (optional, HyperFrames), then you approve and post.

The full workflow the agent follows is in [`SKILL.md`](SKILL.md).

## Your settings stay yours
Machine paths, channels, upload rules and taste live in your own config and preferences file, outside this repo. The skill itself stays general, so everyone can pull updates without conflicts.

## Problems and improvements
Open an [issue](https://github.com/Pr0sAndCon5/ride-shorts/issues) with what you ran, what happened, and your camera model and firmware. Your agent will offer to draft one when something breaks. Improvements are welcome as pull requests from a fork; new camera calibrations especially (see [`references/cameras.md`](references/cameras.md)).

## Credits
Built on [reframe360](https://github.com/joshp123/reframe360) by joshp123 (MIT), via a fork tuned for motorcycles. Full list: [`NOTICE.md`](NOTICE.md). MIT licensed ([`LICENSE`](LICENSE)).
