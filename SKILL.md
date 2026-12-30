---
name: alpha-cleaner
description: Inspect and clean RGBA PNG/WebP/TGA images that have hidden background RGB data in A==0 pixels, low-alpha (A=1..3) noise floors, or isolated semi-transparent background specks (common in AI-generated transparent assets). Use when an image has bloated PNG size, hidden gray/textured backgrounds when alpha is disabled, or starry dots in Photoshop/game engines.
---

# Alpha Cleaner

Detects and cleans two common artifacts in AI-generated or matted RGBA assets:
1. **Non-zero RGB in `A == 0` pixels** (e.g. hidden cement/gray background causing 3x–4x PNG file size bloat).
2. **Low-alpha noise floor & isolated specks** (e.g. `A = 2` background specks and grainy outer glow edges).

## Quick Usage (Agent CLI)

All commands run via `scripts/clean_alpha.py` relative to this skill directory.

### 1. Inspect before modifying (recommended)
```powershell
python "<skill_dir>/scripts/clean_alpha.py" --inspect --json "<path_or_dir>"
```
Returns `needs_clean`, `a0_nonblack_rgb_pixels`, `low_alpha_noise_pixels`, and `far_background_specks`.

### 2. Clean images
- Output `<stem>_clean.png` next to each source file:
  ```powershell
  python "<skill_dir>/scripts/clean_alpha.py" --json "<path_or_dir>"
  ```
- Overwrite in-place:
  ```powershell
  python "<skill_dir>/scripts/clean_alpha.py" --inplace --json "<path_or_dir>"
  ```
- Batch clean a folder recursively into an output directory:
  ```powershell
  python "<skill_dir>/scripts/clean_alpha.py" -r --out-dir "<out_dir>" --json "<folder>"
  ```

### Options
- `--threshold <N>`: Alpha noise floor cutoff (default: `3`).
- `--no-glow-smooth`: Disable gentle smoothing on faint outer glow (`A < 24`).
- `--bleed-px <N>`: Dilate nearest foreground RGB by `N` pixels into adjacent `A == 0` edges to prevent dark fringes under straight-alpha bilinear sampling (default: `0`).
- `--keep-format`: Preserve original `.webp` / `.tga` format on non-inplace outputs.
- `--dry-run`: Preview targets without writing files.

## Human Usage
Drag and drop one or more image files or folders directly onto `拖入图片或文件夹清理Alpha.bat`.
