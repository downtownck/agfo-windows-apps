# -*- coding: utf-8 -*-
"""AGFO System Care - 4.9 sol menu icin renkli simgeler.

Simgeler assets/navicons/*.png dosyalaridir (48 px): Noto Color Emoji (Google, Apache-2.0) gliflerinden paket hazirlanirken
cizilmistir; boylece her bilgisayarda ayni renkli gorunur (Windows'un renkli emoji yazitipi Pillow ile her surumde cizilemiyor).
PNG yoksa emoji yazitipinden, o da olmazsa sayfanin rengiyle yuvarlak koseli rozet ve bas harf kullanilir. tkinter gerektirmez.
"""
import os
import pathlib

# sayfa basligi -> (emoji, rozet rengi)
ICONS = {
    'Genel bakış': ('\U0001F3E0', '#e8833a'), 'Motorlar': ('\u2699', '#7a8794'),
    'Temizlik': ('\U0001F9F9', '#2fa86b'), 'Bloatware': ('\U0001F5D1', '#d9534f'), 'Dosya düzeni': ('\U0001F4C1', '#e3b04b'),
    'Çift dosyalar': ('\U0001F5C2', '#c08401'),
    'İnce ayarlar': ('\U0001F39B', '#7c3aed'), 'Windows özellikleri': ('\U0001F9EA', '#0ea5e9'),
    'Çalışan uygulamalar': ('\U0001F4CA', '#2f7fc1'), 'Servisler': ('\U0001F9E9', '#8b5cf6'), 'Başlangıç': ('\U0001F680', '#f97316'),
    'Bakım ve sağlık': ('\U0001FA7A', '#14b8a6'), 'Zamanlanmış bakım': ('\u23F0', '#ef4444'), 'Güç ve performans': ('\u26A1', '#eab308'),
    'Programlar': ('\U0001F4E6', '#a16207'), 'Uygulama güncellemeleri': ('\U0001F504', '#2563eb'), 'Uygulama kur': ('\U0001F4E5', '#16a34a'),
    'İnternet hızı': ('\U0001F4F6', '#0891b2'), 'DNS yönetimi': ('\U0001F310', '#3b82f6'), 'VPN': ('\U0001F512', '#64748b'),
    'Ağ tarayıcı': ('\U0001F4E1', '#0d9488'), 'Ağ testleri': ('\U0001F50D', '#6366f1'),
    'SSH sunucularım': ('\U0001F5A5', '#475569'), 'SSH oturumları': ('\U0001F4BB', '#334155'),
    'Sistem özeti': ('\U0001F4CB', '#2f5d8a'), 'Aygıt yöneticisi': ('\U0001F50C', '#9333ea'), 'Disk sağlığı': ('\U0001F4BD', '#0f766e'),
    'Sürücüler': ('\U0001F6E0', '#ea580c'), 'Sürücü deposu': ('\U0001F5C4', '#78716c'), 'Üretici desteği': ('\U0001F3ED', '#57534e'),
    'NVIDIA': ('\U0001F7E9', '#76b900'), 'AMD': ('\U0001F7E5', '#ed1c24'), 'Aygıt temizliği': ('\U0001F47B', '#a78bfa'),
    'Kol / Gamepad': ('\U0001F3AE', '#db2777'),
}
DEFAULT = ('\u2B50', '#64748b')
ASSET_DIR = pathlib.Path(__file__).resolve().parent / 'assets' / 'navicons'
FILES = {'Genel bakış': 'genel-bakis', 'Motorlar': 'motorlar', 'Temizlik': 'temizlik', 'Bloatware': 'bloatware', 'Dosya düzeni': 'dosya-duzeni', 'Çift dosyalar': 'cift-dosyalar', 'İnce ayarlar': 'ince-ayarlar', 'Windows özellikleri': 'windows-ozellikleri', 'Çalışan uygulamalar': 'calisan-uygulamalar', 'Servisler': 'servisler', 'Başlangıç': 'baslangic', 'Bakım ve sağlık': 'bakim-ve-saglik', 'Zamanlanmış bakım': 'zamanlanmis-bakim', 'Güç ve performans': 'guc-ve-performans', 'Programlar': 'programlar', 'Uygulama güncellemeleri': 'uygulama-guncellemeleri', 'Uygulama kur': 'uygulama-kur', 'İnternet hızı': 'internet-hizi', 'DNS yönetimi': 'dns-yonetimi', 'VPN': 'vpn', 'Ağ tarayıcı': 'ag-tarayici', 'Ağ testleri': 'ag-testleri', 'SSH sunucularım': 'ssh-sunucularim', 'SSH oturumları': 'ssh-oturumlari', 'Sistem özeti': 'sistem-ozeti', 'Aygıt yöneticisi': 'aygit-yoneticisi', 'Disk sağlığı': 'disk-sagligi', 'Sürücüler': 'suruculer', 'Sürücü deposu': 'surucu-deposu', 'Üretici desteği': 'uretici-destegi', 'NVIDIA': 'nvidia', 'AMD': 'amd', 'Aygıt temizliği': 'aygit-temizligi', 'Kol / Gamepad': 'kol-gamepad'}


