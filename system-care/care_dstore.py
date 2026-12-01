# -*- coding: utf-8 -*-
"""AGFO System Care 4.5.1 — Windows surucu deposu (oemNN.inf) analizi: hangi paket kullanimda, hangisi yerine baskasi gecmis eski
surum, hangisi yinelenen. Salt mantik; arayuz sc_dstore.py, AMD sayfasi da kullanir.

Ornek (gercek vaka): HP'nin AMD paketi 31.0.21923.3003 (ekran surucusu oem16 + yardimci bilesenler oem31/56/61) acilista cokuyordu;
AMD'nin genel surucusu 31.0.21924.61 kurulup calisinca HP paketinin tum dosyalari "yerine baskasi gecmis surum" olur ve depodan
silinirse Windows onu bir daha secemez. Silme /force olmadan yapilir: kullanimdaki paketi pnputil zaten reddeder."""
from __future__ import annotations

import re

PRIMARY_CLASSES = {'display', 'net', 'media', 'bluetooth', 'system', 'hdc', 'scsiadapter', 'usb', 'camera', 'image', 'hidclass', 'mouse',
                   'keyboard', 'biometric', 'monitor', 'sensor', 'printer', 'ports', 'firmware', 'extension', 'softwarecomponent'}
HELPER_CLASSES = {'extension', 'softwarecomponent'}       # birincil surucuye eklenen bilesenler; kullanimdaki aygit listesinde gorunmezler


def provider_key(p):
    s = re.sub(r'[^a-z0-9 ]', ' ', (p or '').lower())
    s = re.sub(r'\b(inc|corp|corporation|co|ltd|llc|gmbh|technologies|technology|semiconductor|limited)\b', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    if 'advanced micro devices' in s or s.startswith('ati') or s == 'amd':
        return 'amd'
    if s.startswith('nvidia'):
        return 'nvidia'
    if s.startswith('intel'):
        return 'intel'
    if s.startswith('realtek'):
        return 'realtek'
    return s


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r'\d+', str(v or ''))[:4]) or (0,)


def normalize(records):
    out = []
    for r in records or []:
        if not isinstance(r, dict) or not re.match(r'(?i)^oem\d+\.inf$', str(r.get('inf') or '')):
            continue
        d = dict(r)
        d['inf'] = d['inf'].lower()
        d['pkey'] = provider_key(d.get('provider'))
        d['ckey'] = (d.get('cls') or '').strip().lower()
        d['used_by'] = [u for u in (d.get('used_by') or []) if u]
        d['in_use'] = bool(d['used_by'])
        out.append(d)
    return out


def analyze(records):
    """Her pakete 'state' ekler: kullanımda / aynı sürüm kullanımda / eski sürüm / yinelenen / kullanılmıyor; ve 'candidate' (silinebilir aday).
    Kural: ayni saglayicinin bir surum kumesi (ayni surumdeki tum INF'ler, yardimci bilesenler dahil) kullanimdaysa o kume korunur.
    Kullanimda olmayan bir kume, ayni saglayicinin AYNI SINIFTA kullanimdaki baska bir surumu varsa "eski surum"dur (yerine baskasi gecmis)."""
    pk = normalize(records)
    sets = {}
    for d in pk:
        sets.setdefault((d['pkey'], d.get('version') or ''), []).append(d)
    used_sets = {k for k, v in sets.items() if any(x['in_use'] for x in v)}
    used_classes = {}
    for d in pk:
        if d['in_use']:
            used_classes.setdefault(d['pkey'], {}).setdefault(d['ckey'], set()).add(d.get('version') or '')
    # ayni surum + ayni sinif + ayni saglayici birden fazla INF -> yinelenen
    seen = {}
    for d in sorted(pk, key=lambda x: int(re.sub(r'\D', '', x['inf']) or 0)):
        seen.setdefault((d['pkey'], d['ckey'], d.get('version') or '', d.get('catalog') or ''), []).append(d)
    for d in pk:
        key = (d['pkey'], d.get('version') or '')
        prim_classes = {x['ckey'] for x in sets[key] if x['ckey'] not in HELPER_CLASSES} or {d['ckey']}
        newer_in_use = [v for c in prim_classes for v in used_classes.get(d['pkey'], {}).get(c, set()) if v != (d.get('version') or '')]
        dup = seen[(d['pkey'], d['ckey'], d.get('version') or '', d.get('catalog') or '')]
        if d['in_use']:
            d['state'], d['candidate'] = 'kullanımda', False
        elif key in used_sets:
            d['state'], d['candidate'] = 'aynı sürüm kullanımda', False
        elif newer_in_use:
            d['state'] = 'eski sürüm (yerine %s kullanılıyor)' % ', '.join(sorted(set(newer_in_use), key=version_tuple, reverse=True)[:2])
            d['candidate'] = True
        elif len(dup) > 1 and dup[0] is not d:
            d['state'], d['candidate'] = 'yinelenen (%s ile aynı)' % dup[0]['inf'], True
        else:
            d['state'], d['candidate'] = 'kullanılmıyor (aygıt takılı değil olabilir)', False
    return pk


def stale_sets(records, provider=None):
    """Silinebilir aday kumeler: [{'provider','version','infs':[...], 'classes':[...]}], en eskiden yeniye."""
    out = {}
    for d in analyze(records):
        if not d['candidate'] or (provider and d['pkey'] != provider):
            continue
        k = (d['pkey'], d.get('version') or '')
        g = out.setdefault(k, {'provider': d.get('provider') or d['pkey'], 'version': d.get('version') or '', 'infs': [], 'classes': []})
        g['infs'].append(d['inf'])
        if d.get('cls') and d['cls'] not in g['classes']:
            g['classes'].append(d['cls'])
    return sorted(out.values(), key=lambda g: version_tuple(g['version']))


UPDATER_ADVICE = {
    'hp': 'HP Support Assistant / HP Image Assistant: otomatik sürücü güncellemesini kapatın; bir HP paketi grafik sürücüsünü geri getirebilir.',
    'lenovo': 'Lenovo Vantage / System Update: otomatik sürücü güncellemesini kapatın.',
    'dell': 'Dell SupportAssist / Command Update: otomatik sürücü güncellemesini kapatın.',
    'asus': 'MyASUS / Armoury Crate: otomatik sürücü güncellemesini kapatın.',
    'amd': 'AMD Software: otomatik sürücü güncellemesi açıksa yeni Adrenalin sürümü kurabilir.',
    'nvidia': 'NVIDIA App / GeForce Experience: otomatik sürücü indirmesini kapatın.',
    'intel': 'Intel Driver & Support Assistant: Intel grafik/Wi-Fi sürücülerini değiştirebilir.',
    'msi': 'MSI Center: otomatik sürücü güncellemesini kapatın.', 'acer': 'Acer Care Center: otomatik güncellemeyi kapatın.',
}


def updater_vendor(name):
    n = (name or '').lower()
    for k, pat in (('hp', r'\bhp\b|hpsupport'), ('lenovo', 'lenovo'), ('dell', 'dell'), ('asus', 'asus|armoury'), ('amd', r'\bamd\b'),
                   ('nvidia', 'nvidia'), ('intel', 'intel'), ('msi', r'\bmsi\b'), ('acer', 'acer')):
        if re.search(pat, n):
            return k
    return ''


def updater_notes(updaters):
    out, seen = [], set()
    for u in updaters or []:
        v = updater_vendor(u.get('name'))
        if v and v not in seen:
            seen.add(v)
            out.append((u.get('name'), UPDATER_ADVICE[v]))
    return out
