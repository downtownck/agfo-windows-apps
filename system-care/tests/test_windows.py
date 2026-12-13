"""Gercek Windows testi (GitHub Actions windows-latest): care_tasks.ps1 salt okunur eylemleri ve uctan uca arayuz.
Hicbir eylem sistemi degistirmez (yalnizca okuma). Kullanim: python -I tests/test_windows.py <system-care klasoru>"""
import base64
import json
import pathlib
import subprocess, os, pathlib, subprocess, sys, tempfile, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')

ROOT = pathlib.Path(sys.argv[1]).resolve()
TMP = pathlib.Path(tempfile.mkdtemp())
os.environ['LOCALAPPDATA'] = str(TMP / 'lad')
os.environ['APPDATA'] = str(TMP / 'ad')
sys.path.insert(0, str(ROOT))
import care_hw as hw  # noqa: E402

RESULTS = []


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else ' - ' + str(detail)[:600]), flush=True)


def ps(action, **kw):
    cmd = ['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(ROOT / 'care_tasks.ps1'), '-Action', action]
    for k, v in kw.items():
        cmd += ['-' + k, v]
    t0 = time.time()
    env = dict(os.environ); env.pop('PSModulePath', None)       # uygulama da boyle calistirir (sc_base.child_env)
    p = subprocess.run(cmd, capture_output=True, timeout=600, env=env)
    out = p.stdout.decode('utf-8', 'replace').lstrip('﻿')
    lines = out.splitlines()
    bad = []
    for ln in lines:
        if ln.startswith('@@'):
            try:
                json.loads(ln[2:])
            except ValueError:
                bad.append(ln[:200])
    print('  %s: kod %s, %d satir, %.1f sn' % (action, p.returncode, len(lines), time.time() - t0), flush=True)
    if p.returncode not in (0, 3):
        print(out[-1500:], p.stderr.decode('utf-8', 'replace')[-1500:], flush=True)
    return p.returncode, lines, bad


# ---- PowerShell gorev motoru: salt okunur eylemler gercek Windows'ta
for act, ok_codes in (('system-info', (0,)), ('devices', (0,)), ('drivers-list', (0,)), ('dns-list', (0,)), ('vpn-status', (0,)),
                      ('phantom-list', (0,)), ('controller-list', (0,)), ('appx-list', (0,)), ('temp-preview', (0,)), ('sensors', (3,))):
    code, lines, bad = ps(act)
    check('ps.%s' % act, code in ok_codes and not bad, (code, bad, lines[-5:]))

code, lines, bad = ps('hw-inventory')
recs = hw.parse_records(lines, 'hw')
kinds = {r['kind'] for r in recs}
check('ps.hw-inventory', code == 0 and not bad and {'os', 'computer', 'cpu', 'volume'} <= kinds, (code, bad, sorted(kinds)))
secs = hw.inventory_sections(recs)
check('hw.sections', any(t == 'İşletim sistemi' for t, _ in secs) and any(t.startswith('İşlemci') for t, _ in secs), [t for t, _ in secs])
print('  bolumler:', [t for t, _ in secs], flush=True)

code, lines, bad = ps('disk-health')
disks = hw.parse_records(lines, 'disk')
check('ps.disk-health', code == 0 and not bad and len(disks) >= 1 and all(hw.disk_verdict(d)[1] for d in disks), (code, bad, disks[:2]))
for d in disks:
    print('  disk:', d.get('name'), '->', hw.disk_verdict(d), flush=True)

# 4.5: AMD surucu tanisi (gercek PowerShell; CI makinesinde AMD kart yok — kayit yine uretilmeli)
import care_amd as _ca  # noqa: E402
code, lines, bad = ps('amd-diag')
_ar = [json.loads(l[2:]) for l in lines if l.startswith('@@') and '"amd-diag"' in l]
check('ps.amd-diag', code == 0 and not bad and len(_ar) == 1 and isinstance(_ar[0].get('gpus'), list) and 'tdr' in _ar[0], (code, bad, lines[-6:]))
if _ar:
    check('amd.analyze_real', bool(_ca.analyze(_ar[0])), _ar[0])

# 4.9: guc planlari, performans modu, zamanlanmis bakim, Czkawka cift dosya, renkli menu simgeleri (CI sanal makinesi)
import base64 as _b9  # noqa: E402
import care_power as _pw  # noqa: E402
import care_sched as _sch  # noqa: E402
import care_dupes as _dp  # noqa: E402
import care_navicons as _ni  # noqa: E402
import care_core as core  # noqa: E402
def _it9(xs):
    return _b9.b64encode(json.dumps([str(x) for x in xs]).encode('utf-8')).decode('ascii')
def _d9(lines, typ):
    return [json.loads(l[2:]) for l in lines if l.startswith('@@') and ('"%s"' % typ) in l]
code, lines, bad = ps('power-list')
_pl9 = _pw.parse_list((_d9(lines, 'power') or [{}])[-1].get('text', ''))
check('power.list_real', code == 0 and not bad and _pl9 and _pw.active(_pl9) is not None, (code, lines[-8:]))
_orig9 = (_pw.active(_pl9) or {}).get('guid', _pw.BALANCED)
code, lines, bad = ps('perf-on', ItemsB64=_it9([_pw.HIGH, 'notepad']))
_bf9 = (_d9(lines, 'perf-before') or [{}])[-1]
code2, lines2, _b = ps('power-list')
_now9 = _pw.active(_pw.parse_list((_d9(lines2, 'power') or [{}])[-1].get('text', '')))
check('perf.on_real', code == 0 and _bf9.get('scheme') == _orig9 and _now9 and _now9['guid'] == _pw.HIGH, (code, _bf9, _now9, lines[-6:]))
code, lines, bad = ps('perf-off', ItemsB64=_it9([_bf9.get('scheme') or _orig9, _bf9.get('allow', ''), _bf9.get('auto', '')]))
code2, lines2, _b = ps('power-list')
_now9 = _pw.active(_pw.parse_list((_d9(lines2, 'power') or [{}])[-1].get('text', '')))
check('perf.off_real', code == 0 and _now9 and _now9['guid'] == _orig9, (code, _now9, lines[-6:]))
_sp9 = _sch.write_script({'temp': True, 'bleachbit': '', 'update': False}, core.APP_DATA_DIR)
_user9 = '%s\\%s' % (os.environ.get('USERDOMAIN', ''), os.environ.get('USERNAME', ''))
code, lines, bad = ps('maint-sched-set', ItemsB64=_it9([_sp9, 'Sunday', '11:00', _user9]))
code2, lines2, _b = ps('maint-sched-status')
_ms9 = (_d9(lines2, 'maint-sched') or [{}])[-1]
check('sched.set_real', code == 0 and _ms9.get('installed') and _ms9.get('time') == '11:00' and 'Sunday' in str(_ms9.get('day')), (code, _ms9, lines[-4:]))
code, lines, bad = ps('maint-sched-set', ItemsB64=_it9([str(ROOT / 'care_tasks.ps1'), 'Sunday', '11:00', _user9]))
check('sched.rejects_other_script', code != 0 and any('Izin verilmeyen' in l for l in lines), lines[-3:])
try:
    (core.APP_DATA_DIR / 'scheduled' / 'last.json').unlink()
except OSError:
    pass
code, lines, bad = ps('maint-sched-run')
_last9 = None
for _i in range(40):
    time.sleep(3)
    _last9 = _sch.read_last(core.APP_DATA_DIR)
    if _last9:
        break
check('sched.run_real', code == 0 and _last9 and _last9.get('ok') is True and 'Geçici dosyalar' in _sch.last_text(_last9), (code, _last9, lines[-4:]))
code, lines, bad = ps('maint-sched-remove')
code2, lines2, _b = ps('maint-sched-status')
check('sched.remove_real', code == 0 and not (_d9(lines2, 'maint-sched') or [{}])[-1].get('installed'), lines2[-3:])
try:
    _cz = _dp.install(core.APP_DATA_DIR, core)
    _dd = pathlib.Path(tempfile.mkdtemp())
    (_dd / 'a').mkdir(); (_dd / 'b').mkdir()
    _blob = os.urandom(300 * 1024)
    for _n in ('a/kopya1.bin', 'b/kopya2.bin', 'b/kopya3.bin'):
        (_dd / _n).write_bytes(_blob)
    (_dd / 'a/tek.bin').write_bytes(os.urandom(300 * 1024))
    _oj = _dd / 'sonuc.json'
    _r9 = subprocess.run(_dp.cmd(_cz, [str(_dd)], 100 * 1024, _oj), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300)
    _g9 = _dp.parse_json(_oj.read_text(encoding='utf-8')) if _oj.is_file() else []
    check('dupes.czkawka_real', _r9.returncode == 0 and len(_g9) == 1 and len(_g9[0]['files']) == 3 and _g9[0]['wasted'] == 2 * 300 * 1024,
          (_r9.returncode, _g9, _r9.stdout[-500:], _r9.stderr[-500:]))
except Exception as _e:                                            # noqa: BLE001
    check('dupes.czkawka_real', False, repr(_e))
import struct as _st9  # noqa: E402
_bad9 = []
for _t in _ni.ICONS:
    _b = _ni.png_path(_t).read_bytes() if _ni.png_path(_t) else b''
    if not (_b[:8] == b'\x89PNG\r\n\x1a\n' and _st9.unpack('>II', _b[16:24]) == (48, 48)):
        _bad9.append(_t)
check('navicons.png_files', not _bad9, _bad9)   # Pillow bu CI ortaminda yok; renkli cizim Linux GUI testinde denetlenir

# 4.6: ViVeTool — gercek indirme (sabit SHA-256), sorgu, yedek + ac + sorgula + sifirla (CI sanal makinesi; zararsiz deneme ID'si)
import care_vive as _vv  # noqa: E402
import care_core as core  # noqa: E402
try:
    _vexe = _vv.install(core.APP_DATA_DIR, core)
    check('vive.install', pathlib.Path(_vexe).is_file() and (pathlib.Path(_vexe).parent / _vv.DICT).is_file(), _vexe)
    _r = subprocess.run(_vv.cmd(_vexe, 'query'), capture_output=True, text=True, timeout=120)
    check('vive.query_runs', _r.returncode == 0, (_r.returncode, _r.stdout[-400:], _r.stderr[-300:]))
    _bk = core.APP_DATA_DIR / 'vivetool-backups' / 'ci.bin'
    _bk.parent.mkdir(parents=True, exist_ok=True)
    _argv = [_vv.cmd(_vexe, 'export', filename=_bk), _vv.cmd(_vexe, 'enable', '12345678'), _vv.cmd(_vexe, 'query', ['12345678'])]
    _items = base64.b64encode(json.dumps([[str(x) for x in a] for a in _argv]).encode()).decode()
    code, lines, bad = ps('vive-run', ItemsB64=_items)
    _cf = [c_ for c_ in _vv.parse_query(lines) if c_['id'] == '12345678']
    check('vive.enable_roundtrip', code == 0 and _bk.is_file() and _cf and _cf[0]['state'] == 'Enabled', (code, lines[-12:]))
    _r2 = subprocess.run(_vv.cmd(_vexe, 'query'), capture_output=True, text=True, timeout=120)
    _all = _vv.parse_query(_r2.stdout.splitlines())
    check('vive.direct_query_parses', any(c_['id'] == '12345678' for c_ in _all), (_r2.returncode, len(_all), _r2.stdout[:600], _r2.stderr[-300:]))
    _items = base64.b64encode(json.dumps([[str(x) for x in _vv.cmd(_vexe, 'reset', '12345678')]]).encode()).decode()
    code, lines, bad = ps('vive-run', ItemsB64=_items)
    check('vive.reset', code == 0, lines[-6:])
    _evil = base64.b64encode(json.dumps([['C:\\Windows\\System32\\cmd.exe', '/enable', '/id:1']]).encode()).decode()
    code, lines, bad = ps('vive-run', ItemsB64=_evil)
    check('vive.rejects_other_exe', code != 0 and any('Izin verilmeyen' in l for l in lines), lines[-4:])
except Exception as _e:  # noqa: BLE001
    check('vive.install', False, repr(_e))

# 4.5.1: surucu deposu (gercek oemNN.inf dosyalari) ve genisletilmis AMD tanisi
import care_dstore as _ds  # noqa: E402
code, lines, bad = ps('driverstore-list')
_dr = [json.loads(l[2:]) for l in lines if l.startswith('@@')]
_pk = [r for r in _dr if r.get('type') == 'dstore']
check('ps.driverstore-list', code == 0 and not bad and len(_pk) > 0 and all(isinstance(r.get('used_by'), list) for r in _pk)
      and any(r['used_by'] for r in _pk) and all(r.get('provider') is not None for r in _pk), (code, bad, len(_pk), _pk[:2]))
_an = _ds.analyze(_pk)
check('dstore.analyze_real', len(_an) == len(_pk) and all('state' in d for d in _an))
if _ar:
    check('amd.diag_extended', all(k in _ar[0] for k in ('kernel_drivers', 'dumps', 'lke_events', 'all_packages', 'updaters')), list(_ar[0]))

# 4.4: internet hizi taramasi ve DNS hiz testi (gercek PowerShell 5.1; yalniz okur)
import care_netopt as _no  # noqa: E402
import base64 as _b64n  # noqa: E402
code, lines, bad = ps('net-scan')
_recs = [json.loads(l[2:]) for l in lines if l.startswith('@@')]
_types = {r.get('type') for r in _recs}
check('ps.net-scan', code == 0 and not bad and {'net-adapter', 'dns-probe', 'net-ping', 'net-do'} <= _types, (code, bad, sorted(_types), lines[-8:]))
_probes = [r for r in _recs if r.get('type') == 'dns-probe']
check('ps.net-scan.dns_measured', any(_no.probe_ok(p_) for p_ in _probes), _probes)
_find = _no.analyze(_recs, [])
check('netopt.analyze_real', any(f_['id'] == 'dns' for f_ in _find) and any(f_['id'] == 'wu' for f_ in _find), [f_['id'] for f_ in _find])
_items = _b64n.b64encode(json.dumps([{'server': '1.1.1.1'}, {'server': '8.8.8.8'}, {'server': 'x;calc'}]).encode()).decode()
code, lines, bad = ps('dns-bench', ItemsB64=_items)
_bp = [json.loads(l[2:]) for l in lines if l.startswith('@@')]
check('ps.dns-bench', code == 0 and not bad and sorted(r['server'] for r in _bp) == ['1.1.1.1', '8.8.8.8'] and any(_no.probe_ok(r) for r in _bp), (code, bad, _bp))

code, lines, bad = ps('pnp-list')
pnp = hw.parse_records(lines, 'pnp')
check('ps.pnp-list', code == 0 and not bad and len(pnp) >= 10 and all(r.get('id') for r in pnp), (code, bad, len(pnp)))
groups = hw.pnp_groups(pnp)
check('hw.pnp_groups', len(groups) >= 3, [g[0] for g in groups])

code, lines, bad = ps('overview')
ov = hw.parse_records(lines, 'ov')
keys = {r['key'] for r in ov}
check('ps.overview', code == 0 and not bad and {'uptime', 'memory', 'reboot', 'devices'} <= keys and any(k.startswith('volume:') for k in keys), (code, bad, sorted(keys)))
cards = hw.overview_cards(ov)
check('hw.overview_cards', cards and all(c['title'] and c['state'] in hw.STATE_RANK for c in cards), cards[:3])
for c in cards:
    print('  kart: %-22s %-5s %s | %s' % (c['title'], c['state'], c['value'], c['detail']), flush=True)

code, lines, bad = ps('pnp-action')                        # parametresiz: kurala uygun reddetmeli (yonetici varsa 2, yoksa 740)
check('ps.pnp-action_guard', code in (2, 740), code)


# ---- 4.0 yetki modeli: care_elevated.ps1 arguman aktarimi ve Runner'in UAC yolu (CI zaten yonetici; runas onaysiz gecer)
import base64, queue as _q  # noqa: E402
probe = [sys.executable, '-c', 'import sys, json; print("ARGS=" + json.dumps(sys.argv[1:]))', 'a b', 'q"x', 'c:\\yol bosluk\\', '', 'çğış']
outf = TMP / 'elev.out'
b64 = base64.b64encode(json.dumps(probe).encode('utf-8')).decode('ascii')
_env = dict(os.environ); _env.pop('PSModulePath', None)
pr = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ROOT / 'care_elevated.ps1'), '-ArgsB64', b64,
                     '-OutFile', str(outf), '-Cwd', str(TMP)], capture_output=True, timeout=120, env=_env)
