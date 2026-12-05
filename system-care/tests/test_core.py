"""AGFO System Care - care_core birim testleri (Windows gerektirmez).  python -I tests/test_core.py <agfo-care klasoru>"""
import json
import os
import pathlib
import sys
import tempfile
import time

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[1])
sys.path.insert(0, str(ROOT))
import care_core as c  # noqa: E402

PASSED = []



def app_source():
    """4.0: arayuz kodu app.pyw (iskelet) + sc_base.py + sayfa modulleri (sc_*.py); sozlesme testleri hepsini birlikte okur."""
    parts = [ROOT / 'sc_base.py', ROOT / 'app.pyw'] + sorted(p for p in ROOT.glob('sc_*.py') if p.name != 'sc_base.py')
    return '\n'.join(p.read_text(encoding='utf-8') for p in parts if p.is_file())


def test(fn):
    fn()
    PASSED.append(fn.__name__)
    return fn


@test
def winget_table_en():
    out = ['   - ', '   \\ ', 'Name                         Id                        Version      Available    Source',
           '------------------------------------------------------------------------------------------',
           'Mozilla Firefox (x64 en-US)  Mozilla.Firefox           128.0        131.0.2      winget',
           'Notepad++                    Notepad++.Notepad++       8.6.4        8.7          winget',
           'Microsoft Visual C++ 2015-…  Microsoft.VCRedist.2015+… 14.38.33130  14.40.33810  winget',
           '3 upgrades available.']
    r = c.parse_winget_table(out)
    assert [x['id'] for x in r] == ['Mozilla.Firefox', 'Notepad++.Notepad++', 'Microsoft.VCRedist.2015+…'], r
    assert r[0]['version'] == '128.0' and r[0]['available'] == '131.0.2' and r[0]['source'] == 'winget'


@test
def winget_table_tr():
    out = ['Ad                Kimlik              Sürüm   Kullanılabilir Kaynak',
           '--------------------------------------------------------------------',
           '7-Zip 23.01 (x64) 7zip.7zip           23.01   24.08          winget',
           'VLC media player  VideoLAN.VLC        3.0.18  3.0.21         winget',
           '2 yükseltme kullanılabilir.']
    r = c.parse_winget_table(out)
    assert [x['id'] for x in r] == ['7zip.7zip', 'VideoLAN.VLC'], r
    assert r[1]['available'] == '3.0.21'


@test
def winget_table_empty():
    assert c.parse_winget_table(['No installed package found matching input criteria.']) == []


@test
def bleachbit_cleaners():
    lines = ['system.tmp', 'system.logs', 'system.free_disk_space', 'google_chrome.cache', 'google_chrome.passwords',
             'google_chrome.cookies', 'deep_scan.tmp', 'garbage line', 'firefox.cache', 'system.tmp']
    d = c.parse_bleachbit_cleaners(lines)
    assert d == {'system': ['tmp', 'logs', 'free_disk_space'], 'google_chrome': ['cache', 'passwords', 'cookies'],
                 'deep_scan': ['tmp'], 'firefox': ['cache']}, d
    assert c.bb_default_selected('system', 'tmp') and c.bb_default_selected('google_chrome', 'cache')
    for cl, op in [('system', 'free_disk_space'), ('google_chrome', 'passwords'), ('google_chrome', 'cookies'), ('deep_scan', 'tmp')]:
        assert not c.bb_default_selected(cl, op), (cl, op)
    assert c.bb_is_risky('google_chrome', 'passwords') and c.bb_is_risky('system', 'free_disk_space')
    assert c.bb_label('google_chrome') == 'Google Chrome' and c.bb_label('x_y') == 'X Y'


@test
def bleachbit_summary():
    s = c.parse_bleachbit_summary(['Delete 1kB C:\\a', '', 'Disk space to be recovered: 1.2GB', 'Files to be deleted: 345'])
    assert s == ['Delete 1kB C:\\a', 'Disk space to be recovered: 1.2GB', 'Files to be deleted: 345'][-3:] or 'Disk space to be recovered: 1.2GB' in s, s


@test
def split_and_exists():
    assert c.split_command('"C:\\Program Files\\App\\unins000.exe" /SILENT') == ('C:\\Program Files\\App\\unins000.exe', '/SILENT')
    assert c.split_command('C:\\Program Files\\App X\\uninstall.exe /S') == ('C:\\Program Files\\App X\\uninstall.exe', '/S')
    assert c.split_command('MsiExec.exe /X{11111111-2222-3333-4444-555555555555}')[0] == 'MsiExec.exe'
    assert c.uninstaller_exists('MsiExec.exe /X{x}', exists=lambda p: False)
    assert not c.uninstaller_exists('"C:\\gone\\u.exe"', exists=lambda p: False)
    assert c.uninstaller_exists('"C:\\here\\u.exe"', exists=lambda p: True)


@test
def program_values_and_uninstall():
    guid = '{11111111-2222-3333-4444-555555555555}'
    assert c.program_from_values({'DisplayName': 'KB123', 'ReleaseType': 'Update', 'UninstallString': 'x.exe'}, 'k') is None
    assert c.program_from_values({'DisplayName': 'Sys', 'SystemComponent': 1, 'UninstallString': 'x.exe'}, 'k') is None
    assert c.program_from_values({'DisplayName': 'NoUninst'}, 'k') is None
    m = c.program_from_values({'DisplayName': 'Tool', 'WindowsInstaller': 1, 'UninstallString': 'MsiExec.exe /I' + guid,
                               'InstallDate': '20260105', 'EstimatedSize': 2048}, guid)
    assert m['msi'] and m['product_code'] == guid and m['date'] == '2026-01-05' and m['size_kb'] == 2048
    assert c.build_uninstall(m, True) == ('msiexec.exe', '/x %s /passive /norestart' % guid)
    assert c.build_uninstall(m, False) == ('msiexec.exe', '/x %s /norestart' % guid)
    e = c.program_from_values({'DisplayName': 'App', 'UninstallString': '"C:\\A\\unins000.exe"', 'QuietUninstallString': '"C:\\A\\unins000.exe" /VERYSILENT'}, 'App_is1')
    assert c.build_uninstall(e, True) == ('C:\\A\\unins000.exe', '/VERYSILENT')
    assert c.build_uninstall(e, False) == ('C:\\A\\unins000.exe', '')
    c.annotate_programs([e, m], exists=lambda p: False)
    assert e['orphan'] and e['kind'] == 'Yetim kayıt' and not m['orphan'] and m['silent']
    assert c.human_size(2048) == '2.0 MB' and c.human_size(0) == ''


@test
def leftovers_safe():
    t = pathlib.Path(tempfile.mkdtemp())
    env = {'ProgramFiles': str(t / 'PF'), 'ProgramData': str(t / 'PD'), 'APPDATA': str(t / 'AD'), 'LOCALAPPDATA': str(t / 'LA')}
    for d in ['PF/Acme Tool', 'PF/Acme/Acme Tool', 'AD/Acme Tool', 'LA/Programs/Acme Tool', 'PF/Shared', 'PD', 'PF/Other App/Acme Tool']:
        (t / d).mkdir(parents=True, exist_ok=True)
    p = {'name': 'Acme Tool 2.1.0', 'publisher': 'Acme, Inc.', 'location': str(t / 'PF/Acme Tool')}
    remaining = [{'name': 'Other App', 'location': str(t / 'PF/Other App')}, {'name': 'Shared', 'location': ''}]
    got = c.leftover_candidates(p, remaining, env=env)
    exp = {os.path.normpath(str(t / d)) for d in ['PF/Acme Tool', 'PF/Acme/Acme Tool', 'AD/Acme Tool', 'LA/Programs/Acme Tool']}
    assert set(got) == exp, got
    # kok klasorler ve baska programin konumu asla onerilmez
    p2 = {'name': 'PD', 'publisher': '', 'location': str(t / 'PD')}
    assert str(t / 'PD') not in c.leftover_candidates(p2, [], env=env)
    p3 = {'name': 'Nested', 'publisher': '', 'location': str(t / 'PF/Other App')}
    assert c.leftover_candidates(p3, remaining, env=env) == []


@test
def bcu_export_merge():
    xml = ('<?xml version="1.0"?><Root xmlns="urn:x"><Items><ApplicationUninstallerEntry><DisplayName>Steam Game</DisplayName>'
           '<DisplayVersion>1.0</DisplayVersion><Publisher>Valve</Publisher><UninstallString>steam://uninstall/1</UninstallString>'
           '<UninstallerKind>Steam</UninstallerKind></ApplicationUninstallerEntry><ApplicationUninstallerEntry><DisplayName>Tool</DisplayName>'
           '<UninstallString>x</UninstallString><Publisher>p</Publisher></ApplicationUninstallerEntry></Items></Root>')
    rows = c.parse_bcu_export(xml)
    assert [r['DisplayName'] for r in rows] == ['Steam Game', 'Tool'], rows
    progs = [{'name': 'Tool', 'version': '', 'publisher': 'p', 'date': '', 'size_kb': 0, 'uninstall': 'x', 'quiet': '', 'location': '',
              'msi': False, 'product_code': '', 'hive': 'HKLM', 'view': 0, 'key': 'k', 'scope': 'Makine'}]
    assert c.merge_bcu_programs(progs, rows) == 1 and progs[0]['name'] == 'Steam Game' and progs[0]['scope'] == 'BCU: Steam'
    assert c.parse_bcu_export('not xml') == []


@test
def sdio_scripts():
    root = pathlib.Path('C:/ProgramData/AGFO/SDIO')
    s = c.sdio_script('scan', root=root)
    lines = [l for l in s.splitlines() if l and not l.startswith('#')]
    assert 'enableinstall off' in lines and not any(l.split()[0] == 'install' for l in lines), lines
    assert 'restorepoint' not in s and 'get indexes' in lines and lines.index('checkupdates') < lines.index('get indexes') < lines.index('init')
    i = c.sdio_script('install', {'missing', 'newer'}, ['lan'], root=root)
    il = [l for l in i.splitlines() if l and not l.startswith('#')]
    assert 'enableinstall on' in il and 'select missing newer lan' in il
    assert il.index([l for l in il if l.startswith('restorepoint')][0]) < il.index('select missing newer lan') < il.index('install')
    nodb = c.sdio_script('scan', update_db=False, root=root)
    assert 'checkupdates' not in nodb and 'get indexes' not in nodb
    allowed = {'logdir', 'drpdir', 'indexdir', 'extractdir', 'logging', 'verbose', 'enableinstall', 'checkupdates', 'onerror', 'get', 'init',
               'writedevicelist', 'snapshot', 'select', 'restorepoint', 'install', 'echo', 'end'}
    for l in il + lines:
        if l.startswith(':'):
            continue
        assert l.split()[0] in allowed, l   # yalnizca SDIO Reference Manual komutlari
    for bad in [lambda: c.sdio_script('install', set(), root=root), lambda: c.sdio_script('scan', root=pathlib.Path('C:/Users/A B/x'))]:
        try:
            bad()
            raise AssertionError('ValueError bekleniyordu')
        except ValueError:
            pass


@test
def winget_cmds():
    assert c.winget_install_cmd('w', 'BleachBit.BleachBit')[:4] == ['w', 'install', '--id', 'BleachBit.BleachBit']
    assert '--silent' in c.winget_install_cmd('w', 'x', upgrade=True) and c.winget_install_cmd('w', 'x', upgrade=True)[1] == 'upgrade'
    assert set(e['winget'] for e in c.ENGINES.values()) == {'BleachBit.BleachBit', 'Klocman.BulkCrapUninstaller', 'GlennDelahoy.SnappyDriverInstallerOrigin'}


@test
def engine_discovery_fs():
    t = pathlib.Path(tempfile.mkdtemp())
    pk = t / 'Microsoft' / 'WinGet' / 'Packages' / 'GlennDelahoy.SnappyDriverInstallerOrigin_Microsoft.Winget.Source_8wekyb3d8bbwe' / 'SDIO'
    pk.mkdir(parents=True)
    for n in ['SDIO_R888.exe', 'SDIO_x64_R888.exe', 'SDIO_x64_R746.exe']:
        (pk / n).write_text('x')
    old = os.environ.get('LOCALAPPDATA')
    os.environ['LOCALAPPDATA'] = str(t)
    try:
        assert os.path.basename(c.find_sdio({})) == 'SDIO_x64_R888.exe'
        assert c.find_sdio({'sdio_dir': str(t / 'none')}).endswith('SDIO_x64_R888.exe')
    finally:
        if old is None:
            os.environ.pop('LOCALAPPDATA')
        else:
            os.environ['LOCALAPPDATA'] = old



@test
def driver_compare_and_parse():
    assert c.parse_version('Intel - Net - 12.19.1.37') == '12.19.1.37'
    assert c.parse_version('Realtek Semiconductor Corp. - MEDIA - 6.0.9235.1') == '6.0.9235.1'
    assert c.parse_version('No version here') == ''
    assert c.compare_driver('12.19.1.37', '2024-01-01', '12.19.2.45', '2025-01-01') == 'newer'
    assert c.compare_driver('12.19.2.45', '', '12.19.2.45', '') == 'current'
    assert c.compare_driver('6.0.9300.1', '', '6.0.9235.1', '') == 'older'
    assert c.compare_driver('1.2', '', '1.2.0.1', '') == 'newer'         # uzunluk farki
    assert c.compare_driver('', '2020-01-01', '', '2021-05-05') == 'newer'  # surum yoksa tarih
    assert c.compare_driver('', '', '', '') == 'unknown'


@test
def driver_view():
    devs = [
        {'id': 'PCI\\NET1', 'name': 'Intel Ethernet', 'cls': 'Net', 'code': 0, 'hwids': ['PCI\\VEN_8086&DEV_15BC&SUBSYS_1', 'PCI\\VEN_8086&DEV_15BC'], 'compat': ['PCI\\CC_0200'],
         'ver': '12.19.1.37', 'date': '2024-01-01', 'provider': 'Intel'},
        {'id': 'PCI\\X', 'name': 'Bilinmeyen aygıt', 'cls': '', 'code': 28, 'hwids': ['PCI\\VEN_10EC&DEV_8168'], 'compat': [], 'ver': '', 'date': ''},
        {'id': 'USB\\OK', 'name': 'Mouse', 'cls': 'Mouse', 'code': 0, 'hwids': ['HID\\VID_1'], 'compat': [], 'ver': '10.0', 'date': '2006-06-21'},
        {'id': 'ACPI\\BAD', 'name': 'Sensor', 'cls': 'System', 'code': 43, 'hwids': ['ACPI\\S1'], 'compat': [], 'ver': '1.0', 'date': '2020-01-01'},
        {'id': 'USB\\OFF', 'name': 'Phone', 'cls': 'USB', 'code': 45, 'hwids': ['USB\\P'], 'compat': [], 'ver': '1', 'date': ''},
    ]
    wus = [
        {'id': 'u1', 'title': 'Intel - Net - 12.19.2.45', 'hwid': 'pci\\ven_8086&dev_15bc', 'date': '2025-01-01', 'sizeMB': 3},
        {'id': 'u2', 'title': 'Realtek - Net - 10.50.0.1', 'hwid': 'PCI\\VEN_10EC&DEV_8168', 'date': '2023-02-02'},
        {'id': 'u3', 'title': 'Intel - Net - 12.0.0.1', 'hwid': 'PCI\\VEN_8086&DEV_15BC', 'date': '2019-01-01'},
        {'id': 'u4', 'title': 'Generic - 1.0', 'hwid': 'PCI\\CC_0200', 'date': '2024-01-01'},   # yalnizca uyumlu kimlik
        {'id': 'u5', 'title': 'Orphan - 2.0', 'hwid': 'USB\\NOPE', 'date': ''},
    ]
    rows, unmatched, st = c.build_driver_view(devs, wus)
    by = {r['dev']['name']: r for r in rows}
    net = by['Intel Ethernet']
    assert [x['wu']['id'] for x in net['cands']] == ['u1', 'u3', 'u4'], [x['wu']['id'] for x in net['cands']]
    assert [x['status'] for x in net['cands']] == ['newer', 'older', 'worse'] and net['best'] == 'newer'   # HWID varken genel surucu 'daha zayif'
    assert not c.DRV_STATUS['worse'][2] and c.DRV_STATUS['newer'][2] and c.DRV_STATUS['missing'][2]
    unk = by['Bilinmeyen aygıt']
    assert unk['state'] == 'missing' and unk['cands'][0]['status'] == 'missing' and c.device_label(unk)[1] == 'st_missing'
    assert c.device_label(by['Sensor'])[0].startswith('Sorunlu: Aygıt sorun bildirdi')
    assert by['Phone']['state'] == 'ok' and c.device_label(by['Phone'])[1] == 'st_old'   # kod 45 sorun sayilmaz
    assert c.device_label(by['Mouse']) == ('Güncel', 'st_ok')
    assert [u['wu']['id'] for u in unmatched] == ['u5']
    assert st == {'devices': 5, 'updates': 2, 'missing': 1, 'problem': 1, 'candidates': 5}, st
    assert rows[0]['best'] in ('missing', 'newer') and rows[1]['best'] in ('missing', 'newer')   # guncellemeler en ustte
    # yalnizca uyumlu kimlikle eslesen aday da gorunur
    rows2, _, _ = c.build_driver_view([dict(devs[0], hwids=['X'])], [wus[3]])
    assert rows2[0]['cands'][0]['match'] == 'Uyumlu kimlik'


@test
def winget_codes():
    assert c.winget_code_text(-1978335215) == '0x8A150011 — kurulum dosyasının karması bildirimle uyuşmuyor'
    assert c.winget_code_text(0x8A15010C - 2 ** 32).endswith('kurulumu iptal ettiniz')
    assert c.winget_code_text(-1978334967) == '0x8A150109 — kurulumu bitirmek için yeniden başlatın'
    assert c.winget_code_text(5) == '5' and c.winget_code_text(-2147024891).startswith('0x80070005')


