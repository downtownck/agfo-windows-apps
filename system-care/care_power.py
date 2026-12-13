# -*- coding: utf-8 -*-
"""AGFO System Care - 4.9 Guc ve performans: guc planlari (powercfg) ve tek tik performans modu.

Performans modu: once mevcut guc plani ve Oyun Modu degerleri kaydedilir, sonra yuksek performansli plan secilir, Oyun Modu
acilir ve kullanicinin sectigi arka plan uygulamalari kapatilir. "Normale don" kaydedilen degerleri birebir geri yazar
(kapatilan uygulamalar yeniden acilmaz). GUI'den bagimsizdir; testler Linux'ta calisir.
"""
import re

ULTIMATE = 'e9a42b02-d5df-448d-aa00-03f14749eb61'
HIGH = '8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c'
BALANCED = '381b4222-f694-41f0-9685-ff5bb260df2e'
SAVER = 'a1841308-3541-4fab-bc81-f71556f20b4a'
KNOWN = {ULTIMATE: 'Nihai Performans', HIGH: 'Yüksek performans', BALANCED: 'Dengeli', SAVER: 'Güç tasarrufu'}
_GUID = re.compile(r'([0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12})')
_LINE = re.compile(r'([0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12})\s*(?:\((.*?)\))?\s*(\*)?\s*$')

# Performans modunda asla kapatilmayacak surecler (Windows'un ve System Care'in kendisi)
PROTECTED = {'system', 'idle', 'registry', 'smss', 'csrss', 'wininit', 'winlogon', 'services', 'lsass', 'svchost', 'dwm', 'explorer',
             'fontdrvhost', 'sihost', 'ctfmon', 'taskhostw', 'runtimebroker', 'searchhost', 'startmenuexperiencehost', 'shellexperiencehost',
             'textinputhost', 'audiodg', 'conhost', 'dllhost', 'wudfhost', 'memory compression', 'securityhealthservice', 'msmpeng',
             'nissrv', 'smartscreen', 'python', 'pythonw', 'powershell', 'pwsh', 'agfo system care', 'taskmgr', 'lsaiso', 'spoolsv'}
_PROC = re.compile(r'^[A-Za-z0-9][A-Za-z0-9 ._()+\-]{0,63}$')
# Onerilen (kullanici secerse) arka plan uygulamalari
SUGGESTED = ('OneDrive', 'Teams', 'ms-teams', 'Spotify', 'Discord', 'Dropbox', 'GoogleDriveFS', 'Skype', 'Slack', 'Zoom', 'EpicGamesLauncher',
             'steamwebhelper', 'Widgets', 'PhoneExperienceHost')


def parse_list(text):
    """`powercfg /list` ciktisi (her dilde) -> [{'guid', 'name', 'active'}]. Etkin plan satirin sonundaki * ile isaretlidir."""
    out, seen = [], set()
    for raw in str(text or '').splitlines():
        m = _LINE.search(raw.strip())
        if not m:
            continue
        guid = m.group(1).lower()
        if guid in seen:
            continue
        seen.add(guid)
        name = (m.group(2) or '').strip() or KNOWN.get(guid, guid)
        out.append({'guid': guid, 'name': name, 'active': bool(m.group(3)), 'known': KNOWN.get(guid, '')})
    return out


def active(plans):
    return next((p for p in plans if p['active']), None)


def perf_target(plans):
    """Performans modu icin plan: kurulu Nihai Performans > Yuksek performans > Nihai'yi ekle (GUID ayni kalir)."""
    guids = {p['guid'] for p in plans}
    if ULTIMATE in guids:
        return ULTIMATE
    if HIGH in guids:
        return HIGH
    return ULTIMATE


def valid_guid(g):
    return bool(_GUID.fullmatch(str(g or '').strip()))


def clean_procs(text_or_list):
    """'Teams, OneDrive.exe' -> ['Teams', 'OneDrive']; korunanlar ve gecersizler atilir, tekrar yok."""
    items = text_or_list if isinstance(text_or_list, (list, tuple)) else re.split(r'[,;\n]+', str(text_or_list or ''))
    out = []
    for p in items:
        p = str(p).strip()
        if p.lower().endswith('.exe'):
            p = p[:-4]
        if not p or not _PROC.match(p) or p.lower() in PROTECTED or p.lower() in (x.lower() for x in out):
            continue
        out.append(p)
    return out


def game_values_text(v):
    """Kayit degeri (None: yok) -> PS'e giden metin ('' = deger silinsin)."""
    return '' if v in (None, '') else str(int(v))
