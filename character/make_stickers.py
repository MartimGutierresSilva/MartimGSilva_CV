"""Turn stickers/src/* into die-cut sticker PNGs (stickers/NN-name.png).

    python make_stickers.py [--sheet contact-sheet.png] [--only 04-msc ...]

Needs numpy, scipy, Pillow and Microsoft Edge or Chrome (used headless, only to rasterise).
Each sticker: artwork on white, outline following its contour, longest side 1024 px.
"""
import argparse
import base64
import math
import os
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = Path(__file__).resolve().parent
SRC, OUT = HERE / "stickers" / "src", HERE / "stickers"
SIZE, BORDER = 1024, 28  # final longest side / white border, px
SS = 2  # supersampling while cutting

# name -> (source file, gap-closing radius in final px, optional badge colour)
# A larger radius merges separate letters into one smooth plate.
STICKERS = {
    "01-ucp": ("ucp-seal-white.svg", 60, "#03296A"),  # official white seal on Católica navy
    "02-cbqf": ("cbqf.svg", 200, None),
    "03-inesctec": ("inesctec-mark.svg", 30, None),
    "04-msc": ("04-msc.svg", 30, None),
    "05-fraunhofer": ("fraunhofer.svg", 200, None),
    "06-brain": ("06-brain.svg", 30, None),
    "07-ecg": ("07-ecg.svg", 24, None),
    "08-eye": ("08-eye.svg", 24, None),
    "09-trophy": ("09-trophy.svg", 30, None),
    "10-iheartai": ("10-iheartai.svg", 40, None),
    "11-oxford": ("oxford.png", 30, None),
    "12-best-paper": ("12-best-paper.svg", 30, None),
    "13-national-winner": ("13-national-winner.svg", 30, None),
    "14-experience": ("14-experience.svg", 24, None),
}


def find_browser():
    for var in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            p = Path(os.environ.get(var, "")) / rel
            if p.is_file():
                return str(p)
    raise SystemExit("Microsoft Edge or Chrome not found")


def wait_for_png(path, timeout=40):
    """Edge's launcher exits before the screenshot is on disk, so wait for a complete file."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            return Image.open(path).convert("RGBA")
        except OSError:  # missing, or still being written
            time.sleep(0.15)
    raise RuntimeError(f"no screenshot after {timeout}s: {path.name}")


def rasterise(browser, src, badge, px, tmp):
    """Render an image file on a transparent page, trimmed to its visible pixels."""
    mime = "image/svg+xml" if src.suffix == ".svg" else "image/png"
    data = base64.b64encode(src.read_bytes()).decode()
    disc = f"background:{badge};border-radius:50%;padding:{px // 18}px;" if badge else ""
    page = tmp / f"{src.stem}.html"
    page.write_text(
        "<body style='margin:0;background:transparent'>"
        f"<img style='display:block;box-sizing:border-box;width:{px}px;height:{px}px;object-fit:contain;{disc}'"
        f" src='data:{mime};base64,{data}'>",
        encoding="utf-8",
    )
    shot = tmp / f"{src.stem}.png"
    subprocess.run(
        [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
         "--default-background-color=00000000", "--force-device-scale-factor=1",
         f"--window-size={px},{px + 200}", f"--user-data-dir={tmp / ('profile-' + src.stem)}",
         f"--screenshot={shot}", page.as_uri()],
        check=True, capture_output=True, timeout=50,
    )
    im = wait_for_png(shot).crop((0, 0, px, px))
    box = im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    if not box:
        raise RuntimeError(f"{src.name} rendered empty")
    return im.crop(box)


def die_cut(art, close):
    b, close = BORDER * SS, close * SS
    scale = (SIZE * SS - 2 * b - 4) / max(art.size)
    art = art.resize([max(1, round(s * scale)) for s in art.size], Image.LANCZOS)
    pad = b + close + 4
    w, h = art.width + 2 * pad, art.height + 2 * pad
    canvas = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    canvas.alpha_composite(art, (pad, pad))
    solid = np.zeros((h, w), bool)
    solid[pad:-pad, pad:-pad] = np.asarray(art.getchannel("A")) > 127
    # grow by border + close, fill holes, shrink by close: rounded outline, no tiny notches
    grown = ndi.binary_fill_holes(ndi.distance_transform_edt(~solid) <= b + close)
    grown = np.pad(grown, 2)
    signed = ndi.distance_transform_edt(grown)[2:-2, 2:-2] - close
    alpha = np.clip(signed + 0.5, 0, 1)
    canvas.putalpha(Image.fromarray((alpha * 255).round().astype("uint8")))
    out = canvas.crop(canvas.getchannel("A").getbbox())
    k = SIZE / max(out.size)
    size = [max(1, round(s * k)) for s in out.size]
    # colour is opaque everywhere (white outside), so RGB and alpha resize independently: no dark fringe
    rgb = out.convert("RGB").resize(size, Image.LANCZOS)
    rgb.putalpha(out.getchannel("A").resize(size, Image.LANCZOS))
    return rgb


def sheet(paths, dest, cell=380, cols=5):
    rows = math.ceil(len(paths) / cols)
    im = Image.new("RGBA", (cols * cell, rows * (cell + 110)), "#e2a07c")
    for i, p in enumerate(paths):
        s = Image.open(p)
        x, y = (i % cols) * cell, (i // cols) * (cell + 110)
        for box, dy in ((cell - 30, 15), (90, cell + 5)):  # large, then at roughly on-face size
            t = s.copy()
            t.thumbnail((box, box), Image.LANCZOS)
            im.alpha_composite(t, (x + (cell - t.width) // 2, y + dy + (box - t.height) // 2))
    im.convert("RGB").save(dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet")
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()
    names = args.only or list(STICKERS)
    browser = find_browser()

    def make(name):
        src, close, badge = STICKERS[name]
        im = die_cut(rasterise(browser, SRC / src, badge, SIZE * SS, tmp), close)
        im.save(OUT / f"{name}.png", optimize=True)
        return f"{name}.png {im.width}x{im.height} aspect {im.width / im.height:.2f}"

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        tmp = Path(d)
        with ThreadPoolExecutor(3) as pool:
            for line in pool.map(make, names):
                print(line)
    if args.sheet:
        sheet([OUT / f"{n}.png" for n in STICKERS], args.sheet)


if __name__ == "__main__":
    main()
