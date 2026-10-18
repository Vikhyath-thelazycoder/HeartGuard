# Assets and third-party licences (T-9.2, P12)

## 3D anatomy — `public/assets/heart.glb` and `public/assets/skeleton.glb` (P12, D-043)

| Item | Value |
|---|---|
| Source | BodyParts3D release 4.0, PART-OF and IS-A trees, polygon reduction 99% — https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html |
| Licence | Creative Commons Attribution 4.0 International (database README licence section, updated 2025-02-25; older OBJ headers mention CC BY-SA 2.1 JP, superseded) |
| Required attribution | "BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International" — shown in the site footer on both pages |
| Anatomy | Real adult male anatomy (from medical imaging), FMA-named structures; heart and skeleton share one coordinate frame, so the heart sits in its true place in the chest |
| Heart parts | Each structure in a `_front` and `_back` half cut along the four-chamber plane: `venae_cavae`, `right_atrium`, `right_ventricle`, `pulmonary_artery`, `left_atrium`, `left_ventricle`, `aorta` (front only: it lies above the plane), `coronary_arteries`, `cardiac_veins`, `valves` (all four valves + papillary muscles); plus `plaque` and the `cut_plane` empty |
| Our changes | BodyParts3D has no ventricular wall (the ventricles are cavity casts), so the muscle is grown from the cavities (LV 9.5 mm, RV 4 mm) and kept out of the atria and vessels; great vessels hollowed (1.8 mm wall); every structure cut and capped (cut faces use the `cut` material); `systole` and `atrial` morph targets (walls move in, base descends, apex twists; atria contract); COLOR_0 masks R fat (near the coronary vessels), G crease shading, B muscle downstream of the plaque; LAD plaque modelled one third along the artery; decimated, re-oriented (Y-up, anterior +Z), meshopt-compressed |
| Skeleton parts | `ribcage` (ribs, costal cartilages, sternum) and `skeleton` (all other bones and intervertebral discs); bone and cartilage materials, G crease shading |
| Size | heart 1.64 MB, 195,203 triangles (budget ≤ 3 MB, ≤ 220k); skeleton 0.71 MB, 130,794 triangles (budget ≤ 2 MB, ≤ 150k) |
| Materials | Untextured; the website's tissue shader adds wet clear coat, procedural muscle/fat/fibre detail and the infarct darkening from the masks |
| Rebuild | `blender -b --factory-startup --python tools/anatomy_model/build_anatomy.py -- --bp3d <download dir> --out <dir>` (Blender 5.2), then `npx --yes @gltf-transform/cli@4.5.1 meshopt <dir>/heart_raw.glb public/assets/heart.glb` and the same for `skeleton_raw.glb` |

## Hero video — `public/assets/hero.mp4`, `hero.webm`, `hero_poster.jpg` (D-044)

Rendered by us in Blender (Cycles) from `heart.glb`'s source scene with `tools/anatomy_model/render_heart.py --mode video`: 200 frames, 25 fps, a seamless 8 s loop at 75 beats per minute (the same beat curve as the live 3D heart). Same licence and attribution as the model; no stock footage. Encode:

```bash
ffmpeg -framerate 25 -i frame_%04d.png -c:v libx264 -pix_fmt yuv420p -crf 26 -preset slow -movflags +faststart -an hero.mp4
ffmpeg -framerate 25 -i frame_%04d.png -c:v libvpx-vp9 -pix_fmt yuv420p -b:v 0 -crf 38 -row-mt 1 -an hero.webm
ffmpeg -i frame_0000.png -q:v 4 hero_poster.jpg
```

`public/assets/heart_static.png` (no-WebGL fallback) is a still from the same render setup (`--mode stills`).

## Owner reference image (OQ-13)

The owner's hero image (`docs/mockups/assets/heart_cutout.png`) is a **look reference only** and is not shipped with the site (owner decision 2026-10-12).

## Libraries (bundled; no runtime CDN)

| Package | Version | Licence |
|---|---|---|
| three | 0.176.0 | MIT |
| gsap (incl. ScrollTrigger) | 3.15.0 | GSAP Standard "no charge" licence (free for all uses since 3.13) |
| lenis | 1.3.4 | MIT |
| chart.js | 4.4.4 | MIT |
| @fontsource-variable/fraunces | 5.1.0 | SIL Open Font License 1.1 |

Dev tools: vite 6.4.3, vitest 4.1.11, jsdom 26.1.0 (MIT). `npm audit`: 0 vulnerabilities (2026-10-12).
