"""Generate the PersonaTrace AI submission film as a HyperFrames project (brag-output/composition/).

Scenes (absolute seconds):
  hook   0.0 - 11.0    title  11.0 - 21.5    demoA 21.5 - 60.2 (onboarding, live URL, live run)
  graph 60.2 - 81.2    demoB  81.2 - 125.0 (demo store, findings, replay, compare/export)
  close 125.0 - 140.0
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
COMP = ROOT / "composition"
TX = ROOT / "work" / "tx"
(COMP / "compositions").mkdir(parents=True, exist_ok=True)

TOTAL = 140.0
NAVY, BLUE, LIME, PRIMARY, INK, PAPER = "#0A1A66", "#0D2AF2", "#D7F12C", "#2952E3", "#161A23", "#F7F8FA"

SCENES = [("hook", 0.0, 11.0), ("title", 11.0, 10.5), ("demoA", 21.5, 38.7), ("graph", 60.2, 21.0),
          ("demoB", 81.2, 43.8), ("close", 125.0, 15.0)]
VO = {"s01": 0.5, "s02": 11.4, "s03": 21.9, "s04": 31.4, "s05": 43.8, "s06": 60.8, "s07": 81.6,
      "s08": 96.6, "s09": 109.5, "s10": 114.9, "s11": 125.6}
WORDS = {k: json.load(open(TX / f"{k}.words.json")) for k in VO}


def w(sid, i):
    """Absolute time of word i of narration sid."""
    return round(VO[sid] + WORDS[sid][i]["start"], 3)


def vo_dur(sid):
    import wave
    with wave.open(str(COMP / "assets" / "vo" / f"{sid}.wav")) as f:
        return f.getnframes() / f.getframerate()


PERSONAS = [  # id, name, archetype, real tag from the persona library
    ("maya", "Maya, 27", "First-time visitor", "First visit"),
    ("harold", "Harold, 74", "Older adult", "150% zoom"),
    ("priya", "Priya, 41", "Low vision", "200% zoom"),
    ("tomas", "Tomás, 35", "Non-native English speaker", "Second language"),
    ("jordan", "Jordan, 31", "Impatient power user", "In a hurry"),
    ("sam", "Sam, 46", "Keyboard-only user", "Keyboard only"),
]

FONTS = """
@font-face { font-family: 'Instrument Sans'; src: url('assets/fonts/InstrumentSans.woff2') format('woff2'); font-weight: 400 700; font-stretch: 75% 100%; }
@font-face { font-family: 'Newsreader'; src: url('assets/fonts/Newsreader-italic.woff2') format('woff2'); font-style: italic; font-weight: 300 700; }
@font-face { font-family: 'Orbitron'; src: url('assets/fonts/Orbitron.ttf') format('truetype'); font-weight: 400 900; }
"""

ROBOT = f"""<svg viewBox="0 0 120 120" width="100%" height="100%" aria-hidden="true">
<circle cx="60" cy="60" r="58" fill="{BLUE}"/><circle cx="60" cy="60" r="58" fill="none" stroke="rgba(255,255,255,.35)" stroke-width="2"/>
<line x1="60" y1="40" x2="60" y2="25" stroke="#fff" stroke-width="4" stroke-linecap="round"/><circle cx="60" cy="22" r="6" fill="{LIME}"/>
<rect x="24" y="56" width="7" height="16" rx="3" fill="#fff"/><rect x="89" y="56" width="7" height="16" rx="3" fill="#fff"/>
<rect x="31" y="40" width="58" height="46" rx="13" fill="#fff"/>
<circle cx="48" cy="60" r="6.5" fill="{BLUE}"/><circle cx="72" cy="60" r="6.5" fill="{BLUE}"/>
<rect x="49" y="73" width="22" height="5" rx="2.5" fill="{LIME}"/></svg>"""


def scene(cid, dur, css, body, script):
    import re
    script = re.sub(r"tl\.set\((.*), 0\);", r"gsap.set(\1);", script)
    return f"""<template>
  <style>
    {FONTS}
    #root {{ position: absolute; inset: 0; overflow: hidden; font-family: 'Instrument Sans', sans-serif; color: #fff; }}
    {css}
  </style>
  <div id="root" data-composition-id="{cid}" data-width="1920" data-height="1080">
{body}
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
{script}
      window.__timelines["{cid}"] = tl;
    }})();
  </script>