@test
def download_sources():
    assert c.host_allowed('https://download.bleachbit.org/get/x.zip', c.ALLOWED_HOSTS['bleachbit'])
    assert not c.host_allowed('http://download.bleachbit.org/x.zip', c.ALLOWED_HOSTS['bleachbit'])          # https zorunlu
    assert not c.host_allowed('https://evilbleachbit.org/x.zip', c.ALLOWED_HOSTS['bleachbit'])             # sonek hilesi
    assert not c.host_allowed('https://bleachbit.org.evil.com/x', c.ALLOWED_HOSTS['bleachbit'])
    assert c.host_allowed('https://objects.githubusercontent.com/a', c.ALLOWED_HOSTS['bcu'])
    html = ('<a href="https://download.bleachbit.org/get/BleachBit-6.0.4-setup.exe">x</a> '
            '<a href="https://download.bleachbit.org/get/BleachBit-6.0.4-portable.zip">p</a> beta: '
            '<a href="https://download.bleachbit.org/get/BleachBit-6.0.5-portable.zip">b</a>')
    # /get/ bir HTML 'indirme basliyor' sayfasidir; dosya /get/ olmadan dogrudan adrestedir (3.1.0 hatasi)
    assert c.bleachbit_portable_url(html) == ('6.0.4', 'https://download.bleachbit.org/BleachBit-6.0.4-portable.zip')  # ilk = kararli
    assert '/get/' not in c.bleachbit_portable_url(None)[1] and c.bleachbit_portable_url(None)[0] == c.BLEACHBIT_FALLBACK
    sums = ('c4cd6bb1f4b163dc28b13cef2995423de69e6776f16387f54943dcc6e7267a6d  BleachBit-6.0.4-setup.exe\n'
            '3425195570e4d191695c45537065dc007a51efd4fd675a47f7b6da6d686a4660  BleachBit-6.0.4-portable.zip\n')
    assert c.parse_sha256sums(sums, 'BleachBit-6.0.4-portable.zip') == c.BLEACHBIT_KNOWN_SHA256['6.0.4']
    assert c.parse_sha256sums(sums, 'nope.zip') is None and c.bleachbit_sums_url('6.0.4') == 'https://download.bleachbit.org/bleachbit-6.0.4-sha256sum.txt'
    rel = {'tag_name': 'v6.3', 'assets': [{'name': 'BCUninstaller_6.3_setup.exe', 'browser_download_url': 'https://github.com/a/s.exe'},
                                         {'name': 'BCUninstaller_6.3_portable.zip', 'browser_download_url': 'https://github.com/a/p.zip', 'digest': 'sha256:ab12'}]}
    assert c.bcu_portable_asset(rel) == ('6.3', 'https://github.com/a/p.zip', 'ab12')
    assert c.bcu_portable_asset({'assets': []}) is None
    page = '<a href="/downloads/sdio/SDIO_1.15.4.809.zip">old</a><a href="https://www.glenn.delahoy.com/downloads/sdio/SDIO_1.16.0.812.zip">new</a>'
    assert c.sdio_zip_url(page) == 'https://www.glenn.delahoy.com/downloads/sdio/SDIO_1.16.0.812.zip'
    assert c.sdio_zip_url('<a href="x.zip">') is None


@test
def safe_extract_and_portable_install():
    import zipfile
    t = pathlib.Path(tempfile.mkdtemp())
    bad = t / 'bad.zip'
    with zipfile.ZipFile(bad, 'w') as z:
        z.writestr('../evil.txt', 'x')
    try:
        c.safe_extract(bad, t / 'X', 'evil.txt'); raise AssertionError('zip-slip reddedilmeliydi')
    except OSError as e:
        assert 'Güvensiz' in str(e)
    assert not (t / 'evil.txt').exists()
    good = t / 'good.zip'
    with zipfile.ZipFile(good, 'w') as z:
        z.writestr('BleachBit-Portable/bleachbit_console.exe', 'exe'); z.writestr('BleachBit-Portable/BleachBit.ini', '[Portable]')
    path = c.safe_extract(good, t / 'BleachBit', 'bleachbit_console.exe')
    assert path.read_text() == 'exe' and not (t / 'BleachBit.new').exists()
    with zipfile.ZipFile(good, 'w') as z:
        z.writestr('BleachBit-Portable/bleachbit_console.exe', 'v2')
    assert c.safe_extract(good, t / 'BleachBit', 'bleachbit_console.exe').read_text() == 'v2'   # guncelleme yerinde
    try:
        c.safe_extract(good, t / 'Other', 'missing.exe'); raise AssertionError
    except OSError:
        assert not (t / 'Other').exists()
    # install_portable uctan uca (sahte sayfa + sahte indirme)
    old = c.ENGINE_DIR
    c.ENGINE_DIR = t / 'engines'
    said = []

    import hashlib, shutil
    good_sha = hashlib.sha256(good.read_bytes()).hexdigest()

    def fake_fetch(url, allowed, **k):
        assert c.host_allowed(url, allowed), url
        if url.endswith('sha256sum.txt'):
            return '%s  BleachBit-6.0.4-portable.zip\n' % good_sha
        return '<a href="https://download.bleachbit.org/get/BleachBit-6.0.4-portable.zip">p</a>'
    got = {}

    def fake_dl(url, dest, allowed, progress=None, should_stop=None, sha256=None):
        got['url'], got['sha'] = url, sha256
        shutil.copy(good, dest)
        return dest, good_sha
    try:
        p = c.install_portable('bleachbit', said.append, fetch=fake_fetch, dl=fake_dl)
        assert p.endswith('bleachbit_console.exe') and pathlib.Path(p).is_file(), p
        assert got == {'url': 'https://download.bleachbit.org/BleachBit-6.0.4-portable.zip', 'sha': good_sha}, got   # dogrudan adres + yayinci ozeti
        # sunucu ZIP yerine HTML dondururse acik hata
        def html_dl(url, dest, allowed, progress=None, should_stop=None, sha256=None):
            pathlib.Path(dest).write_text('<!DOCTYPE html><html>indirme basliyor</html>')
            return dest, 'x'
        try:
            c.install_portable('bleachbit', said.append, fetch=fake_fetch, dl=html_dl); raise AssertionError
        except OSError as e:
            assert 'web sayfası' in str(e), e
        # ozet alinamazsa ve surum bilinmiyorsa kurulmaz
        try:
            c.install_portable('bleachbit', said.append, fetch=lambda u, a, **k: (_ for _ in ()).throw(OSError('yok')) if u.endswith('.txt') else 'BleachBit-9.9.9-portable.zip', dl=fake_dl)
            raise AssertionError
        except OSError as e:
            assert 'doğrulanamayan' in str(e), e
        assert not list((t / 'engines').glob('_*.zip')), 'gecici zip silinmeli'
        assert any('6.0.4' in m for m in said)
    finally:
        c.ENGINE_DIR = old


@test
def download_verify():
    import hashlib, io
    data = b'A' * 700000
    good = hashlib.sha256(data).hexdigest()

    class Resp(io.BytesIO):
        def __init__(self, b, length=None):
            super().__init__(b); self.headers = {'Content-Length': str(length if length is not None else len(b))}
        def __enter__(self): return self
        def __exit__(self, *a): return False
    old = c._request
    t = pathlib.Path(tempfile.mkdtemp())
    seen = []
    try:
        c._request = lambda url, allowed, accept=None: Resp(data)
        dest, dg = c.download('https://download.bleachbit.org/x.zip', t / 'x.zip', c.ALLOWED_HOSTS['bleachbit'], progress=lambda d, n: seen.append((d, n)), sha256=good)
        assert dest.read_bytes() == data and dg == good and seen[-1] == (len(data), len(data))
        try:
            c.download('https://download.bleachbit.org/y.zip', t / 'y.zip', c.ALLOWED_HOSTS['bleachbit'], sha256='0' * 64); raise AssertionError
        except OSError as e:
            assert 'SHA-256' in str(e) and not (t / 'y.zip').exists() and not (t / 'y.zip.part').exists()
        c._request = lambda url, allowed, accept=None: Resp(b'', length=c.MAX_DOWNLOAD + 1)
        try:
            c.download('https://download.bleachbit.org/z.zip', t / 'z.zip', c.ALLOWED_HOSTS['bleachbit']); raise AssertionError
        except OSError as e:
            assert 'büyük' in str(e) and not (t / 'z.zip.part').exists()
    finally:
        c._request = old
    try:
        c.fetch_text('https://example.com/', c.ALLOWED_HOSTS['bleachbit']); raise AssertionError
    except OSError as e:
        assert 'İzin verilmeyen' in str(e)


@test
def registry_discovery():
    t = pathlib.Path(tempfile.mkdtemp())
    (t / 'BB').mkdir(); (t / 'BB' / 'bleachbit_console.exe').write_text('x'); (t / 'U').mkdir()
    progs = [{'name': 'BleachBit', 'location': '', 'uninstall': '"%s"' % (t / 'U' / 'uninstall.exe'), 'icon': '"%s",0' % (t / 'BB' / 'bleachbit.exe')},
             {'name': 'Not BleachBit', 'location': str(t / 'BB'), 'uninstall': '', 'icon': ''}]
    assert c.registry_install_dirs(r'^BleachBit', progs) == [str(t / 'U'), str(t / 'BB')]
    # html sha mismatch -> acik mesaj
    import io
    class R(io.BytesIO):
        headers = {'Content-Length': '30'}
        def __enter__(self): return self
        def __exit__(self, *a): return False
    old = c._request
    c._request = lambda url, allowed, accept=None: R(b'<!DOCTYPE html><html></html>  ')
    try:
        c.download('https://download.bleachbit.org/x.zip', t / 'x.zip', c.ALLOWED_HOSTS['bleachbit'], sha256='0' * 64); raise AssertionError
    except OSError as e:
        assert 'web sayfası' in str(e)
    finally:
        c._request = old


@test
def bloatware_catalog():
    cases = {'king.com.CandyCrushSaga': 'rec', 'Microsoft.BingNews': 'rec', 'Clipchamp.Clipchamp': 'rec', 'Microsoft.MicrosoftOfficeHub': 'rec',
             'Microsoft.549981C3F5F10': 'rec', 'Microsoft.ZuneMusic': 'caution', 'Microsoft.GamingApp': 'caution', 'Microsoft.Xbox.TCUI': 'caution',
             'Microsoft.YourPhone': 'caution', 'SpotifyAB.SpotifyMusic': 'caution', 'Microsoft.Windows.Photos': 'caution', 'Microsoft.Windows.DevHome': 'caution',
             'Microsoft.WindowsStore': 'protected', 'Microsoft.DesktopAppInstaller': 'protected', 'Microsoft.VCLibs.140.00.UWPDesktop': 'protected',
             'Microsoft.UI.Xaml.2.8': 'protected', 'Microsoft.SecHealthUI': 'protected', 'Microsoft.HEVCVideoExtension': 'protected',
             'Microsoft.Windows.ShellExperienceHost': 'protected', 'MicrosoftWindows.Client.WebExperience': 'protected', 'Microsoft.WindowsTerminal': 'protected',
             'RealtekSemiconductorCorp.RealtekAudioControl': 'protected', 'NVIDIACorp.NVIDIAControlPanel': 'protected', 'Contoso.SomeApp': 'other'}
    for n, exp in cases.items():
        assert c.classify_appx(n)[0] == exp, (n, c.classify_appx(n), exp)
    assert c.classify_win32('McAfee WebAdvisor')[0] == 'rec' and c.classify_win32('McAfee LiveSafe')[0] == 'rec'
    assert c.classify_win32('Norton 360')[0] == 'caution' and c.classify_win32('Microsoft 365 - tr-tr')[0] == 'caution'
    assert c.classify_win32('Notepad++') is None and c.classify_win32('Microsoft 365 Apps for enterprise - en-us') is None
    assert c.appx_publisher('CN=Microsoft Corporation, O=Microsoft Corporation, L=Redmond, S=Washington, C=US') == 'Microsoft Corporation'
    assert c.appx_publisher('CN=ADEE2BB7-1234') == 'ADEE2BB7-1234'
    appx = [{'name': 'king.com.CandyCrushSaga', 'full': 'k_1', 'sig': 'Store'}, {'name': 'Contoso.App', 'full': 'c_1', 'sig': 'Store'},
            {'name': 'Microsoft.BingWeather', 'full': 'w_1', 'sig': 'Store'}, {'name': 'Microsoft.WindowsStore', 'full': 's_1', 'sig': 'Store'},
            {'name': 'Foo.Locked', 'full': 'f_1', 'sig': 'Store', 'nonremovable': True}, {'name': 'Microsoft.Something', 'full': 'x_1', 'sig': 'System'}]
    progs = [{'name': 'McAfee WebAdvisor', 'publisher': 'McAfee', 'version': '4', 'orphan': False}, {'name': 'Notepad++', 'publisher': 'x', 'orphan': False},
             {'name': 'WildTangent Games', 'publisher': 'WT', 'orphan': True}]
    g = c.build_bloat_view(appx, progs)
    assert [i['name'] for i in g['rec']] == ['king.com.CandyCrushSaga', 'McAfee WebAdvisor'] and g['rec'][1]['kind'] == 'win32'
    assert [i['name'] for i in g['caution']] == ['Microsoft.BingWeather'] and [i['name'] for i in g['other']] == ['Contoso.App']
    assert {i['name'] for i in g['protected']} == {'Microsoft.WindowsStore', 'Foo.Locked', 'Microsoft.Something'}   # NonRemovable + System imzali


def _mkpkg(path, files, prefix='agfo-care/', manifest=True, version='9.9.0', tamper=None):
    import hashlib, zipfile
    files = dict(files)
    files.setdefault('care_core.py', "# AGFO System Care\nVERSION = '%s'\n" % version)
    files.setdefault('app.pyw', 'print("app %s")\n' % version)
    files.setdefault('care_tasks.ps1', "param()\n'ok'\n")
    with zipfile.ZipFile(path, 'w') as z:
        for rel, data in files.items():
            z.writestr(prefix + rel, data)
        z.writestr(prefix + 'tests/test_x.py', 'x')
        z.writestr(prefix + 'Baslat.cmd', 'x')
        if manifest:
            man = {'app': 'agfo-system-care', 'version': version,
                   'files': {r: hashlib.sha256(d.encode() if isinstance(d, str) else d).hexdigest() for r, d in files.items() if c._is_runtime_file(r)}}
            if tamper:
                man['files'][tamper] = '0' * 64
            z.writestr(prefix + 'MANIFEST.json', json.dumps(man))
    return path


@test
def update_inspect():
    t = pathlib.Path(tempfile.mkdtemp())
    ok = c.inspect_update(_mkpkg(t / 'ok.zip', {'assets/agfo.ico': 'ico', 'README_TR.md': 'r', 'new_module.py': 'X = 1\n'}), '3.3.0')
    assert ok['ok'] and ok['version'] == '9.9.0' and ok['manifest'] is True and not ok['downgrade'] and not ok['errors'], ok
    assert set(ok['files']) == {'app.pyw', 'care_core.py', 'care_tasks.ps1', 'assets/agfo.ico', 'README_TR.md', 'new_module.py'}, ok['files']  # tests/, .cmd haric
    flat = c.inspect_update(_mkpkg(t / 'flat.zip', {}, prefix=''), '3.3.0')
    assert flat['ok'] and flat['prefix'] == ''
    old = c.inspect_update(_mkpkg(t / 'old.zip', {}, version='3.1.0'), '3.3.0')
    assert old['ok'] and old['downgrade']
    nom = c.inspect_update(_mkpkg(t / 'nom.zip', {}, manifest=False), '3.3.0')
    assert nom['ok'] and nom['manifest'] is False and nom['warnings']
    bad = c.inspect_update(_mkpkg(t / 'tamper.zip', {}, tamper='app.pyw'), '3.3.0')
    assert not bad['ok'] and 'SHA-256' in bad['errors'][0]
    import zipfile
    with zipfile.ZipFile(t / 'slip.zip', 'w') as z:
        z.writestr('agfo-care/app.pyw', 'x'); z.writestr('../evil.py', 'x')
    assert not c.inspect_update(t / 'slip.zip', '1')['ok']
    with zipfile.ZipFile(t / 'other.zip', 'w') as z:
        z.writestr('x/readme.txt', 'x')
    assert 'app.pyw yok' in c.inspect_update(t / 'other.zip', '1')['errors'][0]
    with zipfile.ZipFile(t / 'miss.zip', 'w') as z:
        z.writestr('a/app.pyw', 'x'); z.writestr('a/care_core.py', "# AGFO System Care\nVERSION = '9'\n")
    assert 'care_tasks.ps1' in c.inspect_update(t / 'miss.zip', '1')['errors'][0]
    (t / 'junk.zip').write_text('not a zip')
    assert not c.inspect_update(t / 'junk.zip', '1')['ok']
    assert c.version_tuple('3.10.0') > c.version_tuple('3.9.9')


@test
def update_apply_and_rollback():
    t = pathlib.Path(tempfile.mkdtemp())
    inst = t / 'install'; (inst / 'assets').mkdir(parents=True)
    (inst / 'app.pyw').write_text('old app'); (inst / 'care_core.py').write_text("VERSION = '3.3.0'"); (inst / 'care_tasks.ps1').write_text('old ps')
    (inst / 'assets' / 'agfo.ico').write_text('old ico'); (inst / 'legacy.py').write_text('old module'); (inst / 'VERSION').write_text('3.3.0')
    (inst / '__pycache__').mkdir(); (inst / '__pycache__' / 'x.pyc').write_text('c')
    pkg = _mkpkg(t / 'u.zip', {'assets/agfo.ico': 'new ico', 'app.pyw': 'print(1)\n'})
    info = c.inspect_update(pkg, '3.3.0')
    stage = c.stage_update(pkg, info, t / 'stage')
    checks = c.preflight(stage, ps_parser=False)
    assert all(s != 'fail' for _, s, _ in checks) and any(n.startswith('Python derleme: app.pyw') for n, _, _ in checks), checks
    bk = t / 'backups'
    b1 = c.apply_update(stage, inst, bk, '3.3.0', '9.9.0')
    assert (inst / 'app.pyw').read_text() == 'print(1)\n' and (inst / 'assets' / 'agfo.ico').read_text() == 'new ico'
    assert (inst / 'VERSION').read_text() == '9.9.0' and not (inst / 'legacy.py').exists() and not (inst / '__pycache__').exists()
    assert not (inst / 'tests').exists() and not (inst / 'Baslat.cmd').exists()
    assert (pathlib.Path(b1) / 'legacy.py').read_text() == 'old module'
    bl = c.list_backups(bk)
    assert len(bl) == 1 and bl[0]['version'] == '3.3.0'
    # sozdizimi hatali paket on kontrolde yakalanir
    broken = _mkpkg(t / 'b.zip', {'app.pyw': 'def x(:\n'}, version='9.9.1')
    st2 = c.stage_update(broken, c.inspect_update(broken, '9.9.0'), t / 'stage2')
    assert any(s == 'fail' for _, s, _ in c.preflight(st2, ps_parser=False))
    # yarida kesilen kurulum otomatik geri alinir
    pkg3 = _mkpkg(t / 'u3.zip', {'app.pyw': 'print(3)\n', 'extra.py': 'E=1\n'}, version='9.9.2')
    st3 = c.stage_update(pkg3, c.inspect_update(pkg3, '9.9.0'), t / 'stage3')
    try:
        c.apply_update(st3, inst, bk, '9.9.0', '9.9.2', fail_after=2); raise AssertionError
    except OSError as e:
        assert 'geri yüklendi' in str(e)
    assert (inst / 'app.pyw').read_text() == 'print(1)\n' and not (inst / 'extra.py').exists() and (inst / 'VERSION').read_text() == '9.9.0'
    # surume geri donus (once mevcut surum yedeklenir)
    target, b2 = c.rollback_update(bl[0]['path'], inst, '9.9.0')
    assert target == '3.3.0' and (inst / 'app.pyw').read_text() == 'old app' and (inst / 'legacy.py').read_text() == 'old module'
    assert (inst / 'VERSION').read_text() == '3.3.0' and any(b['version'] == '9.9.0' for b in c.list_backups(bk))
    # en fazla 3 yedek tutulur
    for i in range(4):
        pk = _mkpkg(t / ('r%d.zip' % i), {}, version='9.9.%d' % (10 + i))
        s_ = c.stage_update(pk, c.inspect_update(pk, '3.3.0'), t / ('s%d' % i))
        import time as _t; _t.sleep(1.05)
        c.apply_update(s_, inst, bk, 'v%d' % i, '9.9.%d' % (10 + i))
    assert len(c.list_backups(bk)) == c.UPDATE_KEEP_BACKUPS
    man = c.build_manifest(inst)
    assert man['app'] == 'agfo-system-care' and 'app.pyw' in man['files'] and 'VERSION' not in man['files']


