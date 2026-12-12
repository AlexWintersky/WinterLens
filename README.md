<div align="center">

# Winter Lens

**Magnify what’s under your cursor while keeping the rest of your screen in view.**

[![Windows x64](https://img.shields.io/badge/Windows-10%20%2F%2011%20x64-2563A6)](#quick-start)
[![Python 3.13](https://img.shields.io/badge/Python-3.13-345675)](#development)
[![MIT](https://img.shields.io/badge/License-MIT-16796D)](LICENSE)

**[Download WinterLens.exe](https://github.com/AlexWintersky/WinterLens/raw/HEAD/WinterLens.exe)** · [SHA-256](SHA256SUMS.txt) · [Português (Brasil)](README.pt-BR.md)

<img src="panel.png" width="448" alt="Winter Lens settings in Brazilian Portuguese, showing 3× zoom and a 500 × 500 pixel lens">

</div>

## Quick start

Run **WinterLens.exe** on 64-bit Windows. It starts in the system tray and needs no installer or separate Python runtime. Point at a small label, press <kbd>Alt</kbd> + <kbd>J</kbd>, and click through the lens to use the app underneath. Press the shortcut again to return to normal.

> **Mouse tip** · Map Alt + J to a spare mouse button to toggle the lens with one hand.

| Control | Action |
| --- | --- |
| <kbd>Alt</kbd> + <kbd>J</kbd> | Toggle magnification in any app where the shortcut is available |
| <kbd>Shift</kbd> + wheel ↑ / ↓ | Zoom in or out in 0.25× steps while the lens is on |
| Left-click the tray icon | Open settings. Launching the app again also opens this panel |
| Right-click → **Sair** | Exit completely |

The panel is in Brazilian Portuguese. **Ampliação** controls zoom (1.25×–12×). **Tamanho da lupa** changes the side length (150–1,500 px in 50 px steps). **Restaurar** resets both to **3×** and **500 × 500 px**.

## How the lens works

- **Pointer alignment.** At a screen edge, the lens shifts inward and the source rectangle moves with it. The point under the cursor stays aligned with the underlying control to within pixel rounding.
- **Native rendering.** Python handles window messages and coordinates. The Windows Magnification API scales the image in a transparent, click-through overlay. When you turn the lens off, Winter Lens stops the tracking timer and removes the mouse hook.
- **Local settings.** Only zoom and lens size are saved in `%LOCALAPPDATA%\WinterLens\settings.txt`. The app works offline and saves no screenshots or usage history.

Protected content and exclusive full-screen apps may appear blank. If Alt + J is already taken, free the shortcut and restart Winter Lens.

## Development

Use 64-bit Python 3.13 on Windows. Close the running app before testing or rebuilding. From Command Prompt, run

```bat
git clone https://github.com/AlexWintersky/WinterLens.git
cd WinterLens
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements-build.txt
python test_lens.py
compilar.cmd
```

To run from source, install only `requirements.txt` and use `python winterlens.py`. The test exercises edge coordinates, negative monitor positions, wheel increments and the lens lifecycle with simulated cursor and tray events. Check the real tray and mouse behavior on an interactive desktop. Pillow is optional for regenerating the icon with `icon.py`.

## Contributing

[Report an issue](https://github.com/AlexWintersky/WinterLens/issues) with your Windows version, display scaling, monitor layout and steps to reproduce the problem.

[MIT License](LICENSE) · [AlexWintersky](https://github.com/AlexWintersky)
