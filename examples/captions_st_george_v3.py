"""Build the HyperFrames caption layers for the St George v3 Shorts (styles approved in caption round 3).
Usage: captions_st_george_v3.py  (run in the Short's work folder, after assemble.py wrote pendulum_v3.mp4,
lean_v3.mp4 and lean_v3.lean.json). Writes hf_pend/ and hf_lean/ to render with `hyperframes render`."""
import json
import os
import shutil

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fonts")  # Barlow (OFL), bundled

HEAD = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <title>%s</title>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <style>
      @font-face { font-family: "Barlow Condensed"; font-weight: 600; src: url("assets/fonts/BarlowCondensed-SemiBold.ttf"); }
      @font-face { font-family: "Barlow Semi Condensed"; font-weight: 600; src: url("assets/fonts/BarlowSemiCondensed-SemiBold.ttf"); }
      * { box-sizing: border-box; margin: 0; padding: 0; }
      #root { position: absolute; inset: 0; overflow: hidden; background: #000; }
      .bg { position: absolute; inset: 0; width: 100%%; height: 100%%; object-fit: cover; }
      .layer { position: absolute; inset: 0; pointer-events: none; }
      .scrim { position: absolute; left: 0; right: 0; height: 760px;
        background: radial-gradient(ellipse 70%% 55%% at 50%% 50%%, rgba(0,0,0,0.42), rgba(0,0,0,0) 72%%); }
      .center { position: absolute; left: 0; right: 0; text-align: center; }
      .caps { font-family: "Inter", sans-serif; font-weight: 400; text-transform: uppercase; letter-spacing: 0.3em; color: #f3e6d6;
        text-shadow: 3px 4px 0 rgba(0,0,0,0.65), 0 0 2px rgba(0,0,0,0.4); }
      .bcaps { font-family: "Barlow Semi Condensed", sans-serif; font-weight: 600; text-transform: uppercase; letter-spacing: 0.24em; color: #f3e6d6;
        text-shadow: 4px 5px 0 rgba(0,0,0,0.62); }
      .block { font-family: "Barlow Condensed", sans-serif; font-weight: 600; color: #f6ece0; text-shadow: 5px 6px 0 rgba(0,0,0,0.6); }
      .rule { position: absolute; left: 50%%; height: 3px; background: rgba(243,230,214,0.9); transform-origin: 50%% 50%%; box-shadow: 3px 4px 0 rgba(0,0,0,0.55); }
      .wipe { display: inline-block; will-change: clip-path, transform, opacity; }
      .word { display: inline-block; will-change: transform, opacity; }
      .ro { position: absolute; left: 72px; bottom: 520px; text-align: left; }  /* above the bottom quarter (platform UI) */
    </style>
  </head>
  <body>
"""
TAIL = """    <script>
      window.__timelines = window.__timelines || {};
      const tl = gsap.timeline({ paused: true });
%s
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""


def bg(dur):
    return (f'    <div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1080" '
            f'data-height="1920" data-fps="30">\n'
            f'      <video id="bg" class="bg clip" src="assets/bg.mp4" muted data-start="0" data-duration="{dur}" data-track-index="0"></video>\n')


def write(name, title, src, dur, body, js):
    os.makedirs(f"{name}/assets", exist_ok=True)
    shutil.copy(src, f"{name}/assets/bg.mp4")
    os.makedirs(f"{name}/assets/fonts", exist_ok=True)
    for f in ("BarlowCondensed-SemiBold.ttf", "BarlowSemiCondensed-SemiBold.ttf"):
        shutil.copy(os.path.join(FONTS, f), f"{name}/assets/fonts/")
    with open(f"{name}/index.html", "w") as fh:
        fh.write(HEAD % title + bg(dur) + body + "    </div>\n\n" + TAIL % js)


# ---------- pendulum: title C1b, place caption D1 (Valley of Fire, then Valley of Fire -> Zion on the 12 s cut) ----------
CUT = 12.0
pend_body = """
      <div id="title" class="layer clip" data-start="0" data-duration="3.2" data-track-index="1">
        <div class="scrim" style="top:120px"></div>
        <div class="center block" style="top:320px; font-size:220px; text-transform:uppercase; letter-spacing:0.04em"><span class="wipe" id="t-t">St. George</span></div>
        <div id="t-r" class="rule" style="top:600px; width:360px; margin-left:-180px"></div>
        <div class="center bcaps" style="top:630px; font-size:40px"><span class="word" id="t-s">Southern Utah</span></div>
      </div>
      <div id="place1" class="layer clip" data-start="3" data-duration="3" data-track-index="1">
        <div class="scrim" style="top:80px"></div>
        <div id="p1-r" class="rule" style="top:520px; width:280px; margin-left:-140px"></div>
        <div class="center bcaps" style="top:418px; font-size:62px"><span class="wipe" id="p1-a">Valley of Fire</span></div>
      </div>
      <div id="place2" class="layer clip" data-start="10.4" data-duration="4.4" data-track-index="1">
        <div class="scrim" style="top:80px"></div>
        <div id="p2-r" class="rule" style="top:520px; width:280px; margin-left:-140px"></div>
        <div class="center bcaps" style="top:418px; font-size:62px"><span class="wipe" id="p2-a">Valley of Fire</span></div>
        <div class="center bcaps" style="top:418px; font-size:62px"><span class="wipe" id="p2-b">Zion</span></div>
      </div>
"""
C = CUT
pend_js = f"""
      tl.fromTo("#t-t", {{ clipPath: "inset(0 100% 0 0)", x: -30 }}, {{ clipPath: "inset(0 0% 0 0)", x: 0, duration: 1.0, ease: "power2.inOut" }}, 0.2);
      tl.fromTo("#t-r", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.7, ease: "power3.out" }}, 0.85);
      tl.fromTo("#t-s", {{ opacity: 0, y: 10 }}, {{ opacity: 1, y: 0, duration: 0.7, ease: "power2.out" }}, 1.15);
      tl.to(["#t-t", "#t-r", "#t-s"], {{ opacity: 0, duration: 0.45 }}, 2.7);

      tl.fromTo("#p1-r", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.6, ease: "power3.out" }}, 3.15);
      tl.fromTo("#p1-a", {{ clipPath: "inset(0 100% 0 0)", x: -20 }}, {{ clipPath: "inset(0 0% 0 0)", x: 0, duration: 0.7, ease: "power2.out" }}, 3.2);
      tl.to(["#p1-a", "#p1-r"], {{ opacity: 0, duration: 0.45 }}, 5.5);

      tl.set("#p2-b", {{ clipPath: "inset(0 100% 0 0)" }}, 10.4);
      tl.fromTo("#p2-r", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.6, ease: "power3.out" }}, 10.55);
      tl.fromTo("#p2-a", {{ clipPath: "inset(0 100% 0 0)", x: -20 }}, {{ clipPath: "inset(0 0% 0 0)", x: 0, duration: 0.7, ease: "power2.out" }}, 10.6);
      tl.to("#p2-a", {{ x: 40, duration: 0.45, ease: "power1.in" }}, {C - 0.6});
      tl.to("#p2-a", {{ clipPath: "inset(0 0 0 100%)", x: 70, duration: 0.25, ease: "power2.in" }}, {C - 0.15});
      tl.fromTo("#p2-b", {{ clipPath: "inset(0 100% 0 0)", x: -40 }}, {{ clipPath: "inset(0 0% 0 0)", x: 0, duration: 0.5, ease: "power2.out", immediateRender: false }}, {C});
      tl.to(["#p2-b", "#p2-r"], {{ opacity: 0, duration: 0.45 }}, 14.3);
"""
write("hf_pend", "St George pendulum v3", "pendulum_v3.mp4", 24, pend_body, pend_js)

# ---------- lean: A2 hook, live readout (caps label + condensed figure), B1 on the hero ----------
segs = json.load(open("lean_v3.lean.json"))
hero = segs[-1]
dur = round(hero["start"] + hero["dur"], 3)
lean_body = f"""
      <div id="hook" class="layer clip" data-start="0" data-duration="2.9" data-track-index="1">
        <div class="scrim" style="top:40px"></div>
        <div id="a-r1" class="rule" style="top:380px; width:520px; margin-left:-260px"></div>
        <div class="center caps" style="top:426px; font-size:44px"><span class="wipe" id="a-t">How low can we go?</span></div>
        <div id="a-r2" class="rule" style="top:524px; width:520px; margin-left:-260px"></div>
      </div>
      <div id="readout" class="layer clip" data-start="0" data-duration="{hero['start']}" data-track-index="2">
        <div class="ro">
          <div class="caps" style="font-size:26px; letter-spacing:0.32em">Lean angle</div>
          <div class="block" style="font-size:150px; line-height:1.0; margin-top:6px"><span id="ro-n">0°</span></div>
        </div>
      </div>
      <div id="best" class="layer clip" data-start="{hero['start']}" data-duration="{hero['dur']}" data-track-index="1">
        <div class="scrim" style="top:60px"></div>
        <div class="center caps" style="top:340px; font-size:34px"><span class="wipe" id="b-t">Deepest lean of the trip</span></div>
        <div id="b-r" class="rule" style="top:410px; width:120px; margin-left:-60px"></div>
        <div class="center block" style="top:430px; font-size:240px"><span class="word" id="b-n">0°</span></div>
      </div>
"""
sets = []
for s in segs[:-1]:
    for i, v in enumerate(s["vals"]):
        sets.append(f'      tl.set("#ro-n", {{ textContent: "{abs(round(v)):.0f}°" }}, {s["start"] + i * 0.1:.2f});')
peak, hs = 0.0, hero["start"] + 0.4
for i, v in enumerate(hero["vals"]):  # running peak: the figure climbs with the lean and holds the deepest value
    peak = max(peak, abs(v))
    sets.append(f'      tl.set("#b-n", {{ textContent: "{round(peak):.0f}°" }}, {max(hero["start"] + i * 0.1, hs):.2f});')
h0 = hero["start"]
lean_js = f"""
      tl.fromTo(["#a-r1", "#a-r2"], {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.6, ease: "power3.out" }}, 0.1);
      tl.fromTo("#a-t", {{ clipPath: "inset(0 100% 0 0)" }}, {{ clipPath: "inset(0 0% 0 0)", duration: 0.8, ease: "power2.inOut" }}, 0.35);
      tl.to(["#a-r1", "#a-r2", "#a-t"], {{ opacity: 0, duration: 0.4 }}, 2.45);
      tl.fromTo("#b-t", {{ clipPath: "inset(0 100% 0 0)" }}, {{ clipPath: "inset(0 0% 0 0)", duration: 0.8, ease: "power2.inOut" }}, {h0 + 0.2:.2f});
      tl.fromTo("#b-r", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.5, ease: "power3.out" }}, {h0 + 0.8:.2f});
      tl.fromTo("#b-n", {{ y: 24, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.8, ease: "power2.out" }}, {h0 + 0.4:.2f});
      tl.to(["#b-t", "#b-r", "#b-n"], {{ opacity: 0, duration: 0.45 }}, {dur - 0.55:.2f});
""" + "\n".join(sets) + "\n"
write("hf_lean", "Deepest lean v3", "lean_v3.mp4", dur, lean_body, lean_js)
print(f"pendulum 24 s; lean {dur} s, hero peak {peak:.1f}, {len(sets)} readout steps")
