# Credits and third-party software

ride-shorts is MIT-licensed (see `LICENSE`). It builds on these projects. Only the fonts are bundled here; everything else is installed separately and keeps its own license.

| Project | How it's used | License |
|---|---|---|
| [reframe360](https://github.com/joshp123/reframe360) by joshp123 | Reads Insta360 files and their motion data, levels the horizon and renders flat views from the sphere. Two versions from the fork [Pr0sAndCon5/reframe360](https://github.com/Pr0sAndCon5/reframe360): 0.5 with the leveling window raised from 4 to 15 s for long corners (the renderer), and the older Python 0.2 (branch `x4-moto`), which adds Insta360 X4 support (dual-track `.insv` lens order, lens focal correction), vibration-proof leveling, a bike-fixed mode, finer rolling-shutter correction, and a multi-band seam blend. `score_ride.py` and `bike_track.py` import it. | MIT |
| [Anton](https://github.com/googlefonts/AntonFont) | Draft text in `assemble.py` (bundled in `assets/fonts/`). | SIL OFL 1.1 (`assets/fonts/Anton-OFL.txt`) |
| [Barlow](https://github.com/jpt/barlow) | Captions and the lean readout (bundled in `assets/fonts/`). | SIL OFL 1.1 (`assets/fonts/Barlow-OFL.txt`) |
| [FFmpeg](https://ffmpeg.org) | Cutting, encoding, audio (installed separately). | LGPL/GPL |
| [HyperFrames](https://github.com/heygen-com/hyperframes) by HeyGen | Optional: renders caption and title layers (installed separately). | Apache-2.0 |
| numpy, SciPy, OpenCV | Motion-data analysis and image work (installed by `setup.py` with reframe360). | BSD / Apache-2.0 |

Insta360, Insta360 Studio and FlowState are trademarks of Arashi Vision Inc. This project isn't affiliated with or endorsed by Insta360.