@test
def phantom_view():
    import datetime as dt
    today = dt.date(2026, 10, 17)
    devs = [{'id': 'USBSTOR\\DISK&VEN_SANDISK\\1', 'name': 'SanDisk USB', 'cls': 'DiskDrive', 'arrival': '2025-01-02 10:00', 'removal': '2025-01-03 11:00', 'regwrite': ''},
            {'id': 'USB\\VID_1&PID_2\\X', 'name': 'Telefon', 'cls': 'WPD', 'arrival': '', 'removal': '', 'regwrite': '2026-10-10 09:00'},
            {'id': 'SWD\\PRINTENUM\\{A}', 'name': 'Eski yazıcı', 'cls': 'PrintQueue', 'arrival': '2024-01-01 00:00', 'removal': '', 'regwrite': ''},
            {'id': 'ROOT\\LEGACY_X\\0000', 'name': 'Legacy', 'cls': 'LegacyDriver', 'arrival': '', 'removal': '', 'regwrite': ''},
            {'id': 'ACPI\\PNP0A08\\1', 'name': 'PCI Bus', 'cls': 'System', 'arrival': '2020-01-01 00:00', 'removal': '', 'regwrite': ''}]
    g, st = c.build_phantom_view(devs, today)
    flat = {d['name']: d for items in g.values() for d in items}
    assert flat['SanDisk USB']['seen'] == '2025-01-03 11:00' and flat['SanDisk USB']['age'] == 652 and flat['SanDisk USB']['default']
    assert flat['Telefon']['age'] == 7 and not flat['Telefon']['default']                 # 30 gunden yeni
    assert flat['Eski yazıcı']['caution'] and not flat['Eski yazıcı']['default']          # SWD\ yazilim aygiti
    assert flat['Legacy']['age'] is None and flat['Legacy']['caution']                   # ROOT\
    assert flat['PCI Bus']['caution'] and not flat['PCI Bus']['default']                 # System sinifi
    assert st == {'total': 5, 'old30': 3, 'old365': 3, 'caution': 3}, st
    assert list(g) == sorted(g, key=str.lower)
    g2, _ = c.build_phantom_view([{'id': 'USB\\F', 'cls': 'USB', 'regwrite': '2099-01-01 00:00'}], today)
    assert g2['USB'][0]['age'] == 0                                                      # gelecek tarih negatif olmaz

@test
def controller_detection():
    cases = [({'id': 'USB\\VID_045E&PID_0B12\\3039', 'name': 'Xbox Controller', 'cls': 'XnaComposite'}, True, 'usb'),
             ({'id': 'HID\\VID_045E&PID_0B12&IG_00\\7&1', 'name': 'HID-compliant game controller', 'cls': 'HIDClass'}, True, 'usb'),
             ({'id': 'BTHLEDEVICE\\{00001812-0000-1000-8000-00805F9B34FB}_DEV_VID&02045E_PID&0B13_REV&0509_F4F2\\8&1', 'name': 'Bluetooth LE', 'cls': 'HIDClass'}, True, 'bluetooth'),
             ({'id': 'HID\\{00001812-0000-1000-8000-00805F9B34FB}_DEV_VID&02045E_PID&0B13\\9&1', 'name': 'XINPUT device', 'cls': 'HIDClass'}, True, 'bluetooth'),
             ({'id': 'USB\\VID_045E&PID_02FE\\X1', 'name': 'Wireless Adapter', 'cls': 'Net'}, True, 'adapter'),
             ({'id': 'XBOXGIP\\7EED8A1B', 'name': 'Controller', 'cls': 'XboxComposite'}, True, 'adapter'),
             ({'id': 'HID\\VID_045E&PID_07A5&MI_00\\8&2', 'name': 'Microsoft Wireless Mouse', 'cls': 'Mouse'}, False, 'usb'),     # Microsoft fare: asla
             ({'id': 'USB\\VID_045E&PID_0745\\5&3', 'name': 'Microsoft Keyboard', 'cls': 'Keyboard'}, False, 'usb'),
             ({'id': 'USB\\VID_046D&PID_C52B\\6&4', 'name': 'Logitech Receiver', 'cls': 'USB'}, False, 'other'),
             ({'id': 'ROOT\\X\\0', 'name': 'Xbox Game Bar helper', 'cls': 'System'}, True, 'other')]                         # adinda Xbox
    for d, xb, bus in cases:
        assert c.controller_is_xbox(d) is xb, d
        assert c.controller_bus(d['id']) == bus, (d, c.controller_bus(d['id']))


@test
def controller_view_and_advice():
    devs = [{'id': 'USB\\VID_045E&PID_0B12\\1', 'name': 'Xbox Controller', 'cls': 'XnaComposite', 'status': 'OK', 'problem': 0},
            {'id': 'USB\\VID_045E&PID_0B12\\1', 'name': 'Xbox Controller', 'cls': 'XnaComposite', 'status': 'OK', 'problem': 0},       # yinelenen
            {'id': 'HID\\{00001812-0000-1000-8000-00805F9B34FB}_DEV_VID&02045E_PID&0B13\\2', 'name': 'BT input', 'cls': 'HIDClass', 'status': 'Error', 'problem': 10},
            {'id': 'HID\\VID_045E&PID_07A5\\3', 'name': 'Microsoft Mouse', 'cls': 'Mouse', 'status': 'OK', 'problem': 0}]
    rows, st = c.build_controller_view(devs)
    assert [r['name'] for r in rows] == ['BT input', 'Xbox Controller'], rows                     # sorunlu once
    assert st == {'total': 2, 'usb': 1, 'bluetooth': 1, 'adapter': 0, 'problem': 1}, st
    assert rows[0]['problem_dev'] and rows[0]['bus_text'] == 'Bluetooth' and not rows[1]['problem_dev']
    lv = lambda adv: [l for l, _ in adv]
    a = c.controller_advice({'total': 0}, True, [])
    assert lv(a)[0] == 'bad' and 'görünmüyor' in a[0][1] and a[-1][0] == 'info'
    a = c.controller_advice({'total': 1, 'bluetooth': 1, 'usb': 0}, True, [0], {'service': 'Stopped'})
    txt = ' '.join(x for _, x in a)
    assert 'Steam Input' in txt and 'bthserv' in txt and 'yuvası: 1' in txt, a
    a = c.controller_advice({'total': 2, 'usb': 1, 'bluetooth': 1, 'problem': 1}, True, [])
    txt = ' '.join(x for _, x in a)
    assert 'sürücüsünde sorun' in txt and 'USB kablo' in txt and 'Steam Input' not in txt and 'hiçbir XInput yuvasında' in txt, a
    a = c.controller_advice({'total': 1, 'adapter': 1}, False, [], fc_found=False)
    txt = ' '.join(x for _, x in a)
    assert 'Wireless Adapter' in txt and 'yalnızca Windows' in txt and 'FC ayar klasörü bulunamadı' in txt, a


@test
def xinput_helpers():
    assert c.xinput_pressed(0x1000 | 0x0100 | 0x0001) == ['DPAD_UP', 'LB', 'A']
    assert c.xinput_pressed(0) == []
    assert c.xinput_battery_text(1, 0) == 'Kablolu (USB)'
    assert c.xinput_battery_text(2, 1) == 'Alkalin pil · düşük'
    assert c.xinput_battery_text(0, 0) == 'Bağlı değil' and c.xinput_battery_text(7, 0) == 'Bilinmiyor'
    assert not c.stick_drift(3000, -3000) and c.stick_drift(9000, 0) and c.stick_drift(-6000, 6000)
    xr = c.XInputReader()
    if not c.IS_WIN:
        assert not xr.available() and xr.state(0) is None and xr.battery(0) is None and xr.connected_slots() == []


@test
def fc_settings_reset():
    with tempfile.TemporaryDirectory() as td:
        base = pathlib.Path(td)
        for name in ('EA SPORTS FC 9', 'EA SPORTS FC 27', 'EA SPORTS FC 26', 'Other'):
            (base / name).mkdir()
        (base / 'EA SPORTS FC 27' / 'settings').mkdir()
        assert [p.name for p in c.fc_settings_dirs(base)] == ['EA SPORTS FC 9', 'EA SPORTS FC 26', 'EA SPORTS FC 27']
        assert c.fc_settings_dirs(base / 'yok') == []
        fc = base / 'EA SPORTS FC 27'
        assert c.fc_reset_settings(fc) == (None, [])
        (fc / 'settings' / 'Settings_A').write_text('a1')
        (fc / 'settings' / 'settingsB').write_text('b22')
        (fc / 'settings' / 'buttonDataSetupV2.ini').write_text('keep')
        assert [f.name for f in c.fc_settings_files(fc)] == ['Settings_A', 'settingsB']
        bdir, names = c.fc_reset_settings(fc, stamp='20261018-2200')
        assert names == ['Settings_A', 'settingsB'] and bdir.name == 'settings_backup_20261018-2200'
        assert (bdir / 'Settings_A').read_text() == 'a1' and (bdir / 'settingsB').read_text() == 'b22'
        assert sorted(p.name for p in (fc / 'settings').iterdir()) == ['buttonDataSetupV2.ini']
        (fc / 'settings' / 'Settings_A').write_text('a2')
        bdir2, _ = c.fc_reset_settings(fc, stamp='20261018-2200')                                     # ayni saniye: ezmez
        assert bdir2.name == 'settings_backup_20261018-2200-2' and (bdir / 'Settings_A').read_text() == 'a1'


@test
def controller_contract():
    """PowerShell ValidateSet, uygulama eylem listeleri ve iki taraftaki Xbox olcutu (urun kimlikleri) uyumlu."""
    ps = (ROOT / 'care_tasks.ps1').read_text(encoding='utf-8')
    app = app_source()
    for act in ('controller-list', 'controller-reset', 'bt-restart'):
        assert "'%s'" % act in ps.split('[string]$Action')[0] and (" '%s' {" % act) in ps, act
        assert "'%s'" % act in app.split('INTERNAL_PS_ACTIONS = ')[1].split('\n')[0], act
    adm = app.split('ADMIN_ACTIONS = ')[1].split('\n')[0]
    assert "'controller-reset'" in adm and "'bt-restart'" in adm and "'controller-list'" not in adm
    import re
    pids = set(re.search(r"\$pids='([0-9A-F|]+)'", ps).group(1).split('|'))
    assert pids == c.XBOX_PIDS | c.XBOX_ADAPTER_PIDS, pids ^ (c.XBOX_PIDS | c.XBOX_ADAPTER_PIDS)
    assert 'IsXboxDevice $dev' in ps.split(" 'controller-reset' {")[1].split(" 'bt-restart' {")[0]       # sifirlama Xbox olmayanı reddeder


# --------------------------------------------------------------------------- 3.7.0 ince ayarlar
import care_tweaks as tw  # noqa: E402
import care_catalog as cc  # noqa: E402


@test
def tweak_catalog_integrity():
    ids = [t['id'] for t in cc.TWEAKS] + [s['id'] for s in cc.SERVICES]
    assert len(ids) == len(set(ids)), 'yinelenen kimlik'
    cats = {k for k, _ in tw.CATEGORIES}
    for t in cc.TWEAKS:
        assert t['cat'] in cats and t['risk'] in tw.RISK_NAME and t['name'] and t['desc'], t['id']
        kinds = [k for k in ('reg', 'task', 'svc', 'power') if k in t]
        assert len(kinds) == 1, t['id']
        for r in t.get('reg', ()):
            assert r['hive'] in tw.VALID_HIVES and r['kind'] in tw.VALID_KINDS and not r['path'].startswith('\\'), (t['id'], r)
            assert 'on' in r and 'off' in r, t['id']
        for mode in ('apply', 'default'):
            assert not tw.validate_ops(tw.build_write_plan([dict(t, kind='tweak')], mode)), (t['id'], mode)
    for s in cc.SERVICES:
        assert s['start'] in tw.VALID_STARTS and s['risk'] in tw.RISK_NAME, s
    blocked = {s['svc'] for s in cc.SERVICES if s['risk'] == 'blocked'}
    assert {'RpcSs', 'DcomLaunch', 'WinDefend'} <= blocked
    known = set(ids)
    for p in cc.PRESETS:
        assert p['tweaks'] or p['services']
        assert set(p['tweaks']) | set(p['services']) <= known, p['id']
        assert not set(p['services']) & {s['id'] for s in cc.SERVICES if s['risk'] in ('blocked', 'danger')}, p['id']
    assert len({a['id'].lower() for a in cc.INSTALL_APPS}) == len(cc.INSTALL_APPS) and len(cc.INSTALL_APPS) > 100
    assert not any('bcdedit' in repr(t).lower() or 'netsh' in repr(t).lower() for t in cc.TWEAKS)   # serbest komutlar alinmadi


@test
def tweak_os_gate_and_admin():
    by = tw.item_by_id()
    cop = by['tweak-disable-copilot']
    assert tw.os_compatible(cop, 22631) and not tw.os_compatible(cop, 19045) and tw.os_compatible(cop, 0)
    assert tw.needs_admin_item(by['tweak-game-dvr']) and not tw.needs_admin_item(by['tweak-game-mode'])
    assert tw.needs_admin_item(by['svc-diagtrack']) and tw.needs_admin_item(by['tweak-task-ceip'])
    assert tw.preset_items('preset-gamer') and tw.preset_items('yok') == []


@test
def tweak_state_detection():
    by = tw.item_by_id()
    gm = by['tweak-game-mode']                                         # iki HKCU DWord, on=1
    plan = tw.read_plan([gm, by['svc-diagtrack'], by['tweak-task-ceip'], by['tweak-ultimate-perf']])
    refs = [p['ref'] for p in plan]
    assert len(refs) == len(set(refs)) and {p['t'] for p in plan} == {'reg', 'svc', 'task', 'power'}
    def rd(vals):
        out = [{'type': 'read', 'ref': p['ref'], 'key_exists': True, 'exists': v is not None, 'value': v} for p, v in zip([p for p in plan if p['t'] == 'reg'], vals)]
        return tw.reads_by_ref(out)
    assert tw.item_state(gm, rd(['1', '1'])) == 'applied'
    assert tw.item_state(gm, rd(['1', '0'])) == 'partial'
    assert tw.item_state(gm, rd([None, '0'])) == 'not'
    assert tw.item_state(gm, {}) == 'unknown'
    svc = by['svc-diagtrack']
    r = tw.reads_by_ref([{'type': 'read', 'ref': 'svc|diagtrack', 'exists': True, 'start': 'Disabled'}])
    assert tw.item_state(svc, r) == 'applied' and tw.current_text(svc, r) == 'Devre dışı'
    r = tw.reads_by_ref([{'type': 'read', 'ref': 'svc|diagtrack', 'exists': False, 'start': ''}])
    assert tw.item_state(svc, r) == 'missing'
    up = by['tweak-ultimate-perf']
    assert tw.item_state(up, {'power': {'active': 'E9A42B02-D5DF-448D-AA00-03F14749EB61'}}) == 'applied'
    assert tw.item_state(up, {'power': {'active': tw.BALANCED_PLAN}}) == 'not'
    nag = by['tweak-nagle-ack']                                        # tum alt anahtarlar
    key = [p for p in tw.read_plan([nag])][0]['ref']
    assert tw.item_state(nag, {key: {'subs': [{'exists': True, 'value': '1'}, {'exists': True, 'value': '1'}]}}) == 'applied'
    assert tw.item_state(nag, {key: {'subs': [{'exists': True, 'value': '1'}, {'exists': False}]}}) == 'not'
    assert tw.item_state(nag, {key: {'subs': []}}) == 'not'
    st = by['tweak-start-iris']                                        # optional + deleteValueOnEnable
    plan2 = tw.read_plan([st])
    reads = {}
    for p, r in zip(plan2, st['reg']):
        reads[p['ref']] = {'key_exists': True, 'exists': r['on'] is not None, 'value': r['on']}
    assert tw.item_state(st, reads) == 'applied'
    opt = [p['ref'] for p, r in zip(plan2, st['reg']) if r.get('optional')][0]
    reads[opt] = {'key_exists': True, 'exists': True, 'value': '1'}
    assert tw.item_state(st, reads) == 'applied'                        # istege bagli girdi durumu bozmaz