got = outf.read_text(encoding='utf-8-sig').strip() if outf.exists() else ''
check('elev.args_roundtrip', pr.returncode == 0 and got == 'ARGS=' + json.dumps(probe[3:]), (pr.returncode, got, pr.stderr[-400:]))
import sc_base  # noqa: E402
rq = _q.Queue()
rn = sc_base.Runner(rq.put); rn.is_admin = False
sc_base.LOG_DIR = TMP / 'logs'
jb = sc_base.Job('Yonetici testi', cmd=sc_base.ps_cmd('pnp-action'))               # parametresiz -> betik 2 ile reddeder (yonetici olarak)
check('elev.needs', rn.needs_elevation(jb))
rn._run_all([jb])
check('elev.runner_code', jb.code == 2 and any('belirtilmedi' in l for l in jb.lines), (jb.code, jb.lines[-3:]))
jb2 = sc_base.Job('Veri testi', cmd=sc_base.ps_cmd('system-info'), admin=True)
rn._run_all([jb2])
check('elev.runner_lines', jb2.code == 0 and any('Windows' in l for l in jb2.lines), (jb2.code, jb2.lines[:3]))


# ---- 4.1 uretici bilgisi, NVIDIA bilgisi, NVIDIA surucu servisi (cevrim ici), imza denetimi
import care_oem as oem  # noqa: E402
import care_core as core  # noqa: E402
code, lines, bad = ps('oem-info')
o = hw.parse_records(lines, 'oem')
check('ps.oem-info', code == 0 and not bad and o and 'maker' in o[0], (code, o[:1]))
if o:
    inf = oem.identify(o[0]); print('  uretici:', inf['name'], '|', inf['model'], '|', oem.support_links(inf)['drivers'], flush=True)
