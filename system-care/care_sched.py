# -*- coding: utf-8 -*-
"""AGFO System Care - 4.9 Zamanlanmis bakim: haftalik temizlik ve "tumunu guncelle" Windows Gorev Zamanlayici ile.

System Care'in acik kalmasi gerekmez: ayarlar bir PowerShell betigine yazilir (%LOCALAPPDATA%\\AGFO\\SystemCare\\scheduled\\maint.ps1),
gorev bu betigi calistirir ve sonucu last.json / maint.log dosyalarina yazar. Betik yalniz sabit, guvenli adimlar icerir:
7 gunden eski gecici dosyalar, kullanicinin Temizlik sayfasinda sectigi riskli olmayan BleachBit maddeleri, WinGet ile guncelleme.
"""
import json
import pathlib
import re

TASK_PATH = '\\AGFO\\'
TASK_NAME = 'System Care bakim'
DIRNAME = 'scheduled'
SCRIPT = 'maint.ps1'
DAYS = [('Monday', 'Pazartesi'), ('Tuesday', 'Salı'), ('Wednesday', 'Çarşamba'), ('Thursday', 'Perşembe'), ('Friday', 'Cuma'),
        ('Saturday', 'Cumartesi'), ('Sunday', 'Pazar')]
DAY_TR = dict(DAYS)
DAY_EN = {tr: en for en, tr in DAYS}
_TIME = re.compile(r'^([01]?\d|2[0-3]):([0-5]\d)$')
_BB_OPT = re.compile(r'^[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+$')
TIMEOUT_MIN = 120


def sched_dir(app_data_dir):
    return pathlib.Path(app_data_dir) / DIRNAME


def script_path(app_data_dir):
    return sched_dir(app_data_dir) / SCRIPT


def clean_time(t):
    m = _TIME.match(str(t or '').strip())
    if not m:
        raise ValueError('Saat SS:DD biçiminde olmalı (ör. 10:30).')
    return '%02d:%02d' % (int(m.group(1)), int(m.group(2)))


def safe_bb_options(selected, is_risky):
    """Temizlik sayfasindaki secimden zamanlanmis gorevde calisabilecek olanlar (riskli / yavas olanlar asla)."""
    out = []
    for o in selected or []:
        o = str(o)
        if _BB_OPT.match(o) and o not in out:
            cl, op = o.split('.', 1)
            if not is_risky(cl, op) and cl != 'deep_scan':
                out.append(o)
    return out


def _ps_str(s):
    return "'" + str(s).replace("'", "''") + "'"


