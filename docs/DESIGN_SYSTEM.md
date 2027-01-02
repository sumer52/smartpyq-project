# SmartPYQ Design System — master frontend plan

## Repos reviewed (license / decision)
| Repo | License | Decision |
|---|---|---|
| TweakCN | Apache-2.0 | Pattern only: CSS-variable theme tokens. No install. |
| Radix Colors | MIT | Adopted logic: 12-step teal/amber/sand scales in index.css. No dep. |
| shadcn/ui | MIT | Already in tree (button/badge/dialog, cva/clsx/tailwind-merge). |
| Lucide | ISC | Already used (lucide-react), one icon system. |
| Fontsource | OFL fonts | Already used: IBM Plex Sans Variable, one font. |
| React Bits | MIT + Commons Clause | CSS-only patterns only (dot grid/shine); no copied components (redistribution limit). |
| Motion | MIT | framer-motion already present; no new dep. Reduced-motion respected. |
| Magic UI | MIT | Pattern inspiration only; no marquee/beam bloat for a study tool. |
| Radix Primitives | MIT | Already used: Dialog + Slot. Add only when a real need appears. |
| Three.js | MIT | Skipped: heavy 3D, no product need, hurts mobile/Lighthouse. |
| Axe Core | MPL-2.0 | Audit tool only, not shipped. |
| Lighthouse | Apache-2.0 | Audit tool only; scores reported only when actually run. |

## Palette (no violet, no AI gradient, no dull)
- Teal = primary action/links/focus. Amber = attention/Sample only. Mint = success.
- Warm charcoal-sand surfaces, cream text. Dark theme preserved.
- Contrast: cream on charcoal ~13:1, teal-11 on dark ~10:1, white on teal-9 5.5:1.

## Rules
44px touch targets, 16px inputs (no iOS zoom), visible focus, reduced-motion,
no horizontal overflow 320-1920, tables scroll on phone, dialog max 94vw.