code, lines, bad = ps('nvidia-info')
nvr = hw.parse_records(lines, 'nvinfo')
check('ps.nvidia-info', code == 0 and not bad and nvr and isinstance(nvr[0].get('gpus'), list) and nvr[0]['gpus'], (code, nvr[:1]))
code, lines, bad = ps('nvlog-status', Seconds='2')                  # 4.7: salt okuma; CI makinesinde NVIDIA servisi yok
nlr = hw.parse_records(lines, 'nvlog')
check('ps.nvlog-status', code == 0 and not bad and nlr and isinstance(nlr[0].get('service'), dict) and isinstance(nlr[0].get('guard'), dict)
      and nlr[0].get('seconds') == 2 and nlr[0].get('blocked') in (True, False), (code, nlr[:1], lines[-5:]))
if nlr:
    import care_nvlog as _nl
    check('nvlog.analyze_real', _nl.analyze(nlr[0], '') and _nl.state(nlr[0], '')[0], nlr[0])
code, lines, _bad = ps('nvlog-block')
check('ps.nvlog-block_needs_admin_or_service', code in (740, 2), (code, lines[-3:]))   # CI yonetici olsa bile servis yok -> 2; degisiklik yapmaz
data = oem.load_nv_data(ROOT / 'assets' / 'nvidia-data.json')
pf, _k = oem.nv_pfid(data, 'NVIDIA GeForce RTX 4070', False)
try:
    res = oem.nv_parse_lookup(core.fetch_text(oem.nv_lookup_url(pf, oem.nv_os_id(data, 26100)), oem.NV_HOSTS))
