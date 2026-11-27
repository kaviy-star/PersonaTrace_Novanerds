# Brag Plan: PersonaTrace AI

## What is this app?
An AI persona-based UX testing agent: six simulated people (an older adult at 150% zoom, a low-vision user at 200%, a keyboard-only user, a second-language reader, a hurried power user and a first-time visitor) each drive a real browser through your site, think aloud, and give up where real people would. Six LangGraph agents turn that into prioritised, evidence-backed findings.

## The angle
The designathon submission film: an end-to-end product demo, narrated. The people come first (real faces, real limits), then the product doing its job on a real public website, then a controlled demo store with planted problems, then the output a team acts on. Every UI moment is real footage recorded from the running app; nothing is mocked.

## Hook (first 2-3 seconds)
"Every day, someone gives up on a website." in large type on deep Hexaware navy, then the persona portraits arrive one by one as the narration names them (Harold at 150% zoom, Priya with low vision, Sam on a keyboard).

## Key moments (the middle)
- Onboarding: the five-step walkthrough (agents, personas).
- Typing a live URL (practicesoftwaretesting.com, a public test-automation practice store), the goal and success text, pressing Start.
- Live run: real persona browsers on the real site, think-aloud in each persona's voice; punch-in on Priya's "Product added to shopping cart" and on Maya's "I keep ending up back here... I give up."
- The six-agent LangGraph, drawn and animated: Send fan-out to persona branches, auditor, UX analyst, reviewer's retry loop, reporter.
- Larder & Co. demo store: the 1.6:1 "Add to basket" button and the "Proceed to fulfilment" div, called out on screen.
- Output: health score, journey tracks, P0 finding with evidence and quotes, Tomás's replay, v1 vs v2 compare (0 to 100), export menu and report.

## Outro / punchline
"PersonaTrace AI. Every user, tested first." Then the team card: Team Novanerds, Kaviya K (team lead) and Shree Lekha M with contact emails, Hexaware Mavericks branding, ticket TM-728428.

## User flow worth showing
Enter a live URL and goal -> watch six personas test it live -> review findings, replay, compare and export.

## Tone
- Preset: polished
- Creative direction: confident product keynote for a design jury; calm narration, crisp UI, a few cinematic beats (open, title, agent graph, close)
- Interpretation: long holds on real UI with slow camera push-ins, motion on cuts, restrained SFX, no gimmick text.

## Format: landscape — 1920x1080, 30 fps
## Duration: 140 seconds (explicit user request: an end-to-end demo from onboarding to output, with narration and a team card; this overrides the 15-25 s default)