@test
def tweak_write_plan_and_undo():
    by = tw.item_by_id()
    items = [by['tweak-game-dvr'], by['tweak-classic-context-menu'], by['svc-diagtrack'], by['tweak-task-ceip'], by['tweak-ultimate-perf'], by['tweak-nagle-ack']]
    plan = tw.build_write_plan(items, 'apply')
    assert [o['ref'] for o in plan] == list(range(len(plan))) and not tw.validate_ops(plan)
    assert tw.needs_admin_ops(plan) and not tw.needs_admin_ops(tw.build_write_plan([by['tweak-game-mode']], 'apply'))
    dflt = tw.build_write_plan(items, 'default')
    cm = [o for o in dflt if o['item'] == 'tweak-classic-context-menu'][0]
    assert cm['delkey'].startswith('Software\\Classes\\CLSID\\{') and cm['value'] is None
    assert not [o for o in dflt if o['t'] == 'svc']                     # hizmetlerin katalog varsayilani yok
    assert [o['guid'] for o in dflt if o['t'] == 'power'] == [tw.BALANCED_PLAN]
    assert [o['enabled'] for o in dflt if o['t'] == 'task'] == [True] and [o['enabled'] for o in plan if o['t'] == 'task'] == [False]
    before = {}
    for o in plan:
        if o['t'] == 'reg' and o['item'] == 'tweak-game-dvr':
            before[o['ref']] = {'key_exists': False, 'exists': False, 'created_root': 'SOFTWARE\\Policies\\Microsoft\\Windows\\GameDVR'}
        elif o['t'] == 'reg' and o['item'] == 'tweak-classic-context-menu':
            before[o['ref']] = {'key_exists': False, 'exists': False, 'created_root': 'Software\\Classes\\CLSID\\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}'}
        elif o['t'] == 'reg':
            before[o['ref']] = {'subs': [{'path': o['path'] + '\\{A}', 'key_exists': True, 'exists': True, 'value': '2', 'kind': 'DWord'},
                                         {'path': o['path'] + '\\{B}', 'key_exists': True, 'exists': False}]}
        elif o['t'] == 'svc':
            before[o['ref']] = {'exists': True, 'start': 'AutomaticDelayed'}
        elif o['t'] == 'task':
            before[o['ref']] = {'exists': True, 'enabled': True}
        elif o['t'] == 'power':
            before[o['ref']] = {'active': tw.BALANCED_PLAN}
    records = [{'type': 'write', 'ref': o['ref'], 'ok': True, 'before': before[o['ref']]} for o in plan]
    records[-1]['ok'] = False                                           # basarisiz islem geri alinmaz
    with tempfile.TemporaryDirectory() as d:
        sess = tw.record_session(d, 'Uygula: test', plan, records + ['gurultu', {'type': 'read'}][1:])
        assert sess and len(tw.load_journal(d)) == 1 and 'Uygula: test' in tw.session_summary(sess)
        undo = tw.undo_ops(sess['entries'])
        assert not tw.validate_ops(undo), tw.validate_ops(undo)
        kinds = [o['t'] for o in undo]
        assert kinds[0] == 'power' and kinds.count('reg') >= 2           # ters sira
        dvr = [o for o in undo if o['t'] == 'reg' and 'GameDVR' in o['path']][0]
        assert dvr['value'] is None and dvr['prune'] == 'SOFTWARE\\Policies\\Microsoft\\Windows\\GameDVR' and dvr['item'] == 'tweak-game-dvr'
        assert [o['start'] for o in undo if o['t'] == 'svc'] == ['AutomaticDelayed']
        assert [o['enabled'] for o in undo if o['t'] == 'task'] == [True]
        assert not [o for o in undo if 'Interfaces' in o.get('path', '')]   # basarisiz alt-anahtar islemi atlandi
        records[-1]['ok'] = True
        sess2 = tw.record_session(d, 'ikinci', plan, records)
        sub = [o for o in tw.undo_ops(sess2['entries']) if 'Interfaces' in o.get('path', '')]
        assert {(o['path'][-3:], o['value']) for o in sub} == {('{A}', '2'), ('{B}', None)}, sub
        assert sess2['id'] != sess['id'] and len(tw.load_journal(d)) == 2
        tw.mark_undone(d, sess['id'])
        assert tw.load_journal(d)[0]['undone'] is True
        assert tw.record_session(d, 'hepsi hata', plan, [dict(r, ok=False) for r in records]) is None
    # varsayilana donus (silme) oncesi deger yoksa geri alma bos; deger varsa yazilir
    op = {'t': 'reg', 'hive': 'HKCU', 'path': 'Software\\X', 'name': 'V', 'kind': 'DWord', 'value': None}
    assert tw.undo_ops([{'op': op, 'ok': True, 'before': {'key_exists': True, 'exists': False}}]) == []
    assert tw.undo_ops([{'op': op, 'ok': True, 'before': {'key_exists': False, 'exists': False}}]) == []
    u = tw.undo_ops([{'op': op, 'ok': True, 'before': {'key_exists': True, 'exists': True, 'value': 'abc', 'kind': 'String'}}])
    assert u[0]['value'] == 'abc' and u[0]['kind'] == 'String'


@test
def tweak_validate_rejects():
    bad = [{'t': 'reg', 'hive': 'HKCR', 'path': 'x', 'name': 'a', 'kind': 'DWord', 'value': '1'},
           {'t': 'reg', 'hive': 'HKLM', 'path': '..\\x', 'name': 'a', 'kind': 'DWord', 'value': '1'},
           {'t': 'reg', 'hive': 'HKLM', 'path': 'SOFTWARE\\X', 'name': 'a', 'kind': 'Weird', 'value': '1'},
           {'t': 'reg', 'hive': 'HKCU', 'path': 'Software\\X', 'name': '', 'value': None, 'delkey': 'Software\\Microsoft'},
           {'t': 'reg', 'hive': 'HKCU', 'path': 'Software\\X\\Y', 'name': 'a', 'value': None, 'prune': 'Software\\Z'},
           {'t': 'svc', 'name': 'a b', 'start': 'Manual'}, {'t': 'svc', 'name': 'DiagTrack', 'start': 'Boot'},
           {'t': 'task', 'path': '\\Other\\T', 'enabled': False}, {'t': 'power', 'guid': 'nope'},
           {'t': 'dns', 'alias': 'Ethernet', 'servers': ['1.1.1.999']}, {'t': 'cmd', 'line': 'format c:'}]
    for b in bad:
        assert tw.validate_ops([b]), b
    assert tw.valid_ipv4_list('1.1.1.1, 8.8.8.8') == ['1.1.1.1', '8.8.8.8']
    assert tw.valid_ipv4_list('1.1.1.1;300.1.1.1') is None and tw.valid_ipv4_list('') is None and tw.valid_ipv4_list('1.1.1.1 ' * 5) is None
    p = tw.dns_plan([{'alias': 'Ethernet', 'guid': '{G}'}, {'alias': 'Wi-Fi'}], ['1.1.1.1'])
    assert [o['ref'] for o in p] == [0, 1] and not tw.validate_ops(p) and tw.needs_admin_ops(p)
    u = tw.undo_ops([{'op': p[0], 'ok': True, 'before': {'servers': []}}])
    assert u == [{'t': 'dns', 'alias': 'Ethernet', 'guid': '{G}', 'servers': [], 'item': 'dns', 'label': 'Geri al: DNS: Ethernet', 'ref': 0}], u


@test
def tweak_profiles_and_install():
    prof = tw.export_profile(['tweak-game-mode', 'svc-diagtrack', 'yok'])
    assert prof['items'] == ['tweak-game-mode', 'svc-diagtrack']
    assert tw.import_profile(json.loads(json.dumps(prof))) == (['tweak-game-mode', 'svc-diagtrack'], [])
    ids, unk = tw.import_profile({'tweakIds': ['tweak-game-mode', 'tweak-disable-hpet'], 'serviceIds': ['svc-sysmain']})   # WinCleaner profili
    assert ids == ['tweak-game-mode', 'svc-sysmain'] and unk == ['tweak-disable-hpet']
    for bad in ([], {'x': 1}):
        try:
            tw.import_profile(bad)
            raise AssertionError('kabul edilmemeliydi')
        except ValueError:
            pass
    rows = c.parse_winget_table(['Name               Id                         Version  Source',
                                 '------------------------------------------------------------',
                                 'Google Chrome      Google.Chrome              131.0    winget',
                                 'Microsoft Visual…  Microsoft.VisualStudioCo…  1.95     winget'])
    ids = tw.installed_ids(rows)
    assert tw.is_installed('Google.Chrome', ids) and tw.is_installed('Microsoft.VisualStudioCode', ids) and not tw.is_installed('Mozilla.Firefox', ids)
    g = tw.install_groups()
    assert sum(len(v) for v in g.values()) == len(cc.INSTALL_APPS) and 'Tarayıcılar' in g


@test
def tweak_contract_and_packaging():
    ps = (ROOT / 'care_tasks.ps1').read_text(encoding='utf-8')
    app = app_source()
    head = ps.split('[string]$Action')[0]
    for act in ('tweak-read', 'tweak-write', 'dns-list', 'dns-flush', 'explorer-restart'):
        assert "'%s'" % act in head and (" '%s' {" % act) in ps, act
        assert "'%s'" % act in app.split('INTERNAL_PS_ACTIONS = ')[1].split('\n')[0], act
    assert '[string]$PlanFile' in ps and 'RequireAdmin' in ps.split(" 'tweak-write' {")[1].split(" 'dns-list' {")[0]
    assert "StartsWith('Software\\Classes\\CLSID\\{'" in ps and "StartsWith('\\Microsoft\\Windows\\')" in ps    # PS tarafi da sinirlar
    assert 'RegistryView]::Registry64' in ps
    for name in ('care_tweaks.py', 'care_catalog.py'):
        assert c._is_runtime_file(name), name
    man = c.build_manifest(ROOT)
    assert 'care_tweaks.py' in man['files'] and 'care_catalog.py' in man['files'] and man['version'] == c.VERSION
    inst = (ROOT / 'packaging' / 'install_windows.ps1').read_text(encoding='utf-8')
    assert "'care_tweaks.py'" in inst and "'care_catalog.py'" in inst and c.VERSION not in inst.split('$files=')[0]
    assert "('İnce ayarlar', self._tab_tweaks)" in app and "('Uygulama kur', self._tab_install)" in app


# --------------------------------------------------------------------------- 3.8.0 temalar, sol menu, dosya duzeni
import care_theme as th  # noqa: E402


@test
def theme_palettes_and_contrast():
    keys = th.theme_keys()
    assert len(keys) == len(set(keys)) >= 10 and th.DEFAULT in keys and keys[0] == th.DEFAULT
    labels = [t['label'] for t in th.THEMES]
    assert len(labels) == len(set(labels))
    for t in th.THEMES:
        assert set(t['colors']) == set(th.COLOR_KEYS) and t['type'] in ('dark', 'light'), t['key']
        tok = th.tokens(t['key'])
        assert th.contrast(tok['FG'], tok['PANEL']) >= 4.5, t['key']
        assert th.contrast(tok['MUTED'], tok['PANEL']) >= 4.4, (t['key'], tok['MUTED'])
        assert th.contrast(tok['NAV_FG'], tok['NAV_BG']) >= 4.4, t['key']
        for k in ('WARN', 'OK_C', 'BAD_C', 'ACCENT'):
            assert th.contrast(tok[k], tok['PANEL']) >= 2.9, (t['key'], k)
        for k in ('BTN', 'BTN_GO', 'BTN_DANGER'):
            assert th.contrast(tok[k + '_FG'], tok[k]) >= 2.5, (t['key'], k)
        colors = [v for v in tok.values() if isinstance(v, str) and v.startswith('#')]
        assert len(colors) == len(set(colors)), t['key']                 # tema degisiminde jeton geri bulunabilsin
        assert tok['DARK'] == (t['type'] == 'dark')
    assert th.label_to_key('Nord Koyu') == 'nord-dark' and th.label_to_key('yok') == th.DEFAULT
    assert th.theme_by_key('yok')['key'] == th.DEFAULT
    assert th.tb_name('agfo-gece') == 'agfo-gece' and th.tb_name('nord-dark') == 'agfo-nord-dark'
    assert th.ensure_contrast('#777777', '#ffffff', 4.5) != '#777777' and th.contrast(th.ensure_contrast('#777777', '#ffffff', 4.5), '#ffffff') >= 4.5
    assert th.mix('#000000', '#ffffff', 0.5) in ('#808080', '#7f7f7f')


@test
def theme_loader_and_pip():
    import types
    assert th.python_ok((3, 10)) and not th.python_ok((3, 9))
    mod, state = th.load_ttkbootstrap('/yok', enabled=False)
    assert mod is None and 'kapalı' in state
    with tempfile.TemporaryDirectory() as d:
        mod, state = th.load_ttkbootstrap(d)                              # bu ortamda kurulu olmayabilir: hata vermez
        assert (mod is None) == (not state.startswith('etkin')), state
    cmd = th.pip_install_cmd('python.exe', 'C:/x/ui-lib')
    assert cmd[1:4] == ['-m', 'pip', 'install'] and '--target' in cmd and cmd[-1] == 'ttkbootstrap==' + th.TB_VERSION
    with tempfile.TemporaryDirectory() as d:
        w = pathlib.Path(d) / 'pythonw.exe'; w.write_text('')
        assert th.console_python(str(w)) == str(w)
        (pathlib.Path(d) / 'python.exe').write_text('')
        assert th.console_python(str(w)).endswith('python.exe')
    assert str(th.ui_lib_dir('/a')).replace('\\', '/').endswith('/a/ui-lib')


@test
def organizer_bundle_and_nav_contract():
    app = app_source()
    src = ROOT.parent / 'smart-organizer' / 'organizer_core.py'
    if src.is_file():                                                   # depoda: Smart Organizer cekirdegiyle birebir ayni
        assert src.read_bytes() == (ROOT / 'organizer_core.py').read_bytes()
    import organizer_core as oc
    assert oc.APP_FOLDER and callable(oc.scan) and callable(oc.execute_approved)
    for name in ('care_theme.py', 'organizer_core.py'):
        assert c._is_runtime_file(name)
        assert name in c.build_manifest(ROOT)['files']
    inst = (ROOT / 'packaging' / 'install_windows.ps1').read_text(encoding='utf-8')
    assert "'care_theme.py'" in inst and "'organizer_core.py'" in inst and 'ttkbootstrap==' + th.TB_VERSION in inst and '--target $uiLib' in inst
    order = ['Genel bakış', 'Motorlar', 'Temizlik', 'Bloatware', 'Dosya düzeni', 'İnce ayarlar', 'Çalışan uygulamalar', 'Servisler', 'Başlangıç', 'Bakım ve sağlık', 'Programlar',
             'Uygulama güncellemeleri', 'Uygulama kur', 'VPN', 'Sistem özeti', 'Aygıt yöneticisi', 'Disk sağlığı', 'Sürücüler', 'Aygıt temizliği', 'Kol / Gamepad']
    nav = app.split('def nav_pages(self):')[1].split('def _remember_page')[0]
    pos = [nav.index("('%s'," % t) for t in order]
    assert pos == sorted(pos), 'sol menu sirasi'
    assert 'ttk.Notebook(' not in app and 'class NavBook(tk.Frame)' in app
    import re
    raw = [l for l in app.splitlines() if re.search(r'(?<![\w.])tk\.Button\(', l)]
    assert len(raw) == 1 and 'return tk.Button(' in raw[0], raw                                 # tum dugmeler mkbtn uzerinden


# --------------------------------------------------------------------------- 3.9.0 uygulama logolari
import care_icons as ic  # noqa: E402


@test
def icons_parse_and_fetch():
    page = """<html><head><base href="/sub/"><link rel="icon" href="fav-16.png" sizes="16x16">
      <link rel="shortcut icon" href="/favicon.ico"><link rel="mask-icon" href="/m.svg">
      <link rel="icon" type="image/svg+xml" href="/v.svg"><link rel="apple-touch-icon" href="https://cdn.x.com/a180.png">
      <link rel="icon" href="/i192.png" sizes="192x192"><link rel="icon" href="http://insecure/i.png"></head></html>"""
    c_ = ic.icon_candidates(page, 'https://ornek.com/')
    assert c_[0] == 'https://cdn.x.com/a180.png' and c_[1] == 'https://ornek.com/i192.png', c_
    assert 'https://ornek.com/sub/fav-16.png' in c_ and not [u for u in c_ if u.endswith('.svg') or u.startswith('http:')]
    assert c_.index('https://ornek.com/favicon.ico') > c_.index('https://ornek.com/sub/fav-16.png')
    assert ic.icon_candidates('', 'https://a.com/x/') == ['https://a.com/favicon.ico']
    assert ic.initials('Google Chrome') == 'GC' and ic.initials('7-Zip') == '7Z' and ic.initials('VLC') == 'VL' and ic.initials('') == '?'
    assert ic.avatar_color('a') == ic.avatar_color('a') and ic.avatar_color('a') in ic.AVATAR_COLORS
    assert ic.site_url({'site': 'www.google.com/chrome'}) == 'https://www.google.com/chrome/' and ic.site_url({'site': None}) is None
    import struct, zlib
    def png(n):
        raw = b''.join(b'\x00' + b'\x10\x20\x30' * n for _ in range(n))
        ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
        return b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', n, n, 8, 2, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw)) + ch(b'IEND', b'')
    assert ic.png_size(png(32)) == (32, 32) and ic.png_size(b'GIF89a') is None
    calls = []

    def get(url, limit, accept):
        calls.append(url)
        if url == 'https://ornek.com/':
            return page.encode(), 'text/html', url
        if url == 'https://cdn.x.com/a180.png':
            return b'<html>engelli</html>', 'text/html', url              # HTML donen aday atlanir
        if url == 'https://ornek.com/i192.png':
            return png(48), 'image/png', url
        raise OSError('yok')
    with tempfile.TemporaryDirectory() as d:
        app = {'id': 'Ornek.App', 'name': 'Ornek', 'site': 'ornek.com'}
        idx = ic.load_index(d)
        assert ic.needs_fetch(app, d, idx) and not ic.needs_fetch({'id': 'X', 'site': None}, d, idx)
        ok, src = ic.fetch_icon(app, d, get=get)
        assert ok and src == 'https://ornek.com/i192.png' and calls[:3] == ['https://ornek.com/', 'https://cdn.x.com/a180.png', 'https://ornek.com/i192.png']
        large, small = ic.paths(d, 'Ornek.App')
        assert large.exists() and small.exists() and not ic.needs_fetch(app, d, idx)
        app2 = {'id': 'Bos.App', 'name': 'Bos', 'site': 'bos.com'}
        ok, why = ic.fetch_icon(app2, d, get=lambda *a: (_ for _ in ()).throw(OSError('ag yok')))
        assert not ok and 'ag yok' in why
        idx['Bos.App'] = {'ok': False, 't': time.time()}
        ic.save_index(d, idx)
        assert not ic.needs_fetch(app2, d, ic.load_index(d))                    # 30 gun yeniden denenmez
        assert ic.needs_fetch(app2, d, {'Bos.App': {'ok': False, 't': time.time() - 31 * 86400}})
        assert not ic.save_icon(png(8), pathlib.Path(d) / 'k.png', pathlib.Path(d) / 'k2.png')   # cok kucuk
    for bad in ('http://a.com/x.png', 'ftp://a'):
        try:
            ic._get(bad, 10, '*/*')
            raise AssertionError('kabul edilmemeli')
        except ValueError:
            pass
    sites = [a.get('site') for a in cc.INSTALL_APPS]
    assert all('site' in a for a in cc.INSTALL_APPS) and sum(1 for s_ in sites if s_) > 140
    assert not [s_ for s_ in sites if s_ and (s_.startswith(('http://', 'https://')) or ' ' in s_ or s_.startswith('github.com'))]
    assert c._is_runtime_file('care_icons.py') and 'care_icons.py' in c.build_manifest(ROOT)['files']
    assert "'care_icons.py'" in (ROOT / 'packaging' / 'install_windows.ps1').read_text(encoding='utf-8')