except Exception as e:                                              # noqa: BLE001
    res = {'error': str(e)}
print('  NVIDIA servis:', res, flush=True)
check('nv.lookup_online', res and 'studio' not in res.get('name', '').lower() and res.get('version') and oem.version_tuple(res['version']) >= (500,) and core.host_allowed(res['url'], oem.NV_HOSTS), res)
code, lines, bad = ps('sig-check', Paths=os.path.join(os.environ['SystemRoot'], 'explorer.exe'))
sg = hw.parse_records(lines, 'sig')
check('ps.sig-check', code == 0 and sg and sg[0]['status'] == 'Valid' and 'Microsoft' in sg[0]['subject'], sg)


# ---- 4.1.1 Lenovo otomatik guncelleme: LSUClient modulu PowerShell Galerisi'nden kurulabiliyor mu (bu VM Lenovo degil; tarama hatasi beklenir)
code, lines, bad = ps('lenovo-scan')
envc = dict(os.environ); envc.pop('PSModulePath', None)
probe_ps = ("$m=Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'WindowsPowerShell\\Modules'; $env:PSModulePath=$m+';'+$env:PSModulePath; "
            "Import-Module LSUClient -ErrorAction Stop; $n=@(Get-LSUpdate -Model 20XW -All -ErrorAction Stop).Count; 'LSU_ALL=' + $n")
