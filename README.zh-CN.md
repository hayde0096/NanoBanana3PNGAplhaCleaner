# Alpha Cleaner

[English](./README.md) | 简体中文

一个同时面向 **人类用户**（拖放即用 `.exe`）与 **AI Agent**（`--json` 结构化命令行 + `SKILL.md`）的透明图（RGBA）清理工具。

专门解决 AI 生图 / 抠图管线导出透明 PNG 时的两个常见暗坑：
1. **透明区残留完整背景 RGB**（`A == 0`）：隐藏 Alpha 通道后能看到灰墙或原画背景，导致 PNG 体积虚胖 3~4 倍，且易在游戏引擎双线性采样时产生边缘渗色。
2. **极低 Alpha 底噪与孤立散点**（如 `A = 1~3`）：肉眼直接预览不易察觉，但在 Photoshop 载入透明选区、叠加图层、拉曲线，或引擎使用 `alpha > 0` 裁剪时会出现满屏散点与光晕颗粒。

---

## 效果对比（可复现）

![Alpha Cleaner 3x2 Comparison](./docs/comparison.png)

- **上行（带 Alpha 通道）**：三阶段视觉表现几乎一致，体积从 **5,925 KB** 降至 **1,349 KB**（**-77.2%**）。
- **下行（剥离 Alpha 通道）**：原图露出整面水泥灰背景；单纯把 `A==0` 归零后，四角、底部与星光周围仍残留 **11,129 个** 孤立低 Alpha 噪点；经 Alpha Cleaner 完整处理后背景彻底纯净。

仓库已内置原图 [examples/TestBANANA.png](./examples/TestBANANA.png)，可直接复现以上对比结果：
```bash
python scripts/clean_alpha.py --inspect --json examples/TestBANANA.png
python scripts/clean_alpha.py examples/TestBANANA.png
```

---

## 人类用法（开箱即用）

1. 前往 [Releases](https://github.com/hayde0096/NanoBanana3PNGAplhaCleaner/releases) 下载 `alpha_cleaner.exe`（无需安装 Python）。
2. 直接把 **单张或多张图片** 或 **整个文件夹** 拖到 `alpha_cleaner.exe`（或 `拖入图片或文件夹清理Alpha.bat`）上。
3. 默认在同目录输出 `原文件名_clean.png`（不覆盖原图），并在窗口显示清理前后体积对比。
4. 支持格式：`.png` / `.webp` / `.tga`。

---

## Agent / 命令行用法

仓库根目录自带 [SKILL.md](./SKILL.md)，可直接作为 Antigravity / Claude Code / Codex Skill 使用。

### 1. 先诊断再处理（只读）
```bash
alpha_cleaner.exe --inspect --json path/to/image_or_folder
```
返回每个文件的 `needs_clean`、`a0_nonblack_rgb_pixels`（`A==0` 残余 RGB 像素数）、`low_alpha_noise_pixels`、`far_background_specks`（孤立背景散点数）。

### 2. 清理并输出 JSON
```bash
# 生成 _clean.png
alpha_cleaner.exe --json path/to/image.png

# 原地覆盖
alpha_cleaner.exe --inplace --json path/to/image.png

# 递归处理文件夹到指定输出目录
alpha_cleaner.exe -r --out-dir ./cleaned --json ./assets
```

### 常用参数
- `--inspect`：仅检测诊断，不写文件
- `--inplace`：直接覆盖原文件（自动保持 `.png`、无损精确 `.webp` 或 `.tga` 原格式）
- `--out-dir <DIR>`：指定输出目录
- `--keep-format`：非原地输出时保留源格式扩展名（默认输出 `.png`）
- `-r, --recursive`：递归扫描子目录
- `--threshold <N>`：Alpha 底噪阈值（默认 `3`）
- `--no-glow-smooth`：关闭微弱半透明光晕（`A < 24`）平滑
- `--bleed-px <N>`：在前景外侧 `A == 0` 边缘保留 `N` 像素最近邻前景 RGB 扩色，防止直通 Alpha 双线性采样出现暗黑边（默认 `0`）
- `--dry-run`：试运行，不实际写文件
- `--json`：输出机器可解析的 JSON
- `--no-pause`：在资源管理器启动后不暂停等待按键

---

## 从源码运行与打包

```bash
pip install -r requirements.txt
python scripts/clean_alpha.py --inspect --json examples/TestBANANA.png

# 打包单文件 exe
pip install pyinstaller
python -m PyInstaller --onefile --console --name alpha_cleaner scripts/clean_alpha.py
```

## 开源协议

[MIT](./LICENSE)