# --------------------------------------------------------------------------- 3.10.0 guncelleme kurtarma + GitHub uygulamalari
@test
def winget_upgrade_recovery():
    ns = c.upgrade_next_step
    assert ns(0, [], False) == 'ok' and ns(3010, [], False) == 'ok' and ns(-1978334967, [], False) == 'ok'        # 0x8A150109: yeniden baslat
    assert ns(-1978335189, [], False) == 'uptodate'                                                                 # 0x8A15002B
    assert ns(-1978334975, [], False) == 'running'                                                                  # 0x8A150101
    assert ns(1603, [], False) == 'interactive' and ns(1603, [], True) == 'fail'
    assert ns(-1978334968, [], False) == 'interactive'                                                              # 0x8A150108 yayinci hatasi
    assert ns(-1978335215, [], False) == 'fail'                                                                     # 0x8A150011 karma
    assert ns(-1978334956, [], False) == 'reinstall'                                                                # 0x8A150114
    msg = ['A newer version was found, but the install technology is different from the current version installed. Please uninstall the package and install the newer version.']
    assert ns(-1978335188, msg, False) == 'reinstall'
    assert 'kaldırıp yeniden kurmak' in c.winget_failure_reason(-1978335188, msg)
    na = ['No applicable upgrade found.', 'A newer package version is available in a configured source, but it does not apply to your system or requirements.']
    assert ns(-1978335189, na, False) == 'reinstall' and 'eşleşmiyor' in c.winget_failure_reason(-1978335189, na)   # Skywork vakasi
    assert ns(-1978335189, ['No applicable upgrade found.'], False) == 'uptodate'
    r = c.winget_failure_reason(1603, ['   ██████▒▒▒  10.0 MB / 20.0 MB', 'Installer failed with exit code: 1603', '> komut'])
    assert '1603' in r and 'Installer failed' in r and '██' not in r and '> komut' not in r, r
    cmd = c.winget_upgrade_cmd('wg', 'Opera.Opera')
    assert cmd[1] == 'upgrade' and '--silent' in cmd and '--interactive' not in cmd
    u = c.winget_uninstall_cmd('wg', 'Skywork.SkyworkDesktop', interactive=True)
    assert u[1] == 'uninstall' and '--silent' not in u and u[-1] == '--interactive'
    assert '--silent' in c.winget_uninstall_cmd('wg', 'X') and c.winget_force_install_cmd('wg', 'X')[-1] == '--force'
    cmd = c.winget_upgrade_cmd('wg', 'Opera.Opera', interactive=True)
    assert '--silent' not in cmd and cmd[-1] == '--interactive' and '--exact' in cmd
    for h in (0x8A150109, 0x8A15002B, 0x8A150101, 0x8A150108, 0x8A150011, 0x8A150114):
        assert (h - (1 << 32)) & 0xFFFFFFFF == h


@test
def install_catalog_github_additions():
    ids = [a['id'] for a in cc.INSTALL_APPS]
    assert len(ids) == len(set(i.lower() for i in ids)) and len(ids) >= 250
    for must in ('Flow-Launcher.Flow-Launcher', 'LocalSend.LocalSend', 'Ollama.Ollama', 'Devolutions.UniGetUI', 'VSCodium.VSCodium', 'FilesCommunity.Files'):
        assert must in ids, must
    assert 'MartiCliment.UniGetUI' not in ids                                  # winget-pkgs'te yalnizca on surum kaldi
    cats = {a['cat'] for a in cc.INSTALL_APPS}
    assert 'Yapay zekâ' in cats and all(a['desc'] and a['name'] for a in cc.INSTALL_APPS)
    assert not [a for a in cc.INSTALL_APPS if a['id'] in ('Logitech.GHUB', 'valinet.ExplorerPatcher', '2dust.v2rayN')]


# --------------------------------------------------------------------------- 3.11.0 VPN (WireGuard)
import care_vpn as vp  # noqa: E402
c_vpn = vp

CONF = """[Interface]
# Bouncing = 0
PrivateKey = aGVsbG8gd29ybGQgaGVsbG8gd29ybGQgaGVsbG8gd28=
Address = 10.2.0.2/32
DNS = 10.2.0.1

[Peer]
# NL-FREE#12
PublicKey = c2VydmVyIGtleSBzZXJ2ZXIga2V5IHNlcnZlciBrZXk=
AllowedIPs = 0.0.0.0/0, ::/0
Endpoint = 185.107.56.1:51820
"""


@test
def vpn_conf_and_names():
    i = vp.parse_conf(CONF)
    assert i['host'] == '185.107.56.1' and i['port'] == 51820 and i['full_tunnel'] and i['dns'] == '10.2.0.1' and 'privatekey' not in i
    assert vp.parse_conf(CONF.replace('0.0.0.0/0, ::/0', '10.0.0.0/8'))['full_tunnel'] is False
    assert vp.parse_conf(CONF.replace('185.107.56.1:51820', '[2a02::1]:51820'))['host'] == '2a02::1'
    for bad in (CONF.replace('PrivateKey', 'X'), CONF.replace('Endpoint = 185.107.56.1:51820', ''), 'rastgele metin', CONF.replace(':51820', '')):
        try:
            vp.parse_conf(bad)
            raise AssertionError('kabul edilmemeli: %r' % bad[:30])
        except ValueError:
            pass
    assert vp.country_from_name('NL-FREE#12.conf') == 'NL' and vp.country_from_name('mullvad-de-fra-wg-001.conf') == 'DE'
    assert vp.country_from_name('wg-US-NY-5.conf') == 'US' and vp.country_from_name('ProtonVPN_JP-3.conf') == 'JP'
    assert vp.country_from_name('uk-lon-wg-101.conf') == 'GB' and vp.country_from_name('evim.conf') == '' and vp.country_from_name('wg-is-12.conf') == ''
    assert vp.country_name('TR') == 'Türkiye' and vp.country_name('xx') == ''
    assert vp.tunnel_name('NL-FREE#12.conf') == 'NL-FREE-12'
    assert vp.tunnel_name('NL-FREE#12.conf', ['nl-free-12']) == 'NL-FREE-12-2'
    long = vp.tunnel_name('a' * 50 + '.conf', ['a' * 32])
    assert len(long) <= 32 and vp.NAME_RX.match(long) and long.endswith('-2')
    assert vp.NAME_RX.match(vp.tunnel_name('çok garip ad!!.conf'))


@test
def vpn_tools_and_parsers():
    assert vp.parse_ping_ms(['Minimum = 20ms, Maximum = 31ms, Average = 25ms']) == 25
    assert vp.parse_ping_ms(['En az = 20ms, En çok = 31ms, Ortalama = 24ms']) == 24
    assert vp.parse_ping_ms(['64 bytes from 1.1.1.1: icmp_seq=1 ttl=57 time=12.4 ms']) == 12
    assert vp.parse_ping_ms(['Request timed out.', 'İstek zaman aşımına uğradı.']) is None
    dump = 'priv\tpub\t51820\toff\npeerkey\t(none)\t1.2.3.4:51820\t0.0.0.0/0\t1795110000\t2048\t1024\toff\n'
    assert vp.parse_wg_dump(dump) == {'handshake': 1795110000, 'rx': 2048, 'tx': 1024} and vp.parse_wg_dump('') == {'handshake': 0, 'rx': 0, 'tx': 0}
    assert vp.human_bytes(512) == '512 B' and vp.human_bytes(3 * 1048576) == '3.0 MB'
    assert vp.parse_ipinfo('{"ip": "185.107.56.9", "country": "Netherlands", "country_iso": "NL"}') == ('185.107.56.9', 'NL', 'Hollanda')
    assert vp.install_cmd('wg.exe', 'C:/x/a.conf.dpapi') == ['wg.exe', '/installtunnelservice', 'C:/x/a.conf.dpapi']
    assert vp.uninstall_cmd('wg.exe', 'a') == ['wg.exe', '/uninstalltunnelservice', 'a']
    assert vp.ping_cmd('h')[:3] == ['ping', '-n', '2'] and vp.ping_cmd('h', False)[:3] == ['ping', '-c', '2']
    env = {'ProgramFiles': r'C:\PF'}
    assert vp.find_wireguard(env, exists=lambda p: p.endswith('wireguard.exe')).replace('\\', '/').endswith('PF/WireGuard/wireguard.exe')
    assert vp.find_wireguard(env, exists=lambda p: False) is None
    with tempfile.TemporaryDirectory() as d:
        assert vp.stored_config(d, 'a') is None
        (pathlib.Path(d) / 'a.conf').write_text('x')
        assert vp.stored_config(d, 'a').name == 'a.conf'
        (pathlib.Path(d) / 'a.conf.dpapi').write_bytes(b'x')
        assert vp.stored_config(d, 'a').name == 'a.conf.dpapi'                 # WireGuard sifreledikten sonra
    assert str(vp.config_dir(r'C:/PF/WireGuard/wireguard.exe')).replace('\\', '/').endswith('WireGuard/Data/Configurations')
    ps = (ROOT / 'care_tasks.ps1').read_text(encoding='utf-8')
    app = app_source()
    assert "'vpn-status'" in ps.split('[string]$Action')[0] and " 'vpn-status' {" in ps and "'vpn-status'" in app.split('INTERNAL_PS_ACTIONS = ')[1].split('\n')[0]
    assert c._is_runtime_file('care_vpn.py') and "'care_vpn.py'" in (ROOT / 'packaging' / 'install_windows.ps1').read_text(encoding='utf-8')



@test
def vpngate_parse_and_sanitize():
    import base64
    ovpn = """###############################
# VPN Gate
dev tun
proto udp
remote 219.100.37.10 1194
client
cipher AES-128-CBC
auth-user-pass
script-security 2
up /tmp/evil.sh
route-up "calc.exe"
plugin evil.dll
log C:/Windows/x.log
<ca>
-----BEGIN CERTIFICATE-----
up this-line-is-inside-a-block
-----END CERTIFICATE-----
</ca>
"""
    b64 = base64.b64encode(ovpn.encode()).decode()
    csvtext = ('*vpn_servers\n#HostName,IP,Score,Ping,Speed,CountryLong,CountryShort,NumVpnSessions,Uptime,TotalUsers,TotalTraffic,LogType,Operator,Message,OpenVPN_ConfigData_Base64\n'
               'public-vpn-1,219.100.37.10,500000,9,120000000,Japan,JP,12,864000000,100,1,2weeks,Daiyuu Nobori,,%s\n'
               'vpn2,1.2.3.4,900000,20,50000000,Korea Republic of,KR,3,172800000,5,1,2weeks,Gonullu,,%s\n'
               'bos,5.6.7.8,1,1,1,X,XX,0,0,0,0,,,,\n*\n') % (b64, b64)
    lst = c_vpn.parse_vpngate(csvtext)
    assert [g['ip'] for g in lst] == ['1.2.3.4', '219.100.37.10'] and lst[1]['mbps'] == 120.0 and lst[1]['country'] == 'Japonya'
    assert lst[1]['uptime_days'] == 10.0 and lst[0]['cc'] == 'KR' and lst[0]['country'] == 'Güney Kore'
    try:
        c_vpn.parse_vpngate('<html>engelli</html>')
        raise AssertionError('kabul edilmemeli')
    except ValueError:
        pass
    text, remote = c_vpn.vpngate_ovpn(b64)
    assert remote == '219.100.37.10' and 'client' in text and 'remote 219.100.37.10 1194' in text
    for bad in ('script-security', 'up /tmp', 'route-up', 'plugin', 'log C:'):
        assert bad not in text, bad
    assert 'up this-line-is-inside-a-block' in text                         # sertifika blogu bozulmaz
    final = c_vpn.finalize_ovpn(text, r'C:\Users\a b\AppData\auth.txt')
    assert 'auth-user-pass "C:/Users/a b/AppData/auth.txt"' in final and '{AUTH_FILE}' not in final
    try:
        c_vpn.vpngate_ovpn(base64.b64encode(b'dev tun\nproto udp\n').decode())
        raise AssertionError('istemci olmayan kabul edilmemeli')
    except ValueError:
        pass
    assert c_vpn.openvpn_state('x\nInitialization Sequence Completed\n') == 'connected'
    assert c_vpn.openvpn_state('Initialization Sequence Completed\n...\nSIGTERM[soft,exit-with-notification]') == 'error'
    assert c_vpn.openvpn_state('AUTH_FAILED') == 'error' and c_vpn.openvpn_state('TLS: Initial packet') == 'connecting'
    cmd = c_vpn.openvpn_cmd('openvpn.exe', 'c.ovpn', 'o.log')
    assert cmd[:3] == ['openvpn.exe', '--config', 'c.ovpn'] and '--log' in cmd and '--auth-nocache' in cmd
    assert c_vpn.find_openvpn({'ProgramFiles': r'C:\PF'}, exists=lambda p: True).replace('\\', '/').endswith('PF/OpenVPN/bin/openvpn.exe')
    assert c_vpn.VPNGATE_URL.startswith('https://') and c_vpn.OVPN_PKG == 'OpenVPNTechnologies.OpenVPN'



@test
def tailscale_exit_nodes():
    st = {'BackendState': 'Running', 'Self': {'HostName': 'DESKTOP-L3', 'DNSName': 'desktop-l3.tail1234.ts.net.', 'TailscaleIPs': ['100.64.0.1', 'fd7a::1']},
          'Peer': {
              'k1': {'ID': 'n1', 'HostName': 'ugreen-turkiye', 'DNSName': 'ugreen-turkiye.tail1234.ts.net.', 'OS': 'linux', 'TailscaleIPs': ['100.64.0.2', 'fd7a::2'],
                     'Online': True, 'ExitNode': False, 'ExitNodeOption': True},
              'k2': {'ID': 'n2', 'HostName': 'hetzner-cikis', 'DNSName': 'hetzner-cikis.tail1234.ts.net.', 'OS': 'linux', 'TailscaleIPs': ['100.64.0.3'],
                     'Online': True, 'ExitNode': True, 'ExitNodeOption': True},
              'k3': {'ID': 'n3', 'HostName': 'telefon', 'OS': 'android', 'TailscaleIPs': ['100.64.0.4'], 'Online': True, 'ExitNodeOption': False},
              'k4': {'ID': 'n4', 'HostName': 'es-mad-wg-001.mullvad.ts.net', 'DNSName': 'es-mad-wg-001.mullvad.ts.net.', 'OS': 'linux',
                     'TailscaleIPs': ['100.70.0.9'], 'Online': True, 'ExitNodeOption': True, 'Location': {'Country': 'Spain', 'CountryCode': 'ES', 'City': 'Madrid'}},
              'k5': {'ID': 'n5', 'HostName': 'eski-pc', 'DNSName': 'eski-pc.tail1234.ts.net.', 'TailscaleIPs': ['100.64.0.5'], 'Online': False, 'ExitNodeOption': True}}}
    r = c_vpn.parse_ts_status(json.dumps(st))
    assert r['state'] == 'Running' and r['self'] == 'desktop-l3' and r['self_ip'] == '100.64.0.1' and not r['advertising']
    assert [n['name'] for n in r['nodes']] == ['hetzner-cikis', 'ugreen-turkiye', 'es-mad-wg-001', 'eski-pc'], [n['name'] for n in r['nodes']]
    assert r['current']['name'] == 'hetzner-cikis' and r['nodes'][1]['ip'] == '100.64.0.2'
    es = r['nodes'][2]
    assert es['mullvad'] and es['cc'] == 'ES' and es['country'] == 'İspanya' and es['city'] == 'Madrid'
    assert [o['name'] for o in r['others']] == ['telefon']
    assert 'set --advertise-exit-node' in c_vpn.NAS_EXIT_NODE_CMD and 'ip_forward = 1' in c_vpn.NAS_EXIT_NODE_CMD
    import base64 as _b, gzip as _gz

    def _unpack(cmd):
        assert cmd.startswith('echo ') and cmd.endswith(' | base64 -d | gunzip | sudo bash') and len(cmd) < 4000, cmd[-60:]
        return _gz.decompress(_b.b64decode(cmd.split()[1])).decode('utf-8')
    hz = _unpack(c_vpn.LINUX_EXIT_NODE_SCRIPT)
    assert hz == c_vpn.linux_exit_node_body('hetzner-cikis')
    assert 'tailscale set --advertise-exit-node' in hz and '--accept-dns=false' in hz
    assert c_vpn.parse_ts_status({})['nodes'] == [] and c_vpn.parse_ts_status({'Self': {'PrimaryRoutes': ['0.0.0.0/0', '::/0']}})['advertising']
    assert c_vpn.ts_use_cmd('ts', '100.64.0.2') == ['ts', 'set', '--exit-node=100.64.0.2', '--exit-node-allow-lan-access=true']
    assert c_vpn.ts_clear_cmd('ts') == ['ts', 'set', '--exit-node='] and c_vpn.ts_advertise_cmd('ts', True)[-1] == '--advertise-exit-node=true'
    assert 'advertise-exit-node' in c_vpn.UGREEN_COMPOSE and 'hostname: ugreen-turkiye' in c_vpn.UGREEN_COMPOSE and '/dev/net/tun' in c_vpn.UGREEN_COMPOSE
    assert 'network_mode: host' in c_vpn.UGREEN_COMPOSE and 'restart: unless-stopped' in c_vpn.UGREEN_COMPOSE
    assert '--advertise-exit-node' in hz and 'H=hetzner-cikis' in hz and 'ip_forward = 1' in hz
    # 4.3.2/4.3.3: netcup (CyberPanel) icin ayni kurulum; firewalld: maskeleme + tailscale0 guvenilir bolge; CSF/ufw iletimi;
    # guvenlik duvari yeniden yuklenince tailscaled yeniden baslatilir; sonda tani
    nc = _unpack(c_vpn.NETCUP_EXIT_NODE_SCRIPT)
    assert 'H=netcup-cikis' in nc and 'hetzner' not in nc and '--accept-dns=false' in nc and 'tailscale set --advertise-exit-node' in nc
    assert nc.index('firewall-cmd --state') < nc.index('--add-masquerade') < nc.index('--zone=trusted --change-interface=tailscale0')
    assert nc.index('FW=1') < nc.index('systemctl restart tailscaled') < nc.index('tailscale set --advertise-exit-node')
    assert 'AGFO-TAILSCALE' in nc and 'csf -r' in nc and 'ufw route allow in on tailscale0' in nc and '== Tani' in nc and 'SORUN:' in nc
    assert c_vpn.linux_exit_node_script('netcup-cikis') == c_vpn.NETCUP_EXIT_NODE_SCRIPT and set(c_vpn.EXIT_NODE_SERVERS) == {'hetzner', 'netcup'}
    dg = _unpack(c_vpn.EXIT_NODE_DIAG_CMD)
    assert '== Tani' in dg and 'restart' not in dg and '--add-masquerade' not in dg and 'tailscale set' not in dg and 'tailscale up' not in dg
    for bad in ('a b', 'x;rm -rf /', '', 'Netcup'):
        try:
            c_vpn.linux_exit_node_script(bad); raise AssertionError(bad)
        except ValueError:
            pass
    assert c_vpn.find_tailscale({'ProgramFiles': r'C:\PF'}, exists=lambda p: True).replace('\\', '/').endswith('PF/Tailscale/tailscale.exe')
    assert c_vpn.TS_PKG == 'Tailscale.Tailscale'


