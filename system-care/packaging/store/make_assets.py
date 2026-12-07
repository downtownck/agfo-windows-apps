# -*- coding: utf-8 -*-
"""Store paket logolarini assets/agfo.ico'dan uretir (Pillow). Kullanim: python make_assets.py <system-care klasoru> <hedef klasor>"""
import pathlib
import sys

from PIL import Image

SIZES = {'StoreLogo.png': (50, 50), 'Square44x44Logo.png': (44, 44), 'Square150x150Logo.png': (150, 150), 'Wide310x150Logo.png': (310, 150),
         'Square44x44Logo.targetsize-256_altform-unplated.png': (256, 256)}


def main(src, dest):
    ico = Image.open(pathlib.Path(src) / 'assets' / 'agfo.ico')
    best = max(getattr(ico, 'ico').sizes(), key=lambda s: s[0]) if hasattr(ico, 'ico') else ico.size
    ico.size = best
    base = ico.convert('RGBA')
    out = pathlib.Path(dest)
    out.mkdir(parents=True, exist_ok=True)
    for name, (w, h) in SIZES.items():
        side = int(min(w, h) * (0.8 if w != h else 1.0))
        img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        logo = base.resize((side, side), Image.LANCZOS)
        img.paste(logo, ((w - side) // 2, (h - side) // 2), logo)
        img.save(out / name)
    return sorted(SIZES)


if __name__ == '__main__':
    print('\n'.join(main(sys.argv[1], sys.argv[2])))
