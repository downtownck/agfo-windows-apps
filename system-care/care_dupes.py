# -*- coding: utf-8 -*-
"""AGFO System Care - 4.9 Cift dosyalar: acik kaynak Czkawka (qarmin/czkawka, MIT) komut satiri araci ile ayni icerikli dosyalari bulur.

Czkawka System Care paketinde dagitilmaz: kullanici istediginde resmi GitHub surumu (sabit surum + SHA-256) indirilir.
Arama yalniz okur; silme System Care tarafinda, kullanicinin sectigi dosyalar icin Geri Donusum Kutusu'na tasimadir.
"""
import json
import os
import pathlib
import re

VERSION = '12.0.2'
EXE = 'czkawka_cli.exe'
URL = 'https://github.com/qarmin/czkawka/releases/download/%s/windows_czkawka_cli.exe' % VERSION
SHA256 = 'eb7c2009d2dd49cf5202acbd65370caece0a3f819b9515e727cedb1ec088ed1a'
HOSTS = ('github.com', 'githubusercontent.com')
MAX_BYTES = 80 * 1024 * 1024
REPO_URL = 'https://github.com/qarmin/czkawka'
MIN_SIZES = [('100 KB', 100 * 1024), ('1 MB', 1024 * 1024), ('10 MB', 10 * 1024 * 1024), ('100 MB', 100 * 1024 * 1024)]
# Aramaya hic katilmayan Windows / program klasorleri (kullanici secse bile)
_SYS = re.compile(r'^[A-Za-z]:\\(Windows|Program Files|Program Files \(x86\)|ProgramData|\$Recycle\.Bin|System Volume Information|Recovery)(\\|$)',
                  re.I)


def tool_dir(app_data_dir):
    return pathlib.Path(app_data_dir) / 'tools' / 'czkawka'


def find_exe(app_data_dir):
    p = tool_dir(app_data_dir) / EXE
    return p if p.is_file() else None


def install(app_data_dir, core, progress=None, should_stop=None):
    dest = tool_dir(app_data_dir) / EXE
    core.download(URL, dest, HOSTS, progress=progress, should_stop=should_stop, sha256=SHA256, max_bytes=MAX_BYTES)
    return dest


def default_dirs(home=None):
    home = pathlib.Path(home or os.path.expanduser('~'))
    return [str(home / n) for n in ('Desktop', 'Documents', 'Downloads', 'Pictures', 'Videos', 'Music') if (home / n).is_dir()]


def is_system_path(p):
    return bool(_SYS.match(str(p)))


def cmd(exe, dirs, min_size, out_json):
    """Ayni icerik (BLAKE3 ozet) aramasi; sonuc JSON dosyasina, konsola yalniz ilerleme."""
    dirs = [str(d) for d in dirs if d and not is_system_path(d)]
    if not dirs:
        raise ValueError('Aranacak klasör yok (Windows ve program klasörleri aranmaz).')
    c = [str(exe), 'dup']
    for d in dirs:                                             # clap: her klasor icin ayri -d
        c += ['-d', d]
    c += ['-E', 'DEFAULT', '-m', str(int(min_size)), '-s', 'HASH', '-t', 'BLAKE3',
          '-C', str(out_json), '-N', '-W']
    return c


def parse_json(text):
    """Czkawka HASH sonucu {boyut: [[{path,size,modified_date,hash}, ...], ...]} -> boşa giden alana göre azalan gruplar."""
    try:
        data = json.loads(text) if isinstance(text, str) else text
    except ValueError:
        return []
    groups = []
    if isinstance(data, dict):
        buckets = data.values()
    elif isinstance(data, list):
        buckets = [data]
    else:
        return []
    for bucket in buckets:
        for grp in (bucket if isinstance(bucket, list) else []):
            if isinstance(grp, dict):                          # bazi surumlerde tek grup duz liste
                grp = [grp]
            files = []
            for f in grp if isinstance(grp, list) else []:
                if isinstance(f, dict) and f.get('path'):
                    files.append({'path': str(f['path']), 'size': int(f.get('size') or 0), 'mtime': int(f.get('modified_date') or 0)})
            if len(files) >= 2:
                size = max(f['size'] for f in files)
                groups.append({'size': size, 'hash': str((grp[0] or {}).get('hash', '')) if isinstance(grp[0], dict) else '',
                               'files': sorted(files, key=lambda f: f['path'].lower()), 'wasted': size * (len(files) - 1)})
    groups.sort(key=lambda g: (-g['wasted'], g['files'][0]['path'].lower()))
    return groups


def auto_select(groups, keep='newest'):
    """Her grupta bir dosya korunur, digerleri secilir. keep: newest | oldest | shortest (en kisa yol)."""
    sel = []
    for g in groups:
        fs = g['files']
        if keep == 'oldest':
            k = min(fs, key=lambda f: (f['mtime'], f['path']))
        elif keep == 'shortest':
            k = min(fs, key=lambda f: (len(f['path']), f['path']))
        else:
            k = max(fs, key=lambda f: (f['mtime'], f['path']))
        sel.extend(f['path'] for f in fs if f is not k)
    return sel


def human(n):
    n = float(n or 0)
    for u in ('B', 'KB', 'MB', 'GB', 'TB'):
        if n < 1024 or u == 'TB':
            return ('%.0f %s' if u == 'B' else '%.1f %s') % (n, u)
        n /= 1024


def chunks(paths, limit=6000):
    """recycle-paths komut satiri siniri icin yol listesini parcalar ('|' ile birlesik uzunluk <= limit)."""
    cur, size, out = [], 0, []
    for p in paths:
        if cur and size + len(p) + 1 > limit:
            out.append(cur)
            cur, size = [], 0
        cur.append(p)
        size += len(p) + 1
    if cur:
        out.append(cur)
    return out
