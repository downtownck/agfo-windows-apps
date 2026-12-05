# -*- coding: utf-8 -*-
"""AGFO System Care 4.7 — NVIDIA nvlog SSD yazma bekcisi (salt mantik; arayuz sc_vendor.py NVIDIA sekmesi).

Sorun (Kasim 2026): 621.14 ve 621.24 surucülerinde NVDisplay.Container.exe (NVIDIA Display Container LS servisi)
C:\\ProgramData\\NVIDIA Corporation\\nvtopps\\nct\\nvlog.nvlgstg dosyasini bosta bile surekli yeniden yazar
(raporlarda saatte ~30 GB). NVIDIA 621.35 hotfix'ini cikardi; bazi kullanicilarda yazma bir sure sonra geri donuyor.

Engelleme: dosyayi yazan tek eklenti _nvtopps.dll; konteyner onu istege bagli eklenti olarak yukler ve
...\\Services\\NVDisplay.ContainerLocalSystem\\Parameters\\LocalSystem\\_nvtopps : DisableLoad=1 ile yuklemez.
Surucu yeniden kurulunca bu ayar silinebilir; bekci (zamanlanmis gorev) bu yuzden yazma hizini olcer ve esik
asilirsa ayari yeniden uygular. Geri alma: _nvtopps anahtari silinir."""
from __future__ import annotations

SERVICE = 'NVDisplay.ContainerLocalSystem'
PLUGIN_KEY = r'HKLM\SYSTEM\CurrentControlSet\Services\NVDisplay.ContainerLocalSystem\Parameters\LocalSystem\_nvtopps'
LOG_FILE = r'C:\ProgramData\NVIDIA Corporation\nvtopps\nct\nvlog.nvlgstg'
TASK_PATH, TASK_NAME = '\\AGFO\\', 'NVIDIA nvlog Guard'
GUARD_DIR = r'%ProgramData%\AGFO\NvLogGuard'

AFFECTED = {'621.14', '621.24'}            # sorunlu oldugu dogrulanan surumler
PARTIAL = {'621.35'}                       # hotfix: yazmayi azaltir, bazi sistemlerde geri doner
DEFAULT_THRESHOLD_MBH = 500                # bekci esigi (MB/saat); saglikli surucu birkac-on MB/saat yazar
THRESHOLDS = (100, 250, 500, 1000, 2000)
WARN_MBH = 100                             # olcumde "dikkat" siniri


def rate_text(mb_h):
    if mb_h is None:
        return '-'
    if mb_h >= 1024:
        return '%.1f GB/saat' % (mb_h / 1024.0)
    if mb_h >= 10:
        return '%d MB/saat' % round(mb_h)
    return '%.1f MB/saat' % mb_h


def size_text(n):
    if not n:
        return '0'
    for unit, div in (('GB', 1 << 30), ('MB', 1 << 20), ('KB', 1 << 10)):
        if n >= div:
            return '%.1f %s' % (n / float(div), unit)
    return '%d B' % n


def driver_note(ver):
    if ver in AFFECTED:
        return 'sorunlu sürüm'
    if ver in PARTIAL:
        return 'hotfix (sorun bazı bilgisayarlarda geri dönüyor)'
    return ''


