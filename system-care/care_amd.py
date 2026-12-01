# -*- coding: utf-8 -*-
"""AGFO System Care 4.5 — AMD ekran surucusu tanisi (salt mantik; arayuz sc_vendor.py AmdPage).

care_tasks.ps1 amd-diag kaydindan bulgular uretir ve onarim adimlarini (yedekle -> kaldir -> yeniden kur) onerir.
OEM (HP, Lenovo, Dell...) dizustulerinde AMD'nin genel surucusu her zaman uygun olmayabilir: once ureticinin surucusu onerilir."""
from __future__ import annotations

import re

AMD_DRIVER_PAGE = 'https://www.amd.com/en/support/download/drivers.html'
HP_DRIVER_PAGE = 'https://support.hp.com/tr-tr/drivers'

PROBLEM_CODES = {
    1: 'aygıt doğru yapılandırılmamış', 3: 'sürücü bozuk ya da bellek yetersiz', 10: 'aygıt başlatılamıyor',
    12: 'yeterli kaynak bulunamıyor', 18: 'sürücü yeniden yüklenmeli', 19: 'kayıt defteri girdisi bozuk', 21: 'aygıt kaldırılıyor',
    22: 'aygıt devre dışı', 24: 'aygıt yok ya da sürücüsü eksik', 28: 'sürücü yüklü değil', 31: 'Windows sürücüyü yükleyemiyor',
    37: 'sürücü başlatılamadı', 39: 'sürücü bozuk ya da eksik', 43: 'Windows aygıtı durdurdu (sürücü sorun bildirdi)',
    45: 'aygıt bağlı değil', 48: 'sürücü uyumsuzluk nedeniyle engellendi', 52: 'sürücünün dijital imzası doğrulanamıyor',
}
LIVE_KERNEL = {
    '141': 'ekran kartı yanıt vermedi ve sıfırlandı (video motoru zaman aşımı)',
    '117': 'ekran sürücüsü yanıt vermedi ve kurtarıldı (TDR)',
    '1a1': 'ekran kartı askıda kaldı', '1a8': 'ekran kartı askıda kaldı (siyah ekran)', '193': 'ekran çekirdeği tanı dökümü',
}


def amd_gpus(rec):
    return [g for g in rec.get('gpus') or [] if g.get('amd')]


def is_basic_display(g):
    return bool(re.search(r'(?i)microsoft basic display|microsoft temel görüntü', g.get('name') or '')) or (g.get('inf') or '').lower() == 'display.inf'


def driver_age_days(date_s, today):
    try:
        y, m, d = (int(x) for x in str(date_s)[:10].split('-'))
        import datetime
        return (today - datetime.date(y, m, d)).days
    except (ValueError, TypeError):
        return None


