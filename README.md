# Alpha Cleaner

English | [简体中文](./README.zh-CN.md)

A lightweight RGBA image cleaner designed for both **humans** (drag-and-drop `.exe`) and **AI agents** (structured `--json` CLI + `SKILL.md`).

It fixes two common issues found in AI-generated or matted transparent PNG assets:
1. **Hidden background RGB in `A == 0` pixels**: Disabling the alpha channel reveals a full textured background (e.g. a gray cement wall), bloating PNG file sizes by 3x–4x and causing color bleeding under bilinear filtering in game engines.
2. **Low-alpha noise floor & isolated specks (`A = 1..3`)**: Invisible in normal previews, but exposed as scattered dots and grainy halos in Photoshop (when loading transparency selections, stacking layers, or adjusting curves) and in shaders using `alpha > 0` clipping.

---

## Visual Comparison (Reproducible)

![Alpha Cleaner 3x2 Comparison](./docs/comparison.png)

- **Top row (With Alpha)**: Visually identical across all three stages, while file size drops from **5,925 KB** to **1,349 KB** (**-77.2%**).
- **Bottom row (Alpha Stripped)**: The original image hides a full cement-gray wall; zeroing `A == 0` alone still leaves **11,129** isolated low-alpha specks around the corners and sparkles; Alpha Cleaner removes both cleanly.

The original sample [examples/TestBANANA.png](./examples/TestBANANA.png) is included so you can reproduce these results directly:
```bash
python scripts/clean_alpha.py --inspect --json examples/TestBANANA.png
python scripts/clean_alpha.py examples/TestBANANA.png
```

---

## For Humans (Drag & Drop)

1. Download `alpha_cleaner.exe` from [Releases](https://github.com/hayde0096/NanoBanana3PNGAplhaCleaner/releases) (no Python installation required).
2. Drag and drop **one or more images** or **entire folders** directly onto `alpha_cleaner.exe` (or `拖入图片或文件夹清理Alpha.bat`).
3. Outputs `<filename>_clean.png` in the same folder by default (without overwriting originals) and displays size savings in the console.
4. Supported formats: `.png`, `.webp`, `.tga`.

---

## For AI Agents & CLI

This repository includes [SKILL.md](./SKILL.md) and can be used directly as an Antigravity / Claude Code / Codex Skill.

### 1. Inspect before modifying (read-only)
```bash
alpha_cleaner.exe --inspect --json path/to/image_or_folder
```
Reports `needs_clean`, `a0_nonblack_rgb_pixels`, `low_alpha_noise_pixels`, and `far_background_specks` per file.

### 2. Clean with JSON output
```bash
# Output <stem>_clean.png next to source
alpha_cleaner.exe --json path/to/image.png

# Overwrite in-place
alpha_cleaner.exe --inplace --json path/to/image.png

# Recursively process a folder into a target directory
alpha_cleaner.exe -r --out-dir ./cleaned --json ./assets
```

### Options
- `--inspect`: Diagnose only without writing files
- `--inplace`: Overwrite source files in-place (preserving `.png`, lossless exact `.webp`, or `.tga` format)
- `--out-dir <DIR>`: Write cleaned files to a target directory
- `--keep-format`: Preserve original `.webp` / `.tga` extension when writing non-inplace outputs (defaults to `.png`)
- `-r, --recursive`: Scan subdirectories recursively
- `--threshold <N>`: Low-alpha noise floor cutoff (default: `3`)
- `--no-glow-smooth`: Disable gentle smoothing on faint outer glow (`A < 24`)
- `--bleed-px <N>`: Dilate nearest foreground RGB by `N` pixels into adjacent `A == 0` edges to prevent dark fringes under straight-alpha bilinear texture filtering (default: `0`)
- `--dry-run`: Preview targets without writing files
- `--json`: Output machine-readable JSON
- `--no-pause`: Do not pause on exit when invoked from Explorer

---

## Build from Source

```bash
pip install -r requirements.txt
python scripts/clean_alpha.py --inspect --json examples/TestBANANA.png

# Build standalone Windows executable
pip install pyinstaller
python -m PyInstaller --onefile --console --name alpha_cleaner scripts/clean_alpha.py
```

## License

[MIT](./LICENSE)