def analyze(rec, driver=''):
    """[(seviye, baslik, ayrinti)] — seviye: sorun / dikkat / bilgi / tamam."""
    out = []
    svc = rec.get('service') or {}
    if not svc.get('exists'):
        return [('bilgi', 'NVIDIA Display Container servisi yok', 'Bu bilgisayarda NVIDIA ekran sürücüsü kurulu görünmüyor.')]
    note = driver_note(driver)
    if note:
        out.append(('dikkat' if driver in PARTIAL else 'sorun', 'Sürücü %s: %s' % (driver, note),
                    'Sorunlu sürümler 621.14 ve 621.24; 621.35 hotfix\'i yazmayı azaltır ama tam çözmeyebilir.'))
    rate = rec.get('rate_mb_h')
    if rec.get('readable') is False:
        out.append(('bilgi', 'Yazma hızı okunamadı', 'Servis süreci okunamadı (servis durmuş olabilir).'))
    elif rate is not None:
        if rate >= DEFAULT_THRESHOLD_MBH:
            out.append(('sorun', 'NVDisplay.Container çok yazıyor: %s' % rate_text(rate),
                        '%d saniyelik ölçüm. Engelle düğmesi yazmayı hemen durdurur.' % (rec.get('seconds') or 0)))
        elif rate >= WARN_MBH:
            out.append(('dikkat', 'Yazma yüksek: %s' % rate_text(rate), 'Bekçi açıksa eşik aşıldığında kendiliğinden engeller.'))
        else:
            out.append(('tamam', 'Yazma normal: %s' % rate_text(rate), '%d saniyelik ölçüm.' % (rec.get('seconds') or 0)))
    f = rec.get('file') or {}
    if f.get('exists'):
        out.append(('bilgi', 'nvlog dosyası: %s' % size_text(f.get('size')), 'Son yazma: %s' % (f.get('mtime') or '-')))
    out.append(('tamam' if rec.get('blocked') else 'bilgi', 'Engel: %s' % ('açık (_nvtopps yüklenmiyor)' if rec.get('blocked') else 'kapalı'), ''))
    g = guard_info(rec)
    if g.get('installed'):
        out.append(('tamam' if g.get('enabled') else 'dikkat', 'Bekçi: %s' % ('çalışıyor' if g.get('enabled') else 'devre dışı'),
                    'Eşik %s MB/saat · son çalışma %s' % (g.get('threshold') or '?', g.get('last_run') or '-')))
    else:
        out.append(('bilgi', 'Bekçi: kurulu değil', ''))
    return out


def guard_info(rec):
    """Gorev bilgisi standart kullaniciya gorunmeyebilir: esik ve son calisma bekci gunlugunden tamamlanir."""
    g = dict(rec.get('guard') or {})
    last = next((e for e in reversed(rec.get('log') or []) if isinstance(e, dict)), None)
    if last:
        if not g.get('threshold') and last.get('th'):
            g['threshold'] = last['th']
        if not g.get('last_run') and last.get('t'):
            g['last_run'] = last['t']
    return g


def state(rec, driver=''):
    """Baslik etiketi: (metin, renk anahtari ok/warn/muted)."""
    if not (rec.get('service') or {}).get('exists'):
        return 'NVIDIA servisi yok', 'muted'
    rate = rec.get('rate_mb_h')
    if rate is not None and rate >= DEFAULT_THRESHOLD_MBH and not rec.get('blocked'):
        return 'Çok yazıyor: %s' % rate_text(rate), 'warn'
    if rec.get('blocked'):
        return 'Engelli' + (' · bekçi açık' if (rec.get('guard') or {}).get('enabled') else ''), 'ok'
    if (rec.get('guard') or {}).get('enabled'):
        return 'Bekçi izliyor', 'ok'
    if driver in AFFECTED:
        return 'Sorunlu sürücü (%s)' % driver, 'warn'
    return ('Normal: %s' % rate_text(rate)) if rate is not None else 'Ölçülmedi', 'muted' if rate is None else 'ok'


GUARD_EVENTS = {'measure': 'ölçüm', 'block': 'engellendi', 'reapply': 'engel yeniden uygulandı', 'restart': 'servis yeniden başlatıldı',
                'no-service': 'servis yok', 'error': 'hata'}


def guard_log_rows(entries, limit=20):
    """Bekci gunlugu (JSON satirlari) -> [(zaman, olay, ayrinti)], en yeni ustte."""
    rows = []
    for e in (entries or [])[-limit:][::-1]:
        if not isinstance(e, dict):
            continue
        ev = GUARD_EVENTS.get(e.get('ev'), e.get('ev') or '?')
        det = []
        if e.get('mbh') is not None:
            det.append(rate_text(e.get('mbh')))
        if e.get('msg'):
            det.append(str(e['msg']))
        rows.append((str(e.get('t') or ''), ev, ' · '.join(det)))
    return rows
