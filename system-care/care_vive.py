# -*- coding: utf-8 -*-
"""AGFO System Care 4.6 — ViVeTool (thebookisclosed/ViVe, GPL-3.0) ile Windows'un gizli / kademeli acilan ozelliklerini
(feature ID) yonetme. Salt mantik; arayuz sc_vive.py.

ViVeTool depoya konmaz: ilk kullanimda resmi GitHub surumu indirilir ve SHA-256 ile dogrulanir (surum sabitlenmistir).
Her degisiklikten once mevcut ozel yapilandirmalar /export ile yedeklenir; geri almak /import /replace ile birebirdir."""
from __future__ import annotations

import json
import os
import pathlib
import re

VERSION = '0.3.4'
REPO_URL = 'https://github.com/thebookisclosed/ViVe'
ASSETS = {
    'x64': ('https://github.com/thebookisclosed/ViVe/releases/download/v0.3.4/ViVeTool-v0.3.4-IntelAmd.zip',
            'cc27f073f3fe5dd2c3d947faf558fd4b2f8e34454f812689b0d65ee8a52e4147'),
    'arm64': ('https://github.com/thebookisclosed/ViVe/releases/download/v0.3.4/ViVeTool-v0.3.4-SnapdragonArm64.zip',
              '30ad9a4912686355bfce60e1d7bef608735475b7e2160d67418eed8f5e3ba8c7'),
}
HOSTS = ('github.com', 'githubusercontent.com')
MIN_BUILD = 18963
EXE = 'ViVeTool.exe'
DICT = 'FeatureDictionary.pfs'
_ID = re.compile(r'^\d{1,10}$')


def arch():
    a = (os.environ.get('PROCESSOR_ARCHITEW6432') or os.environ.get('PROCESSOR_ARCHITECTURE') or '').upper()
    return 'arm64' if 'ARM' in a else 'x64'


def tool_dir(app_data_dir):
    return pathlib.Path(app_data_dir) / 'tools' / 'vivetool'


def find_exe(app_data_dir):
    d = tool_dir(app_data_dir)
    if not d.is_dir():
        return None
    hits = [p for p in d.rglob(EXE)]
    return hits[0] if hits else None


def install(app_data_dir, core, progress=None, should_stop=None):
    """Resmi surumu indirir (SHA-256 sabit), guvenli acar. Dondurur: ViVeTool.exe yolu."""
    url, sha = ASSETS[arch()]
    d = tool_dir(app_data_dir)
    z = d.parent / ('ViVeTool-v%s-%s.zip' % (VERSION, arch()))
    core.download(url, z, HOSTS, progress=progress, should_stop=should_stop, sha256=sha, max_bytes=20 * 1024 * 1024)
    try:
        return core.safe_extract(z, d, EXE)
    finally:
        try:
            z.unlink()
        except OSError:
            pass


# --------------------------------------------------------------------------- komutlar
def clean_ids(text):
    """'41415841, 39809531' -> ['41415841', '39809531']; gecersizler atilir, sira korunur, tekrar yok."""
    out = []
    for p in re.split(r'[\s,;]+', str(text or '')):
        if _ID.match(p) and p not in out and int(p) > 0:
            out.append(p)
    return out


def cmd(exe, action, ids=(), variant=None, filename=None, replace=False):
    exe = str(exe)
    if action in ('enable', 'disable', 'reset'):
        ids = clean_ids(','.join(ids) if isinstance(ids, (list, tuple)) else ids)
        if not ids:
            raise ValueError('Özellik kimliği (ID) gerekli.')
        c = [exe, '/' + action, '/id:' + ','.join(ids)]
        if action == 'enable' and variant not in (None, ''):
            v = int(variant)
            if not 0 <= v <= 63:
                raise ValueError('Varyant 0-63 arası olmalı.')
            c.append('/variant:%d' % v)
        return c
    if action == 'query':
        return [exe, '/query'] + (['/id:' + ','.join(clean_ids(','.join(ids)))] if ids else [])
    if action in ('fullreset', 'lkgstatus', 'fixlkg', 'changestamp'):
        return [exe, '/' + action]
    if action == 'export':
        return [exe, '/export', '/filename:' + str(filename)]
    if action == 'import':
        return [exe, '/import', '/filename:' + str(filename)] + (['/replace'] if replace else [])
    raise ValueError(action)