def png_path(title):
    """Sayfanin hazir simge dosyasi (yoksa varsayilan yildiz; o da yoksa None)."""
    p = ASSET_DIR / (FILES.get((title or '').strip(), 'default') + '.png')
    return p if p.is_file() else None
EMOJI_FONTS = ('seguiemj.ttf',)


def icon_for(title):
    return ICONS.get((title or '').strip(), DEFAULT)


def emoji_font_path():
    """Windows'un renkli emoji yazitipi (yoksa None)."""
    windir = os.environ.get('WINDIR') or os.environ.get('SystemRoot') or r'C:\Windows'
    for name in EMOJI_FONTS:
        p = pathlib.Path(windir) / 'Fonts' / name
        if p.exists():
            return str(p)
    for p in ('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf', '/usr/share/fonts/noto/NotoColorEmoji.ttf'):   # Linux (testler / onizleme)
        if os.path.exists(p):
            return p
    return None


def _badge(Image, ImageDraw, ImageFont, title, color, px):
    """Yazitipi yoksa: renkli yuvarlak koseli rozet + beyaz bas harf."""
    s = px * 4
    img = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=s // 4, fill=color)
    letter = (title or '?').strip()[:1].upper()
    try:
        font = ImageFont.truetype('DejaVuSans-Bold.ttf', int(s * 0.62))
    except OSError:
        try:
            font = ImageFont.load_default(size=int(s * 0.62))
        except TypeError:                                          # eski Pillow
            font = ImageFont.load_default()
    box = d.textbbox((0, 0), letter, font=font)
    d.text(((s - (box[2] - box[0])) / 2 - box[0], (s - (box[3] - box[1])) / 2 - box[1]), letter, font=font, fill='#ffffff')
    return img.resize((px, px), Image.LANCZOS)


def render(title, px=20, font_path=None, use_png=True):
    """PIL RGBA gorseli (Pillow yoksa None). Once hazir PNG; font_path=False: emoji denenmez (testler)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    pp = png_path(title) if use_png else None
    if pp:
        try:
            return Image.open(pp).convert('RGBA').resize((px, px), Image.LANCZOS)
        except OSError:
            pass
    emoji, color = icon_for(title)
    fp = emoji_font_path() if font_path is None else font_path
    if fp:
        try:
            big = 109                                              # Segoe UI Emoji renkli katmanlari bu boyutta net
            font = ImageFont.truetype(fp, big)
            img = Image.new('RGBA', (big * 2, big * 2), (0, 0, 0, 0))
            ImageDraw.Draw(img).text((big // 3, big // 3), emoji, font=font, embedded_color=True)
            bbox = img.getbbox()
            solid = sum(1 for px in img.getdata() if px[3] > 200)
            if bbox and solid > 0.05 * (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]):   # yazitipi bos / tek renk cizdiyse rozet
                img = img.crop(bbox)
                w, h = img.size
                side = max(w, h)
                sq = Image.new('RGBA', (side, side), (0, 0, 0, 0))
                sq.paste(img, ((side - w) // 2, (side - h) // 2))
                return sq.resize((px, px), Image.LANCZOS)
        except (OSError, ValueError, TypeError):
            pass
    return _badge(Image, ImageDraw, ImageFont, title, color, px)