## Visual identity (from the project)
- Ground: Hexaware deep navy #0A1A66 with an electric blue #0D2AF2 glow (the deck and Mavericks template)
- Accent: Mavericks lime #D7F12C
- App: PersonaTrace primary #2952E3, sidebar #1E2230, paper #F7F8FA
- Text: #FFFFFF on navy; #161A23 on light cards
- Display font: Instrument Sans (the app's own face, condensed 82% for headings)
- Voice/quote font: Newsreader italic (the app's think-aloud face)
- Wordmark: Orbitron (the deck's "PersonaTrace AI" pill)
- Strongest visual element: the live persona tiles thinking aloud; the persona portraits

## Share copy (draft)
PersonaTrace AI sends six real kinds of people through your site before your customers do: an older adult at 150% zoom, a low-vision user, a keyboard-only user and more, each in a real browser, thinking aloud. Built by Team Novanerds for the Hexaware Mavericks Designathon.

## Audio direction
- Role: warm bed under narration, sparse professional accents
- Music: happy-beats-business-moves-vol-1 (ende.app, CC BY 4.0), 120 BPM
- Music treatment: 0.30 for the first second, ducks to ~0.13 under the voice, lifts to 0.30 after the final line and fades out over the last 3 s
- Music cue guidance: preset cue file available (vol-1, 120.19 BPM); natural timing chosen over beat locks because the voice is the clock; the title wordmark lands near a strong cue at ~13.0 s
- Audio-reactive treatment: subtle; the navy stage's blue glow breathes with the bed's RMS (build-time modulation, no visualiser)
- SFX posture: sparse, motion-matched: soft drops as portraits land, a card-slide on scene changes (rotated takes), one bell on the wordmark, mouse clicks only on real on-screen clicks, soft ticks as graph nodes light
- Restraint rule: nothing over the voice louder than the bed; no stingers on every cut

## Voiceover script
(Kokoro af_heart, one file per scene, start of each scene + ~0.4 s)
1. Every day, someone gives up on a website. An older man at 150% zoom. A woman with low vision. Someone who can only use a keyboard.
2. PersonaTrace AI sends them in first, before your customers ever arrive. Built by Team Novanerds, for the Hexaware Mavericks Designathon.
3. It starts with a short walkthrough. How the six agents share the work, and the six personas, each with real abilities, limits, and patience.
4. Paste any live URL. Describe the goal the way you'd brief a participant, and what success looks like. Here: find a claw hammer on a real public store, and add it to the cart.
5. Every persona gets its own real browser, with their own zoom and input, and thinks aloud as they go. Priya, at 200% zoom, gets the hammer into her cart. Maya keeps landing on pages with no add to cart button, and gives up.
6. Behind the screen, six AI agents work together as one LangGraph. The orchestrator fans out a branch for every persona. The auditor checks each page for accessibility. The UX analyst turns signals into prioritised findings. A reviewer checks every explanation against the evidence, and the reporter publishes.
7. For a controlled test, PersonaTrace ships demo apps with planted problems. In Larder & Co, the add to basket button is almost invisible, and "proceed to fulfilment" is jargon, on a button a keyboard can't even reach.
8. Then the result. Journey tracks show exactly where each person gave up. Findings are grouped by root cause and ranked from P0 to P3, with the evidence, and each persona's own words.
9. Replay any step: the screen they saw, what they clicked, and what they were thinking.
10. Fix the problems, test version two, and compare. From nobody getting through, to all six. Then export the report, or send the findings to Jira.
11. PersonaTrace AI. Every user, tested first. From Team Novanerds: Kaviya K, and Shree Lekha M.

## Storyboard

### Scene 1 — Hook — 11.0 s (0.0-11.0)
Navy stage. "Every day, someone gives up on a website." blurs in word by word, then shrinks to the top as portraits land in a 3x2 grid: Harold (on "older man"), Priya (on "low vision"), Sam (on "keyboard"), then Maya, Tomás, Jordan together. Each card: photo, first name, one real limit from the persona library (150% zoom / 200% zoom, high contrast / keyboard only / first visit / second language / in a hurry). A thin lime scan line passes over each photo as it lands.
Sequential/interaction: yes, portraits one by one, timed to the words.
Audio intent: quiet, human. Audio-coupled idea: soft drop per portrait.
Transition mood: dramatic -> the grid pulls back and dims as the title builds.

### Scene 2 — Title — 10.5 s (11.0-21.5)
Hexaware wordmark (white) and the Mavericks badge on a white card at the top. "Team Novanerds presents". Robot badge + "PersonaTrace AI" in Orbitron, letters arriving one by one with a light sweep; "Every user, tested first." below with a lime rule. Six small portraits orbit in a row beneath.
Audio: bell on the wordmark landing. Transition: zoom through into the first UI frame.

### Scene 3 — Onboarding — 9.5 s (21.5-31.0)
Chapter chip "1 Onboarding". Footage: welcome steps 1-3 (agents diagram, persona cards), slight push-in.
Transition: soft slide.

### Scene 4 — Test any live URL — 12.4 s (31.0-43.4)
Chapter chip "2 Test a live website". Footage: Your URL tab, typing https://practicesoftwaretesting.com, goal and success text, persona and engine cards, the Start click.
Sequential/interaction: real typed input and cursor clicks; mouse click SFX on the two clicks.

### Scene 5 — Live run — 16.8 s (43.4-60.2)
Footage: live run page, browsers filling with the real Toolshop store (sped up 2.75x), then real time with punch-ins: Priya completed + "Product added to shopping cart" toast; Maya's think-aloud about no Add to cart button; Maya: "I keep ending up back here... I give up." Lime outline labels on the punched-in elements.

### Scene 6 — Six agents, one LangGraph — 21.0 s (60.2-81.2)
Native animated diagram on navy: Orchestrator -> (Send x6, six portrait dots fly out) -> Persona agents -> Auditor -> UX analyst -> Reviewer -> Reporter, with a dashed lime "retry with notes" loop from Reviewer back to UX analyst. Each node lights as the narration names it. Footer chips: LangGraph StateGraph, LangChain ChatOpenAI, Playwright, axe-core.
Audio: soft tick per node.

### Scene 7 — Demo store with planted problems — 15.0 s (81.2-96.2)
Chapter chip "3 Demo app with planted problems". Footage of Larder & Co. v1: home, product, the faint button clicked, basket. Callouts: "Add to basket: 1.6:1 contrast" and "Not a real button: keyboard can't reach it".

### Scene 8 — Findings — 13.0 s (96.2-109.2)
Chapter chip "4 The output". Footage: run summary (0 of 6, health 0/100), journey tracks, findings list, P0 finding with evidence and quotes.

### Scene 9 — Replay — 5.4 s (109.2-114.6)
Footage: Tomás's replay stepping through the account wall.

### Scene 10 — Compare and export — 10.4 s (114.6-125.0)
Footage: compare v1 vs v2 (0 -> 100, 6 of 6 completed), Export menu, printable report.

### Scene 11 — Close and team — 15.0 s (125.0-140.0)
Wordmark + tagline, then the team card: Team Novanerds · Chennai; Kaviya K, Team lead, 2000147342@hexaware.com; Shree Lekha M, Team member, 2000147336@hexaware.com; Hexaware Mavericks Gen AI Designathon · TM-728428; Hexaware wordmark and Mavericks badge.
Audio: music lifts after the last line, fades out by 140 s.

**Music mood for this video:** upbeat, warm, low under the voice
**Audio summary:** a warm 120 BPM bed that steps back for the narration and lifts for the close, with a handful of soft, motion-matched accents.

## Notes on data shown
- The footage contains persona names (fictional) and placeholder test data only. The URL run targets a public site built for test-automation practice. No API keys, customer data or internal hostnames appear (the demo apps run on 127.0.0.1, which is visible only in the replay's address bar).
- Team names and emails are shown at the user's explicit request.