chk = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', probe_ps], capture_output=True, env=envc, timeout=600)
outp = chk.stdout.decode('utf-8', 'replace')
print('  lenovo-scan kod', code, '|', ' / '.join(lines[-2:]), '| ThinkPad 20XW katalogu:', outp.strip()[-80:], chk.stderr.decode('utf-8', 'replace')[-300:], flush=True)
import re as _re
mm = _re.search(r'LSU_ALL=(\d+)', outp)
check('lsu.catalog_works', mm and int(mm.group(1)) > 5 and not bad, (code, outp[-300:]))
code, lines, bad = ps('dell-scan')
check('ps.dell-scan_missing', code == 3 and any('kurulu degil' in l for l in lines), (code, lines[-3:]))


# ---- 4.2 surecler / servisler / baslangic (gercek Windows)
import care_procs as pr  # noqa: E402
code, lines, bad = ps('proc-list')
procs = hw.parse_records(lines, 'proc')
check('ps.proc-list', code == 0 and not bad and len(procs) > 20 and any(p['name'].lower().startswith('python') for p in procs), (code, len(procs)))
victim = subprocess.Popen(['ping', '-n', '300', '127.0.0.1'], stdout=subprocess.DEVNULL)
time.sleep(1)
code, lines, bad = ps('proc-kill', ItemsB64=pr.b64_items([{'pid': victim.pid, 'name': 'PING'}, {'pid': 4, 'name': 'System'}]), Op='kill')
time.sleep(1)
check('ps.proc-kill', victim.poll() is not None and any('Kritik' in l for l in lines), (code, victim.poll(), lines[-4:]))
code, lines, bad = ps('svc-list')
svcs = hw.parse_records(lines, 'svc')
check('ps.svc-list', code == 0 and not bad and len(svcs) > 100 and any(s['name'] == 'Winmgmt' and s['state'] == 'Running' for s in svcs), (code, len(svcs)))
code, lines, bad = ps('svc-action', ItemsB64=pr.b64_items([{'name': 'Winmgmt'}]), Op='stop')
check('ps.svc-action_guard', any('Kritik servis' in l for l in lines), lines[-3:])
import winreg  # noqa: E402
rk = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run')
winreg.SetValueEx(rk, 'AGFOTestBaslangic', 0, winreg.REG_SZ, '"C:\\Windows\\notepad.exe" /x')
try:
    code, lines, bad = ps('startup-list')
    st = [r for r in hw.parse_records(lines, 'startup') if r['name'] == 'AGFOTestBaslangic']
    check('ps.startup-list', code == 0 and not bad and st and st[0]['enabled'] and st[0]['scope'] == 'hkcu-run', st)
    code, lines, bad = ps('startup-set', ItemsB64=pr.b64_items([{'scope': 'hkcu-run', 'name': 'AGFOTestBaslangic'}]), Op='disable')
    code2, lines2, _b = ps('startup-list')
    st2 = [r for r in hw.parse_records(lines2, 'startup') if r['name'] == 'AGFOTestBaslangic']
    ps('startup-set', ItemsB64=pr.b64_items([{'scope': 'hkcu-run', 'name': 'AGFOTestBaslangic'}]), Op='enable')
    code3, lines3, _b = ps('startup-list')
    st3 = [r for r in hw.parse_records(lines3, 'startup') if r['name'] == 'AGFOTestBaslangic']
    check('ps.startup-set', code == 0 and st2 and st2[0]['enabled'] is False and st3 and st3[0]['enabled'] is True, (code, st2, st3))
