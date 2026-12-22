# SmartPYQ design toolkit — 36 repository review

The approved design is charcoal `#191E1D`, dark surface `#252C29`, ivory `#F2EBDD`, muted brass `#D7B777`, and the original robot branding. Student navigation stays Home → PYQ Library → AI Analysis → Practice → AI Assistant. Quick Find is an action, not another page.

All 36 repository READMEs were reviewed for fit. The table distinguishes existing/used packages, guidance, references adapted through original implementation, and alternatives not installed. Installing overlapping UI, 3D, animation, editor and icon packages would increase complexity and download cost; it would not make the student experience better.

| # | Repository | Adoption | SmartPYQ decision |
|---:|---|---|---|
| 1 | [anthropics/skills](https://github.com/anthropics/skills) | Guidance | Distinctive, purposeful study workspace; avoid generic gradients and decorative copy. |
| 2 | [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | Guidance | Consistent dark theme, hierarchy, responsive touch targets, task-based navigation. |
| 3 | [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) | Guidance | Keep the restrained charcoal/brass/ivory design, robot identity and intentional spacing. |
| 4 | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | Guidance | Polish focus, spacing, responsive layout and restrained effects. |
| 5 | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | Guidance | Accessibility, motion preferences and frontend performance checks. |
| 6 | [DavidHDev/react-bits](https://github.com/DavidHDev/react-bits) | Reference | Pointer-responsive spotlight, implemented locally in CSS without copying component code. |
| 7 | [magicuidesign/magicui](https://github.com/magicuidesign/magicui) | Reference | One restrained, warm interaction accent rather than many animated surfaces. |
| 8 | [ibelick/motion-primitives](https://github.com/ibelick/motion-primitives) | Reference | Short transition timings and state-driven entrance/exit; existing Motion implementation. |
| 9 | [nolly-studio/cult-ui](https://github.com/nolly-studio/cult-ui) | Reference | Task-focused search and readable, contained study surfaces. |
| 10 | [codse/animata](https://github.com/codse/animata) | Reference | Micro-interactions, locally implemented; no competing motion runtime. |
| 11 | [shadcn-ui/ui](https://github.com/shadcn-ui/ui) | Existing architecture | Retain existing composable Radix-based UI wrappers. |
| 12 | [radix-ui/primitives](https://github.com/radix-ui/primitives) | Direct runtime | Existing Radix Dialog powers global Quick Find, modal focus and Escape. |
| 13 | [tailwindlabs/headlessui](https://github.com/tailwindlabs/headlessui) | Reference | Accessible disclosure menus, semantic buttons and keyboard dismissal; no extra kit. |
| 14 | [saadeghi/daisyui](https://github.com/saadeghi/daisyui) | Reference | Shared semantic theme colors, no competing theme/component layer. |
| 15 | [floating-ui/floating-ui](https://github.com/floating-ui/floating-ui) | Reviewed | Radix and native CSS handle this simple overlay; no redundant positioning dependency. |
| 16 | [tengbao/vanta](https://github.com/tengbao/vanta) | Reviewed | Keep existing low-cost animated background rather than adding a separate WebGL background. |
| 17 | [tsparticles/tsparticles](https://github.com/tsparticles/tsparticles) | Reviewed | Keep existing lightweight intro canvas particles; no second particle engine. |
| 18 | [mrdoob/three.js](https://github.com/mrdoob/three.js) | Reviewed | Keep CSS perspective/depth for study cards; no unnecessary WebGL scene. |
| 19 | [pmndrs/react-three-fiber](https://github.com/pmndrs/react-three-fiber) | Reviewed | No additional React 3D renderer for a text-first study platform. |
| 20 | [motiondivision/motion](https://github.com/motiondivision/motion) | Direct runtime | Existing Framer Motion powers navigation and card transitions. |
| 21 | [greensock/GSAP](https://github.com/greensock/GSAP) | Reference | Keep effects short, focused and interruptible; no duplicate animation runtime. |
| 22 | [darkroomengineering/lenis](https://github.com/darkroomengineering/lenis) | Reviewed | Retain native scrolling, avoiding a smooth-scroll takeover that interferes with studying. |
| 23 | [formkit/auto-animate](https://github.com/formkit/auto-animate) | Reference | Small state transitions using existing Motion and CSS rather than a second runtime. |
| 24 | [lucide-icons/lucide](https://github.com/lucide-icons/lucide) | Direct runtime | Lucide icons used for main navigation, account and Quick Find. |
| 25 | [tabler/tabler-icons](https://github.com/tabler/tabler-icons) | Reviewed | Use one consistent icon family in the updated navigation; no extra icon library. |
| 26 | [phosphor-icons/react](https://github.com/phosphor-icons/react) | Reviewed | No third competing icon pack; existing Lucide fits the desired style. |
| 27 | [tailwindlabs/tailwindcss](https://github.com/tailwindlabs/tailwindcss) | Direct runtime | Existing Tailwind utility styling plus shared CSS tokens. |
| 28 | [fontsource/fontsource](https://github.com/fontsource/fontsource) | Reviewed | Keep approved Fraunces/IBM Plex Sans and asynchronous font loading; self-hosting can be evaluated separately. |
| 29 | [microsoft/playwright](https://github.com/microsoft/playwright) | Reference | Browser-based route, interaction and viewport checks via the existing Chrome DevTools harness, not the Playwright package. |
| 30 | [sacredvoid/logo-generator](https://github.com/sacredvoid/logo-generator) | Reference | Brand consistency and multi-size favicon checks; preserve the user's existing robot logo. |
| 31 | [mcpware/logoloom](https://github.com/mcpware/logoloom) | Reference | Retain coherent wordmark, app icons and metadata, rather than generating an unrelated mark. |
| 32 | [penpot/penpot](https://github.com/penpot/penpot) | Reference | Shared tokens and design-system discipline; no standalone design editor embedded. |
| 33 | [SVG-Edit/svgedit](https://github.com/SVG-Edit/svgedit) | Reference | Asset-editing and integrity workflow; unchanged raster logo and existing vector icon components. |
| 34 | [svg/svgo](https://github.com/svg/svgo) | Reviewed | Original brand assets are raster/ICO; no SVG optimizer added without a meaningful optimization target. |
| 35 | [itgalaxy/favicons](https://github.com/itgalaxy/favicons) | Reference | Build-time checks verify icon formats and dimensions, manifest and metadata. |
| 36 | [svgdotjs/svg.js](https://github.com/svgdotjs/svg.js) | Reviewed | Existing Lucide components and CSS cover vector needs without another SVG runtime. |

## Verification

- Build validates brand asset integrity before generating the sitemap.
- Browser regression tests cover the intro, mobile and desktop navigation, reduced motion, route guards, and Quick Find interaction.
- The production backend and database are unchanged. A successful admin sign-in requires an authorized test account, distinct from testing route guards or the login form.