</template>
"""


# ======================================================================= hook
def build_hook():
    t0 = 0.0
    css = f"""
    .hl {{ position: absolute; left: 0; top: 430px; width: 1920px; white-space: nowrap; text-align: center; font-size: 100px; font-weight: 650;
           font-stretch: 82%; letter-spacing: -0.02em; line-height: 1.05; }}
    .hl span {{ display: inline-block; margin: 0 .12em; }}
    .row {{ position: absolute; left: 110px; top: 300px; width: 1700px; height: 520px; }}
    .card {{ position: absolute; top: 0; width: 262px; height: 516px; border-radius: 22px; background: rgba(255,255,255,.07);
             border: 1.5px solid rgba(255,255,255,.14); overflow: hidden; }}
    .ph {{ position: absolute; left: 0; top: 0; width: 262px; height: 300px; overflow: hidden; }}
    .ph img {{ width: 262px; height: 300px; object-fit: cover; display: block; }}
    .scan {{ position: absolute; left: 0; top: 0; width: 262px; height: 4px; background: {LIME}; box-shadow: 0 0 18px 6px rgba(215,241,44,.55); }}
    .br {{ position: absolute; width: 34px; height: 34px; border-color: {LIME}; border-style: solid; border-width: 0; }}
    .nm {{ position: absolute; left: 18px; top: 312px; font-size: 38px; font-weight: 650; font-stretch: 85%; }}
    .ar {{ position: absolute; left: 18px; top: 358px; width: 236px; font-size: 28px; font-stretch: 88%; color: #C9D0F2; line-height: 1.1; }}
    .tg {{ position: absolute; left: 18px; bottom: 16px; padding: 4px 12px; border-radius: 999px; background: {LIME}; color: {NAVY};
           font-size: 28px; font-weight: 650; font-stretch: 88%; }}
    """
    words = "Every day, someone gives up on a website.".split()
    hl = "".join(f'<span id="hk-w{i}">{x}</span> ' for i, x in enumerate(words))
    cards = []
    for i, (pid, name, arch, tag) in enumerate(PERSONAS):
        x = i * 288
        cards.append(f"""      <div class="card" id="hk-c{i}" style="left:{x}px">
        <div class="ph"><img src="assets/img/personas/{pid}.jpg" alt=""><div class="scan" id="hk-s{i}"></div>
          <div class="br" id="hk-b{i}a" style="left:14px;top:14px;border-left-width:4px;border-top-width:4px"></div>
          <div class="br" id="hk-b{i}b" style="right:14px;bottom:14px;border-right-width:4px;border-bottom-width:4px"></div></div>
        <div class="nm">{name}</div><div class="ar">{arch}</div><div class="tg">{tag}</div>
      </div>""")
    body = f"""    <div class="hl" id="hk-hl">{hl}</div>
    <div class="row" id="hk-row">
{chr(10).join(cards)}
    </div>"""
    js = []
    # headline words blur in
    for i in range(len(words)):
        st = round(w("s01", 0) + 0.05 + i * 0.09, 3)
        js.append(f'tl.fromTo("#hk-w{i}", {{opacity: 0, filter: "blur(10px)"}}, {{opacity: 1, filter: "blur(0px)", duration: 0.22, ease: "power4.out"}}, {st});')
    js.append('tl.fromTo("#hk-hl", {y: 0, scale: 1}, {y: -318, scale: 0.72, duration: 0.9, ease: "power3.inOut"}, 3.1);')
    # cards: Harold, Priya, Sam on their words; then Maya, Tomás, Jordan together
    order = [(1, w("s01", 9) - 0.15), (2, w("s01", 16) - 0.15), (5, w("s01", 22) - 0.1),
             (0, 9.25), (3, 9.35), (4, 9.45)]
    for idx, at in order:
        at = round(at, 3)
        js.append(f'tl.fromTo("#hk-c{idx}", {{opacity: 0, y: 70, scale: 0.94}}, {{opacity: 1, y: 0, scale: 1, duration: 0.7, ease: "expo.out"}}, {at});')
        js.append(f'tl.fromTo("#hk-s{idx}", {{y: -10, opacity: 1}}, {{y: 300, opacity: 0.0, duration: 0.85, ease: "power2.inOut"}}, {at + 0.15:.3f});')
        js.append(f'tl.fromTo(["#hk-b{idx}a", "#hk-b{idx}b"], {{opacity: 0, scale: 1.5}}, {{opacity: 1, scale: 1, duration: 0.3, ease: "power3.out"}}, {at + 0.2:.3f});')
        js.append(f'tl.to(["#hk-b{idx}a", "#hk-b{idx}b"], {{opacity: 0, duration: 0.3, ease: "power2.in"}}, {at + 1.3:.3f});')
    # cards not yet arrived stay hidden from the start
    js.append('tl.set(["#hk-c0","#hk-c1","#hk-c2","#hk-c3","#hk-c4","#hk-c5"], {opacity: 0}, 0);')
    js.sort(key=lambda s: 0 if s.startswith("tl.set") else 1)
    # exit: push through
    js.append('tl.to("#hk-row", {scale: 1.18, opacity: 0, filter: "blur(14px)", duration: 0.55, ease: "power3.in"}, 10.4);')
    js.append('tl.to("#hk-hl", {opacity: 0, filter: "blur(8px)", duration: 0.35, ease: "power2.in"}, 10.4);')
    sfx = [(round(t0 + at, 3), f"interface/drop_00{k % 3 + 1}", 0.5) for k, (_, at) in enumerate(order[:4])]
    sfx.append((10.45, "casino/card-slide-1", 0.4))
    return scene("hook", 11.0, css, body, "\n".join("      " + s for s in js)), sfx


# ======================================================================= title
def lockup_css(prefix):
    return f"""
    .{prefix}-lock {{ position: absolute; left: 0; top: 330px; width: 1920px; height: 170px; display: flex; justify-content: center; align-items: center; gap: 34px; }}
    .{prefix}-bot {{ width: 150px; height: 150px; flex: none; }}
    .{prefix}-wm {{ position: relative; font-family: 'Orbitron', sans-serif; font-weight: 800; font-size: 112px; letter-spacing: 0.01em; line-height: 1; white-space: nowrap; }}
    .{prefix}-wm span {{ display: inline-block; }}
    .{prefix}-wm .ai {{ color: {LIME}; }}
    .{prefix}-sweep {{ position: absolute; left: 0; top: 0; color: transparent; white-space: nowrap;
       background: linear-gradient(105deg, transparent 42%, rgba(255,255,255,.95) 50%, transparent 58%); background-size: 300% 100%;
       background-position: 100% 0; -webkit-background-clip: text; background-clip: text; }}
    """


def lockup_html(prefix):
    letters = "".join(f'<span id="{prefix}-l{i}">{c}</span>' for i, c in enumerate("PersonaTrace"))
    return f"""    <div class="{prefix}-lock" id="{prefix}-lock">
      <div class="{prefix}-bot" id="{prefix}-bot">{ROBOT}</div>
      <div class="{prefix}-wm" id="{prefix}-wm">{letters}<span id="{prefix}-lsp">&nbsp;</span><span class="ai" id="{prefix}-ai">AI</span>
        <div class="{prefix}-sweep" id="{prefix}-sweep" aria-hidden="true" data-layout-ignore>PersonaTrace&nbsp;AI</div></div>
    </div>"""


def build_title():
    css = lockup_css("tt") + f"""
    .brand {{ position: absolute; left: 660px; top: 70px; width: 600px; height: 104px; border-radius: 22px; background: #fff;
              display: flex; align-items: center; justify-content: center; gap: 30px; }}
    .brand .hx {{ height: 30px; }}
    .brand .sep {{ width: 2px; height: 54px; background: #E1E4EE; }}
    .brand .mv {{ height: 74px; }}
    .pres {{ position: absolute; left: 0; top: 248px; width: 1920px; text-align: center; font-size: 34px; color: {LIME}; font-weight: 600; }}
    .tag {{ position: absolute; left: 0; top: 548px; width: 1920px; text-align: center; font-size: 58px; font-weight: 600; font-stretch: 85%; }}
    .rule {{ position: absolute; left: 810px; top: 636px; width: 300px; height: 5px; border-radius: 3px; background: {LIME}; }}
    .faces {{ position: absolute; left: 620px; top: 720px; width: 680px; height: 96px; }}
    .face {{ position: absolute; top: 0; width: 92px; height: 92px; border-radius: 50%; overflow: hidden; border: 3px solid rgba(255,255,255,.85); }}
    .face img {{ width: 92px; height: 92px; object-fit: cover; display: block; }}
    .made {{ position: absolute; left: 0; top: 860px; width: 1920px; text-align: center; font-size: 28px; color: #C9D0F2; }}
    """
    faces = "".join(f'<div class="face" id="tt-f{i}" style="left:{i * 116}px"><img src="assets/img/personas/{p[0]}.jpg" alt=""></div>' for i, p in enumerate(PERSONAS))
    body = f"""    <div class="brand" id="tt-brand"><img class="hx" src="assets/img/brand/hexaware-purple.svg" alt="Hexaware"><div class="sep"></div><img class="mv" src="assets/img/brand/mavericks.png" alt="Mavericks, Rise and Shine"></div>
    <div class="pres" id="tt-pres">Team Novanerds presents</div>
{lockup_html("tt")}
    <div class="tag" id="tt-tag">Every user, tested first.</div>
    <div class="rule" id="tt-rule"></div>
    <div class="faces" id="tt-faces">{faces}</div>
    <div class="made" id="tt-made">Hexaware Mavericks Gen AI Designathon</div>"""
    base = SCENES[1][1]
    js = [
        'tl.fromTo("#tt-brand", {opacity: 0, y: -30}, {opacity: 1, y: 0, duration: 0.7, ease: "expo.out"}, 0.2);',
        'tl.fromTo("#tt-pres", {opacity: 0, filter: "blur(8px)"}, {opacity: 1, filter: "blur(0px)", duration: 0.25, ease: "power4.out"}, 0.55);',
        'tl.fromTo("#tt-bot", {opacity: 0, scale: 0.6, rotation: -25}, {opacity: 1, scale: 1, rotation: 0, duration: 0.8, ease: "elastic.out(1, 0.75)"}, 0.75);',
    ]
    for i in range(12):
        js.append(f'tl.fromTo("#tt-l{i}", {{opacity: 0.0, y: 18, filter: "blur(6px)"}}, {{opacity: 1, y: 0, filter: "blur(0px)", duration: 0.22, ease: "power4.out"}}, {0.9 + i * 0.05:.3f});')
    js += [
        'tl.fromTo("#tt-ai", {opacity: 0, scale: 1.6, filter: "blur(10px)"}, {opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.35, ease: "expo.out"}, 1.55);',
        'tl.fromTo("#tt-sweep", {backgroundPosition: "100% 0"}, {backgroundPosition: "0% 0", duration: 1.1, ease: "power2.inOut"}, 1.95);',
        f'tl.fromTo("#tt-tag", {{opacity: 0, filter: "blur(8px)"}}, {{opacity: 1, filter: "blur(0px)", duration: 0.25, ease: "power4.out"}}, 2.5);',
        'tl.fromTo("#tt-rule", {scaleX: 0}, {scaleX: 1, duration: 0.6, ease: "expo.out"}, 2.8);',
    ]
    for i in range(6):
        js.append(f'tl.fromTo("#tt-f{i}", {{opacity: 0, y: 24}}, {{opacity: 1, y: 0, duration: 0.5, ease: "expo.out"}}, {3.3 + i * 0.08:.3f});')
    made_at = round(w("s02", 19) - base, 3)
    js.append(f'tl.fromTo("#tt-made", {{opacity: 0, filter: "blur(8px)"}}, {{opacity: 1, filter: "blur(0px)", duration: 0.25, ease: "power4.out"}}, {made_at});')
    # exit: zoom through the wordmark into the app
    js.append('tl.to(["#tt-lock", "#tt-tag", "#tt-rule"], {scale: 1.35, opacity: 0, filter: "blur(16px)", duration: 0.5, ease: "power3.in"}, 10.0);')
    js.append('tl.to(["#tt-brand", "#tt-pres", "#tt-faces", "#tt-made"], {opacity: 0, duration: 0.3, ease: "power2.in"}, 10.0);')
    sfx = [(round(base + 1.5, 3), "impact/impactBell_heavy_000", 0.45), (round(base + 10.0, 3), "casino/card-slide-3", 0.4)]
    return scene("title", 10.5, css, body, "\n".join("      " + s for s in js)), sfx


# ======================================================================= shared window for app footage
WIN = dict(x=168, y=92, w=1584, h=891)
WIN_CSS = f"""
    .win {{ position: absolute; left: {WIN['x']}px; top: {WIN['y']}px; width: {WIN['w']}px; height: {WIN['h']}px; border-radius: 18px;
            overflow: hidden; background: {PAPER}; box-shadow: 0 50px 110px rgba(0,0,12,.6), 0 0 0 1px rgba(255,255,255,.12); }}
    .fit {{ position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; transform-origin: 0 0; transform: scale({WIN['w'] / 1920:.5f}); }}
    .cam {{ position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; transform-origin: 0 0; }}
    .cam video {{ position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; object-fit: cover; }}
    .dip {{ position: absolute; inset: 0; background: #000; opacity: 0; }}
    .chap {{ position: absolute; left: {WIN['x']}px; top: 26px; height: 48px; display: flex; align-items: center; gap: 14px; }}
    .chap .n {{ width: 46px; height: 46px; border-radius: 50%; background: {LIME}; color: {NAVY}; font-size: 28px; font-weight: 700;
                display: flex; align-items: center; justify-content: center; }}
    .chap .t {{ font-size: 30px; font-weight: 600; font-stretch: 88%; white-space: nowrap; }}
    .callout {{ position: absolute; }}
    .callout .box {{ position: absolute; inset: 0; border: 4px solid {LIME}; border-radius: 10px; box-shadow: 0 0 0 6px rgba(215,241,44,.25), 0 0 30px rgba(215,241,44,.5); }}
    .callout .lab {{ position: absolute; left: -4px; white-space: nowrap; padding: 8px 16px; border-radius: 10px; background: {NAVY}; color: #fff;
                     font-weight: 650; box-shadow: 0 10px 30px rgba(0,0,20,.35); }}
    .callout .lab b {{ color: {LIME}; font-weight: 700; }}
"""


def chapter(cid, n, text):
    return f'    <div class="chap" id="{cid}"><div class="n">{n}</div><div class="t">{text}</div></div>'


def video(vid, src, start, dur, ms, rate):
    return (f'<video id="{vid}" class="clip" src="assets/clips/{src}" data-start="{start:.3f}" data-duration="{dur:.3f}" '
            f'data-media-start="{ms:.3f}" data-playback-rate="{rate}" muted playsinline></video>')


def callout(cid, start, dur, x, y, bw, bh, label, size, above=True):
    lab_y = f"top:{-int(size * 2.4)}px" if above else f"top:{bh + 12}px"
    return (f'<div class="callout clip" data-layout-allow-overflow id="{cid}" data-start="{start:.3f}" data-duration="{dur:.3f}" style="left:{x}px;top:{y}px;width:{bw}px;height:{bh}px">'
            f'<div class="box" id="{cid}-box"></div><div class="lab" id="{cid}-lab" style="{lab_y};font-size:{size}px">{label}</div></div>')


def callout_js(cid, start, dur):
    return [f'tl.fromTo("#{cid}-box", {{opacity: 0, scale: 1.25}}, {{opacity: 1, scale: 1, duration: 0.35, ease: "expo.out"}}, {start:.3f});',
            f'tl.fromTo("#{cid}-lab", {{opacity: 0, y: 12}}, {{opacity: 1, y: 0, duration: 0.4, ease: "expo.out"}}, {start + 0.12:.3f});',
            f'tl.to(["#{cid}-box", "#{cid}-lab"], {{opacity: 0, duration: 0.2, ease: "power2.in"}}, {start + dur - 0.22:.3f});']


def cam_to(cam, at, s, cx, cy, dur=0.9, ease="power2.inOut"):
    """Frame source point (cx, cy) at the window's centre with zoom s (clamped to the frame)."""
    x = 960 - cx * s
    y = 540 - cy * s
    x = min(0, max(1920 - 1920 * s, x))
    y = min(0, max(1080 - 1080 * s, y))
    return f'tl.to("#{cam}", {{x: {x:.1f}, y: {y:.1f}, scale: {s}, duration: {dur}, ease: "{ease}"}}, {at:.3f});'


def build_demoA():
    base = SCENES[2][1]
    S3, S4, S5 = 0.0, 9.5, 21.9  # local starts
    css = WIN_CSS
    cams = []
    # S3 onboarding (media 3.6 -> 20.2 at 1.75x)
    cams.append(('dA-c3', video("dA-v3", "onboarding.mp4", S3, 9.5, 3.6, 1.75), ""))
    # S4 live URL setup (media 0 -> 19.84 at 1.6x)
    cams.append(('dA-c4', video("dA-v4", "url.mp4", S4, 12.4, 0.0, 1.6), ""))
    # S5 live run: A wide at 2.75x, B real time with punch-ins, D a minute later
    A, B, D = S5, S5 + 6.4, S5 + 14.0
    ov_b = (callout("dA-k1", B + 0.9, 4.0, 636, 1022, 232, 46, "Priya, at <b>200% zoom</b>", 30)
            + callout("dA-k2", B + 1.3, 3.6, 1476, 988, 330, 80, "<b>Completed</b>", 30))
    ov_c = callout("dA-k3", B + 5.1, 2.5, 402, 786, 460, 128, "Maya: <b>no Add to cart button</b>", 22)
    ov_d = callout("dA-k4", D + 0.5, 2.3, 402, 786, 460, 112, "Maya <b>gives up</b>", 22)
    cams.append(('dA-c5a', video("dA-v5a", "url.mp4", A, 6.4, 20.0, 2.75), ""))
    cams.append(('dA-c5b', video("dA-v5b", "url.mp4", B, 7.6, 38.0, 1), ov_b + ov_c))
    cams.append(('dA-c5d', video("dA-v5d", "url.mp4", D, 2.8, 94.3, 1), ov_d))
    camhtml = "\n".join(f'        <div class="cam" id="{c}" data-layout-allow-overflow>{v}{o}</div>' for c, v, o in cams)
    body = f"""{chapter("dA-ch1", 1, "Onboarding")}
{chapter("dA-ch2", 2, "Test a live website")}
    <div class="win" id="dA-win"><div class="fit">
{camhtml}
      </div><div class="dip" id="dA-dip"></div></div>"""
    js = [
        # window enters from the title's zoom-through
        'tl.fromTo("#dA-win", {opacity: 0, scale: 1.1}, {opacity: 1, scale: 1, duration: 0.6, ease: "power3.out"}, 0);',
        'tl.fromTo("#dA-ch1", {opacity: 0, x: -30}, {opacity: 1, x: 0, duration: 0.6, ease: "expo.out"}, 0.35);',
        'tl.set("#dA-ch2", {opacity: 0}, 0);',
        # S3: slow push
        'tl.fromTo("#dA-c3", {scale: 1, x: 0, y: 0}, {scale: 1.06, x: -58, y: -20, duration: 9.5, ease: "none"}, 0);',
        # S4: whip in from the right, chapter swap
        f'tl.fromTo("#dA-c4", {{x: 260, opacity: 0.3}}, {{x: 0, opacity: 1, duration: 0.45, ease: "expo.out"}}, {S4:.3f});',
        f'tl.to("#dA-ch1", {{opacity: 0, x: -20, duration: 0.2, ease: "power2.in"}}, {S4 - 0.1:.3f});',
        f'tl.fromTo("#dA-ch2", {{opacity: 0, x: -30}}, {{opacity: 1, x: 0, duration: 0.6, ease: "expo.out"}}, {S4 + 0.15:.3f});',
        cam_to("dA-c4", S4 + 1.0, 1.32, 1015, 650, 1.1),
        cam_to("dA-c4", S4 + 8.2, 1.0, 960, 540, 1.0),
        # S5 match cut on the Start click: new screen arrives slightly large and settles
        f'tl.fromTo("#dA-c5a", {{scale: 1.04, x: -38, y: -22}}, {{scale: 1, x: 0, y: 0, duration: 0.5, ease: "power3.out"}}, {A:.3f});',
        f'tl.set("#dA-c5b", {{x: 0, y: 0, scale: 1}}, {B - 0.01:.3f});',
        cam_to("dA-c5b", B + 0.1, 1.4, 1120, 694, 0.9),
        cam_to("dA-c5b", B + 4.9, 1.9, 630, 790, 0.8),
        # D: dip cut a minute later
        f'tl.to("#dA-dip", {{opacity: 0.45, duration: 0.1, ease: "none"}}, {D - 0.1:.3f});',
        f'tl.set("#dA-dip", {{opacity: 0}}, {D:.3f});',
        f'tl.set("#dA-c5d", {{x: -237, y: -961, scale: 1.9}}, {D - 0.05:.3f});',
        # exit
        'tl.to(["#dA-win", "#dA-ch2"], {opacity: 0, y: -40, duration: 0.4, ease: "power3.in"}, 38.25);',
    ]
    for cid, st, du in (("dA-k1", B + 0.9, 4.0), ("dA-k2", B + 1.3, 3.6), ("dA-k3", B + 5.1, 2.5), ("dA-k4", D + 0.5, 2.3)):
        js += callout_js(cid, st, du)
    sfx = [(base + S4 + 1.37, "ui/mouseclick1", 0.45), (base + S4 + 2.3, "ui/mouseclick1", 0.4),
           (base + S4 + 12.06, "ui/mouseclick1", 0.5), (base + S4, "casino/card-slide-5", 0.3),
           (base + B + 0.1, "ui/rollover2", 0.35), (base + B + 4.9, "ui/rollover4", 0.35), (base + 38.2, "casino/card-slide-7", 0.4)]
    return scene("demoA", 38.7, css, body, "\n".join("      " + s for s in js)), [(round(a, 3), b, c) for a, b, c in sfx]


# ======================================================================= graph
def build_graph():
    base = SCENES[3][1]
    NW, GAP, X0, Y0, NH = 236, 52, 118, 392, 188
    nodes = [("Orchestrator", "plan, collect"), ("Persona agents", "observe, think, act"), ("Auditor", "axe-core + custom checks"),
             ("UX analyst", "group, prioritise, explain"), ("Reviewer", "grounding check"), ("Reporter", "health score, report")]
    css = f"""
    .ttl {{ position: absolute; left: 0; top: 96px; width: 1920px; text-align: center; font-size: 76px; font-weight: 650; font-stretch: 82%; letter-spacing: -0.015em; }}
    .sub {{ position: absolute; left: 0; top: 196px; width: 1920px; text-align: center; font-size: 30px; color: #C9D0F2; }}
    .frame {{ position: absolute; left: 88px; top: 330px; width: 1744px; height: 410px; border: 2px dashed rgba(215,241,44,.55); border-radius: 26px; }}
    .fchip {{ position: absolute; left: 140px; top: 308px; padding: 4px 16px; border-radius: 999px; background: {LIME}; color: {NAVY}; font-size: 28px; font-weight: 700; }}
    .node {{ position: absolute; z-index: 2; top: {Y0}px; width: {NW}px; height: {NH}px; border-radius: 20px; background: #16288A;
             border: 2px solid rgba(255,255,255,.2); padding: 20px 18px; }}
    .node .nt {{ font-size: 32px; font-weight: 650; font-stretch: 86%; line-height: 1.1; }}
    .node .ns {{ margin-top: 10px; font-size: 28px; font-stretch: 86%; color: #BFC7EE; line-height: 1.1; }}
    .node .dot {{ position: absolute; right: 16px; top: 18px; width: 16px; height: 16px; border-radius: 50%; background: rgba(255,255,255,.25); }}
    .glow {{ position: absolute; inset: -2px; border-radius: 20px; border: 3px solid {LIME}; box-shadow: 0 0 34px rgba(215,241,44,.55); opacity: 0; }}
    .elab {{ position: absolute; top: 438px; width: {GAP + 64}px; text-align: center; font-size: 22px; font-stretch: 85%; font-weight: 650; color: {LIME}; }}
    .mini {{ position: absolute; width: 34px; height: 34px; border-radius: 50%; overflow: hidden; border: 2px solid #fff; }}
    .mini img {{ width: 34px; height: 34px; object-fit: cover; display: block; }}
    .loopl {{ position: absolute; top: 668px; font-size: 28px; font-weight: 650; color: {LIME}; white-space: nowrap; }}
    .chips {{ position: absolute; left: 0; top: 790px; width: 1920px; display: flex; justify-content: center; gap: 16px; }}
    .chip {{ padding: 8px 20px; border-radius: 999px; border: 1.5px solid rgba(255,255,255,.3); font-size: 28px; font-stretch: 88%; color: #E6E9FA; }}
    svg.edges {{ position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; overflow: visible; }}
    """
    nh = []
    ycen = Y0 + NH / 2
    edges = []
    labels = ["Send ×6", "pages", "signals", "drafts", "approved"]
    for i, (t, s) in enumerate(nodes):
        x = X0 + i * (NW + GAP)
        nh.append(f'    <div class="node" id="gr-n{i}" style="left:{x}px"><div class="glow" id="gr-g{i}"></div><div class="dot" id="gr-d{i}"></div><div class="nt">{t}</div><div class="ns">{s}</div></div>')
        if i < 5:
            x1, x2 = x + NW + 6, x + NW + GAP - 6
            edges.append(f'<path id="gr-e{i}" d="M{x1} {ycen} L{x2 - 4} {ycen}" stroke="#fff" stroke-width="3" fill="none" marker-end="url(#gr-ar)" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1"/>')
    # reviewer -> analyst retry loop (below the nodes)
    xr = X0 + 4 * (NW + GAP) + NW / 2
    xa = X0 + 3 * (NW + GAP) + NW / 2
    yb = Y0 + NH + 6
    loop = (f'<path id="gr-loop" d="M{xr} {yb} C{xr} {yb + 70}, {xa} {yb + 70}, {xa} {yb + 8}" stroke="{LIME}" stroke-width="3" fill="none" '
            f'stroke-dasharray="10 9" marker-end="url(#gr-arl)" opacity="0"/>')
    svg = f"""    <svg class="edges" viewBox="0 0 1920 1080"><defs>
      <marker id="gr-ar" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="#fff"/></marker>
      <marker id="gr-arl" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="{LIME}"/></marker></defs>
      {''.join(edges)}{loop}</svg>"""
    px = X0 + (NW + GAP)
    minis = "".join(f'<div class="mini" id="gr-m{i}" style="left:{X0 + NW / 2 - 17}px;top:{Y0 + NH + 14}px"><img src="assets/img/personas/{p[0]}.jpg" alt=""></div>' for i, p in enumerate(PERSONAS))
    chips = "".join(f'<div class="chip" id="gr-t{i}">{c}</div>' for i, c in enumerate(["LangGraph StateGraph", "LangChain ChatOpenAI", "OpenAI or Gemini", "Playwright + Chromium", "axe-core 4.10", "FastAPI"]))
    body = f"""    <div class="ttl" id="gr-ttl">Six agents. One LangGraph.</div>
    <div class="sub" id="gr-sub">Parallel persona branches, an accessibility audit, and a reviewer that sends weak explanations back</div>
    <div class="frame" id="gr-frame"></div><div class="fchip" id="gr-fchip">LangGraph StateGraph</div>
{svg}
{chr(10).join(nh)}
    {minis}
    <div class="loopl" id="gr-ll" style="left:{(xa + xr) / 2 - 92}px">retry with notes</div>
    <div class="chips" id="gr-chips">{chips}</div>
    <div id="gr-pkw" style="position:absolute;left:0;top:0;width:1920px;height:1080px;opacity:0" data-layout-ignore><div id="gr-pk" style="position:absolute;left:0;top:{ycen - 7}px;width:14px;height:14px;border-radius:50%;background:{LIME};box-shadow:0 0 16px 4px rgba(215,241,44,.7)"></div></div>
    <div class="loopl" id="gr-sl" style="left:{X0 + NW / 2 + 20}px;top:{Y0 + NH + 60}px">Send, one branch per persona</div>"""
    t = lambda i: round(w("s06", i) - base, 3)  # noqa: E731
    hi = [t(13), t(20) + 0.2, t(22), t(29), t(37), t(46)]
    js = [
        'tl.fromTo("#gr-ttl", {opacity: 0, filter: "blur(10px)"}, {opacity: 1, filter: "blur(0px)", duration: 0.3, ease: "power4.out"}, 0.15);',
        'tl.fromTo("#gr-sub", {opacity: 0}, {opacity: 1, duration: 0.5, ease: "power2.out"}, 0.6);',
        'tl.fromTo(["#gr-frame", "#gr-fchip"], {opacity: 0}, {opacity: 1, duration: 0.6, ease: "power2.out"}, 0.8);',
    ]
    for i in range(6):
        js.append(f'tl.fromTo("#gr-n{i}", {{opacity: 0, y: 40}}, {{opacity: 1, y: 0, duration: 0.6, ease: "expo.out"}}, {0.9 + i * 0.09:.3f});')
    for i in range(5):
        js.append(f'tl.fromTo("#gr-e{i}", {{strokeDashoffset: 1, opacity: 0}}, {{strokeDashoffset: 0, opacity: 1, duration: 0.35, ease: "power2.out"}}, {1.5 + i * 0.12:.3f});')
    for i in range(6):
        js.append(f'tl.fromTo("#gr-t{i}", {{opacity: 0, y: 16}}, {{opacity: 1, y: 0, duration: 0.5, ease: "expo.out"}}, {2.2 + i * 0.07:.3f});')
    # highlights as the narration names each agent; earlier ones stay marked done
    for i, at in enumerate(hi):
        js.append(f'tl.fromTo("#gr-g{i}", {{opacity: 0}}, {{opacity: 1, duration: 0.3, ease: "power2.out"}}, {at:.3f});')
        js.append(f'tl.fromTo("#gr-n{i}", {{scale: 1}}, {{scale: 1.05, duration: 0.4, ease: "power3.out"}}, {at:.3f});')
        js.append(f'tl.to("#gr-d{i}", {{backgroundColor: "{LIME}", duration: 0.2}}, {at:.3f});')
        nxt = hi[i + 1] if i < 5 else 20.4
        js.append(f'tl.to("#gr-g{i}", {{opacity: 0, duration: 0.3}}, {nxt:.3f});')
        js.append(f'tl.to("#gr-n{i}", {{scale: 1, duration: 0.4, ease: "power2.out"}}, {nxt:.3f});')
    # Send fan-out: six portraits fly from the orchestrator into the persona node
    fan = t(14)
    for i in range(6):
        tx = px + 14 + i * 31 - (X0 + NW / 2 - 17)
        js.append(f'tl.fromTo("#gr-m{i}", {{opacity: 0, x: 0, y: 0, scale: 0.4}}, {{opacity: 1, x: {tx:.1f}, y: 0, scale: 1, duration: 0.75, ease: "power3.inOut"}}, {fan + i * 0.09:.3f});')
    js.append(f'tl.set(["#gr-m0","#gr-m1","#gr-m2","#gr-m3","#gr-m4","#gr-m5"], {{opacity: 0}}, 0);')
    js.append(f'tl.fromTo("#gr-sl", {{opacity: 0, y: 10}}, {{opacity: 1, y: 0, duration: 0.4, ease: "expo.out"}}, {fan + 0.6:.3f});')
    js.sort(key=lambda s: 0 if s.startswith("tl.set") else 1)
    # reviewer loop
    rl = hi[4] + 1.0
    js.append(f'tl.fromTo("#gr-loop", {{opacity: 0, strokeDashoffset: 0}}, {{opacity: 1, strokeDashoffset: -76, duration: 2.4, ease: "none"}}, {rl:.3f});')
    js.append(f'tl.fromTo("#gr-ll", {{opacity: 0, y: 10}}, {{opacity: 1, y: 0, duration: 0.4, ease: "expo.out"}}, {rl + 0.2:.3f});')
    # a lime packet keeps travelling the pipeline (no dead holds)
    js.append(f'tl.fromTo("#gr-pk", {{x: {X0 + NW - 6}}}, {{x: {X0 + 5 * (NW + GAP) - 6}, duration: 2.6, ease: "none", repeat: 4, repeatDelay: 0.4}}, 3.2);')
    js.append('tl.fromTo("#gr-pkw", {opacity: 0}, {opacity: 1, duration: 0.2}, 3.2);')
    js.append('tl.to("#gr-pkw", {opacity: 0, duration: 0.2}, 17.6);')
    js.append('tl.fromTo("#gr-frame", {scale: 1}, {scale: 1.008, duration: 18, ease: "sine.inOut"}, 2.0);')
    # exit
    js.append('tl.to("#root > *", {opacity: 0, duration: 0.35, ease: "power2.in"}, 20.6);')
    sfx = [(round(base + at, 3), "interface/select_008", 0.3) for at in hi]
    sfx += [(round(base + fan, 3), "casino/card-slide-5", 0.3), (round(base + 20.6, 3), "casino/card-slide-1", 0.35)]
    return scene("graph", 21.0, css, body, "\n".join("      " + s for s in js)), sfx


# ======================================================================= demoB
def build_demoB():
    base = SCENES[4][1]
    S7, S8, S9, S10 = 0.0, 15.0, 28.0, 33.4
    css = WIN_CSS
    c7 = (callout("dB-k1", S7 + 6.6, 2.6, 1088, 506, 156, 50, "Add to basket: <b>1.6:1 contrast</b>", 23)
          + callout("dB-k2", S7 + 10.0, 4.6, 1122, 410, 598, 82, "Not a real button: <b>keyboard can't reach it</b>", 26))
    cams = [
        ("dB-c7", video("dB-v7", "demo.mp4", S7, 15.0, 0.0, 1.15), c7),
        ("dB-c8", video("dB-v8", "results.mp4", S8, 13.0, 0.0, 1.42), ""),
        ("dB-c9", video("dB-v9", "replay.mp4", S9, 5.4, 3.4, 1.68), ""),
        ("dB-c10a", video("dB-v10a", "compare.mp4", S10, 5.6, 0.0, 1.25), ""),
        ("dB-c10b", video("dB-v10b", "export.mp4", S10 + 5.6, 2.7, 0.75, 1.5), ""),
        ("dB-c10c", video("dB-v10c", "report.mp4", S10 + 8.3, 2.1, 0.8, 2.3), ""),
    ]
    camhtml = "\n".join(f'        <div class="cam" id="{c}" data-layout-allow-overflow>{v}{o}</div>' for c, v, o in cams)
    body = f"""{chapter("dB-ch3", 3, "Demo app with planted problems")}
{chapter("dB-ch4", 4, "The output")}
    <div class="win" id="dB-win"><div class="fit">
{camhtml}
      </div><div class="dip" id="dB-dip"></div></div>"""
    js = [
        'tl.set("#dB-ch4", {opacity: 0}, 0);',
        'tl.fromTo("#dB-win", {opacity: 0, y: 60, scale: 0.96}, {opacity: 1, y: 0, scale: 1, duration: 0.7, ease: "expo.out"}, 0);',
        'tl.fromTo("#dB-ch3", {opacity: 0, x: -30}, {opacity: 1, x: 0, duration: 0.6, ease: "expo.out"}, 0.3);',
        cam_to("dB-c7", S7 + 5.3, 1.6, 1166, 528, 0.9),
        cam_to("dB-c7", S7 + 9.5, 1.32, 1420, 452, 0.7),
        # S8: chapter swap and slide up into the results
        f'tl.to("#dB-ch3", {{opacity: 0, x: -20, duration: 0.2, ease: "power2.in"}}, {S8 - 0.15:.3f});',
        f'tl.fromTo("#dB-ch4", {{opacity: 0, x: -30}}, {{opacity: 1, x: 0, duration: 0.6, ease: "expo.out"}}, {S8 + 0.1:.3f});',
        f'tl.fromTo("#dB-c8", {{y: 140, opacity: 0.4}}, {{y: 0, opacity: 1, duration: 0.55, ease: "expo.out"}}, {S8:.3f});',
        cam_to("dB-c8", S8 + 1.0, 1.06, 960, 480, 2.5),
        cam_to("dB-c8", S8 + 9.6, 1.1, 960, 600, 1.6),
        # S9 replay: whip from the left
        f'tl.fromTo("#dB-c9", {{x: -240, opacity: 0.3}}, {{x: 0, opacity: 1, duration: 0.45, ease: "expo.out"}}, {S9:.3f});',
        f'tl.fromTo("#dB-c9", {{scale: 1}}, {{scale: 1.05, duration: 4.9, ease: "none"}}, {S9 + 0.45:.3f});',
        # S10 compare, export, report
        f'tl.fromTo("#dB-c10a", {{x: 240, opacity: 0.3}}, {{x: 0, opacity: 1, duration: 0.45, ease: "expo.out"}}, {S10:.3f});',
        cam_to("dB-c10a", S10 + 0.8, 1.22, 1010, 470, 1.4),
        f'tl.to("#dB-dip", {{opacity: 0.4, duration: 0.1}}, {S10 + 5.5:.3f});',
        f'tl.set("#dB-dip", {{opacity: 0}}, {S10 + 5.6:.3f});',
        f'tl.set("#dB-c10b", {{x: 0, y: 0, scale: 1.04}}, {S10 + 5.59:.3f});',
        f'tl.to("#dB-c10b", {{scale: 1, duration: 0.5, ease: "power3.out"}}, {S10 + 5.6:.3f});',
        cam_to("dB-c10b", S10 + 6.5, 1.5, 1500, 380, 0.8),
        f'tl.fromTo("#dB-c10c", {{y: 120, opacity: 0.4}}, {{y: 0, opacity: 1, duration: 0.5, ease: "expo.out"}}, {S10 + 8.3:.3f});',
        'tl.to(["#dB-win", "#dB-ch4"], {opacity: 0, scale: 0.94, duration: 0.45, ease: "power3.in"}, 43.3);',
    ]
    for cid, st, du in (("dB-k1", S7 + 6.6, 2.6), ("dB-k2", S7 + 10.0, 4.6)):
        js += callout_js(cid, st, du)
    sfx = [(base + 4.5, "ui/mouseclick1", 0.4), (base + 8.2, "ui/mouseclick1", 0.45), (base + S8, "casino/card-slide-3", 0.35),
           (base + S8 + 9.15, "ui/mouseclick1", 0.4), (base + S9, "casino/card-slide-5", 0.35), (base + S9 + 1.67, "ui/mouseclick1", 0.35),
           (base + S9 + 3.45, "ui/mouseclick1", 0.35), (base + S10, "casino/card-slide-7", 0.35), (base + S10 + 6.6, "ui/mouseclick1", 0.4),
           (base + S10 + 8.3, "casino/card-slide-1", 0.3)]
    return scene("demoB", 43.8, css, body, "\n".join("      " + s for s in js)), [(round(a, 3), b, c) for a, b, c in sfx]


# ======================================================================= close
def build_close():
    base = SCENES[5][1]
    css = lockup_css("cl") + f"""
    .tag {{ position: absolute; left: 0; top: 520px; width: 1920px; text-align: center; font-size: 54px; font-weight: 600; font-stretch: 85%; }}
    .team {{ position: absolute; left: 260px; top: 300px; width: 1400px; height: 500px; border-radius: 30px; background: #fff; color: {INK}; }}
    .team .tn {{ position: absolute; left: 70px; top: 54px; font-size: 64px; font-weight: 700; font-stretch: 84%; letter-spacing: -0.01em; color: {NAVY}; }}
    .team .tm {{ position: absolute; left: 72px; top: 136px; font-size: 30px; color: #4A5578; }}
    .team .hr {{ position: absolute; left: 70px; top: 196px; width: 1260px; height: 2px; background: #E4E7F0; }}
    .mem {{ position: absolute; top: 236px; width: 600px; }}
    .mem .nm {{ font-size: 46px; font-weight: 650; font-stretch: 86%; color: {INK}; }}
    .mem .rl {{ display: inline-block; margin-top: 12px; padding: 6px 16px; border-radius: 999px; background: {LIME}; color: {NAVY}; font-size: 28px; font-weight: 700; }}
    .mem .em {{ margin-top: 22px; font-size: 30px; color: {PRIMARY}; font-weight: 600; }}
    .brandrow {{ position: absolute; left: 0; top: 852px; width: 1920px; display: flex; justify-content: center; align-items: center; gap: 40px; }}
    .brandrow .hx {{ height: 32px; }}
    .brandrow .mvw {{ height: 92px; padding: 10px 22px; border-radius: 18px; background: #fff; display: flex; align-items: center; }}
    .brandrow .mvw img {{ height: 72px; }}
    """
    body = f"""{lockup_html("cl")}
    <div class="tag" id="cl-tag">Every user, tested first.</div>
    <div class="team" id="cl-team">
      <div class="tn">Team Novanerds</div>
      <div class="tm">Chennai, Hexaware Mavericks Gen AI Designathon, ticket TM-728428</div>
      <div class="hr"></div>
      <div class="mem" id="cl-m1" style="left:70px"><div class="nm">Kaviya K</div><div class="rl">Team lead</div><div class="em">2000147342@hexaware.com</div></div>
      <div class="mem" id="cl-m2" style="left:730px"><div class="nm">Shree Lekha M</div><div class="rl">Team member</div><div class="em">2000147336@hexaware.com</div></div>
    </div>
    <div class="brandrow" id="cl-brand"><img class="hx" src="assets/img/brand/hexaware-white.svg" alt="Hexaware"><div class="mvw"><img src="assets/img/brand/mavericks.png" alt="Mavericks, Rise and Shine"></div></div>"""
    team_at = round(w("s11", 7) - base, 3)
    js = ['tl.fromTo("#cl-bot", {opacity: 0, scale: 0.6, rotation: -25}, {opacity: 1, scale: 1, rotation: 0, duration: 0.8, ease: "elastic.out(1, 0.75)"}, 0.2);']
    for i in range(12):
        js.append(f'tl.fromTo("#cl-l{i}", {{opacity: 0, y: 18, filter: "blur(6px)"}}, {{opacity: 1, y: 0, filter: "blur(0px)", duration: 0.22, ease: "power4.out"}}, {0.35 + i * 0.045:.3f});')
    js += [
        'tl.fromTo("#cl-ai", {opacity: 0, scale: 1.6, filter: "blur(10px)"}, {opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.35, ease: "expo.out"}, 0.95);',
        'tl.fromTo("#cl-sweep", {backgroundPosition: "100% 0"}, {backgroundPosition: "0% 0", duration: 1.1, ease: "power2.inOut", repeat: 1, repeatDelay: 8.0}, 1.3);',
        'tl.fromTo("#cl-tag", {opacity: 0, filter: "blur(8px)"}, {opacity: 1, filter: "blur(0px)", duration: 0.25, ease: "power4.out"}, 1.9);',
        # lockup rises and shrinks; the team card arrives
        f'tl.to("#cl-lock", {{y: -230, scale: 0.6, duration: 0.8, ease: "power3.inOut"}}, {team_at - 0.4:.3f});',
        f'tl.to("#cl-tag", {{opacity: 0, y: -40, duration: 0.35, ease: "power2.in"}}, {team_at - 0.4:.3f});',
        f'tl.fromTo("#cl-team", {{opacity: 0, y: 80, scale: 0.97}}, {{opacity: 1, y: 0, scale: 1, duration: 0.8, ease: "expo.out"}}, {team_at:.3f});',
        f'tl.fromTo("#cl-m1", {{opacity: 0, x: -30}}, {{opacity: 1, x: 0, duration: 0.6, ease: "expo.out"}}, {team_at + 0.45:.3f});',
        f'tl.fromTo("#cl-m2", {{opacity: 0, x: -30}}, {{opacity: 1, x: 0, duration: 0.6, ease: "expo.out"}}, {team_at + 0.75:.3f});',
        f'tl.fromTo("#cl-brand", {{opacity: 0, y: 30}}, {{opacity: 1, y: 0, duration: 0.7, ease: "expo.out"}}, {team_at + 1.1:.3f});',
        f'tl.to("#cl-team", {{scale: 1.025, duration: {13.6 - team_at - 0.8:.2f}, ease: "none"}}, {team_at + 0.8:.3f});',
        f'tl.fromTo("#cl-lock", {{x: 0}}, {{x: 14, duration: {13.6 - team_at:.2f}, ease: "none"}}, {team_at:.3f});',
        'tl.to("#root > *", {opacity: 0, duration: 1.2, ease: "power2.in"}, 13.6);',
    ]
    sfx = [(round(base + 0.3, 3), "impact/impactSoft_medium_003", 0.4), (round(base + team_at, 3), "impact/impactSoft_medium_001", 0.4)]
    return scene("close", 15.0, css, body, "\n".join("      " + s for s in js)), sfx


# ======================================================================= captions
CAPS = {
    "s01": [("Every day, someone gives up on a website.", 0), ("An older man at 150% zoom.", 8), ("A woman with low vision.", 15), ("Someone who can only use a keyboard.", 20)],
    "s02": [("PersonaTrace AI sends them in first,", 0), ("before your customers ever arrive.", 7), ("Built by Team Novanerds,", 12), ("for the Hexaware Mavericks Designathon.", 17)],
    "s03": [("It starts with a short walkthrough.", 0), ("How the six agents share the work,", 6), ("and the six personas, each with real abilities, limits and patience.", 13)],
    "s04": [("Paste any live URL.", 0), ("Describe the goal the way you'd brief a participant,", 4), ("and what success looks like.", 13), ("Here: find a claw hammer on a real public store,", 18), ("and add it to the cart.", 28)],
    "s05": [("Every persona gets its own real browser,", 0), ("with their own zoom and input,", 7), ("and thinks aloud as they go.", 13), ("Priya, at 200% zoom, gets the hammer into her cart.", 19), ("Maya keeps landing on pages with no Add to cart button,", 29), ("and gives up.", 40)],
    "s06": [("Behind the screen, six AI agents work together as one LangGraph.", 0), ("The orchestrator fans out a branch for every persona.", 12), ("The auditor checks each page for accessibility.", 21), ("The UX analyst turns signals into prioritised findings.", 28), ("A reviewer checks every explanation against the evidence,", 36), ("and the reporter publishes.", 44)],
    "s07": [("For a controlled test, PersonaTrace ships demo apps with planted problems.", 0), ("In Larder & Co., the Add to basket button is almost invisible,", 12), ("and “Proceed to fulfilment” is jargon,", 24), ("on a button a keyboard can't even reach.", 30)],
    "s08": [("Then the result.", 0), ("Journey tracks show exactly where each person gave up.", 3), ("Findings are grouped by root cause and ranked from P0 to P3,", 12), ("with the evidence, and each persona's own words.", 24)],
    "s09": [("Replay any step:", 0), ("the screen they saw, what they clicked, and what they were thinking.", 3)],
    "s10": [("Fix the problems, test version two, and compare.", 0), ("From nobody getting through, to all six.", 8), ("Then export the report, or send the findings to Jira.", 15)],
    "s11": [("PersonaTrace AI. Every user, tested first.", 0), ("From Team Novanerds: Kaviya K and Shree Lekha M.", 7)],
}


def build_caps():
    groups = []
    for sid, phrases in CAPS.items():
        ws = WORDS[sid]
        for k, (text, wi) in enumerate(phrases):
            st = VO[sid] + ws[wi]["start"] - 0.05
            en = VO[sid] + (ws[phrases[k + 1][1]]["start"] - 0.08 if k + 1 < len(phrases) else ws[-1]["end"] + 0.35)
            groups.append((round(st, 3), round(en - st, 3), text))
    css = """
    .cap { position: absolute; left: 160px; top: 996px; width: 1600px; height: 64px; display: flex; justify-content: center; align-items: center; }
    .cap span { font-size: 34px; font-weight: 550; color: #fff; text-shadow: 0 2px 10px rgba(0,0,20,.6); white-space: nowrap; }
    """
    body = "\n".join(f'    <div class="cap clip" id="cp-{i}" data-start="{st:.3f}" data-duration="{du:.3f}" data-layout-allow-caption-zone><span id="cp-{i}t">{t}</span></div>'
                     for i, (st, du, t) in enumerate(groups))
    js = [f'tl.fromTo("#cp-{i}t", {{opacity: 0}}, {{opacity: 1, duration: 0.12, ease: "power2.out"}}, {st:.3f});' for i, (st, du, t) in enumerate(groups)]
    return scene("caps", TOTAL, css, body, "\n".join("      " + s for s in js))


# ======================================================================= root
def sfx_len(f):
    import subprocess
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(COMP / "assets" / "sfx" / f"{f}.ogg")], capture_output=True, text=True).stdout
    return float(out.strip())


def build_root(sfx):
    aud = json.load(open(ROOT / "work" / "bed-audio.json"))
    frames = aud["frames"]
    rms = [f["rms"] for f in frames]
    lo, hi = min(rms), max(rms)
    glow = []
    t = 0.0
    while t < TOTAL:
        i = min(int(t * aud["fps"]), len(rms) - 1)
        win = rms[i:i + int(aud["fps"] * 0.5)] or [rms[i]]
        v = (sum(win) / len(win) - lo) / (hi - lo + 1e-9)
        glow.append(f'tl.to("#glow", {{opacity: {0.42 + 0.42 * v:.3f}, duration: 0.5, ease: "sine.inOut"}}, {t:.2f});')
        t += 0.5
    music_auto = json.dumps({"version": 1, "lanes": [{"target": "volume", "points": [
        {"t": 0, "v": 0.3}, {"t": 0.45, "v": 0.14}, {"t": 132.6, "v": 0.14}, {"t": 133.8, "v": 0.32}, {"t": 137.0, "v": 0.32}, {"t": 140.0, "v": 0.0}]}]})
    hosts = "\n".join(
        f'      <div id="{cid}" data-composition-id="{cid}" data-composition-src="compositions/{cid}.html" data-start="{st}" data-duration="{du}" '
        f'data-track-index="1" data-track-kind="graphics" data-width="1920" data-height="1080" style="z-index:2"></div>'
        for cid, st, du in SCENES)
    vos = "\n".join(f'      <audio id="vo-{sid}" class="clip" src="assets/vo/{sid}.wav" data-start="{st}" data-duration="{vo_dur(sid):.3f}" data-track-index="11" data-volume="1"></audio>'
                    for sid, st in VO.items())
    # SFX: one lane, a second only where two overlap
    sfx = sorted(sfx)
    lanes_end = []
    tags = []
    for i, (st, f, vol) in enumerate(sfx):
        lane = next((k for k, e in enumerate(lanes_end) if e <= st), None)
        if lane is None:
            lanes_end.append(0)
            lane = len(lanes_end) - 1
        d = sfx_len(f)
        lanes_end[lane] = st + d + 0.05
        tags.append(f'      <audio id="sfx-{i}" class="clip" src="assets/sfx/{f}.ogg" data-start="{st:.3f}" data-duration="{d:.3f}" data-track-index="{12 + lane}" data-volume="{vol}"></audio>')
    html = f"""<!doctype html>
<html lang="en" data-composition-variables='[{{"id":"color-ground","type":"color","label":"Background","default":"{NAVY}"}},{{"id":"color-accent","type":"color","label":"Accent","default":"{LIME}"}},{{"id":"color-glow","type":"color","label":"Glow","default":"{BLUE}"}}]'>
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <title>PersonaTrace AI: Team Novanerds</title>
    <script src="assets/vendor/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: 1920px; height: 1080px; overflow: hidden; background: {NAVY}; }}
      #root {{ position: relative; width: 1920px; height: 1080px; overflow: hidden; }}
      #stage {{ position: absolute; inset: 0; z-index: 0; background: radial-gradient(ellipse 90% 80% at 50% 42%, #10237f 0%, {NAVY} 55%, #050c3a 100%); }}
      #glow {{ position: absolute; z-index: 1; left: 160px; top: -120px; width: 1600px; height: 1000px; background: radial-gradient(closest-side, rgba(13,42,242,.55), rgba(13,42,242,0)); opacity: .5; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1920" data-height="1080">
      <div id="stage" data-layout-ignore></div><div id="glow" data-layout-ignore></div>
{hosts}
      <div id="caps" data-composition-id="caps" data-composition-src="compositions/caps.html" data-start="0" data-duration="{TOTAL}" data-track-index="2" data-track-kind="captions" data-width="1920" data-height="1080" style="z-index:5"></div>
      <audio id="music" class="clip" src="assets/music/bed.mp3" data-start="0" data-duration="{TOTAL}" data-track-index="10" data-volume="1" data-automation='{music_auto}'></audio>
{vos}
{chr(10).join(tags)}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      // audio-reactive: the stage glow breathes with the music bed's RMS (pre-extracted, build-time)
      {chr(10).join("      " + g for g in glow).lstrip()}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""
    (COMP / "index.html").write_text(html)


if __name__ == "__main__":
    all_sfx = []
    for name, fn in (("hook", build_hook), ("title", build_title), ("demoA", build_demoA), ("graph", build_graph),
                     ("demoB", build_demoB), ("close", build_close)):
        html, sfx = fn()
        (COMP / "compositions" / f"{name}.html").write_text(html)
        all_sfx += sfx
    (COMP / "compositions" / "caps.html").write_text(build_caps())
    build_root(all_sfx)
    print("built", len(all_sfx), "sfx")
