---
name: premium-site-audit
description: Audit a website or web app for why it feels cheap or generic, then fix it with small, purposeful interactions and polish. Use when asked to make a site feel premium, to do a UI or site audit, or to polish an AI-generated design.
---

# Premium site audit

Same colours and layout can feel cheap or premium. The difference is how the page responds. Audit first, then fix.

## Rules

- Do not change the brand, colours, content or layout unless asked.
- Every motion must answer a user action or explain a change. No decoration for its own sake.
- Animate only `transform`, `opacity` and `clip-path` where possible.
- Respect `prefers-reduced-motion` in every change.
- Never add fake data: no invented ratings, counts, reviews or urgency timers.

## Step 1: Audit

Run `python scripts/audit.py <folder>` for a first pass over the code, then open the site and use it like a visitor: search, switch tabs, open a menu, submit, delete, wait on a slow load, use only the keyboard, and view at 375px width. The script only finds hints; confirm each one in the browser.

Score each area 0, 1 or 2 (missing, partial, good):

| # | Area | Pass when |
|---|------|-----------|
| 1 | Press feedback | Buttons visibly react to hover, press and keyboard focus |
| 2 | Loading | Skeleton matches the final layout; no jump when content arrives |
| 3 | Async actions | Submit shows progress, success and error in place |
| 4 | Destructive actions | Undo, or hold/confirm |
| 5 | Menus and dialogs | Open from their trigger; close with Esc and outside click |
| 6 | Tabs and navigation | The active marker moves; the user keeps their place |
| 7 | Page changes | Content transitions instead of blinking |
| 8 | Lists | Add, remove and reorder are visible |
| 9 | Numbers | Totals and prices change smoothly, with fixed-width digits |
| 10 | Empty and error states | Say what happened and offer a next action |
| 11 | Type and spacing | One type scale, one spacing scale |
| 12 | Access and speed | Contrast passes, focus is visible, no layout shift |

Report the score out of 24, then the three fixes a visitor would notice most.

## Step 2: Timing

| Change | Duration |
|--------|----------|
| Press, hover | 100-150 ms |
| Toggle, tab, menu | 180-250 ms |
| Dialog, page, list | 250-400 ms |

Enter with `cubic-bezier(.22,1,.36,1)`. Exit faster than enter.

## Step 3: Fix

Use the snippets in `references/patterns.md`. Adapt them to the project's framework and tokens. Fix access and loading problems before adding delight. Pick at most one signature interaction tied to the product.

## Step 4: Verify

Use the site again with mouse, keyboard, touch width and reduced motion. Check the console. Report before and after scores and anything left unfixed.
