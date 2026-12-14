# ![LensNado — Linux Image Viewer](assets/cover.png)

Browse folders, zoom in on details, and check transparent artwork against black, white, or a checkerboard. LensNado runs locally on Linux and saves edits as new PNG files so originals stay intact.

![LensNado displaying the PulseNado banner](assets/preview.png)

## install

Run these commands as your normal desktop user.

```bash
git clone https://github.com/cuzzaintit321/LensNado.git
cd LensNado
bash install.sh
~/.local/bin/lensnado
```

If you downloaded the ZIP, extract it and run the last two commands from the extracted folder. Launch LensNado from the applications menu, use Open With in your file manager, or run `~/.local/bin/lensnado`. Your default image viewer stays unchanged.

The installer checks for Python 3 and PyQt5, and offers system packages via DNF, APT or pacman if the bindings are missing. Package availability varies by release. Other systems with PyQt5 can run `python3 lensnado.py` directly. Optional Qt image plugins enable formats such as WebP and TIFF. Animated and multipage files show the first frame. SVG files are rasterized. Images above 100 megapixels are rejected when the decoder reports the size up front.

## controls

- Drop a folder or images onto the window. Opening one file also loads its folder for browsing. Ctrl+O opens files and Ctrl+Shift+O opens a folder.
- Left and right arrows browse in natural filename order. Scroll to zoom at the pointer and drag to pan. Double-click toggles fit and actual size. F fits without enlarging, 1 shows actual size and F11 toggles full screen.
- B cycles checkerboard, black and white backgrounds. These previews never change the image.
- R rotates clockwise. C starts cropping. Drag a rectangle and press Enter to apply or Escape to cancel. Ctrl+R discards all edits since opening or saving.
- Ctrl+Shift+S saves a new PNG and switches to that copy. Existing files are never overwritten. Export preserves transparency but may change metadata, animation, bit depth or color profiles. Keep originals.
- I displays file information. Ctrl+Q quits.

Run tests with `QT_QPA_PLATFORM=offscreen /usr/bin/python3 -m unittest -v` with QtTest installed.

## remove

Close the viewer and remove only the installed files.

```bash
rm -f ~/.local/bin/lensnado ~/.local/share/applications/lensnado.desktop ~/.local/share/lensnado/{lensnado.py,lensnado.png}
```

## license

Copyright © 2026 Jason Paul Edwards. All rights reserved. See [LICENSE](LICENSE) for terms and licensing inquiries.