# --------------------------------------------------------------------------- 3.14.0 SuperTools (ag araclari) + gizlilik
ST_MODULES = ('scanner_core.py', 'supertools_core.py', 'supertools_ui.py', 'ssh_profiles.py', 'ssh_password_vault.py',
              'ssh_password_transport.py', 'ssh_workspace.py')


@test
def supertools_bundle_and_privacy():
    import os, tempfile, importlib.util
    st = ROOT.parent / 'supertools'
    inst = (ROOT / 'packaging' / 'install_windows.ps1').read_text(encoding='utf-8')
    for name in ST_MODULES + ('net_tools.py',):
        if st.is_dir() and name != 'net_tools.py':                       # depoda: SuperTools modulleriyle bayt bayt ayni
            assert (st / name).read_bytes() == (ROOT / name).read_bytes(), name
        assert c._is_runtime_file(name) and name in c.build_manifest(ROOT)['files'], name
        assert "'%s'" % name in inst, name
    tmp = tempfile.mkdtemp()
    old = os.environ.get('LOCALAPPDATA')
    os.environ['LOCALAPPDATA'] = tmp
    try:
        import ssh_profiles as sp, ssh_password_vault as sv
        paths = [sp.storage_path(), sv.vault_path()]
        try:
            import net_tools as nt                                      # tkinter gerektirir
            paths.append(nt.settings_path())
        except ImportError:
            pass
        for pth in paths:       # kayitlar yalnizca yerel kullanici klasorunde
            assert str(pth).startswith(tmp) and 'AGFO-MultiSubnet-Scanner' in str(pth) and ROOT not in pth.parents, pth
    finally:
        if old is None:
            os.environ.pop('LOCALAPPDATA', None)
        else:
            os.environ['LOCALAPPDATA'] = old
    app = app_source()
    for t in ('Ağ tarayıcı', 'Ağ testleri', 'SSH sunucularım', 'SSH oturumları'):
        assert "('%s'," % t in app
    gi = ROOT.parent / '.gitignore'
    if gi.is_file():
        g = gi.read_text(encoding='utf-8')
        assert 'ssh-profiles*.json' in g and '*.dpapi*' in g
    chk = ROOT.parent / '.github' / 'scripts' / 'privacy_check.py'
    if chk.is_file():
        spec = importlib.util.spec_from_file_location('privacy_check', chk)
        pc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pc)
        found = pc.scan(ROOT.parent)
        assert not found, found
        bad = pathlib.Path(tempfile.mkdtemp())
        (bad / 'not.md').write_text('ssh ornek@10.0.0.5 ve 192.168.1.' + '102', encoding='utf-8')
        (bad / 'ssh-profiles.json').write_text('[]', encoding='utf-8')
        assert len(pc.scan(bad)) == 2, pc.scan(bad)


@test
def installer_lists_all_runtime_modules():
    """4.0: kurulum betigi kok klasordeki her .py/.pyw/.ps1 dosyasini kopyalamali (sayfa modulleri unutulmasin)."""
    inst = (ROOT / 'packaging' / 'install_windows.ps1').read_text(encoding='utf-8')
    for p in sorted(ROOT.iterdir()):
        if p.suffix in ('.py', '.pyw', '.ps1') and p.is_file():
            assert "'%s'" % p.name in inst, p.name
    for p in sorted(ROOT.glob('sc_*.py')):
        assert c._is_runtime_file(p.name) and p.name in c.build_manifest(ROOT)['files'], p.name


# --------------------------------------------------------------------------- 4.1 uretici destegi ve NVIDIA
import care_oem as oem  # noqa: E402


def core_host_ok(url):
    return c.host_allowed(url, oem.NV_HOSTS)


@test
def oem_vendor_links():
    dell = oem.identify({'maker': 'Dell Inc.', 'model': 'Latitude 5420', 'serial': 'ABC1234', 'sku': '0A12'})
    L = oem.support_links(dell)
    assert dell['vendor'] == 'dell' and L['direct'] == 'https://www.dell.com/support/home/tr-tr/product-support/servicetag/ABC1234/drivers', L
    hp = oem.identify({'maker': 'HP', 'model': 'HP ProBook 450 G8 Notebook PC', 'serial': '5CD1234XYZ', 'sku': '2X7X3EA#AB8'})
    Lh = oem.support_links(hp)
    assert hp['vendor'] == 'hp' and Lh['direct'] is None and Lh['copy'] == '5CD1234XYZ' and Lh['copy_label'] == 'seri numarası'
    assert 'site%3Ahp.com' in Lh['search'] and Lh['drivers'].startswith('https://support.hp.com/')
    le = oem.identify({'maker': 'LENOVO', 'model': '21CF0032TX', 'family': 'ThinkPad T14 Gen 3', 'serial': 'PF3XYZ12'})
    assert le['vendor'] == 'lenovo' and le['model'] == 'ThinkPad T14 Gen 3 (21CF0032TX)' and [t[0] for t in oem.vendor_tools(le)][:2] == ['Lenovo Vantage', 'Lenovo System Update']
    asus = oem.identify({'maker': 'ASUSTeK COMPUTER INC.', 'model': 'VivoBook_ASUSLaptop X412FA_X412FA', 'serial': 'K9N0CV00123'})
    assert oem.support_links(asus)['direct'] == 'https://www.asus.com/tr/supportonly/x412fa/helpdesk_download/'
    custom = oem.identify({'maker': 'System manufacturer', 'model': 'System Product Name', 'serial': 'System Serial Number',
                           'board_maker': 'ASUSTeK COMPUTER INC.', 'board': 'ROG STRIX B550-F GAMING'})
    Lc = oem.support_links(custom)
    assert custom['vendor'] == 'asus' and custom['generic'] and custom['serial'] == '' and Lc['direct'] is None and Lc['copy'] == 'ROG STRIX B550-F GAMING'
    for maker, key in (('Acer', 'acer'), ('Sony Corporation', 'sony'), ('Micro-Star International Co., Ltd.', 'msi'), ('Casper Bilgisayar Sistemleri A.S.', 'casper'),
                       ('MONSTER', 'monster'), ('Microsoft Corporation', 'microsoft'), ('TOSHIBA', 'toshiba')):
        assert oem.vendor_key(maker) == key, maker
    unk = oem.identify({'maker': 'Zxy Ltd', 'model': 'Q1'})
    assert unk['vendor'] is None and oem.support_links(unk)['drivers'].startswith('https://www.google.com/search?q=')
    for k, v in oem.VENDORS.items():
        assert v[2].startswith('https://') and all(src in ('winget', 'msstore') for _n, src, _i, _d in v[5]), k
    assert oem.tool_install_cmd('wg', 'msstore', '9N7R5S6B0ZZH')[1:5] == ['install', '--id', '9N7R5S6B0ZZH', '--source'] and 'msstore' in oem.tool_install_cmd('wg', 'msstore', 'x')


@test
def nvidia_helpers():
    assert oem.nv_version('32.0.15.6094') == '560.94' and oem.nv_version('31.0.15.1694') == '516.94' and oem.nv_version('') == ''
    assert oem.nv_clean_name('NVIDIA GeForce RTX 4070 SUPER') == 'GeForce RTX 4070 SUPER' and oem.nv_clean_name('NVIDIA GeForce GTX 1060 6GB') == 'GeForce GTX 1060'
    assert oem.nv_clean_name('Intel(R) UHD Graphics') == ''
    data = oem.load_nv_data(ROOT / 'assets' / 'nvidia-data.json')
    pf, kind = oem.nv_pfid(data, 'NVIDIA GeForce RTX 4070', False)
    assert pf and kind == 'desktop', (pf, kind)
    pfn, kn = oem.nv_pfid(data, 'NVIDIA GeForce RTX 4060 Laptop GPU', True)
    assert pfn and kn == 'notebook'
    assert oem.nv_os_id(data, 26100) == '135' and oem.nv_os_id(data, 19045) == '57'
    url = oem.nv_lookup_url(pf, '135')
    assert url.startswith('https://gfwsl.geforce.com/') and 'pfid=%s' % pf in url and 'dch=1' in url and core_host_ok(url)
    pay = {'Success': '1', 'IDS': [{'downloadInfo': {'Version': '581.57', 'DownloadURL': 'https://us.download.nvidia.com/Windows/581.57/581.57-desktop-win10-win11-64bit-international-dch-whql.exe',
                                                    'Name': 'GeForce%20Game%20Ready%20Driver', 'ReleaseDateTime': 'Thu Oct 16, 2025', 'DetailsURL': 'https://www.nvidia.com/x'}}]}
    r = oem.nv_parse_lookup(json.dumps(pay))
    assert r['version'] == '581.57' and r['name'] == 'GeForce Game Ready Driver' and core_host_ok(r['url'])
    assert oem.nv_parse_lookup({'Success': '0'}) is None and oem.nv_parse_lookup({'Success': '1', 'IDS': [{'downloadInfo': {'DownloadURL': 'http://x/y.exe'}}]}) is None
    assert oem.version_tuple('581.57') > oem.version_tuple('560.94')
    assert oem.nv_install_cmd('d.exe') == ['d.exe', '-s', '-noreboot'] and oem.nv_install_cmd('d.exe', True)[-1] == '-clean'
    assert oem.nv_install_cmd('d.exe', minimal_setup='x/setup.exe')[:2] == ['x/setup.exe', '-passive']
    assert oem.nv_extract_cmd('7z', 'd.exe', 'out')[-6:] == oem.MIN_FILES and '-oout' in oem.nv_extract_cmd('7z', 'd.exe', 'out')
    cfg = '<a/>\n<file name="${{EulaHtmlFile}}"/>\n<file name="${{PrivacyPolicyFile}}"/>\n<b/>\n'
    assert oem.strip_setup_cfg(cfg) == '<a/>\n<b/>\n'
    dd = oem.ddu_cmd('ddu.exe')
    assert dd[:3] == ['ddu.exe', '-silent', '-cleannvidia'] and '-restart' in dd and '-createsystemrestorepoint' in dd and '-restart' not in oem.ddu_cmd('d', restart=False)
    assert 'assets/nvidia-data.json' in c.build_manifest(ROOT)['files']
    ps = (ROOT / 'care_tasks.ps1').read_text(encoding='utf-8')
    for act in ('oem-info', 'nvidia-info', 'nvidia-uninstall', 'nvidia-remove-packages', 'sig-check'):
        assert "'%s'" % act in ps.split('[string]$Action')[0] and " '%s' {" % act in ps, act
    assert 'UninstallPackage Display.Driver' in ps and "'-silent','-n'" in ps and '/delete-driver $inf /uninstall /force' in ps


@test
def oem_auto_update_and_nv_limit():
    assert oem.auto_update_mode(oem.identify({'maker': 'LENOVO', 'model': '82XF'})) == 'lenovo'
    assert oem.auto_update_mode(oem.identify({'maker': 'Dell Inc.', 'model': 'XPS 13'})) == 'dell'
    assert oem.auto_update_mode(oem.identify({'maker': 'HP', 'model': 'x'})) == 'other'
    assert oem.auto_update_mode(oem.identify({'maker': 'System manufacturer', 'board_maker': 'LENOVO', 'board': 'x'})) == 'other'
    ps = (ROOT / 'care_tasks.ps1').read_text(encoding='utf-8')
    for act in ('lenovo-scan', 'lenovo-install', 'dell-scan', 'dell-install'):
        assert "'%s'" % act in ps.split('[string]$Action')[0] and " '%s' {" % act in ps, act
    assert 'Install-Module -Name LSUClient -Scope CurrentUser' in ps and 'Installer.Unattended' in ps and "'/applyUpdates','-silent','-reboot=disable'" in ps
    assert '[string]$IncludeBios' in ps
    assert oem.NV_MAX_BYTES > 2 * 1024 ** 3 and 'max_bytes' in (ROOT / 'care_core.py').read_text(encoding='utf-8')
    import tempfile, http.server, threading
    big = tempfile.mkdtemp()
    data = b'x' * 2048
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
        def log_message(self, *a):
            pass
    old = c.MAX_DOWNLOAD
    try:
        c.MAX_DOWNLOAD = 1024                                        # genel sinirin altinda kalan buyuk dosya: max_bytes ile izin verilir
        srv = http.server.HTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=srv.handle_request, daemon=True).start()
        import urllib.request
        url = 'http://127.0.0.1:%d/f.exe' % srv.server_port
        orig = c._request
        c._request = lambda u, allowed, accept=None: urllib.request.urlopen(u, timeout=10)
        dest, _h = c.download(url, pathlib.Path(big) / 'f.exe', ('127.0.0.1',), max_bytes=4096)
        assert dest.stat().st_size == 2048
    finally:
        c.MAX_DOWNLOAD = old
        c._request = orig


# --------------------------------------------------------------------------- 4.2 surecler / servisler / baslangic
import care_procs as pr  # noqa: E402


@test
def procs_services_startup_helpers():
    assert pr.is_critical_proc({'name': 'lsass', 'pid': 700}) and pr.is_critical_proc({'name': 'svchost.exe', 'pid': 1200}) and pr.is_critical_proc({'name': 'x', 'pid': 4})
    assert not pr.is_critical_proc({'name': 'chrome', 'pid': 5000, 'session': 1, 'path': 'C:\\Program Files\\Google\\chrome.exe'})
    recs = [{'type': 'proc', 'pid': 10, 'name': 'chrome', 'cpu': 3.0, 'mem': 500, 'title': 'Google', 'path': 'C:\\Program Files\\c.exe'},
            {'type': 'proc', 'pid': 11, 'name': 'svchost', 'cpu': 9.0, 'mem': 900, 'title': '', 'path': 'C:\\Windows\\System32\\svchost.exe'},
            {'type': 'proc', 'pid': 12, 'name': 'helper', 'cpu': 0.0, 'mem': 50, 'title': '', 'path': 'C:\\Tools\\h.exe'}]
    assert [r['pid'] for r in pr.filter_procs(recs)] == [11, 10, 12]
    assert [r['pid'] for r in pr.filter_procs(recs, windowed_only=True)] == [10]
    assert [r['pid'] for r in pr.filter_procs(recs, hide_system=True)] == [10, 12] and [r['pid'] for r in pr.filter_procs(recs, 'TOOLS')] == [12]
    assert pr.is_critical_service('RpcSs') and pr.is_critical_service({'name': 'WinDefend'}) and not pr.is_critical_service('Spooler')
    svcs = [{'type': 'svc', 'name': 'Spooler', 'display': 'Print Spooler', 'state': 'Running', 'path': 'C:\\Windows\\System32\\spoolsv.exe'},
            {'type': 'svc', 'name': 'AdobeARM', 'display': 'Adobe Update', 'state': 'Stopped', 'path': '"C:\\Program Files\\Adobe\\arm.exe"'}]
    assert [r['name'] for r in pr.filter_services(svcs)] == ['Spooler', 'AdobeARM'] and [r['name'] for r in pr.filter_services(svcs, third_party=True)] == ['AdobeARM']
    assert [r['name'] for r in pr.filter_services(svcs, running_only=True)] == ['Spooler']
    assert pr.command_exe('"C:\\A B\\x.exe" --min') == 'C:\\A B\\x.exe' and pr.command_exe('C:\\Tools\\t.exe /s') == 'C:\\Tools\\t.exe'
    assert pr.command_exe('rundll32 a.dll,Start') == 'rundll32' and pr.command_exe('') == ''
    u, a = pr.split_by_admin([{'scope': 'hkcu-run', 'name': 'a'}, {'scope': 'hklm-run', 'name': 'b'}, {'scope': 'common-folder', 'name': 'c'}])
    assert [x['name'] for x in u] == ['a'] and [x['name'] for x in a] == ['b', 'c']
    import base64 as _b
    assert json.loads(_b.b64decode(pr.b64_items([{'pid': 1, 'name': 'çğ'}]))) == [{'pid': 1, 'name': 'çğ'}]
    ps = (ROOT / 'care_tasks.ps1').read_text(encoding='utf-8')
    for act in ('proc-list', 'proc-kill', 'svc-list', 'svc-action', 'startup-list', 'startup-set'):
        assert "'%s'" % act in ps.split('[string]$Action')[0] and " '%s' {" % act in ps, act
    assert 'StartupApproved\\Run' in ps and "$b[0]=3" in ps and "$b[0]=2" in ps and "Set-Service -Name $name -StartupType Disabled" in ps
    for crit in ('rpcss', 'winmgmt', 'mpssvc'):
        assert crit in ps.split("'svc-action' {")[1].split("'startup-list' {")[0]


