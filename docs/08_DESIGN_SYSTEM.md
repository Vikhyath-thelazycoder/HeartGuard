# 08 · Design System

> **Authority:** visual language, colour/type/spacing tokens, 3D and motion rules, components, charts, accessibility. Page behaviour: [09_UI_UX_SPECIFICATION.md](09_UI_UX_SPECIFICATION.md). Frontend stack: D-25 in [22](22_DECISIONS_AND_OPEN_QUESTIONS.md).
> **Revision 2 (2026-10-11):** the owner asked for a website with a scroll-driven 3D heart and a red/white theme (D-25, D-27). This replaces the earlier Streamlit-based design system.

---

## 1. Design direction

**A living anatomy lesson in red and white.** The public page feels like scrolling through a beautifully lit anatomy exhibit: a slowly beating 3D heart, then the heart opening up part by part, then a calm, clean form and an honest result. The technical material lives on a separate **Model & Data** page.

**Principles**
1. **Red is the brand, not the verdict.** Red/white gradients carry identity (hero, section headers, buttons). The *result* itself is shown in neutral dark text, never as a red "danger" or green "safe" signal (D-13).
2. **Wow at the top, calm where it counts.** Motion and 3D live in the hero and anatomy sections. The form, result and safety sections are still and quiet.
3. **Meaning never depends on colour.** Because the whole theme is red, warnings and errors are distinguished by icon + bold label + border style, not by hue alone.
4. **Caveats sit next to the claim they qualify.**
5. **Fast and offline-safe.** All libraries and the 3D model ship with the site (bundled by Vite); no remote fonts or CDNs at runtime.

**Avoid:** traffic-light result colours, gauges/speedometers for probability, fake "live" indicators, fake badges or certifications, stock photos, decorative ECG lines on every section, heavy animation in the form/result sections, scroll-jacking that traps keyboard users.

## 2. Colour tokens

Contrast ratios computed with the WCAG 2.x formula on 2026-10-11. Text ≥ 4.5 : 1; meaning-bearing UI ≥ 3 : 1.

### 2.1 Light theme (default)