def needs_admin(action):
    return action not in ('query', 'lkgstatus', 'changestamp')


# --------------------------------------------------------------------------- cikti ayristirma
_HEAD = re.compile(r'^\[(\d+)\](?:\s+\((.+)\))?\s*$')
_KV = re.compile(r'^\s*([A-Za-z]+)\s*:\s*(.*?)\s*$')


def parse_query(lines):
    """ViVeTool /query ciktisi -> [{'id','name','priority','state','type','variant'}]."""
    out, cur = [], None
    for raw in lines or []:
        line = str(raw).rstrip()
        m = _HEAD.match(line.strip())
        if m:
            cur = {'id': m.group(1), 'name': m.group(2) or '', 'priority': '', 'state': '', 'type': '', 'variant': '0'}
            out.append(cur)
            continue
        if cur is None:
            continue
        kv = _KV.match(line)
        if not kv:
            continue
        k, v = kv.group(1).lower(), kv.group(2)
        if k in ('priority', 'state', 'type', 'variant'):
            cur[k] = re.sub(r'\s*\(\d+\)$', '', v).strip()
    return out


def is_user_override(c):
    return c.get('type', '').lower() == 'override' and c.get('priority', '').lower() in ('user', 'userpolicy', 'test')


STATE_TR = {'enabled': 'açık', 'disabled': 'kapalı', 'default': 'varsayılan'}


def state_tr(s):
    return STATE_TR.get((s or '').lower(), s or '')


# --------------------------------------------------------------------------- ozellik adi sozlugu
def load_dictionary(path):
    """FeatureDictionary.pfs: 'Ad,ID' satirlari -> [(ad, id)]."""
    out = []
    try:
        text = pathlib.Path(path).read_text(encoding='utf-8', errors='replace')
    except OSError:
        return out
    for line in text.splitlines():
        name, _, fid = line.rpartition(',')
        fid = fid.strip()
        if name and _ID.match(fid):
            out.append((name.strip(), fid))
    return out


def search(dictionary, query, limit=300):
    q = (query or '').strip().lower()
    if not q:
        return sorted(dictionary, key=lambda x: x[0].lower())[:limit]   # bos arama: ilk sayfa (alfabetik)
    terms = q.split()
    out = []
    for name, fid in dictionary:
        n = name.lower()
        if q == fid or all(t in n or t == fid for t in terms):
            out.append((name, fid))
            if len(out) >= limit:
                break
    return out