@test
def ai_manager_client():
    """4.3: AI Manager istemcisi — ayni uc/anahtar AI Editor ile; profil, gizlilik maskesi, sifreli saklama, AI Editor'den alma."""
    import care_ai as ai
    sent = []

    def req(url, method='GET', headers=None, payload=None, timeout=0):
        sent.append({'url': url, 'method': method, 'headers': headers or {}, 'payload': payload})
        if '/wp-json/' in url:
            return 404, b'<html>not found</html>', {}
        if url.endswith('%2Feditor%2Fping') or 'editor/ping' in url:
            return 200, json.dumps({'plugin_version': '17.16.0', 'profiles': ['editor', 'system_care']}).encode(), {}
        if 'editor/info' in url:
            return 200, json.dumps({'plugin_version': '17.16.0', 'user': 'Ali', 'text_ready': True, 'text_provider': 'OpenAI', 'text_model': 'gpt-5.5'}).encode(), {}
        return 200, json.dumps({'text': '## Sonuç\n**Güvenli**: kapatın.', 'provider': 'OpenAI', 'model': 'gpt-5.5'}).encode(), {}
    tok = 'agfoed.5.abcd1234.' + 'B' * 40
    cl = ai.ManagerClient('agfo.example/wp-admin/', tok, request=req, sleep=lambda s: None)
    assert cl.base == 'https://agfo.example' and cl.auth_headers() == {'X-AGFO-Editor-Token': tok}
    t = cl.test()
    assert t['ok'] and t['profile'] and t['model'] == 'OpenAI / gpt-5.5' and t['version'] == '17.16.0', t
    assert '/wp-json/agfo-ai/v1/editor/ping' in sent[0]['url'] and '?rest_route=/agfo-ai/v1/editor/ping' in sent[1]['url']      # kalici baglanti yoksa ?rest_route=
    sent.clear()
    r = cl.chat([{'role': 'user', 'content': 'soru'}], 'veri')
    p = sent[-1]['payload']
    assert p['profile'] == 'system_care' and p['document'] == 'veri' and p['messages'] == [{'role': 'user', 'content': 'soru'}] and p['instruction']
    assert len(sent) == 1 and sent[0]['method'] == 'POST' and sent[0]['headers']['X-AGFO-Editor-Token'] == tok      # rota bicimi hatirlanir
    assert r['text'] == 'Sonuç\nGüvenli: kapatın.' and r['model'] == 'gpt-5.5', r
    # hata mesajlari
    for status, body, frag in ((401, {'code': 'agfo_editor_token_invalid'}, 'yeni anahtar'), (403, {'code': 'agfo_editor_forbidden', 'message': 'yok'}, 'yetkisi yok'),
                               (500, {'code': 'x', 'message': 'patladı'}, 'patladı')):
        c2 = ai.ManagerClient('https://agfo.example', tok, request=lambda *a, s=status, b=body, **k: (s, json.dumps(b).encode(), {}), sleep=lambda s: None)
        try:
            c2.chat([{'role': 'user', 'content': 'x'}]); raise AssertionError('hata bekleniyordu')
        except ai.AIError as e:
            assert frag in str(e), (status, e)
    tries = []
    c3 = ai.ManagerClient('https://agfo.example', tok, sleep=tries.append,
                          request=lambda *a, **k: (429, b'{"code":"rate"}', {'Retry-After': '3'}) if len(tries) < 2 else (200, b'{"text":"tamam"}', {}))
    assert c3.chat([{'role': 'user', 'content': 'x'}])['text'] == 'tamam' and tries == [3.0, 3.0]

    # 4.4.2: zaman asimi (502/504) tekrarlanmaz; toplam sure butcesi asilmaz; Durdur
    calls504 = []
    c5 = ai.ManagerClient('https://agfo.example', tok, sleep=lambda s: None,
                          request=lambda *a, **k: calls504.append(1) or (504, b'<html>Gateway Timeout</html>', {}))
    try:
        c5.chat([{'role': 'user', 'content': 'x'}]); raise AssertionError('504 hata vermeli')
    except ai.AIError as e:
        assert 'zaman aşımı' in str(e) and len(calls504) == 1, (e, calls504)
    clk = [0.0]
    def slow(*a, **k):
        clk[0] += 60
        return 503, b'{"code":"busy"}', {}
    c6 = ai.ManagerClient('https://agfo.example', tok, request=slow, sleep=lambda s: clk.__setitem__(0, clk[0] + s), clock=lambda: clk[0])
    try:
        c6.chat([{'role': 'user', 'content': 'x'}]); raise AssertionError('butce asimi hata vermeli')
    except ai.AIError:
        assert clk[0] <= ai.BUDGET + 60, clk
    c7 = ai.ManagerClient('https://agfo.example', tok, request=lambda *a, **k: (200, b'{"text":"x"}', {}))
    try:
        c7.chat([{'role': 'user', 'content': 'x'}], should_stop=lambda: True); raise AssertionError('durdurulmali')
    except ai.AIError as e:
        assert 'Durduruldu' in str(e)
    sent2 = []
    ai.ManagerClient('https://agfo.example', tok, request=lambda u, m='GET', h=None, p=None, t=0: sent2.append((p, t)) or (200, b'{"text":"x"}', {})).chat([{'role': 'user', 'content': 'x'}])
    assert sent2[0][0]['max_output_tokens'] == 2400 and sent2[0][1] <= ai.TIMEOUT and ai.MAX_DOCUMENT <= 30000
    try:
        ai.ManagerClient('http://agfo.example', tok); raise AssertionError('http reddedilmeli')
    except ai.AIError:
        pass
    try:
        ai.ManagerClient('https://agfo.example').chat([{'role': 'user', 'content': 'x'}]); raise AssertionError('anahtarsiz reddedilmeli')
    except ai.AIError as e:
        assert 'ayarlanmamış' in str(e)
    # gizlilik maskesi
    raw = ('C:\\Users\\ayse\\AppData\\x.exe  OFIS-PC  ornek@example.com  AA:BB:CC:DD:EE:FF  Seri no: PF3ABC12  8.8.8.8  192.168.1.50  '
           '100.101.2.3  agfoed.5.abcd1234.' + 'C' * 40 + ' sk-abcdef123456789')
    m = ai.mask_private(raw, user='ayse', computer='OFIS-PC')
    for leak in ('ayse', 'OFIS-PC', 'ornek@', 'AA:BB', 'PF3ABC12', '8.8.8.8', 'CCCCCCCC', '123456789'):
        assert leak not in m, (leak, m)
    assert '192.168.1.50' in m and '100.101.2.3' in m and '<kullanıcı>' in m and '<bilgisayar>' in m and '<genel IP>' in m, m
    doc = ai.build_document([('A', 'x' * 70000), ('B', '')], mask=False)
    assert len(doc) <= ai.MAX_DOCUMENT and '=== B' not in doc
    # baglam metinleri
    assert 'chrome' in ai.procs_context([{'name': 'chrome', 'cpu': 3, 'mem': 1048576 * 50}]) and ai.procs_context([]) == ''
    svc = ai.services_context([{'name': 'Spooler', 'state': 'Running', 'start': 'Auto', 'path': 'C:\\Windows\\System32\\spoolsv.exe'},
                               {'name': 'Ornek', 'state': 'Stopped', 'start': 'Auto', 'path': 'C:\\Program Files\\O\\o.exe'}])
    assert 'Ornek' in svc and 'Spooler |' not in svc and 'toplam 2' in svc, svc
    assert 'devre dışı' in ai.startup_context([{'name': 'X', 'enabled': False, 'scope': 'hkcu-run', 'command': 'x.exe'}])
    assert ai.log_context('a' * 20000).startswith('İŞLEM GÜNLÜĞÜ') and len(ai.log_context('a' * 20000)) < 12100
    # sifreli saklama + AI Editor'den alma
    st = ai.store_config({}, 'https://agfo.example', tok)
    assert tok not in json.dumps(st) and ai.load_config(st)['token'] == tok and ai.load_config({})['url'] == ''
    with tempfile.TemporaryDirectory() as d:
        pth = pathlib.Path(d) / 'settings.json'
        pth.write_text(json.dumps({'manager_url': 'https://agfocert.com', 'manager_token': ai.protect(tok, ai.EDITOR_ENTROPY)}), encoding='utf-8')
        assert ai.import_ai_editor(pth) == {'url': 'https://agfocert.com', 'token': tok, 'user': '', 'password': ''}
        pth.write_text(json.dumps({'manager_url': 'https://agfocert.com'}), encoding='utf-8')
        assert ai.import_ai_editor(pth) == {} and ai.import_ai_editor(pathlib.Path(d) / 'yok.json') == {}
    assert ai.TOKEN_RX.match(tok) and not ai.TOKEN_RX.match('agfoed.x')
    # DPAPI entropisi AI Editor ile ayni olmali (ayni kullanici anahtari cozebilsin)
    ed = (ROOT.parent / 'ai-editor' / 'src' / 'agfo_secrets.py')
    if ed.is_file():
        assert "ENTROPY = b'AGFO-AI-Editor/1'" in ed.read_text(encoding='utf-8')
    src = app_source()
    assert "('AI asistan', self._tab_ai)" in src and 'AiPage' in src and "ai_ask_about('servisler'" in src


@test
def ai_actions():
    """4.3.1: AI onerileri — AGFO_ACTIONS satiri ayrilir, beyaz liste, gercek kayitlarla dogrulama, kritik koruma."""
    import care_ai as ai
    txt = ('Öneriler:\n- Steam kapatılabilir.\n\nAGFO_ACTIONS: [{"type":"startup_disable","name":"Steam","risk":"Güvenli","why":"oyun"},'
           '{"type":"format_disk","name":"C:","risk":"riskli"},{"type":"startup_disable","name":"steam"},{"type":"service_stop","name":"RpcSs"},'
           '{"type":"service_disabled","name":"Ornek Updater","risk":"dikkat"},{"type":"process_end","name":"chrome.exe"},'
           '{"type":"process_end","name":"lsass"},{"type":"open_page","name":"nvidia"},{"type":"open_settings","name":"ms-settings:display-advanced"},'
           '{"type":"open_settings","name":"cmd.exe /c del"},{"type":"startup_enable","name":"Eski"}]')
    body, acts = ai.parse_actions(txt)
    assert body == 'Öneriler:\n- Steam kapatılabilir.' and 'AGFO_ACTIONS' not in body
    assert [a['type'] for a in acts].count('startup_disable') == 1 and not any(a['type'] == 'format_disk' for a in acts) and acts[0]['risk'] == 'güvenli'
    assert ai.parse_actions('x\n```json\nAGFO_ACTIONS: []\n```')[1] == [] and ai.parse_actions('metin\nAGFO_ACTIONS: [{"type":')[0] == 'metin'
    assert ai.parse_actions('düz metin') == ('düz metin', [])
    st = [{'name': 'Steam', 'scope': 'hkcu-run', 'enabled': True}, {'name': 'Eski.lnk', 'scope': 'common-folder', 'enabled': False}]
    sv = [{'name': 'RpcSs', 'display': 'RPC', 'state': 'Running', 'start': 'Auto'},
          {'name': 'OrnekUpd', 'display': 'Ornek Updater', 'state': 'Stopped', 'start': 'Auto'}]
    pc = [{'pid': 10, 'name': 'chrome', 'session': 1, 'path': 'C:\\c.exe'}, {'pid': 11, 'name': 'chrome', 'session': 1, 'path': 'C:\\c.exe'},
          {'pid': 700, 'name': 'lsass', 'session': 0}]
    v = {(a['type'], a['name']): a for a in ai.validate_actions(acts, st, sv, pc, ['NVIDIA', 'Temizlik'])}
    assert v[('startup_disable', 'Steam')]['ok'] and v[('startup_disable', 'Steam')]['targets'] == [st[0]]
    assert not v[('service_stop', 'RpcSs')]['ok'] and 'gerekli' in v[('service_stop', 'RpcSs')]['note']
    sd = v[('service_disabled', 'Ornek Updater')]
    assert sd['ok'] and sd['targets'][0]['name'] == 'OrnekUpd'
    assert v[('process_end', 'chrome.exe')]['ok'] and len(v[('process_end', 'chrome.exe')]['targets']) == 2
    assert not v[('process_end', 'lsass')]['ok']
    assert v[('open_page', 'nvidia')]['targets'] == ['NVIDIA'] and v[('open_settings', 'ms-settings:display-advanced')]['ok']
    assert not v[('open_settings', 'cmd.exe /c del')]['ok']
    en = v[('startup_enable', 'Eski')]
    assert en['ok'] and en['targets'] == [st[1]] and 'UAC' in en['note']
    assert ai.needed_lists(acts) == ['procs', 'services', 'startup']
    sent = []
    cl = ai.ManagerClient('https://agfo.example', 'agfoed.5.abcd1234.' + 'B' * 40, sleep=lambda s: None,
                          request=lambda u, m='GET', h=None, p=None, t=0: sent.append(p) or (200, json.dumps({'text': txt}).encode(), {}))
    r = cl.chat([{'role': 'user', 'content': 'x'}])
    assert 'AGFO_ACTIONS' in sent[0]['instruction'] and len(sent[0]['instruction']) < 4000 and '<' not in sent[0]['instruction']
    assert len(r['actions']) == len(acts) and 'AGFO_ACTIONS' not in r['text']
    cl.chat([{'role': 'user', 'content': 'x'}], actions=False)
    assert 'AGFO_ACTIONS' not in sent[1]['instruction']


sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from net_fixture import NET_SCAN  # noqa: E402


@test
def netopt_analysis():
    """4.4: internet hizi taramasi — DNS olcerek, *SpeedDuplex otomatik, DO paylasimi, ping, WU hizmeti onerilmez."""
    import care_netopt as no
    f = {x['id']: x for x in no.analyze(NET_SCAN, startups=[{'enabled': True}] * 12 + [{'enabled': False}])}
    d = f['dns']
    assert d['action']['kind'] == 'dns' and d['action']['servers'] == ['1.1.1.1', '1.0.0.1'] and d['risk'] == 'güvenli' and d['checked']
    assert [a['alias'] for a in d['action']['adapters']] == ['Ethernet'] and '29 ms daha hızlı' in d['advice'] and 'Modem' in d['current']
    n = f['nic-Ethernet']
    assert n['action'] == {'kind': 'nic', 'alias': 'Ethernet', 'value': '0', 'old': '4'} and n['risk'] == 'dikkat' and not n['checked']
    assert f['do']['action'] == {'kind': 'do'} and f['do']['checked'] and 'mod 3' in f['do']['current']
    assert f['ping-internet']['risk'] == 'bilgi' and f['ping-gateway']['risk'] == 'tamam'
    assert f['startup']['current'] == '12 etkin / 13' and f['startup']['action'] == {'kind': 'page', 'page': 'Başlangıç'}
    assert 'msedge (22)' in f['procs']['current'] and f['wu']['action']['kind'] == 'settings' and 'önerilmez' in f['wu']['advice']
    assert 'wifi' not in f                                                          # kablolu: Wi-Fi notu yok
    # DNS: fark kucukse degistirme; Tailscale DNS'ine dokunma; yerel filtre DNS'i -> dikkat
    close = [dict(r, median=15.0) if r.get('server') == '192.168.1.1' else r for r in NET_SCAN]
    assert no.dns_finding(close)['action'] is None and 'yeterince hızlı' in no.dns_finding(close)['advice']
    ts = [dict(r, dns_current=['100.100.100.100']) if r.get('alias') == 'Ethernet' else r for r in NET_SCAN]
    assert no.dns_finding(ts)['action'] is None and 'Tailscale' in no.dns_finding(ts)['current']
    ph = [dict(r, dns_current=['192.168.1.5']) if r.get('alias') == 'Ethernet' else (dict(r, server='192.168.1.5') if r.get('server') == '192.168.1.1' else r) for r in NET_SCAN]
    assert no.dns_finding(ph)['risk'] == 'dikkat' and 'Pi-hole' in no.dns_finding(ph)['advice']
    best = [dict(r, dns_current=['1.1.1.1']) if r.get('alias') == 'Ethernet' else r for r in NET_SCAN]
    assert no.dns_finding(best)['action'] is None and 'Zaten en hızlı' in no.dns_finding(best)['advice']
    # baglanti hizi otomatikse yalniz kablo uyarisi (kart 1G destekli, baglanti 100M)
    auto = [dict(r, speed_duplex=dict(r['speed_duplex'], value='0', display='Auto Negotiation')) if r.get('alias') == 'Ethernet' else r for r in NET_SCAN]
    assert [x['id'] for x in no.nic_findings(auto)] == ['link-Ethernet'] and no.nic_findings(auto)[0]['action'] is None
    # DO modlari
    assert no.do_finding([{'type': 'net-do', 'policy': 0, 'settings': 3}])['action'] is None
    assert no.do_finding([{'type': 'net-do'}])['checked'] is False and no.do_mode({})[0] == 1
    # Wi-Fi zayif sinyal
    wifi = [{'type': 'net-adapter', 'alias': 'Wi-Fi', 'kind': 'wifi', 'virtual': False, 'dns_current': []}, {'type': 'net-wifi', 'signal': 41, 'radio': '802.11ac'}]
    assert 'zayıf' in no.wifi_finding(wifi)['advice']
    bs = no.bench_servers([{'dns_current': ['192.168.1.1', '100.100.100.100', '1.1.1.1']}])
    assert bs[:4] == ['1.1.1.1', '8.8.8.8', '9.9.9.9', '94.140.14.14'] and bs[-1] == '192.168.1.1' and len(bs) == 11 and '100.100.100.100' not in bs
    assert {'1.1.1.2', '9.9.9.10', '208.67.222.222', '76.76.2.0', '185.228.168.9', '86.54.11.100'} <= set(bs) and len(set(bs)) == len(bs)
    import care_tweaks as tw
    assert all(tw.valid_ipv4_list(' '.join(p[2])) == p[2] for p in tw.DNS_PRESETS if p[2]) and len({p[0] for p in tw.DNS_PRESETS}) == len(tw.DNS_PRESETS)
    rk = no.dns_ranking(NET_SCAN); bm = rk[0]['median']
    assert [no.verdict(p_, bm) for p_ in rk] == ['en iyi grup', 'çok iyi', 'iyi', 'erişilemiyor / güvenilmez']
    assert [p['server'] for p in no.dns_ranking(NET_SCAN)][:3] == ['1.1.1.1', '8.8.8.8', '192.168.1.1']
    ps1 = (ROOT / 'care_tasks.ps1').read_text(encoding='utf-8')
    for act in ('net-scan', 'nic-speed-set', 'dns-bench'):
        assert "'%s'" % act in ps1.split(')][string]$Action')[0] and ("\n '%s' {" % act) in ps1, act
    assert 'RequireAdmin' in ps1.split("'nic-speed-set' {")[1].split("\n '")[0]
    src = app_source()
    assert "('İnternet hızı', self._tab_netspeed)" in src and "('DNS yönetimi', self._tab_dns)" in src


from amd_fixture import AMD_DIAG, AMD_FIXED  # noqa: E402


