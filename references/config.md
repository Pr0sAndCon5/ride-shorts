# config.json

Your own settings, kept outside this repo so updates never overwrite them. `setup.py` creates the file from `config.example.json`; `python3 scripts/rs_config.py` shows where it is and what's in effect.

Location (first match wins): the `RIDE_SHORTS_CONFIG` environment variable; Windows `%APPDATA%\ride-shorts\config.json`; macOS and Linux `~/.config/ride-shorts/config.json` (or under `$XDG_CONFIG_HOME`).

Every key is optional. Paths can start with `~`.

| Key | What it's for | Default |
|---|---|---|
| `camera` | Your camera model, as the files report it. Anything but `"Insta360 X4"` sends the agent to `cameras.md` first. | `"Insta360 X4"` |
| `footage_dir` | Where your raw rides are: one folder per ride or trip, with the camera's recording folders inside. Copy them there however you like (SD card reader, Insta360 app, cloud sync, a network share). | none (the agent asks) |
| `music_dir` | Your music library, if you have one. Keep each track's license or credit text next to it. | none |
| `work_dir`, `drafts_dir`, `posted_dir` | Work in progress, finished Shorts ready to post, and posted ones. | `~/ride-shorts-work`, none, none |
| `preferences_file` | A Markdown file with your own taste and rules (style, captions, folders, upload copy). The agent reads it every session, it overrides the skill's defaults, and new taste notes go there. Start from `preferences-template.md`. | none |
| `video_encoder` | ffmpeg encoder for assembly: `libx264` (works everywhere), `h264_nvenc` (NVIDIA), `h264_videotoolbox` (Mac), `h264_qsv` (Intel). `setup.py` lists what your ffmpeg has. | `libx264` |
| `render_jobs` | Clips rendered at once. Each full-res job uses about 1 GB of memory (2.5 GB in `bike` mode). | `2` |
| `reframe360`, `reframe360_py`, `python` | Only if you installed reframe360 0.5, the older Python version or its Python yourself instead of with `setup.py`. | `bin/` and `.venv/` in this folder |
| `grade` | Color of rendered clips: `"rec709"` (the camera's own), `"none"` or a `.cube` file. | `assets/ride-look.cube` |
| `copy.require_everywhere` | Text every post must include, e.g. your website. `check_copy.py` flags posts missing it. | `[]` |
| `copy.require_meta` | Extra text every Instagram/Facebook caption must include, e.g. a hashtag. | `[]` |
| `copy.meta_no_gear` | Flag camera and gear talk in Instagram/Facebook captions. | `false` |
| `remote` | Optional: render on a second, faster computer over SSH (below). | none |

## remote (optional)

For people who keep footage on one computer and want renders done on another. Most people won't need it.

```json
"remote": {
  "host": "me@my-desktop",
  "shell": "bash -lc {cmd}",
  "quote": "single",
  "root": "/home/me/ride-shorts-remote",
  "copy_root": null,
  "reframe360": "/home/me/ride-shorts/bin/reframe360",
  "reframe360_py": "/home/me/ride-shorts/.venv/bin/reframe360",
  "python": "python3",
  "jobs": 4
}
```

- `host`: anything `ssh` accepts. Key login must work without a password prompt.
- `shell`: how to run a bash command there; `{cmd}` is replaced by the quoted command. The remote needs a bash shell with GNU `find` (Linux, or WSL on Windows). For a Windows machine with WSL whose SSH server starts in `cmd.exe`: `"wsl.exe -- bash -lc {cmd}"` with `"quote": "double"`.
- `root`: the remote folder for copied footage and jobs, as the remote bash sees it. `copy_root`: the same folder as `scp` sees it, if different (WSL: `root` `/mnt/d/video`, `copy_root` `D:/video`).
- `reframe360`, `reframe360_py`, `python`: commands on the remote. Run `setup.py` there too.
- `jobs`: clips at once on the remote.
