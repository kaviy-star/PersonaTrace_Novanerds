# Hyperframes Composition Brief: PersonaTrace AI

## Objective
Create the narrated end-to-end submission film for PersonaTrace AI (Hexaware Mavericks Gen AI Designathon, Team Novanerds).

## Output
- Composition directory: `brag-output/composition/`
- Rendered video: `brag-output/brag.mp4`
- Format: landscape — 1920x1080, 30 fps
- Duration: 140 s (explicit user request for an end-to-end demo; see brag-plan.md)

## Source Material
- Project root: the designathon repo (FastAPI app in `app/`, demo apps in `demo_apps/`, deck `PersonaTrace_Novanerds.pptx`)
- Primary files read: README.md, app/templates/*.html, app/static/css/app.css, app/personas.py, app/agents/run_graph.py, demo_apps/templates/larder/*
- Product name: PersonaTrace AI
- Tagline / strongest claim: "Every user, tested first."
- Key UI to show: live persona tiles with think-aloud; findings, journey tracks, replay, compare (recorded from the running app into `assets/clips/`)
- Copy that must appear verbatim:
  - Every user, tested first.
  - Persona limits from app/personas.py (150% zoom, 200% zoom, keyboard only, second language, in a hurry, first visit)
  - "Add to basket" 1.6:1 contrast; "Proceed to fulfilment"

## Creative Direction
- Tone preset: polished; direction: confident product keynote for a design jury
- Hook: "Every day, someone gives up on a website." with portraits landing on the narrated words
- Outro: wordmark, tagline, team card with contact details
- Avoid: generic SaaS language, abstract filler, invented metrics, redesigning the product UI

## Visual Identity
- Ground #0A1A66, glow #0D2AF2, accent #D7F12C, app primary #2952E3, ink #FFFFFF / #161A23
- Display: Instrument Sans (assets/fonts, condensed); quotes: Newsreader italic; wordmark: Orbitron
- References: Hexaware wordmark SVG and Mavericks badge (from the event template), PersonaTrace mark, persona photos (Unsplash License)

## Storyboard
See brag-plan.md. Scenes: 1 Hook 11.0 · 2 Title 10.5 · 3 Onboarding 9.5 · 4 Live URL 12.4 · 5 Live run 16.8 · 6 LangGraph 21.0 · 7 Demo store 15.0 · 8 Findings 13.0 · 9 Replay 5.4 · 10 Compare/export 10.4 · 11 Close 15.0

## Audio
- Role: warm bed + sparse accents; narration is the clock (one Kokoro af_heart WAV per scene in assets/vo/)
- Music: assets/music/bed.mp3 (happy-beats-business-moves-vol-1, CC BY 4.0, 120 BPM), ducked to ~0.13 under voice via data-automation
- Cue guidance: bundled preset (120.19 BPM); natural timing preferred, wordmark near a strong cue
- Audio-reactive: subtle stage-glow breathing from bed RMS (work/bed-audio.json, extracted with media-use's extract-audio-data.py)
- SFX: brag library (CC0 Kenney), copied into assets/sfx/: drops for portraits, card-slides for scene changes (rotated), one bell on the wordmark, mouseclick1 on real clicks, rollover/select ticks for graph nodes
- Captions: burned-in narration captions from whisper word timings (corrected spellings), for muted viewing and accessibility

## Hyperframes Instructions
Per brag step 3: hyperframes contract, format, motion, look; check is the gate; local render only; no telemetry (HYPERFRAMES_NO_TELEMETRY=1).