def analyze(rec, today=None):
    """[(seviye, baslik, ayrinti)] — seviye: sorun / dikkat / bilgi / tamam."""
    import datetime
    today = today or datetime.date.today()
    out = []
    gpus = amd_gpus(rec)
    devs = [d for d in rec.get('devices') or [] if d.get('err')]
    if not gpus and not rec.get('devices'):
        out.append(('bilgi', 'AMD ekran kartı bulunamadı', 'Bu bilgisayarda AMD (VEN_1002) ekran aygıtı görünmüyor.'))
        return out
    for g in gpus:
        if is_basic_display(g):
            out.append(('sorun', 'AMD sürücüsü yüklü değil', '%s Microsoft Temel Görüntü Bağdaştırıcısı ile çalışıyor: çözünürlük, parlaklık ve hız kısıtlı. '
                                                          'Sürücüyü yeniden kurun (adım 3).' % (g.get('pnp') or 'Aygıt')))
        if g.get('err'):
            out.append(('sorun', 'Aygıt hatası: kod %d' % g['err'], '%s — %s.' % (g.get('name'), PROBLEM_CODES.get(g['err'], 'bilinmeyen hata'))))
        age = driver_age_days(g.get('date'), today)
        if not is_basic_display(g) and age is not None and age > 540:
            out.append(('dikkat', 'Sürücü eski (%s)' % g.get('date'), '%s sürücüsü yaklaşık %d aylık. Üreticinin (HP) ya da AMD\'nin güncel sürücüsünü deneyin.'
                        % (g.get('name'), age // 30)))
    for d in devs:
        if not any(d.get('pnp') == g.get('pnp') for g in gpus):
            out.append(('sorun', 'Aygıt hatası: kod %d' % d['err'], '%s — %s.' % (d.get('name'), PROBLEM_CODES.get(d['err'], 'bilinmeyen hata'))))
    tdr, ev = int(rec.get('tdr') or 0), int(rec.get('driver_events') or 0)
    lke = rec.get('live_kernel') or {}
    gpu_lke = {k: v for k, v in lke.items() if k in LIVE_KERNEL}
    if tdr or gpu_lke:
        parts = []
        if tdr:
            parts.append('%d kez "ekran sürücüsü yanıt vermeyi durdurdu ve kurtarıldı" (olay 4101)' % tdr)
        for k, v in sorted(gpu_lke.items()):
            parts.append('%d kez LiveKernelEvent %s: %s' % (v, k, LIVE_KERNEL[k]))
        sev = 'sorun' if (tdr + sum(gpu_lke.values())) >= 3 else 'dikkat'
        out.append((sev, 'Son 14 günde sürücü çökmesi', '; '.join(parts) + '. Son olay: %s. Temiz kurulum (adım 1-3) en etkili çözümdür; '
                    'sürerse MPO\'yu kapatmayı ve üreticinin sürücüsünü deneyin.' % (rec.get('last_event') or '?')))
    if ev:
        out.append(('dikkat', 'AMD sürücü günlük kayıtları', '%d hata/uyarı (amdkmdag / amdwddmg). Örnekler aşağıda.' % ev))
    if rec.get('app_crashes'):
        out.append(('dikkat', 'AMD yazılımı çöküyor', '%d kez AMD Software / Radeon bileşeni çöktü. Sürücüyle birlikte AMD Software da temiz kurulmalı.'
                    % rec['app_crashes']))
    pk = rec.get('packages') or []
    if len(pk) >= 3:
        out.append(('dikkat', 'Depoda %d AMD sürücü paketi' % len(pk), 'Eski sürücü paketleri birikmiş; Windows yanlış sürümü seçebilir. Temiz kurulumda '
                    'hepsi kaldırılır.'))
    wu = rec.get('wu') or {}
    if wu.get('exclude') != 1 and wu.get('search_order') != 0 and (tdr or gpu_lke or len(pk) >= 2):
        out.append(('bilgi', 'Windows Update sürücüyü değiştirebilir', 'Windows Update, kurduğunuz AMD/HP sürücüsünün üzerine kendi sürümünü kurabilir '
                    '(sorunların sık nedeni). Kurulumdan sonra "Windows Update sürücü kurmasın" seçeneğini açabilirsiniz.'))
    if rec.get('mpo') == 5:
        out.append(('bilgi', 'MPO kapalı', 'Multiplane Overlay kapatılmış (titreme/siyah ekran düzeltmesi). Gerekmiyorsa İnce ayarlar > Geçmiş\'ten geri alınabilir.'))
    maker = (rec.get('maker') or '')
    if re.search(r'(?i)^hp\b|hewlett', maker) and gpus:
        out.append(('bilgi', 'HP dizüstü', 'HP dizüstülerinde önce HP\'nin AMD sürücüsü önerilir (HP Support Assistant ya da HP Image Assistant; '
                    'HP destek sayfası). AMD\'nin genel sürücüsü bazı HP modellerinde "uyumlu değil" diyebilir ya da parlaklık/güç sorunları çıkarabilir.'))
    if not [o for o in out if o[0] in ('sorun', 'dikkat')]:
        out.insert(0, ('tamam', 'Belirgin sorun bulunmadı', 'Aygıt çalışıyor, son 14 günde sürücü çökmesi kaydı yok.'))
    return out


def summary(rec):
    gpus = amd_gpus(rec)
    if not gpus:
        return 'AMD ekran kartı yok'
    g = gpus[0]
    return '%s · sürücü %s (%s)' % (g.get('name'), g.get('driver') or '—', g.get('date') or '—')


def ddu_cmd(exe, vendor='amd', restart=True, restore_point=True):
    """Display Driver Uninstaller komut satiri (AMD icin -cleanamd)."""
    flag = {'amd': '-cleanamd', 'nvidia': '-cleannvidia', 'intel': '-cleanintel'}[vendor]
    cmd = [str(exe), '-silent', flag, '-nosafemodemsg']
    if restore_point:
        cmd.append('-createsystemrestorepoint')
    if restart:
        cmd.append('-restart')
    return cmd