@test
def amd_diagnosis():
    """4.5: AMD surucu tanisi — hata kodu 43, cokmeler (4101 / LiveKernelEvent 141), eski paketler, HP notu, DDU -cleanamd."""
    import datetime as _dt
    import care_amd as ca
    f = ca.analyze(AMD_DIAG, today=_dt.date(2026, 12, 1))
    titles = {t: (sev, d) for sev, t, d in f}
    assert titles['Aygıt hatası: kod 43'][0] == 'sorun' and 'durdurdu' in titles['Aygıt hatası: kod 43'][1]
    assert sum(1 for _s, t, _d in f if t.startswith('Aygıt hatası')) == 1            # ayni aygit iki kez sayilmaz
    cr = titles['Son 14 günde sürücü çökmesi']
    assert cr[0] == 'sorun' and '4 kez' in cr[1] and 'LiveKernelEvent 141' in cr[1] and '1abc' not in cr[1]
    assert titles['Sürücü eski (2022-03-01)'][0] == 'dikkat' and titles['Depoda 3 AMD sürücü paketi'][0] == 'dikkat'
    assert 'HP dizüstü' in titles and 'Windows Update sürücüyü değiştirebilir' in titles and 'AMD yazılımı çöküyor' in titles
    assert 'Belirgin sorun bulunmadı' not in titles
    ok = dict(AMD_DIAG, gpus=[dict(AMD_DIAG['gpus'][0], err=0, date='2026-10-01')], devices=[], tdr=0, driver_events=0, live_kernel={}, app_crashes=0,
              packages=AMD_DIAG['packages'][:1], maker='LENOVO', all_packages=[], updaters=[])
    f2 = ca.analyze(ok, today=_dt.date(2026, 12, 1))
    assert f2[0][0] == 'tamam' and not [x for x in f2 if x[0] in ('sorun', 'dikkat')], f2
    basic = dict(ok, gpus=[dict(ok['gpus'][0], name='Microsoft Basic Display Adapter', inf='display.inf')])
    assert any(t == 'AMD sürücüsü yüklü değil' for _s, t, _d in ca.analyze(basic, today=_dt.date(2026, 12, 1)))
    assert ca.analyze({'gpus': [{'name': 'Intel UHD', 'amd': False}], 'devices': []})[0][1] == 'AMD ekran kartı bulunamadı'
    assert ca.ddu_cmd('d.exe') == ['d.exe', '-silent', '-cleanamd', '-nosafemodemsg', '-createsystemrestorepoint', '-restart']
    assert ca.summary(AMD_DIAG).startswith('AMD Radeon(TM) Graphics · sürücü 30.0.13025.1000')
    ps1 = (ROOT / 'care_tasks.ps1').read_text(encoding='utf-8')
    head = ps1.split(')][string]$Action')[0]
    for act in ('amd-diag', 'amd-backup', 'amd-remove-packages', 'amd-restore', 'hpia-drivers'):
        assert "'%s'" % act in head and ("\n '%s' {" % act) in ps1, act
    for act in ('amd-backup', 'amd-remove-packages', 'amd-restore', 'hpia-drivers'):
        assert 'RequireAdmin' in ps1.split("\n '%s' {" % act)[1].split("\n '")[0], act
    assert "pnputil.exe /delete-driver $x.inf /uninstall /force" in ps1 and "/export-driver $x.inf" in ps1
    import care_tweaks as tw
    it = tw.item_by_id()['tweak-wu-no-drivers']
    assert it['reg'][0]['name'] == 'ExcludeWUDriversInQualityUpdate' and it['reg'][0]['off'] is None and 'tweak-disable-mpo' in tw.item_by_id()
    assert "('AMD', self._tab_amd)" in app_source()


@test
def driverstore_and_amd_verify():
    """4.5.1: surucu deposu analizi (yerine baskasi gecmis HP paketi + yardimci bilesenleri), AMD dogrulamasi, guncelleyici uyarilari."""
    import care_dstore as ds
    import care_amd as ca
    a = {d['inf']: d for d in ds.analyze(AMD_DIAG['all_packages'])}
    assert a['oem90.inf']['state'] == 'kullanımda' and not a['oem90.inf']['candidate']
    assert a['oem91.inf']['state'] == 'aynı sürüm kullanımda' and a['oem92.inf']['state'] == 'aynı sürüm kullanımda'
    for i in ('oem16.inf', 'oem31.inf', 'oem56.inf', 'oem61.inf'):
        assert a[i]['candidate'] and a[i]['state'].startswith('eski sürüm (yerine 31.0.21924.61'), (i, a[i]['state'])
    st = ds.stale_sets(AMD_DIAG['all_packages'], 'amd')
    assert len(st) == 1 and st[0]['version'] == '31.0.21923.3003' and sorted(st[0]['infs']) == ['oem16.inf', 'oem31.inf', 'oem56.inf', 'oem61.inf']
    assert ds.stale_sets(AMD_DIAG['all_packages'], 'intel') == []
    # genel: ilgisiz saglayicinin kullanilmayan paketi aday degil; ayni sinifta yeni surum kullanimdaysa eski surum aday; yinelenen
    gen = [{'inf': 'oem1.inf', 'provider': 'Intel Corporation', 'cls': 'Net', 'version': '23.10.0.8', 'used_by': ['Wi-Fi']},
           {'inf': 'oem2.inf', 'provider': 'Intel', 'cls': 'Net', 'version': '22.250.1.2', 'used_by': []},
           {'inf': 'oem3.inf', 'provider': 'Realtek', 'cls': 'MEDIA', 'version': '6.0.9', 'used_by': []},
           {'inf': 'oem4.inf', 'provider': 'Logitech', 'cls': 'HIDClass', 'version': '1.0', 'catalog': 'l.cat', 'used_by': []},
           {'inf': 'oem5.inf', 'provider': 'Logitech', 'cls': 'HIDClass', 'version': '1.0', 'catalog': 'l.cat', 'used_by': []},
           {'inf': 'setupapi.inf', 'provider': 'x'}]
    g = {d['inf']: d for d in ds.analyze(gen)}
    assert set(g) == {'oem1.inf', 'oem2.inf', 'oem3.inf', 'oem4.inf', 'oem5.inf'}
    assert g['oem2.inf']['candidate'] and not g['oem3.inf']['candidate'] and 'takılı değil' in g['oem3.inf']['state']
    assert not g['oem4.inf']['candidate'] and g['oem5.inf']['candidate'] and 'oem4.inf' in g['oem5.inf']['state']
    assert ds.provider_key('Advanced Micro Devices, Inc.') == ds.provider_key('ATI Technologies Inc.') == 'amd'
    assert ds.updater_notes([{'name': 'HP Support Assistant'}, {'name': 'HPSupportAssistant'}, {'name': 'NVIDIA App'}])[0][1].startswith('HP Support')
    assert len(ds.updater_notes([{'name': 'HP Support Assistant'}, {'name': 'HP Image Assistant'}])) == 1
    # AMD tanisi: eski paket ve guncelleyici bulgulari
    f = {t: (sv, d) for sv, t, d in ca.analyze(AMD_DIAG)}
    assert 'oem16.inf' in f['Kullanılmayan eski AMD paketleri'][1] and 'Sürücü değiştirebilecek güncelleyici: HP Support Assistant' in f
    # dogrulama: duzeltmeden once sorunlu, sonra (since) temiz
    v0 = {t: ok for ok, t, _d in ca.verify(AMD_DIAG, since='2026-11-01 00:00')}
    assert v0['Hata kodu 0'] is False and v0['Yeni WATCHDOG dökümü yok'] is False and v0['Yeni ekran kartı çekirdek olayı yok (141 / 117 / 1b0)'] is False
    v1 = ca.verify(AMD_FIXED, since='2026-12-01 12:00')
    assert all(ok for ok, _t, _d in v1), v1
    assert ca.verify(dict(AMD_FIXED, kernel_drivers=[{'name': 'amdwddmg', 'state': 'Stopped'}]), '2026-12-01 12:00')[2][0] is False
    assert ca.LIVE_KERNEL['1b0']
    ps1 = (ROOT / 'care_tasks.ps1').read_text(encoding='utf-8')
    dsd = ps1.split("\n 'driverstore-delete' {")[1].split("\n '")[0]
    assert 'RequireAdmin' in dsd and 'pnputil.exe /delete-driver $inf 2>&1' in dsd and '$inf /force' not in dsd and '$inf /uninstall' not in dsd
    assert "\n 'driverstore-list' {" in ps1 and "'driverstore-export'" in ps1.split(')][string]$Action')[0]
    assert "('Sürücü deposu', self._tab_dstore)" in app_source()


VIVE_QUERY_OUT = """ViVeTool v0.3.4 - Windows feature configuration tool

[41415841] (StartMenuRecommendedSectionToggle)
Priority        : User (8)
State           : Enabled (2)
Type            : Override (0)

[39809531]
Priority        : Service (4)
State           : Disabled (1)
Type            : Experiment (1)
Variant         : 3
"""


@test
def vive_tool():
    """4.6: ViVeTool — sabit surum + SHA-256, komut kurucular (ID dogrulama), /query ayristirma, sozluk arama, guvenli kurulum."""
    import hashlib, zipfile, io
    import care_vive as vv
    assert vv.VERSION == '0.3.4' and all(len(sha) == 64 for _u, sha in vv.ASSETS.values())
    assert all(u.startswith('https://github.com/thebookisclosed/ViVe/releases/download/v0.3.4/') for u, _s in vv.ASSETS.values())
    assert vv.clean_ids('41415841, 39809531;x 0 41415841 99999999999') == ['41415841', '39809531']
    assert vv.cmd('V.exe', 'enable', '41415841,39809531') == ['V.exe', '/enable', '/id:41415841,39809531']
    assert vv.cmd('V.exe', 'enable', ['1'], variant='3') == ['V.exe', '/enable', '/id:1', '/variant:3']
    assert vv.cmd('V.exe', 'disable', '7') == ['V.exe', '/disable', '/id:7'] and vv.cmd('V.exe', 'reset', '7') == ['V.exe', '/reset', '/id:7']
    assert vv.cmd('V.exe', 'import', filename='b.bin', replace=True) == ['V.exe', '/import', '/filename:b.bin', '/replace']
    assert vv.cmd('V.exe', 'export', filename='b.bin') == ['V.exe', '/export', '/filename:b.bin'] and vv.cmd('V.exe', 'fullreset') == ['V.exe', '/fullreset']
    for bad in (lambda: vv.cmd('V.exe', 'enable', 'abc'), lambda: vv.cmd('V.exe', 'enable', '1', variant='99'), lambda: vv.cmd('V.exe', 'format')):
        try:
            bad(); raise AssertionError('hata bekleniyordu')
        except ValueError:
            pass
    q = vv.parse_query(VIVE_QUERY_OUT.splitlines())
    assert q == [{'id': '41415841', 'name': 'StartMenuRecommendedSectionToggle', 'priority': 'User', 'state': 'Enabled', 'type': 'Override', 'variant': '0'},
                 {'id': '39809531', 'name': '', 'priority': 'Service', 'state': 'Disabled', 'type': 'Experiment', 'variant': '3'}], q
    assert vv.is_user_override(q[0]) and not vv.is_user_override(q[1]) and vv.state_tr('Enabled') == 'açık'
    with tempfile.TemporaryDirectory() as d:
        pf = pathlib.Path(d) / 'FeatureDictionary.pfs'
        pf.write_text('Servicing_SearchIconOnTabSwitch_56246293,56246293\nStartMenuRecommendedSectionToggle,41415841\nbozuk satir\nFileExplorerTabs,39145991\n', encoding='utf-8')
        dic = vv.load_dictionary(pf)
        assert len(dic) == 3 and vv.search(dic, 'start menu') == vv.search(dic, 'startmenu') == [('StartMenuRecommendedSectionToggle', '41415841')]
        assert vv.search(dic, '39145991') == [('FileExplorerTabs', '39145991')] and len(vv.search(dic, '')) == 3 and vv.search(dic, '', limit=1)[0][0] < 'S'
        # kurulum: SHA-256 dogrulanir, zip guvenli acilir
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('ViVeTool.exe', b'MZ'); z.writestr('FeatureDictionary.pfs', 'A,1\n'); z.writestr('Albacore.ViVe.dll', b'x')
        data = buf.getvalue()
        old = dict(vv.ASSETS)
        vv.ASSETS['x64'] = ('https://github.com/x/y.zip', hashlib.sha256(data).hexdigest())
        vv.ASSETS['arm64'] = vv.ASSETS['x64']

        class FakeCore:
            safe_extract = staticmethod(c.safe_extract)

            @staticmethod
            def download(url, dest, allowed, progress=None, should_stop=None, sha256=None, max_bytes=None):
                assert c.host_allowed(url, allowed) and sha256 == hashlib.sha256(data).hexdigest()
                pathlib.Path(dest).parent.mkdir(parents=True, exist_ok=True); pathlib.Path(dest).write_bytes(data)
        try:
            exe = vv.install(d, FakeCore)
            assert pathlib.Path(exe).name == 'ViVeTool.exe' and vv.find_exe(d) is not None and (pathlib.Path(exe).parent / 'FeatureDictionary.pfs').is_file()
            assert not list((pathlib.Path(d) / 'tools').glob('*.zip'))
        finally:
            vv.ASSETS.clear(); vv.ASSETS.update(old)
    ps1 = (ROOT / 'care_tasks.ps1').read_text(encoding='utf-8')
    vr = ps1.split("\n 'vive-run' {")[1].split("\n '")[0]
    assert 'RequireAdmin' in vr and "tools\\vivetool" in vr and "'ViVeTool.exe'" in vr and 'Izin verilmeyen komut' in vr
    assert "('Windows özellikleri', self._tab_vive)" in app_source()

@test
def vive_names_areas_notes():
    import care_vive as vv, tempfile as _tf, pathlib as _pl
    assert vv.humanize('StartMenuRecommendedSectionToggle') == 'Start Menu Recommended Section Toggle'
    assert vv.humanize('Feature_Servicing_Win11') == 'Feature Servicing Win 11'
    assert vv.area('TaskbarEndTask') == 'Görev çubuğu' and vv.area('StartMenuX') == 'Başlat menüsü'
    assert vv.area('RestartManager') == '' and vv.area('StartupBoost') == '' and vv.area('AiAction') == 'Copilot / AI'
    q = vv.ai_question([('39145991', 'FileExplorerTabs')] * 50)
    assert q.count('39145991 |') == vv.AI_LIMIT and 'uydurma' in q
    got = vv.parse_ai_notes('39145991 | Sekmeler | önerim: güvenli\n- **42592269** : Görevi sonlandır\n11111111 | istenmedi\nmetin', ['39145991', '42592269'])
    assert got == {'39145991': 'Sekmeler · önerim: güvenli', '42592269': 'Görevi sonlandır'}, got
    d = _pl.Path(_tf.mkdtemp())
    assert vv.load_notes(d) == {}
    vv.save_notes(d, {'39145991': 'x', 'kötü': 'y'})
    assert vv.load_notes(d) == {'39145991': 'x'}
    (d / vv.NOTES_FILE).write_text('{bozuk', encoding='utf-8')
    assert vv.load_notes(d) == {}


@test
def nvlog_guard():
    """4.7: NVIDIA nvlog yazma bekcisi — sorunlu surum, hiz esikleri, durum etiketi, bekci gunlugu; PS eylemleri ve yetki modeli; bekci betigi."""
    import care_nvlog as nl
    assert nl.rate_text(30720) == '30.0 GB/saat' and nl.rate_text(450.4) == '450 MB/saat' and nl.rate_text(2.5) == '2.5 MB/saat' and nl.rate_text(None) == '-'
    assert nl.size_text(3 << 30) == '3.0 GB' and nl.size_text(0) == '0'
    assert nl.driver_note('621.24') == 'sorunlu sürüm' and nl.driver_note('621.35').startswith('hotfix') and nl.driver_note('621.01') == ''
    assert nl.analyze({'service': {'exists': False}})[0][1] == 'NVIDIA Display Container servisi yok'
    hot = {'service': {'exists': True, 'status': 'Running'}, 'seconds': 15, 'rate_mb_h': 30000.0, 'readable': True,
           'file': {'exists': True, 'size': 2 << 30, 'mtime': '2026-12-05 09:00:00'}, 'blocked': False, 'guard': {'installed': False}, 'log': []}
    f = nl.analyze(hot, '621.24')
    assert f[0][0] == 'sorun' and f[0][1].startswith('Sürücü 621.24') and any(lv == 'sorun' and 'çok yazıyor' in t for lv, t, _d in f), f
    assert nl.state(hot, '621.24') == ('Çok yazıyor: 29.3 GB/saat', 'warn')
    ok = dict(hot, rate_mb_h=0.0, blocked=True, guard={'installed': True, 'enabled': True, 'threshold': 500, 'last_run': '2026-12-05 09:30'})
    assert nl.state(ok, '621.24') == ('Engelli · bekçi açık', 'ok')
    assert any(t == 'Bekçi: çalışıyor' for _l, t, _d in nl.analyze(ok)) and any(t.startswith('Yazma normal') for _l, t, _d in nl.analyze(ok))
    assert nl.analyze(dict(hot, rate_mb_h=None, readable=False))[0][1] == 'Yazma hızı okunamadı'
    rows = nl.guard_log_rows([{'t': '2026-12-05 08:00', 'ev': 'measure', 'mbh': 3.1}, {'t': '2026-12-05 08:30', 'ev': 'reapply', 'mbh': 28000}, 'bozuk'])
    assert rows[0][1] == 'engel yeniden uygulandı' and rows[0][2] == '27.3 GB/saat' and rows[1] == ('2026-12-05 08:00', 'ölçüm', '3.1 MB/saat'), rows
    hidden = dict(hot, guard={'installed': True, 'enabled': True, 'threshold': 0, 'last_run': ''}, log=[{'t': '2026-12-05 09:32', 'ev': 'measure', 'mbh': 21.0, 'th': 500}])
    assert any(d == 'Eşik 500 MB/saat · son çalışma 2026-12-05 09:32' for _l, t, d in nl.analyze(hidden) if t == 'Bekçi: çalışıyor')   # 4.7.1
    assert "$o['th'] = $ThresholdMBh" in (ROOT / 'nvlog_guard.ps1').read_text(encoding='utf-8')
    ps1 = (ROOT / 'care_tasks.ps1').read_text(encoding='utf-8')
    head = ps1.split(')][string]$Action')[0]
    app = app_source()
    acts = ('nvlog-status', 'nvlog-block', 'nvlog-unblock', 'nvlog-guard-on', 'nvlog-guard-off')
    adm = app.split('ADMIN_ACTIONS = ')[1].split('\n')[0]
    for act in acts:
        assert "'%s'" % act in head and ("\n '%s' {" % act) in ps1, act
        assert "'%s'" % act in app.split('INTERNAL_PS_ACTIONS = ')[1].split('\n')[0], act
        body = ps1.split("\n '%s' {" % act)[1].split("\n '")[0]
        assert (('RequireAdmin' in body) == (act != 'nvlog-status')) and (("'%s'" % act in adm) == (act != 'nvlog-status')), act
    assert '[int]$Seconds = 15' in ps1 and '[int]$ThresholdMBh = 500' in ps1
    assert r"Services\NVDisplay.ContainerLocalSystem\Parameters\LocalSystem\_nvtopps" in ps1 and "'nvlog.nvlgstg*'" in ps1
    on = ps1.split("\n 'nvlog-guard-on' {")[1].split("\n '")[0]
    assert "'*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)RX'" in on and '/inheritance:r' in on   # kullanici betigi degistiremez
    assert "-UserId 'SYSTEM'" in on and 'RepetitionInterval (New-TimeSpan -Minutes 30)' in on and "Delay='PT3M'" in on
    g = (ROOT / 'nvlog_guard.ps1').read_text(encoding='utf-8')
    assert 'param([int]$ThresholdMBh = 500' in g and 'DisableLoad -PropertyType DWord -Value 1' in g and "'reapply'" in g and 'Win32_PerfRawData_PerfProc_Process' in g
    assert all(ord(ch) < 128 for ch in g), 'bekci betigi ASCII olmali'
    assert 'NVIDIA nvlog Guard' in (ROOT / 'Kaldir.cmd').read_text(encoding='utf-8')
    src = (ROOT / 'sc_vendor.py').read_text(encoding='utf-8')
    assert 'self._nvlog_build(f)' in src and "ps_cmd('nvlog-status'" in src


print('PASS core: %d test (%s)' % (len(PASSED), ', '.join(PASSED)))
