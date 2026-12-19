# Hyperframes Composition Brief: SmartPYQ

## Objective
Create a short launch-style brag video for **SmartPYQ**, an intelligent previous-year question paper (PYQ) platform for Osmania University.

## Output
- Composition directory: `brag-output/composition/`
- Rendered video: `brag-output/brag.mp4`
- Format: landscape — 1920x1080 at 30fps
- Duration: 20s

## Source Material
- Project root: `c:\Users\sumer\Desktop\smartpyq-copy`
- Primary files read:
  - `smartpyq-frontend/index.html`
  - `smartpyq-frontend/src/index.css`
  - `smartpyq-frontend/src/pages/HomePage.jsx`
  - `smartpyq-frontend/src/pages/AnalysisPage.jsx`
  - `smartpyq-frontend/src/pages/PracticePage.jsx`
  - `smartpyq-frontend/src/components/PYQNavigator.jsx`
  - `README.md`
- Product name: **SmartPYQ**
- Tagline / strongest claim: `"Analyze PYQs. Find Patterns. Predict Exam Trends."` / `"Asked 3 years in a row"`
- Key UI or visual moment to recreate:
  1. `AnnotatedPaper` from `HomePage.jsx`: Ice Mint (`#D9FAF6`) Osmania University paper (`OSMANIA UNIVERSITY · B.Sc MSCS · Semester V · Database Systems · Time: 3 hours · Max marks: 80`), with `#2ED4C7` aqua highlight sweep over Q9 (`Explain normalization in DBMS with suitable examples. (8 marks)`), `'23 '24 '25` year stamps, and dark pill `"Asked 3 years in a row"`.
  2. `PYQNavigator` → `AnalysisPage` → `PracticePage` flow: selecting `'23 '24 '25` papers, clicking `Analyze Selected Papers`, viewing `🔥 A · Very High Priority` + `Topic Frequency` (`SQL Queries 85%`, `Normalization 72%`, `ER Model 58%`, `Transactions 42%`), clicking `Practice These Questions`, and revealing `Teacher Answer` in original format (`Text / Image / PDF`).
- Copy that must appear verbatim:
  - `"Analyze PYQs. Find Patterns."`
  - `"Predict Exam Trends."`
  - `"OSMANIA UNIVERSITY"`
  - `"B.Sc MSCS · Semester V · Database Systems"`
  - `"Explain normalization in DBMS with suitable examples."`
  - `"Asked 3 years in a row"`
  - `"AI Analysis finds patterns in past papers. It cannot guarantee what the next exam asks."`
  - `"SmartPYQ"` / `"Learn Smarter • Score Better"`

## Creative Direction
- Tone preset: `polished`
- Creative direction: Crisp editorial academic-product film with quiet confidence and wry exam-night honesty
- Interpretation: Every title lands cleanly (`expo.out` / `power4.out`) and holds dead still; motion comes from purposeful UI state changes (cursor selections, highlighter sweep, bar fills, carry-across transitions) rather than decorative loops or bounce.
- Angle: SmartPYQ turns chaotic exam-paper PDFs into structured evidence — highlighting repeated questions across years and pairing them with teacher answers, while staying honest that past patterns aren't a crystal ball.
- Hook: Deep Ocean `#062C30` stage opens immediately on frame 0 with the headline, course strip (`B.Com · B.Sc · BCA · BBA · No login required`), and the Osmania University paper corner peeking in.
- Outro / punchline: SmartPYQ mascot badge (`assets/logo.webp`), `"Learn Smarter • Score Better"`, and `"AI Analysis finds patterns in past papers. It cannot guarantee what the next exam asks."`
- Avoid:
  - Generic SaaS language ("Streamline your workflow", "10x faster")
  - Abstract filler visuals or waveform/equalizer graphics
  - Unrelated visual redesign (keep exact Teal Ocean + Ice Mint Reading Room palette)
  - Real user/student personal data

## Visual Identity
- LOOK: Deep Ocean `#062C30` ground, Ice Mint `#D9FAF6` paper surface with `#062C30` ink, `#0A363A` / `#0C3B3F` dashboard panels with `#14595C` borders, `#2ED4C7` Bright Aqua highlight & `#82ECE4` Soft Aqua accents; `Inter` 600/700 UI display + `EB Garamond` paper serif + `JetBrains Mono` data tags; BANNED: purple/indigo gradients, generic neon blobs, bounce eases, ungrounded marketing claims.
- Background: `#062C30` (Deep Ocean), secondary `#082F33`, card `#0A363A`, border `#14595C`
- Text: `#D9FAF6` (Ice Mint primary), `#B5EDE8` (secondary), `#82ECE4` (accent text)
- Accent: `#0FA3A8` (Primary Teal), `#2ED4C7` (Bright Aqua), `#82ECE4` (Soft Aqua)
- Display font: `Inter` (bundled, UI headings) & `EB Garamond` (bundled serif for the exam paper)
- Body font: `Inter` & `JetBrains Mono` (bundled)
- Visual references from the project: `smartpyq-frontend/public/logo.webp`, `AnnotatedPaper` (`HomePage.jsx`), `AnalysisPage.jsx`, `PracticePage.jsx`