def build_script(cfg, app_data_dir):
    """cfg: {temp, bleachbit (exe yolu ya da ''), bb_options [..], update} -> PowerShell betigi (metin)."""
    d = sched_dir(app_data_dir)
    bb_exe = cfg.get('bleachbit') or ''
    opts = [o for o in cfg.get('bb_options') or [] if _BB_OPT.match(o)]
    lines = [
        '# AGFO System Care - zamanlanmis bakim (System Care bu dosyayi kendisi yazar; elle degistirmeyin)',
        "$ErrorActionPreference='Continue'",
        '$dir=' + _ps_str(str(d)),
        "$log=Join-Path $dir 'maint.log'",
        "$res=[ordered]@{started=(Get-Date).ToString('yyyy-MM-dd HH:mm:ss');steps=@()}",
        "function Step($name,$ok,$text) { $script:res.steps+=[ordered]@{name=$name;ok=[bool]$ok;text=[string]$text}; "
        "Add-Content -LiteralPath $log -Encoding UTF8 -Value ((Get-Date).ToString('yyyy-MM-dd HH:mm:ss')+' ['+$name+'] '+$text) }",
    ]
    if cfg.get('temp'):
        lines += [
            '# 1) 7 gunden eski gecici dosyalar (klasorler ve baglantilar silinmez)',
            "try { $n=0; $b=0L; $cut=(Get-Date).AddDays(-7)",
            " foreach($r in @($env:TEMP,(Join-Path $env:LOCALAPPDATA 'Temp')) | Where-Object { $_ } | Sort-Object -Unique) {",
            "  if(-not (Test-Path -LiteralPath $r -PathType Container)) { continue }",
            "  foreach($f in @(Get-ChildItem -LiteralPath $r -File -Force -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -lt $cut -and -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) })) {",
            "   try { $len=$f.Length; Remove-Item -LiteralPath $f.FullName -Force -ErrorAction Stop; $n++; $b+=$len } catch {} } }",
            " Step 'temp' $true ('{0} dosya, {1:N1} MB silindi' -f $n,($b/1MB)) } catch { Step 'temp' $false $_.Exception.Message }",
        ]
    if bb_exe and opts:
        lines += [
            '# 2) BleachBit (Temizlik sayfasinda secilen, riskli olmayan maddeler)',
            '$bb=' + _ps_str(bb_exe),
            "if(Test-Path -LiteralPath $bb) { try { $o=& $bb --clean " + ' '.join(_ps_str(o) for o in opts) +
            " 2>&1 | Out-String; $t=($o -split \"`r?`n\" | Where-Object { $_.Trim() } | Select-Object -Last 3) -join ' / '; "
            "Step 'bleachbit' ($LASTEXITCODE -eq 0) $t } catch { Step 'bleachbit' $false $_.Exception.Message } }",
            "else { Step 'bleachbit' $false 'BleachBit bulunamadi' }",
        ]
    if cfg.get('update'):
        lines += [
            '# 3) WinGet ile tum uygulamalari guncelle',
            "$wg=(Get-Command winget.exe -ErrorAction SilentlyContinue).Source",
            "if(-not $wg) { $wg=Join-Path $env:LOCALAPPDATA 'Microsoft\\WindowsApps\\winget.exe' }",
            "if(Test-Path -LiteralPath $wg) { try { $o=& $wg upgrade --all --silent --accept-source-agreements --accept-package-agreements "
            "--disable-interactivity 2>&1 | Out-String; $t=($o -split \"`r?`n\" | Where-Object { $_.Trim() } | Select-Object -Last 2) -join ' / '; "
            "Step 'update' ($LASTEXITCODE -eq 0) $t } catch { Step 'update' $false $_.Exception.Message } }",
            "else { Step 'update' $false 'WinGet bulunamadi' }",
        ]
    lines += [
        "$res.finished=(Get-Date).ToString('yyyy-MM-dd HH:mm:ss')",
        "$res.ok=-not ($res.steps | Where-Object { -not $_.ok })",
        "[IO.File]::WriteAllText((Join-Path $dir 'last.json'),($res | ConvertTo-Json -Depth 4),[Text.UTF8Encoding]::new($false))",
        "$keep=@(Get-Content -LiteralPath $log -Encoding UTF8 -ErrorAction SilentlyContinue | Select-Object -Last 400); "
        "if($keep.Count) { Set-Content -LiteralPath $log -Encoding UTF8 -Value $keep }",
    ]
    return '\r\n'.join(lines) + '\r\n'


def write_script(cfg, app_data_dir):
    d = sched_dir(app_data_dir)
    d.mkdir(parents=True, exist_ok=True)
    p = script_path(app_data_dir)
    p.write_text('﻿' + build_script(cfg, app_data_dir), encoding='utf-8')     # PowerShell 5.1 UTF-8'i BOM ile tanir
    return p


def read_last(app_data_dir):
    try:
        d = json.loads((sched_dir(app_data_dir) / 'last.json').read_text(encoding='utf-8-sig'))
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


STEP_TR = {'temp': 'Geçici dosyalar', 'bleachbit': 'BleachBit', 'update': 'Uygulama güncellemeleri'}


def last_text(last):
    if not last:
        return 'Henüz çalışmadı.'
    steps = last.get('steps') or []
    if isinstance(steps, dict):
        steps = [steps]
    parts = ['%s %s: %s' % ('✓' if s.get('ok') else '✗', STEP_TR.get(s.get('name'), s.get('name')), s.get('text') or '') for s in steps]
    return 'Son çalışma %s\n%s' % (last.get('finished') or last.get('started') or '?', '\n'.join(parts) or '(adım yok)')