finally:
    winreg.DeleteValue(rk, 'AGFOTestBaslangic')
    try:
        ak = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run', 0, winreg.KEY_SET_VALUE)
        winreg.DeleteValue(ak, 'AGFOTestBaslangic')
    except OSError:
        pass

# ---- Uctan uca arayuz: gercek PowerShell ile Genel bakis, Sistem ozeti, Aygit yoneticisi, Disk sagligi
setdir = TMP / 'lad' / 'AGFO' / 'SystemCare'
setdir.mkdir(parents=True, exist_ok=True)
(setdir / 'settings.json').write_text(json.dumps({'auto_update_check': False, 'modern_ui': False, 'last_page': 'Motorlar'}), encoding='utf-8')
import importlib.machinery, importlib.util  # noqa: E402
loader = importlib.machinery.SourceFileLoader('care_app', str(ROOT / 'app.pyw'))
spec = importlib.util.spec_from_loader('care_app', loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)
m.messagebox.showinfo = lambda *a, **k: None
m.messagebox.showerror = lambda *a, **k: print('showerror', a, flush=True)
m.messagebox.askyesno = lambda *a, **k: False
app = m.App()


def pump(sec=0.3):
    t0 = time.time()
    while time.time() - t0 < sec:
        app.update()
        time.sleep(0.02)