# ---------------------------------------------------------------- 4.6.2: okunur ad, alan, açıklama (yerel önbellek + AI)
def humanize(name):
    """'StartMenuRecommendedSectionToggle' -> 'Start Menu Recommended Section Toggle'."""
    s = re.sub(r'[_\-.]+', ' ', str(name or ''))
    s = re.sub(r'(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', ' ', s)
    s = re.sub(r'(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


# (anahtar kelimeler, Türkçe alan) — ilk eşleşen kazanır; kelimeler okunur ad üzerinde, küçük harfle aranır
AREAS = (
    (('start menu', 'startmenu', 'start '), 'Başlat menüsü'),
    (('taskbar', 'system tray', 'systray', 'tray '), 'Görev çubuğu'),
    (('file explorer', 'explorer', 'shell'), 'Dosya Gezgini / kabuk'),
    (('copilot', 'recall', 'click to do', ' ai ', 'semantic', 'studio effects'), 'Copilot / AI'),
    (('widget', 'news', 'feeds'), 'Pencere öğeleri'),
    (('search',), 'Arama'),
    (('settings', 'setting '), 'Ayarlar'),
    (('notification', 'toast', 'action center', 'quick settings'), 'Bildirim / hızlı ayarlar'),
    (('lock screen', 'lockscreen', 'login', 'logon', 'sign in', 'hello'), 'Kilit / oturum açma'),
    (('snap', 'window', 'desktop', 'virtual desktop', 'alt tab'), 'Pencere / masaüstü'),
    (('wifi', 'wi fi', 'network', 'ethernet', 'vpn', 'dns', 'cellular'), 'Ağ'),
    (('bluetooth',), 'Bluetooth'),
    (('audio', 'sound', 'volume', 'speaker', 'microphone', 'mic '), 'Ses'),
    (('display', 'hdr', 'brightness', 'monitor', 'graphics', 'gpu'), 'Ekran / grafik'),
    (('battery', 'power', 'energy', 'sleep'), 'Güç / pil'),
    (('update', 'windows update'), 'Windows Update'),
    (('defender', 'security', 'smart app', 'firewall', 'bitlocker', 'passkey'), 'Güvenlik'),
    (('store', 'app install', 'winget'), 'Microsoft Store / uygulama'),
    (('edge', 'browser', 'web '), 'Edge / web'),
    (('touch', 'pen', 'tablet', 'keyboard', 'mouse', 'gesture', 'input'), 'Giriş (dokunma/kalem/klavye)'),
    (('camera', 'webcam', 'photo', 'paint', 'snipping', 'notepad', 'clock'), 'Yerleşik uygulamalar'),
    (('phone', 'android', 'mobile'), 'Telefon bağlantısı'),
    (('narrator', 'accessibility', 'magnifier', 'voice access', 'caption'), 'Erişilebilirlik'),
    (('wsl', 'linux', 'sandbox', 'hyper v', 'dev drive', 'developer'), 'Geliştirici'),
    (('print', 'printer', 'scanner'), 'Yazıcı'),
    (('storage', 'disk', 'backup', 'one drive', 'onedrive'), 'Depolama / yedek'),
    (('game', 'gaming', 'xbox'), 'Oyun'),
)


def area(name):
    h = ' %s ' % humanize(name).lower()
    for keys, label in AREAS:
        # 'kelime ' (sonu boşluklu) tam kelime; diğerleri kelime başından önek olarak aranır
        if any(re.search(r'\b' + re.escape(k.strip()) + (r'\b' if k.endswith(' ') else ''), h) for k in keys):
            return label
    return ''


NOTES_FILE = 'vivetool-aciklamalar.json'


def load_notes(app_data_dir):
    try:
        d = json.loads((pathlib.Path(app_data_dir) / NOTES_FILE).read_text(encoding='utf-8'))
        return {str(k): str(v) for k, v in d.items() if re.fullmatch(r'\d{1,10}', str(k)) and str(v).strip()} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_notes(app_data_dir, notes):
    p = pathlib.Path(app_data_dir) / NOTES_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(notes, ensure_ascii=False, indent=0, sort_keys=True), encoding='utf-8')
    tmp.replace(p)


AI_LIMIT = 40


def ai_question(items):
    """items: [(id, ad)] -> AI'ya gidecek soru. Yanıt her satırda 'ID | açıklama' biçiminde istenir."""
    rows = '\n'.join('%s | %s' % (fid, name or '(adı bilinmiyor)') for fid, name in items[:AI_LIMIT])
    return ('Aşağıdaki Windows 11 özellik bayraklarını (ViVeTool feature ID, ad) Türkçe açıkla. Her biri için TEK satır yaz, biçim tam olarak: '
            'ID | ne işe yarar (en çok 20 kelime) | önerim: güvenli / deneysel / dokunma. Adından anlaşılmıyorsa "belirsiz" de, uydurma. '
            'Başka metin, başlık ya da madde işareti ekleme.\n\n' + rows)


def parse_ai_notes(text, ids):
    """'12345678 | açıklama | önerim: …' satırları -> {id: 'açıklama · önerim: …'}; yalnız istenen ID'ler kabul edilir."""
    want, out = set(str(i) for i in ids), {}
    for raw in str(text or '').splitlines():
        m = re.match(r'^\W*?(\d{1,10})\W*\s*[|:\-–]\s*(.+)$', raw.strip())
        if not m or m.group(1) not in want:
            continue
        parts = [p.strip(' *`') for p in m.group(2).split('|') if p.strip(' *`')]
        if parts:
            out[m.group(1)] = ' · '.join(parts)[:300]
    return out