## Storyboard
Use `brag-output/brag-plan.md` as the creative contract.

Scene summary:
1. **Hook & Promise** — `4.0s` (0.0s–4.0s) — Headline `"Analyze PYQs. Find Patterns. Predict Exam Trends."`, `"Osmania University · Free · No login required"`, and paper preview rising in.
2. **Select Years & Highlight the Pattern** — `5.5s` (4.0s–9.5s) — PYQ Hub chip selection (`'23 '24 '25`), cursor click `"Analyze Selected Papers"`, `#2ED4C7` highlighter sweep over Q9, `'23 '24 '25` stamps, `"Asked 3 years in a row"` pill (beat-locked near `8.74s`).
3. **Analysis Dashboard → Exam Practice Mode** — `6.0s` (9.5s–15.5s) — `🔥 A · Very High Priority`, `Repeated Questions (3×)`, beat-grid `Topic Frequency` bars (`85%`, `72%`, `58%`, `42%`), cursor click `"Practice These Questions"` (near `13.11s`) → `Exam Practice Mode` with `Teacher Answer · Original Format (Text / Image / PDF)`.
4. **Honest Punchline & Brand Outro** — `4.5s` (15.5s–20.0s) — `SmartPYQ` mascot (`assets/logo.webp`), `"Learn Smarter • Score Better"`, and `"AI Analysis finds patterns in past papers. It cannot guarantee what the next exam asks."` (settled by `17.47s`, held cleanly to `20.0s`).

## Audio
- Audio role: Warm, steady corporate-editorial bed with sparse tactile UI/reveal accents
- Audio arc: Fade-in over 0.4s to `0.26`, steady support through Scenes 1–3, gentle `1.5s` fade-out across Scene 4 to 20.0s.
- Music: `assets/music/happy-beats-business-moves-vol-12-by-ende-dot-app.mp3`
- Music treatment: `data-start="0"`, `data-duration="20"`, `data-volume="0.26"`, `data-fade-in="0.4"`, `data-fade-out="1.5"` on track index 10.
- Music cue guidance: Precomputed preset `C:\Users\sumer\.gemini\config\skills\brag\assets\music\cues\happy-beats-business-moves-vol-12-by-ende-dot-app.music-cues.json` (109.96 BPM). Strong cues targeted: `8.74s` (verdict pill `"Asked 3 years in a row"`), `13.11s` (click `"Practice These Questions"`), `17.47s` (SmartPYQ outro lock). Beat grid (`10.37s, 10.93s, 11.46s, 12.02s`) for Topic Frequency bars.
- Audio-reactive treatment: Subtle — extract per-frame RMS/bass via `extract-audio-data.py` into `assets/audio-data.json` (inlined into root/scenes as a static JS data file) to modulate the Deep Ocean radial aura glow subtly with RMS/bass. No waveform/equalizer visuals.
- SFX selection guidance: Sparse, low/medium high-frequency risk picks from `sfx-analysis.md`:
  - `impact/impactSoft_medium_001.ogg` — subtle scene/paper settle
  - `interface/click_003.ogg` — simulated button clicks (`Analyze Selected Papers`, `Practice These Questions`)
  - `interface/drop_001.ogg` — `"Asked 3 years in a row"` pill landing
  - `interface/bong_001.ogg` — gentle mark confirmation on Scene 4 outro
- Exact SFX choice: Chosen and placed to match final animation timestamps on dedicated non-overlapping SFX track index(es) (`11`, `12`).
- Audio files: Copy chosen music, SFX, and `smartpyq-frontend/public/logo.webp` into `brag-output/composition/assets/`.

## Hyperframes Instructions
- Use root `index.html` + 4 sub-composition scenes in `brag-output/composition/compositions/`:
  - `scene-1-hook.html`
  - `scene-2-paper.html`
  - `scene-3-flow.html`
  - `scene-4-outro.html`
- Follow Hyperframes contract strictly:
  - Root `index.html` declares `data-composition-variables` (palette + fonts) and mounts each scene host (`data-composition-id`, `data-composition-src`, `data-start`, `data-duration`, `data-track-index="1"`, `data-track-kind="graphics"`), plus `<audio>` clips on tracks 10+.
  - Each sub-composition wraps styles, markup, and `<script>` inside `<template>`, styles `#root` with `inset: 0`, builds a paused GSAP timeline using `fromTo` (never `from`), and registers `window.__timelines["<id>"] = tl`.
  - Never animate `display`/`visibility`/`autoAlpha` on `.clip` elements directly; never put CSS `transform` on GSAP-animated elements; never use unseeded `Math.random()`, `Date.now()`, timers, or `repeat: -1`.
  - Use bundled fonts (`Inter`, `EB Garamond`, `JetBrains Mono`) so offline `check` has zero missing font errors.
  - Ensure Frame 0 (`t = 0`) is NOT empty (`first_frame_empty` craft check): Scene 1 has visible headline/eyebrow/paper element already rendered at `t = 0` or entering smoothly with visible base chrome.
  - Write `*.motion.json` sidecar assertions and run `hyperframes check --json --snapshots` as the pre-render gate before rendering `brag-output/brag.mp4`.