def idle(timeout=300):
    t0 = time.time()
    while time.time() - t0 < timeout:
        pump(0.2)
        if not app.busy:
            return True
    return False


pump(1.0); idle()
for i in range(len(app.tabs.pages)):
    app.tabs.select(i); pump(0.05)
check('gui.all_pages', len(app.tabs.pages) == 34, len(app.tabs.pages))
idle()
app.tabs.select('Genel bakış'); pump(0.3)
if not app.ov_loaded:
    idle(); app.ov_refresh()
check('gui.overview', idle() and app.ov_loaded and len(app.ov_cards) >= 5 and app.ov_score.get().startswith('Sağlık puanı'), (app.ov_score.get(), len(app.ov_cards)))
app.tabs.select('Sistem özeti'); app.hw_scan()
check('gui.hwinfo', idle() and len(app.hw_tree.get_children()) >= 4, len(app.hw_tree.get_children()))
app.tabs.select('Aygıt yöneticisi'); app.dm_scan()
check('gui.devmgr', idle() and len(app.dm_records) >= 10 and len(app.dm_tree.get_children()) >= 3, len(app.dm_records))
app.tabs.select('Disk sağlığı'); app.dh_scan()
check('gui.diskhealth', idle() and len(app.dh_tree.get_children()) >= 1, len(app.dh_records))
rep = hw.report_html(*app._hw_report_parts())
check('gui.report', 'İşletim sistemi' in rep and len(rep) > 2000, len(rep))
check('gui.not_busy', not app.busy)
app.destroy()
fails = [n for n, ok in RESULTS if not ok]
print('%s windows: %d/%d' % ('PASS' if not fails else 'FAIL', len(RESULTS) - len(fails), len(RESULTS)))
sys.exit(1 if fails else 0)