| Token | Hex | Use | Contrast (surface #FFFFFF) |
|---|---|---|---|
| `--bg` | `#FFF7F8` | Page background (blush white) | — |
| `--surface` | `#FFFFFF` | Cards, form | — |
| `--tint` | `#FDE8EC` | Section bands, info panels | — |
| `--text` | `#2A0E14` | Body text, result value | 17.93 |
| `--text-2` | `#6B3F48` | Captions, helper text | 8.64 |
| `--primary` | `#B4152E` | Buttons, links, active nav, headings accents | 6.80 (white text on it: 6.80) |
| `--primary-strong` | `#8E0F24` | Hover/pressed, error panel border + icon | 9.36 |
| `--accent` | `#E0394F` | Large display text, 3D highlights, chart marks only (not small text) | 4.31 |
| `--border` | `#F3D6DB` | Decorative dividers | decorative |
| `--border-strong` | `#B07C86` | Input outlines, table rules | 3.46 |
| `--focus` | `#1D4E89` | Focus ring (blue on purpose so it stands out in a red UI) | 8.39 |
| `--warning` | `#8A5300` | Plausibility / sparse-support warnings (amber, distinct from brand red) | 6.33 |
| `--info` | `#5A3A41` | Notes and caveats (neutral wine-grey) | 9.92 |
| `--success` | `#1E6B47` | "Check passed" ticks only (never for the result) | 6.46 |

**Gradients**
- `--grad-hero`: `linear-gradient(135deg, #8E0F24 0%, #B4152E 45%, #D7263D 100%)` — white text allowed (lowest stop #D7263D gives 4.96 : 1).
- `--grad-soft`: `linear-gradient(180deg, #FFFFFF 0%, #FDE8EC 100%)` — section backgrounds.
- `--grad-glow`: `radial-gradient(circle at 50% 40%, rgba(224,57,79,.35), transparent 60%)` — behind the 3D heart.
- Never put body-size white text over `#F25C6E` or lighter (3.22 : 1).

**"Red-morph" surfaces** (frosted glass): `background: rgba(255,255,255,.72); backdrop-filter: blur(14px); border: 1px solid rgba(180,21,46,.18)`. Used for the floating anatomy labels and the hero call-to-action card only. Fallback without `backdrop-filter`: solid `--surface`.

### 2.2 Dark theme

| Token | Hex | Contrast (surface #1F0D12) |
|---|---|---|
| `--bg` / `--surface` | `#14070A` / `#1F0D12` | — |
| `--text` | `#FBEFF1` | 16.65 |
| `--text-2` | `#D4AEB5` | 9.36 |
| `--primary` | `#FF6B7F` (dark text on it: 7.20) | 6.81 |
| `--warning` | `#E8B04B` | 9.55 |
| `--border-strong` | `#8C5A63` | 3.34 |
| `--focus` | `#7FB2E5` | 8.36 |

### 2.3 Chart palette (Model & Data page)

`--chart-1 #B4152E` (selected model), `--chart-2 #1D4E89` (comparison), `--chart-3 #8A5300`, `--chart-4 #5A3A41`, `--chart-neutral #6B3F48` (reference lines), grid `#F3D6DB`. Series also differ by marker/dash. SHAP: "raised" `#B4152E` ▲, "lowered" `#1D4E89` ▼, always with text.

## 3. Typography

Self-hosted fonts bundled with the site (no Google Fonts request at runtime), with system fallbacks.

- **Display:** "Fraunces" (variable, SIL Open Font License — licence to be confirmed at T-9.1) for the hero and section titles; fallback `Georgia, "Times New Roman", serif`.
- **Body/UI:** system stack `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans", Arial, sans-serif` ("Noto Sans" covers Indian-language glyphs if Hindi copy is added later).
- **Numbers:** body stack with `font-variant-numeric: tabular-nums`.

| Token | Size / line-height | Weight | Use |
|---|---|---|---|
| `--t-hero` | clamp(40px, 7vw, 88px) / 1.0 | 600 | Hero headline |
| `--t-h1` | clamp(30px, 4vw, 44px) / 1.15 | 600 | Section titles |
| `--t-h2` | 24px / 32px | 600 | Card titles |
| `--t-body` | 17px / 28px | 400 | Paragraphs (≤ 68 ch) |
| `--t-small` | 14px / 22px | 400 | Helper text, captions |
| `--t-label` | 13px / 18px, uppercase, +0.06em | 600 | Form labels, eyebrows |
| `--t-result` | 56px / 64px | 600 | The single probability value |

## 4. Spacing, layout and breakpoints

4 px base: `--s1` 4 · `--s2` 8 · `--s3` 12 · `--s4` 16 · `--s5` 24 · `--s6` 32 · `--s7` 48 · `--s8` 64 · `--s9` 96 · `--s10` 128.
Content max width 1180 px; reading text ≤ 68 ch; section padding `--s9` desktop / `--s7` mobile; side gutter ≥ 16 px. Breakpoints: 640, 960, 1280 px. Below 960 px the anatomy section switches from "pinned 3D + side labels" to "3D on top, label list below".

## 5. 3D and motion

| Element | Rule |
|---|---|
| Libraries | Three.js (WebGL rendering, GLTF loading), GSAP + ScrollTrigger (scroll timelines), Lenis (smooth scrolling). Versions pinned in `frontend/package.json` (T-9.1) |
| Heart asset | **One photorealistic, textured 3D heart model (GLB)** used from the hero through the dissection. Look target: the owner's reference image (`mockups/assets/heart_cutout.png`) — glossy muscle, epicardial fat, red/blue vessels, visible coronary arteries. Requirements: PBR materials (base colour, normal, roughness maps), **separately named meshes** for chambers, valves, aorta, pulmonary artery, venae cavae and coronary arteries, licence permitting reuse (candidates: BodyParts3D, NIH 3D, CC-licensed Sketchfab models — **NOT YET VERIFIED**). Attribution in footer and `frontend/ASSETS.md`. Selected in T-9.2 (D-32): **BodyParts3D, CC BY 4.0 — 476 KB, 94k triangles, 9 named parts; glossy look via runtime PBR, no photographic textures (D-36)** |
| Budget | GLB ≤ 5 MB after Draco/meshopt compression; ≤ 150k triangles; target 60 fps on the reference MacBook **[benchmark]** |
| Hero (scroll 0 %) | The 3D heart floats on the red hero with a soft glow, slow idle rotation and a realistic double "lub-dub" beat (≤ 3 % scale, ~1.1 s). Lit with a key light, red rim light and an environment map so the surface looks wet and glossy like the reference image |
| Scroll-driven opening (scroll ≈ 15 → 85 %) | **The same heart, one continuous animation** — no second model, no cut. A pinned section driven by GSAP ScrollTrigger (scrub) + Lenis smooth scrolling: (1) the heart stops beating and turns to a front view; (2) parts slowly separate outward along predefined vectors, one after another (venae cavae → right atrium → right ventricle → pulmonary artery → left atrium → left ventricle → aorta → coronary arteries); (3) as each part separates, it glows softly and its **label and one-line description fade in** beside it, with a thin leader line; (4) at the end all parts hang apart with labels visible, the coronary arteries highlighted (link to what heart attacks are). Scrolling back reverses everything smoothly |
| Exit (scroll ≈ 85 → 100 %) | Parts glide back together, the heart resumes beating and shrinks into a small badge as the check section arrives |
| Motion feel | Smooth, slow and "anime-like": eased (power2/expo in-out), no jumps; each part's move takes ~8–10 % of the section's scroll; labels fade/slide 12 px; target 60 fps **[benchmark]** |
| Fallbacks | Reduced motion → no scrub, parts shown separated with labels and Next/Previous buttons; no WebGL → the owner's reference image (`heart_cutout.png`, provenance OQ-13) with a static labelled diagram |
| Reduced motion | `prefers-reduced-motion: reduce` → no Lenis smoothing, no beat, no auto-rotation; anatomy becomes click-through steps |
| No WebGL | Fallback: static labelled heart illustration (SVG/PNG) with the same part list |
| Performance | Render loop paused when the canvas is off-screen; DPR capped at 2; lazy-load the GLB after first paint |
| Accessibility | Canvas has `aria-hidden="true"`; every label and function sentence also exists as normal HTML text; keyboard users can skip the 3D sections with a "Skip to the check" link |

## 6. Components

| Component | Appearance | Behaviour / states |
|---|---|---|
| Top navigation | Transparent over hero, turns white with a thin `--border` on scroll; links: Anatomy · Check · Guidance · Model & Data | Current section underlined; mobile menu button |
| Hero CTA card | Red-morph glass card: one-line purpose + "Start the check" button + "Not a medical test" line | Button scrolls to the form |
| Anatomy label | Glass card, part name (`--t-h2`), one-line function, step counter "3 of 8" | Synced to scroll; also clickable list |
| Section header | Eyebrow label + display title + one-sentence intro | — |
| Form | White card, grouped fieldsets, labels above inputs, units in labels ("Weight (kg)"), "(required)" text, optional fields with "Prefer not to say" | Inline errors with ✕ + field name; error summary at top; submit disabled text explains why |
| Primary button | `--primary` fill, white text, 8 px radius | Hover `--primary-strong`; loading spinner + "Estimating…" |
| Result card | White card on `--grad-soft`; big neutral number (`--t-result`, `--text`), sentence of meaning, base-rate comparison, input-check chips | No red/green, no gauge, no "high/low risk" label |
| Check chips | Pill with icon + word: ✓ Passed / ⚠ Unusual value / ⚠ Few similar respondents / – Not available | Icon and word always present |
| Explanation bars | Horizontal bars, ▲/▼ + "raised/lowered the score" text | "Explanation unavailable" state |
| What-If card | Two numbers side by side, Δ in percentage points, changed answers listed, disclaimer box attached | Only achievable changes offered |
| Next-steps card | General healthy-habit steps + "talk to a doctor" message; stronger check-up wording when the estimate is higher (D-26) | Same safety banner for every result |
| Emergency banner | `--tint` background, 3 px `--primary-strong` left border, ✕-free "⚠ Emergency" label, number **112** in bold | Always visible in the check and guidance sections |
| Warning panel | `--warning` 2 px dashed border + ⚠ + "Warning:" | Plausibility / sparse support |
| Error panel | `--primary-strong` 2 px solid border + ✕ + "Cannot continue:" | Never shown with a probability |
| Model & Data metric tile | Label, value, CI, help tooltip | "—" + reason when unavailable |
| Footer | Disclaimer, data attribution (NFHS-5 India; WHO 2019 risk model, South Asia), 3D model attribution, version | Every page |

## 7. Charts (Model & Data page)

Chart.js (bundled) for calibration curves, ROC/PR curves, confusion matrices (as tables + heatmap), missingness bars, target distribution, global SHAP and subgroup dot plots. Every chart: title, axis labels with units, one-line takeaway, data-table alternative.

## 8. Implementation rules

1. Design tokens live in `frontend/src/styles/tokens.css`; components use tokens only (no literal colours).
2. No user-provided text is ever inserted as HTML (`textContent` only).
3. All third-party code installed via npm with exact versions and bundled; no runtime CDN.
4. Contrast test (T-9.1) reads `tokens.css` and checks the ratios in §2.

## 9. Accessibility (target WCAG 2.2 AA)

Keyboard access for all controls; visible blue focus ring; skip link past 3D; reduced-motion mode; colour-independent status; labels and units on all inputs; chart text alternatives; plain-language copy. Known WebGL limitations documented in the UAT report.
