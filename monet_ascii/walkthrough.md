# Monet Live Morphing ASCII — Code Walkthrough

A single-file HTML/CSS/JS application that loads 15 renditions of Claude Monet's *Houses of Parliament* series, pre-samples each painting onto a fixed monospace character grid, pre-renders a soft atmospheric under-glow, and smoothly morphs between paintings in real time on an HTML5 `<canvas>`.

---

## Table of Contents

1. [System Architecture](#1-system-architecture)
2. [Layout & Styling (`<style>` & `<body>`)](#2-layout--styling-style--body)
3. [Configuration & State (`PAINTINGS`, `CONFIG`, Globals)](#3-configuration--state-paintings-config-globals)
4. [Asset Loading Pipeline](#4-asset-loading-pipeline)
5. [Grid Sampling & Glow Pre-Computation (`initGrid`)](#5-grid-sampling--glow-pre-computation-initgrid)
6. [Animation State Machine (`animate` & `easeInOut`)](#6-animation-state-machine-animate--easeinout)
7. [Frame Rendering Pipeline (`drawFrame`)](#7-frame-rendering-pipeline-drawframe)
8. [Playback Controls & Edge Cases](#8-playback-controls--edge-cases)
9. [Known Quirks & Audit Notes](#9-known-quirks--audit-notes)

---

## 1. System Architecture

The app splits work into two distinct phases so the 60 FPS loop stays lightweight:

- **Startup / Pre-computation (runs once):** Load images → sample RGB grids → pre-blur glow canvases.
- **Runtime Loop (runs per frame):** Compute phase/blend → skip if unchanged → composite glow + interpolated ASCII glyphs.

```mermaid
flowchart TD
    A[PAINTINGS array] --> B[Promise.all Image Loader + encodeURI]
    B --> C[initGrid]
    C --> D[sampler canvas: RGB pixelGrids]
    C --> E[offscreen canvases: blurred glowLayers]
    D --> F[requestAnimationFrame: animate]
    E --> F
    F --> G{playing?}
    G -- No --> F
    G -- Yes --> H{blend !== lastBlend?}
    H -- No --> F
    H -- Yes --> I[drawFrame: bg + glow + ASCII grid]
    I --> F
```

```text
+-------------------------------------------------------------------+
| Viewer (.viewer, fit-content, max-width: 93vw)                    |
|  +-------------------------------------------------------------+  |
|  | Frame (.frame)                                              |  |
|  |  +-------------------------------------------------------+  |  |
|  |  | <canvas id="canvas">                                  |  |  |
|  |  |  Layer 1: #0b0b0d solid background                    |  |  |
|  |  |  Layer 2: Pre-blurred glowA / glowB (globalAlpha)     |  |  |
|  |  |  Layer 3: cols x rows colored ASCII glyphs (fillText) |  |  |
|  |  +-------------------------------------------------------+  |  |
|  +-------------------------------------------------------------+  |
|  | Controls (.controls, 90% width, centered)                   |  |
|  |  [ <- Prev ] [ Next -> ]     #title     [ Pause ]           |  |
|  +-------------------------------------------------------------+  |
+-------------------------------------------------------------------+
```

---

## 2. Layout & Styling (`<style>` & `<body>`)

The UI pairs a dark radial vignette with a framed `<canvas>` and a translucent control bar below it.

```html
  <div class="viewer" style="display: flex; flex-direction: column; align-items: stretch; gap: 16px; max-width: 93vw; width: fit-content;">
    <div class="frame" style="max-width: none;"><canvas id="canvas"></canvas></div>

    <div class="controls">
      <div class="btns">
        <button id="prev">← Prev</button>
        <button id="next">Next →</button>
      </div>
      <span id="title">Loading...</span>
      <button id="toggle">Pause</button>
    </div>
  </div>
```

Key visual choices:
- `width: fit-content` on `.viewer` lets the container hug the canvas width (capped at `93vw`).
- `canvas` uses `{ alpha: false }` in `getContext("2d", { alpha: false })` so the compositor does not need to blend against underlying page transparency.
- `.controls` uses `backdrop-filter: blur(12px)` and `width: 90%` centered via `align-self: center`.

---

## 3. Configuration & State (`PAINTINGS`, `CONFIG`, Globals)

```js
    const COLUMNS = 200;
    const NUMBER_RAMP = " `.-',:~_\"^;!*r+\/=|><lcviL7ztjfx1sTJYCunIyFo235eV%hkwZSa4XPGEAU$bdpqm96&KOH0Dg#R8QBWNM@";
    // const NUMBER_RAMP = "7123549608";
    const HOLD_SECONDS = 2.5;
    const MORPH_SECONDS = 1.5;
    const SATURATION = 1.25;
    const ROW_TIGHTNESS = 0.9;
```

- **`COLUMNS` (`200`):** Horizontal character resolution; `rows` is derived from `images[0]`'s aspect ratio and character cell proportions.
- **`NUMBER_RAMP`:** A long density ramp (space through `@`) mapped by perceived luminance. Changing it to the commented digit ramp shifts the aesthetic from painterly ASCII to numeric matrix/mosaic.
- **`HOLD_SECONDS` / `MORPH_SECONDS`:** Dwell time on a settled painting (`2.5s`) and transition duration (`1.5s`).
- **`ROW_TIGHTNESS` (`0.9`):** Slightly compresses vertical line spacing (`11 * 0.9 = 9.9px`) to reduce horizontal striping.

---

## 4. Asset Loading Pipeline

All 15 paintings in `houses_of_parliament_renditions/` are loaded concurrently before the animation loop starts:

```js
    Promise.all(PAINTINGS.map(p => new Promise((res, rej) => {
      const img = new Image();
      img.onload = () => res(img);
      img.onerror = () => rej(p.src);
      img.src = encodeURI(p.src);
    }))).then(loaded => {
      images = loaded;
      initGrid();
      phaseStart = performance.now();
      requestAnimationFrame(animate);
    }).catch(src => { titleEl.textContent = `Could not load ${src}`; });
```

- `encodeURI(p.src)` safely handles spaces, commas, parentheses, and non-ASCII/en-dash characters in the filenames.
- Because `initGrid()` reads `getImageData()` from a canvas, serving over HTTP (e.g., `python -m http.server 8000`) avoids `file://` canvas-tainting restrictions.

---

## 5. Grid Sampling & Glow Pre-Computation (`initGrid`)

```js
    function initGrid() {
      const font = `bold 11px Consolas, "Courier New", monospace`;
      ctx.font = font;
      charW = ctx.measureText("8").width;
      charH = 11 * ROW_TIGHTNESS;

      const ref = images[0];
      rows = Math.floor(COLUMNS * (ref.height / ref.width) * (charW / charH));
      canvas.width = Math.ceil(COLUMNS * charW);
      canvas.height = Math.ceil(rows * charH);
      ctx.font = font;
      ctx.textBaseline = "top";

      sampler.width = COLUMNS;
      sampler.height = rows;
      samplerCtx.filter = `saturate(${SATURATION * 100}%) contrast(106%)`;

      pixelGrids = images.map(img => {
        samplerCtx.clearRect(0, 0, COLUMNS, rows);
        samplerCtx.drawImage(img, 0, 0, COLUMNS, rows);
        return samplerCtx.getImageData(0, 0, COLUMNS, rows).data;
      });

      glowLayers = images.map(img => {
        const off = document.createElement("canvas");
        off.width = canvas.width;
        off.height = canvas.height;
        const octx = off.getContext("2d");
        octx.filter = `blur(10px) saturate(${SATURATION * 100}%)`;
        octx.drawImage(img, 0, 0, off.width, off.height);
        return off;
      });
    }
```

Why this is efficient:
1. **Pixel grids (`Uint8ClampedArray`):** Each image is drawn once at `COLUMNS × rows` with `saturate(125%) contrast(106%)`, so per-frame morphing only does array math—no DOM/canvas resampling.
2. **Pre-blurred glow layers:** Running `ctx.filter = "blur(10px)"` inside `drawFrame` would stall frame times; baking each glow layer once turns per-frame glow blending into a fast `drawImage` composite.

---

## 6. Animation State Machine (`animate` & `easeInOut`)

```mermaid
stateDiagram-v2
    [*] --> hold : Images loaded
    hold --> morph : elapsed >= HOLD_SECONDS && images.length > 1
    morph --> hold : p >= 1 (currentIdx = nextIdx, title updated)
    hold --> morph : Next / Prev clicked
    morph --> morph : Next / Prev clicked (retargets nextIdx)
```

```js
    const easeInOut = t => t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;

    function animate(now) {
      requestAnimationFrame(animate);
      if (!playing) return;

      const elapsed = (now - phaseStart) / 1000;
      let blend = 0;
      titleEl.textContent = PAINTINGS[currentIdx].title;

      if (phase === "hold") {
        if (elapsed >= HOLD_SECONDS && images.length > 1) {
          phase = "morph";
          phaseStart = now;
        }
      } else {
        const p = Math.min(elapsed / MORPH_SECONDS, 1);
        blend = easeInOut(p);
        if (p >= 1) {
          currentIdx = nextIdx;
          nextIdx = (currentIdx + 1) % images.length;
          titleEl.textContent = PAINTINGS[currentIdx].title;
          phase = "hold";
          phaseStart = now;
          blend = 0;
        }
      }

      if (blend !== lastBlend) {
        drawFrame(pixelGrids[currentIdx], pixelGrids[nextIdx], blend);
        lastBlend = blend;
      }
    }
```

- **Delayed title swap:** `titleEl.textContent` stays pinned to `PAINTINGS[currentIdx].title` throughout `morph` and only switches when `p >= 1` promotes `nextIdx` to `currentIdx`.
- **Dirty-frame guard:** `if (blend !== lastBlend)` avoids re-rendering ~`200 * rows` glyphs every frame while holding at `blend === 0`.

---

## 7. Frame Rendering Pipeline (`drawFrame`)

```js
      const inv = 1 - blend;
      const rampMax = NUMBER_RAMP.length - 1;

      for (let y = 0; y < rows; y++) {
        const dy = y * charH;
        const rowOffset = y * COLUMNS * 4;
        for (let x = 0; x < COLUMNS; x++) {
          const p = rowOffset + x * 4;
          const r = (gridA[p] * inv + gridB[p] * blend) | 0;
          const g = (gridA[p + 1] * inv + gridB[p + 1] * blend) | 0;
          const b = (gridA[p + 2] * inv + gridB[p + 2] * blend) | 0;
          const lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;

          ctx.fillStyle = `rgb(${r},${g},${b})`;
          ctx.fillText(NUMBER_RAMP[(lum * rampMax) | 0], x * charW, dy);
        }
      }
```

- **RGB lerp:** `(a * (1 - blend) + b * blend) | 0` truncates to an integer without `Math.floor` call overhead.
- **Luma & glyph selection:** Rec. 601 weights (`0.299R + 0.587G + 0.114B`) map the interpolated color onto `NUMBER_RAMP`.

---

## 8. Playback Controls & Edge Cases

- **Pause / Play (`toggleBtn`):** Stores `pausedAt = performance.now() - phaseStart` on pause and restores `phaseStart` on resume so mid-morph progress isn't lost.
- **Prev / Next (`jump(step)`):** Uses `(currentIdx + step + images.length) % images.length` for safe wrap-around, sets `lastBlend = -1` to force a redraw, and resets `pausedAt = 0`.

---

## 9. Known Quirks & Audit Notes

1. **Duplicate `#title` CSS rule:** The second `#title` block sets `white-space: nowrap; overflow: hidden; text-overflow: ellipsis;`, overriding the earlier `white-space: normal` rule. Remove the duplicate rule to show full titles.
2. **Aspect-ratio locking:** `rows` is computed solely from `images[0]`; paintings with markedly different aspect ratios will stretch or compress to fit the shared grid.
3. **Single-image guard:** `jump()` returns early when `images.length < 2`, and `hold` does not enter `morph` unless `images.length > 1`.