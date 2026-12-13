"""GUI testi (Xvfb): sol menu, sayfa gecisleri, tum renk temalarinin canli uygulanmasi, Dosya duzeni analiz/tasima/geri alma.
Kullanim: xvfb-run -a python tests/test_gui_nav.py <agfo-care klasoru> [classic|modern] [ekran-goruntusu-klasoru]
modern: ttkbootstrap kuruluysa onu kullanir; classic: ayarla kapatir."""
import json
import os
import pathlib
import sys
import tempfile
import time

ROOT = pathlib.Path(sys.argv[1]).resolve()
MODE = sys.argv[2] if len(sys.argv) > 2 else 'classic'
SHOTS = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else None
TMP = pathlib.Path(tempfile.mkdtemp())
os.environ['LOCALAPPDATA'] = str(TMP / 'lad')
os.environ['APPDATA'] = str(TMP / 'ad')
setdir = TMP / 'lad' / 'AGFO' / 'SystemCare'
setdir.mkdir(parents=True)
(setdir / 'settings.json').write_text(json.dumps({'auto_update_check': False, 'modern_ui': MODE == 'modern', 'last_page': 'İnce ayarlar'}), encoding='utf-8')
sys.path.insert(0, str(ROOT))
import importlib.machinery, importlib.util  # noqa: E402
loader = importlib.machinery.SourceFileLoader('care_app', str(ROOT / 'app.pyw'))
spec = importlib.util.spec_from_loader('care_app', loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)
import care_theme as theme  # noqa: E402

RESULTS = []


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else ' - %s' % (detail,)), flush=True)


import care_icons as icons  # noqa: E402
import struct, zlib  # noqa: E402


def make_png(n=64, rgb=(200, 40, 40)):
    raw = b''.join(b'\x00' + bytes(rgb) * n for _ in range(n))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', n, n, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


FAKE_OK = {'Google.Chrome', 'Mozilla.Firefox', '7zip.7zip', 'VideoLAN.VLC'}


def fake_fetch(app, cdir, get=None):
    if app['id'] in FAKE_OK:
        large, small = icons.paths(cdir, app['id'])
        return icons.save_icon(make_png(), large, small), 'sahte'
    return False, 'sahte: yok'


icons.fetch_icon = fake_fetch
m.icons.fetch_icon = fake_fetch
m.messagebox.askyesno = lambda *a, **k: True
m.messagebox.showinfo = lambda *a, **k: None
m.messagebox.showwarning = lambda *a, **k: None
m.messagebox.showerror = lambda *a, **k: print('showerror', a)
app = m.App()
app.geometry('1280x860+0+0')


def pump(sec=0.3):
    t0 = time.time()
    while time.time() - t0 < sec:
        app.update()
        time.sleep(0.02)


def idle(timeout=30):
    t0 = time.time()
    while time.time() - t0 < timeout:
        pump(0.1)
        if not app.busy:
            return True
    return False


def shot(name):
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        pump(0.4)
        os.system('import -window root -crop %dx%d+%d+%d %s' % (app.winfo_width(), app.winfo_height(), app.winfo_rootx(), app.winfo_rooty(),
                                                              SHOTS / ('%s-%s.png' % (MODE, name))))


pump(1.0)
idle()
check('mode', (m.TB is not None) == (MODE == 'modern'), m.TB_STATE)
titles = [p['title'] for p in app.tabs.pages]
check('nav.pages', titles == ['Genel bakış', 'Motorlar', 'Temizlik', 'Bloatware', 'Dosya düzeni', 'Çift dosyalar', 'İnce ayarlar', 'Windows özellikleri', 'Çalışan uygulamalar', 'Servisler', 'Başlangıç', 'Güç ve performans', 'Bakım ve sağlık', 'Zamanlanmış bakım', 'Programlar',
                              'Uygulama güncellemeleri', 'Uygulama kur', 'İnternet hızı', 'DNS yönetimi', 'VPN', 'Ağ tarayıcı', 'Ağ testleri', 'SSH sunucularım', 'SSH oturumları',
                              'Sistem özeti', 'Aygıt yöneticisi', 'Disk sağlığı', 'Sürücüler', 'Sürücü deposu', 'Üretici desteği', 'NVIDIA', 'AMD', 'Aygıt temizliği', 'Kol / Gamepad'], titles)
check('nav.last_page', app.tabs.tab(app.tabs.current, 'text') == 'İnce ayarlar', app.tabs.current)
seen = []
app.tabs.bind('<<NotebookTabChanged>>', lambda _e: seen.append(app.tabs.current), add='+')
for i in range(len(titles)):
    app.tabs.select(i)
    pump(0.05)
    check('nav.select.%d' % i, app.tabs.pages[i]['frame'].winfo_ismapped() and sum(p['frame'].winfo_ismapped() for p in app.tabs.pages) == 1)
check('nav.events', len(seen) >= len(titles) - 1, seen)
check('nav.compat', app.tabs.nametowidget(app.tabs.select()) is app.tabs.pages[app.tabs.current]['frame'] and app.tabs.tab(app.tabs.index('Dosya düzeni'), 'text') == 'Dosya düzeni')
idle()
app.tabs.select('İnce ayarlar')
shot('ince-ayarlar-agfo-gece')

for key in theme.theme_keys()[1:] + [theme.DEFAULT]:
    app.theme_box.set(theme.theme_by_key(key)['label'])
    app.theme_box.event_generate('<<ComboboxSelected>>')
    pump(0.15)
    tok = theme.tokens(key)
    ok = (m.THEME_KEY == key and app.log.cget('bg').lower() == tok['LOG_BG'] and app.cget('bg').lower() == tok['BG']
          and app.tabs.pages[app.tabs.current]['lab'].cget('bg').lower() == tok['NAV_SEL']
          and app.tabs.pages[0]['lab'].cget('bg').lower() == tok['NAV_BG']
          and str(app.tw_tree.tree.tag_configure('st_new', 'foreground')).lower() == tok['OK_C'])
    check('theme.%s' % key, ok, (m.THEME_KEY, app.log.cget('bg'), tok['LOG_BG'], app.cget('bg'), tok['BG']))
    if key in ('agfo-acik', 'nord-dark', 'catppuccin-light'):
        shot('ince-ayarlar-' + key)
check('theme.saved', json.loads((setdir / 'settings.json').read_text(encoding='utf-8')).get('theme') == theme.DEFAULT)

# Dosya duzeni: gecici Masaustu / Belgeler
desk, docs = TMP / 'Desktop', TMP / 'Documents'
for d in (desk, docs):
    d.mkdir()
(desk / 'fatura_2026_ekim.pdf').write_bytes(b'%PDF-1.4 fatura')
(desk / 'tatil.jpg').write_bytes(b'\xff\xd8\xff')
(docs / 'BRCGS denetim raporu.docx').write_bytes(b'PK')
app.org_roots = {'Masaüstü': desk, 'Belgeler': docs}
app.tabs.select('Dosya düzeni')
app.org_scan()
check('org.scan_idle', idle())
names = sorted(it.path.name for it in app.org_items)
check('org.scan', names == ['BRCGS denetim raporu.docx', 'fatura_2026_ekim.pdf', 'tatil.jpg'], names)
check('org.rows', len(app.org_tree.get_children()) == 3)
shot('dosya-duzeni')
app.org_tree.selection_set([it.item_id for it in app.org_items if it.path.name == 'tatil.jpg'])
app.org_decide('Kabul', False)
app.org_move()
check('org.move_idle', idle())
moved = [it for it in app.org_items if it.decision == 'Taşındı']
check('org.moved', len(moved) == 1 and not (desk / 'tatil.jpg').exists() and moved[0].target(app.org_roots).exists(), [it.decision for it in app.org_items])
app.org_undo()
check('org.undo', idle() and (desk / 'tatil.jpg').exists() and app.org_items == [])
# Uygulama kur: buyuk simge gorunumu, logolar, secim esitlemesi
app.tabs.select('Uygulama kur')
pump(0.5)
check('inst.default_grid', app.inst_view.get() == 'grid' and app.inst_gridf.winfo_ismapped())
t0 = time.time()
while app.inst_icon_busy and time.time() - t0 < 30:
    pump(0.2)
pump(0.6)
import care_catalog as cc  # noqa: E402
check('inst.tiles', len(app.inst_tiles) == len(cc.INSTALL_APPS), len(app.inst_tiles))
check('inst.icons', set(app.inst_img_l) == FAKE_OK, sorted(app.inst_img_l))
idx = icons.load_index(app.inst_icon_dir)
check('inst.index', idx.get('Google.Chrome', {}).get('ok') is True and idx.get('Brave.Brave', {}).get('ok') is False
      and 'Microsoft.WindowsTerminal' not in idx)                                # sitesi olmayan denenmez
app._inst_toggle('Google.Chrome'); app._inst_toggle('Brave.Brave'); app._inst_toggle('Brave.Brave')
check('inst.toggle', app.inst_sel == {'Google.Chrome'} and app.inst_count.get() == '1 seçili', (app.inst_sel, app.inst_count.get()))
shot('uygulama-kur-grid')
app.inst_q.set('chrome'); pump(0.3)
check('inst.search_grid', set(app.inst_tiles) == {'Google.Chrome'}, sorted(app.inst_tiles))
app.inst_q.set(''); pump(0.2)
app.inst_view.set('list'); app._inst_switch_view(); pump(0.3)
check('inst.list_sync', [p['id'] for p in app.inst_tree.checked_payloads() if p] == ['Google.Chrome'])
check('inst.list_icon', str(app.inst_tree.tree.item('i:Google.Chrome', 'image')) not in ('', '()'))
app.inst_tree.set_checked('i:Mozilla.Firefox', True)
app.inst_view.set('grid'); app._inst_switch_view(); pump(0.3)
check('inst.grid_sync', app.inst_sel == {'Google.Chrome', 'Mozilla.Firefox'}, app.inst_sel)
app.theme_box.set('AGFO Açık'); app.theme_box.event_generate('<<ComboboxSelected>>'); pump(0.3)
tok = theme.tokens('agfo-acik')
check('inst.theme_tiles', app.inst_tiles['Google.Chrome']['tile'].cget('bg').lower() == tok['NAV_SEL']
      and app.inst_tiles['Brave.Brave']['tile'].cget('bg').lower() == tok['PANEL2'])
shot('uygulama-kur-grid-acik')
# Uygulama guncellemeleri: sessiz basarisiz -> pencereli deneme; farkli kurulum turu -> kaldirip yeniden kur
if os.name != 'nt':
    fw = TMP / 'winget'
    fw.write_text("""#!/bin/sh
case "$*" in
  *"upgrade --source"*)
    echo 'Name          Id                 Version  Available Source'
    echo '---------------------------------------------------------'
    echo 'Opera Stable  Opera.Opera        140.0    140.1     winget'
    echo 'WordCraft     ArtCraft.WordCraft 0.10.0   0.18.1    winget'
    echo 'skywork       Skywork.Desktop    1.1.0    2.4.0     winget'
    echo '3 upgrades available.'; exit 0;;
  *"upgrade"*"--interactive"*) echo 'Successfully installed'; exit 0;;
  *"upgrade"*"Skywork.Desktop"*) echo 'No applicable upgrade found.'; echo 'A newer package version is available in a configured source, but it does not apply to your system or requirements.'; exit 43;;
  *"upgrade"*"Opera.Opera"*) echo 'Installer failed with exit code: 1603'; exit 67;;
  *"upgrade"*"ArtCraft.WordCraft"*) echo 'A newer version was found, but the install technology is different from the current version installed. Please uninstall the package and install the newer version.'; exit 1;;
  *"uninstall"*"Skywork.Desktop"*) echo 'Uninstall failed with exit code: 1603'; exit 67;;
  *"install"*"Skywork.Desktop"*"--force"*) echo 'Successfully installed'; exit 0;;
  *"install"*"Skywork.Desktop"*) exit 5;;
  *"uninstall"*|*"install"*) echo ok; exit 0;;
esac
exit 9
""")
    fw.chmod(0o755)
    app.engines = {'winget': {'path': str(fw)}}
    app.tabs.select('Uygulama güncellemeleri')
    app.apps_scan(); idle()
    at = app.app_tree
    ids = [at.payload[i]['id'] for i in at.labels]
    check('upd.rows', ids == ['Opera.Opera', 'ArtCraft.WordCraft', 'Skywork.Desktop'], ids)
    app.apps_update(); check('upd.idle', idle(60))
    st = {at.payload[i]['id']: (at.tree.set(i, 'state'), at.tree.set(i, 'why')) for i in at.labels}
    check('upd.opera_interactive', st['Opera.Opera'][0] == 'Güncellendi' and '--interactive' in app.log.get('1.0', 'end'), st)
    check('upd.wordcraft_reinstall', st['ArtCraft.WordCraft'][0] == 'Yeniden kurulmalı' and 'kaldırıp yeniden' in st['ArtCraft.WordCraft'][1]
          and 'ArtCraft.WordCraft' in app.app_reinstall, st)
    check('upd.skywork_reinstall', st['Skywork.Desktop'][0] == 'Yeniden kurulmalı' and 'Skywork.Desktop' in app.app_reinstall, st)
    app.apps_reinstall(); check('upd.reinstall_idle', idle(60))
    st = {at.payload[i]['id']: at.tree.set(i, 'state') for i in at.labels}
    check('upd.reinstalled', st['ArtCraft.WordCraft'] == 'Güncellendi' and st['Skywork.Desktop'] == 'Güncellendi' and not app.app_reinstall, st)
    lt = app.log.get('1.0', 'end')
    why = {at.payload[i]['id']: at.tree.set(i, 'why') for i in at.labels}
    check('upd.skywork_fallbacks', 'uninstall --id Skywork.Desktop' in lt and '--interactive' in lt.split('uninstall --id Skywork.Desktop', 2)[-1]
          and '--force' in lt and 'üzerine kuruldu' in why['Skywork.Desktop'], why['Skywork.Desktop'])
    shot('guncellemeler')
# VPN: sahte WireGuard ile ice aktarma, ulke, gecikme, en hizliya baglanma, silme
if os.name != 'nt':
    wgd = TMP / 'WireGuard'; wgd.mkdir()
    fwg = wgd / 'wireguard.exe'
    fwg.write_text('#!/bin/sh\necho "wireguard $*" >> "%s"\nexit 0\n' % (TMP / 'wg.log'))
    fwg.chmod(0o755)
    fping = TMP / 'fakeping'
    fping.write_text('#!/bin/sh\ncase "$1" in 10.0.0.1) echo "Average = 40ms";; 10.0.0.2) echo "Average = 12ms";; *) echo "Request timed out.";; esac\n')
    fping.chmod(0o755)
    m.vpn.ping_cmd = lambda host, windows=True: [str(fping), host]
    confs = []
    for fname, ip in (('DE-fra-1.conf', '10.0.0.1'), ('de-ber-2.conf', '10.0.0.2'), ('US-NY#5.conf', '10.0.0.3'), ('bozuk.conf', None)):
        pth = TMP / fname
        pth.write_text(('[Interface]\nPrivateKey = a2V5\nAddress = 10.9.0.2/32\n[Peer]\nPublicKey = cHVi\nAllowedIPs = 0.0.0.0/0\nEndpoint = %s:51820\n' % ip) if ip else 'yok')
        confs.append(str(pth))
    app.vpn_wg = str(fwg); app.admin = True
    m.filedialog.askopenfilenames = lambda **k: confs
    app.tabs.select('VPN'); pump(0.3)
    app.vpn_import(); pump(0.2)
    names = sorted(t['name'] for t in app.vpn_tunnels)
    check('vpn.import', names == ['DE-fra-1', 'US-NY-5', 'de-ber-2'] and (wgd / 'Data' / 'Configurations' / 'DE-fra-1.conf').exists(), names)
    check('vpn.countries', {t['name']: t['country'] for t in app.vpn_tunnels} == {'DE-fra-1': 'DE', 'de-ber-2': 'DE', 'US-NY-5': 'US'})
    check('vpn.country_filter', 'Almanya (DE)' in app.vpn_country.cget('values') and 'ABD (US)' in app.vpn_country.cget('values'))
    app.vpn_country.set('Almanya (DE)'); app._vpn_render()
    check('vpn.filter_rows', sorted(app.vpn_tree.get_children()) == ['DE-fra-1', 'de-ber-2'])
    app.vpn_fastest()
    t0 = time.time()
    while time.time() - t0 < 15 and 'wireguard /installtunnelservice' not in ((TMP / 'wg.log').read_text() if (TMP / 'wg.log').exists() else ''):
        pump(0.2)
    idle()
    wl = (TMP / 'wg.log').read_text() if (TMP / 'wg.log').exists() else ''
    check('vpn.fastest', app.vpn_ping.get('de-ber-2') == 12 and app.vpn_ping.get('DE-fra-1') == 40 and 'de-ber-2.conf' in wl and 'DE-fra-1.conf' not in wl, (app.vpn_ping, wl))
    app.vpn_running = {'de-ber-2': 'Running'}; app._vpn_render()
    check('vpn.status_line', app.vpn_status.get().startswith('BAĞLI: de-ber-2') and 'Almanya' in app.vpn_status.get(), app.vpn_status.get())
    shot('vpn')
    app.vpn_connect(next(t for t in app.vpn_tunnels if t['name'] == 'US-NY-5')); idle()
    wl = (TMP / 'wg.log').read_text()
    check('vpn.switch', 'uninstalltunnelservice de-ber-2' in wl and wl.rfind('US-NY-5.conf') > wl.rfind('uninstalltunnelservice de-ber-2'), wl)
    app.vpn_country.set('Tümü'); app._vpn_render()
    app.vpn_tree.selection_set('DE-fra-1'); app.vpn_remove(); idle()
    check('vpn.remove', 'DE-fra-1' not in [t['name'] for t in app.vpn_tunnels] and not (wgd / 'Data' / 'Configurations' / 'DE-fra-1.conf').exists())
    saved = json.loads((setdir / 'vpn-tunnels.json').read_text(encoding='utf-8'))
    check('vpn.saved', sorted(t['name'] for t in saved) == ['US-NY-5', 'de-ber-2'] and not any('PrivateKey' in json.dumps(t) or 'a2V5' in json.dumps(t) for t in saved))
# VPN Gate: onbellekteki liste, ulke suzgeci, en hizliya baglan (sahte OpenVPN), kesme
if os.name != 'nt':
    import base64
    ov = base64.b64encode(b'client\ndev tun\nproto udp\nremote 10.1.0.1 1194\nauth-user-pass\nup /tmp/x.sh\n').decode()
    rows = ['%s,%s,%d,9,%d,Japan,%s,5,86400000,1,1,2weeks,Op%d,,%s' % ('h%d' % i, ip, 1000 - i, sp, cc, i, ov)
            for i, (ip, sp, cc) in enumerate((('10.0.0.1', 90000000, 'JP'), ('10.0.0.2', 40000000, 'JP'), ('10.0.0.3', 70000000, 'KR')))]
    gl = '*vpn_servers\n#HostName,IP,Score,Ping,Speed,CountryLong,CountryShort,NumVpnSessions,Uptime,TotalUsers,TotalTraffic,LogType,Operator,Message,OpenVPN_ConfigData_Base64\n' + '\n'.join(rows) + '\n*\n'
    app.gate_dir.mkdir(parents=True, exist_ok=True)
    (app.gate_dir / 'list.csv').write_text(gl, encoding='utf-8')
    fov = TMP / 'openvpn'
    fov.write_text('#!/bin/sh\nwhile [ $# -gt 0 ]; do [ "$1" = "--log" ] && L="$2"; [ "$1" = "--config" ] && C="$2"; shift; done\n'
                   'cp "$C" "%s"; echo "Initialization Sequence Completed" > "$L"; sleep 30\n' % (TMP / 'used.ovpn'))
    fov.chmod(0o755)
    m.vpn.find_openvpn = lambda *a, **k: str(fov)
    app.vpn_src.set('gate'); app._vpn_switch_src(); pump(0.3)
    check('gate.list', sorted(app.gate_tree.get_children()) == ['10.0.0.1', '10.0.0.2', '10.0.0.3'], app.gate_tree.get_children())
    check('gate.countries', 'Japonya (JP)' in app.vpn_country.cget('values') and 'Güney Kore (KR)' in app.vpn_country.cget('values'), app.vpn_country.cget('values'))
    app.vpn_country.set('Japonya (JP)'); app._vpn_refresh()
    check('gate.filter', sorted(app.gate_tree.get_children()) == ['10.0.0.1', '10.0.0.2'])
    app.vpn_fastest()
    t0 = time.time()
    while time.time() - t0 < 15 and not (app.gate_active and app.gate_active.get('state') == 'connected'):
        pump(0.2)
    check('gate.connected', app.gate_active and app.gate_active['ip'] == '10.0.0.1' and app.gate_active['state'] == 'connected', app.gate_active)
    used = (TMP / 'used.ovpn').read_text() if (TMP / 'used.ovpn').exists() else ''
    check('gate.sanitized', 'up /tmp/x.sh' not in used and 'auth-user-pass "' in used and (app.gate_dir / 'auth.txt').read_text() == 'vpn\nvpn\n', used)
    check('gate.status', app.vpn_status.get().startswith('BAĞLI (VPN Gate): JP'), app.vpn_status.get())
    check('gate.saved', json.loads((setdir / 'settings.json').read_text(encoding='utf-8')).get('vpngate_active', {}).get('ip') == '10.0.0.1')
    shot('vpn-gate')
    app.vpn_disconnect(); pump(0.3)
    check('gate.stopped', app.gate_proc is None and app.gate_active is None and 'vpngate_active' not in json.loads((setdir / 'settings.json').read_text(encoding='utf-8')))
# Tailscale cikis noktalari: kullanici tanimli sunucu / NAS, sahte tailscale.exe
if os.name != 'nt':
    tsj = TMP / 'ts.json'
    def ts_state(active):
        return json.dumps({'BackendState': 'Running', 'Self': {'HostName': 'pc', 'DNSName': 'pc.t.ts.net.', 'TailscaleIPs': ['100.64.0.1']},
                           'Peer': {'a': {'ID': '1', 'HostName': 'nas-cikis', 'DNSName': 'nas-cikis.t.ts.net.', 'OS': 'linux', 'TailscaleIPs': ['100.64.0.2'],
                                          'Online': True, 'ExitNodeOption': True, 'ExitNode': active == 'nas'},
                                    'b': {'ID': '2', 'HostName': 'sunucu-cikis', 'DNSName': 'sunucu-cikis.t.ts.net.', 'OS': 'linux', 'TailscaleIPs': ['100.64.0.3'],
                                          'Online': True, 'ExitNodeOption': True, 'ExitNode': active == 'sunucu'}}})
    tsj.write_text(ts_state(None))
    fts = TMP / 'tailscale.exe'
    fts.write_text('#!/bin/sh\necho "ts $*" >> "%s"\ncase "$*" in status*) cat "%s";; esac\nexit 0\n' % (TMP / 'ts.log', tsj))
    fts.chmod(0o755)
    m.vpn.find_tailscale = lambda *a, **k: str(fts)
    app.vpn_src.set('ts'); app._vpn_switch_src()
    t0 = time.time()
    while time.time() - t0 < 10 and not app.ts_tree.get_children():
        pump(0.2)
    check('ts.nodes', sorted(app.ts_tree.get_children()) == ['100.64.0.2', '100.64.0.3'], app.ts_tree.get_children())
    check('ts.info', 'Profil yükle' in app.ts_info.get() and 'Kur / onar' in app.ts_info.get(), app.ts_info.get())
    check('ts.generic_location', app.ts_tree.set('100.64.0.3', 'loc') == 'kendi sunucunuz / NAS')
    # 4.8: profil dosyasi -> liste ve konum etiketi; disa aktarma ayni dosyayi uretir
    _pf = TMP / 'profil.json'
    _pf.write_text(m.vpn.export_exit_profile([{'name': 'Sunucum', 'host': 'sunucu-cikis', 'kind': 'linux', 'label': 'Yurt dışı — kiralık sunucu'},
                                              {'name': 'Ev NAS', 'host': 'nas-cikis', 'kind': 'nas'}]), encoding='utf-8')
    app.ts_import_profile(str(_pf)); pump(0.2)
    check('ts.profile_import', [x['host'] for x in app.ts_servers] == ['sunucu-cikis', 'nas-cikis'] and app.ts_srv_pick.get().startswith('Sunucum')
          and app.ts_tree.set('100.64.0.3', 'loc') == 'Yurt dışı — kiralık sunucu'
          and json.loads((setdir / 'settings.json').read_text(encoding='utf-8'))['ts_exit_servers'][0]['host'] == 'sunucu-cikis')
    _pf2 = TMP / 'profil2.json'; app.ts_export_profile(str(_pf2))
    check('ts.profile_export', m.vpn.parse_exit_profile(_pf2.read_text(encoding='utf-8')) == app.ts_servers)
    check('ts.add_rejects_bad', app.ts_add_server({'name': 'X', 'host': 'kötü ad'}) is False and len(app.ts_servers) == 2)
    app.ts_add_server({'name': 'Ofis', 'host': 'ofis-cikis', 'kind': 'linux'})
    check('ts.add', [x['host'] for x in app.ts_servers][-1] == 'ofis-cikis' and app.ts_srv_pick.get().startswith('Ofis'))
    app.ts_tree.selection_set('100.64.0.2'); app.vpn_connect(); idle()
    tl = (TMP / 'ts.log').read_text()
    check('ts.use', 'ts set --exit-node=100.64.0.2 --exit-node-allow-lan-access=true' in tl, tl)
    tsj.write_text(ts_state('nas')); app.ts_refresh()
    t0 = time.time()
    while time.time() - t0 < 10 and not app._ts_current():
        pump(0.2)
    check('ts.status', app.vpn_status.get().startswith('BAĞLI (Tailscale çıkışı): nas-cikis'), app.vpn_status.get())
    shot('vpn-tailscale')
    _svpn = sys.modules['sc_vpn']; _ask_v, _info_v = _svpn.messagebox.askyesno, _svpn.messagebox.showinfo
    _svpn.messagebox.showinfo = lambda *a, **k: None
    _svpn.messagebox.askyesno = lambda *a, **k: False
    app.ts_srv_pick.current(1); app.ts_setup_selected()
    check('ts.nas_compose', 'hostname: nas-cikis' in app.clipboard_get() and '--advertise-exit-node' in app.clipboard_get())
    _seq = iter([True, False]); _svpn.messagebox.askyesno = lambda *a, **k: next(_seq)
    app.ts_copy_nas(app.ts_servers[1])
    check('ts.clipboard', 'set --advertise-exit-node' in app.clipboard_get() and 'docker exec' in app.clipboard_get())
    _svpn.messagebox.askyesno, _svpn.messagebox.showinfo = _ask_v, _info_v
    app.vpn_disconnect(); idle()
    check('ts.clear', 'ts set --exit-node=' in (TMP / 'ts.log').read_text().splitlines()[-1] or 'ts set --exit-node=\n' in (TMP / 'ts.log').read_text())

# ---- Ag araclari (SuperTools): tarayici, SSH profili yerel klasorde, kayitli sunucuda tek komut
net = app.net
app.tabs.select('Ağ tarayıcı'); pump(1.5)
check('net.discovered', net.discovered)
import scanner_core as sc  # noqa: E402
for r in (sc.HostResult('10.0.0.5', True, (22, 445), hostname='ornek-nas', elapsed_ms=4, mac='00:11:22:33:44:55'),
          sc.HostResult('10.0.0.9', False, (), discovery='ARP', verified=False)):
    net._insert_result(r)
check('net.rows', sorted(net.tree.get_children()) == ['10.0.0.5', '10.0.0.9'] and '1 aktif' in net.found_var.get(), net.found_var.get())
shot('net-scan')
check('net.tags', net.tree.item('10.0.0.5', 'tags') == ('smb',) and net.tree.item('10.0.0.9', 'tags') == ('candidate',))
net.tree.selection_set('10.0.0.5')
net._ssh_from_selected(); pump(0.3)
check('net.ssh_from_scan', net.ssh_host_var.get() == '10.0.0.5' and app.tabs.tab(app.tabs.current, 'text') == 'SSH sunucularım')
net.ssh_user_var.set('yonetici'); net._ssh_save(); pump(0.2)
prof_file = TMP / 'lad' / 'AGFO-MultiSubnet-Scanner' / 'ssh-profiles.json'
check('net.profile_local_only', prof_file.is_file() and len(net.ssh_profiles) == 1 and not list(ROOT.rglob('ssh-profiles*.json')), prof_file)
opened, sent = [], []
net._ssh_open_password = lambda failed=False, profile_override=None: opened.append(profile_override)
picked = net.ssh_profiles[0]
net._pick_profile = lambda title, hint='': picked
check('net.run_on_server', net.run_on_server('echo TAMAM', 'Test') and opened == [picked] and net._pending_cmd == {picked.id: 'echo TAMAM'})


class FakeTransport:
    def send(self, text): sent.append(text)
    def close(self): pass


rec = net.ssh_workspace.add_session(picked)
net.msg_queue.put(('ssh_live_connected', (rec.id, FakeTransport(), picked.name, False)))
pump(1.5)
check('net.pending_cmd_sent', sent == ['echo TAMAM\n'] and not net._pending_cmd, sent)
check('net.diag_built', str(net.diag_output.cget('bg')).lower() == m.LOG_BG.lower() and net.diag_tool_combo.get() == 'DNS MX', net.diag_output.cget('bg'))
net._set_diag_output('deneme'); check('net.diag_output', net.diag_output.get('1.0', 'end-1c') == 'deneme')
cur = m.THEME_KEY
alt = next(k for k in theme.theme_keys() if k != cur)
app.apply_theme(alt); pump(0.3)
check('net.retheme', str(net.diag_output.cget('bg')).lower() == m.LOG_BG.lower() and str(net.scope_text.cget('bg')).lower() == m.TREE_BG.lower())
app.apply_theme(cur); pump(0.2)
shot('net-ssh')
net._pending_cmd.clear(); opened.clear()
dlg = app.ts_copy_script(); pump(0.2)       # 4.3.4: pencere — komutu kopyala / okunur betik / SSH ile calistir
check('net.vpn_cmd_dialog', app.clipboard_get() == m.vpn.LINUX_EXIT_NODE_SCRIPT and dlg['text'].get('1.0', 'end-1c') == m.vpn.LINUX_EXIT_NODE_SCRIPT
      and dlg['win'].winfo_exists() and not opened)
dlg['toggle'](); pump(0.1)
check('net.vpn_cmd_readable', 'H=%s' % m.vpn.DEFAULT_EXIT_HOST in dlg['text'].get('1.0', 'end-1c'))
app.clipboard_clear(); dlg['copy']()
check('net.vpn_cmd_copy', app.clipboard_get() == m.vpn.LINUX_EXIT_NODE_SCRIPT and 'Kopyalandı' in dlg['status'].get())
dlg['run'](); pump(0.2)
check('net.vpn_server_via_ssh', opened == [picked] and net._pending_cmd.get(picked.id, '') == m.vpn.LINUX_EXIT_NODE_SCRIPT, net._pending_cmd)
net._pending_cmd.clear(); opened.clear()
app.ts_copy_script({'name': 'Panel', 'host': 'panel-cikis', 'kind': 'linux', 'label': ''})['run'](); pump(0.2)
check('net.vpn_named_server_via_ssh', opened == [picked] and net._pending_cmd.get(picked.id, '') == m.vpn.linux_exit_node_script('panel-cikis'))
net._pending_cmd.clear(); opened.clear()
app.ts_diag_server()['run'](); pump(0.2)
check('net.vpn_diag_via_ssh', opened == [picked] and net._pending_cmd.get(picked.id, '') == m.vpn.EXIT_NODE_DIAG_CMD)
net._pending_cmd.clear()

# ---- 4.0 Genel bakis ve Donanim (sahte PowerShell kayitlari)
OV = [{'type': 'ov', 'key': 'disks', 'state': 'ok', 'value': '2 disk saglikli'}, {'type': 'ov', 'key': 'devices', 'state': 'warn', 'value': '1 sorunlu aygit'},
      {'type': 'ov', 'key': 'volume:C', 'state': 'bad', 'value': '%5 bos', 'detail': 'C 12 GB bos / 240 GB'},
      {'type': 'ov', 'key': 'defender', 'state': 'ok', 'value': 'Gercek zamanli koruma acik', 'detail': 'Imza yasi: 0 gun'}]
app.tabs.select('Genel bakış'); pump(0.2)
app._ov_render(OV); pump(0.2)
titles_ov = [c['title'] for c in app.ov_cards]
check('ov.cards', titles_ov[:3] == ['Disk sağlığı', 'Aygıtlar', 'Disk C:'] and 'Microsoft Defender' in titles_ov, titles_ov)
check('ov.score', app.ov_score.get() == 'Sağlık puanı: 67 / 100' and 'Gerçek zamanlı koruma açık' in [c['value'] for c in app.ov_cards], app.ov_score.get())
shot('overview')
HW = [{'type': 'hw', 'kind': 'cpu', 'name': 'Ornek CPU 8 Cekirdek', 'cores': 8, 'threads': 16, 'mhz': 3600},
      {'type': 'hw', 'kind': 'ram', 'name': 'DIMM A1', 'size': 17179869184, 'mhz': 3200, 'smbtype': 26, 'maker': 'Ornek'},
      {'type': 'hw', 'kind': 'ram', 'name': 'DIMM B1', 'size': 17179869184, 'mhz': 3200, 'smbtype': 26, 'maker': 'Ornek'},
      {'type': 'hw', 'kind': 'disk', 'name': 'Ornek NVMe 1TB', 'size': 1000204886016, 'media': 4, 'bus': 17, 'health': 0}]
app.tabs.select('Sistem özeti'); pump(0.2)
app._hw_render(HW)
secs = [app.hw_tree.item(i, 'text') for i in app.hw_tree.get_children()]
mem = [app.hw_tree.item(i, 'values')[0] for i in app.hw_tree.get_children('s1')]
check('hw.sections', secs == ['İşlemci', 'Bellek', 'Diskler'] and mem[0].startswith('32.0 GB (2 modül, DDR4)'), (secs, mem))
PNP = [{'type': 'pnp', 'name': 'Ornek Ag Karti', 'cls': 'Net', 'id': 'PCI\\VEN_1', 'code': 0, 'present': True, 'ver': '1.0'},
       {'type': 'pnp', 'name': 'Bilinmeyen aygit', 'cls': '', 'id': 'ACPI\\X1', 'code': 28, 'present': True},
       {'type': 'pnp', 'name': 'Eski USB bellek', 'cls': 'DiskDrive', 'id': 'USBSTOR\\Y', 'code': 0, 'present': False}]
app.tabs.select('Aygıt yöneticisi'); pump(0.2)
app._dm_set(PNP)
groups = [app.dm_tree.item(i, 'text') for i in app.dm_tree.get_children()]
check('dm.groups', groups == ['Diğer aygıtlar (1)', 'Ağ bağdaştırıcıları (1)'] and app.dm_count.get() == '2 aygıt · 1 sorunlu', (groups, app.dm_count.get()))
check('dm.problem_text', app.dm_tree.set('g0_0', 'state') == 'Sürücü yüklü değil')
app.dm_hidden.set(True); app._dm_render()
check('dm.hidden', len(app.dm_tree.get_children()) == 3)
captured = []
real_start, real_admin = app.start, app.admin
app.start = lambda jobs, quiet=False: captured.extend(jobs) or True
app.admin = True
app.dm_tree.selection_set('g0_0'); app.dm_action('disable')
check('dm.action_cmd', captured and '-PnpOp' in captured[0].cmd and 'disable' in captured[0].cmd and 'ACPI\\X1' in captured[0].cmd, captured and captured[0].cmd)
app.start, app.admin = real_start, real_admin
app.tabs.select('Disk sağlığı'); pump(0.2)
app._dh_set([{'type': 'disk', 'name': 'Ornek SSD', 'media': 'SSD', 'bus': 'NVMe', 'size': 512110190592, 'health': 'Healthy', 'temp': 64, 'wear': 3, 'hours': 1200, 'admin': True}])
check('dh.verdict', app.dh_tree.item('d0', 'tags') == ('warn',) and app.dh_tree.set('d0', 'verdict').startswith('Dikkat'), app.dh_tree.set('d0', 'verdict'))
rep_html = __import__('care_hw').report_html(*app._hw_report_parts())
check('hw.report', 'Ornek CPU' in rep_html and 'Sorunlu aygıtlar' in rep_html and 'Ornek SSD' in rep_html and 'text-decoration:none' in rep_html)
shot('devmgr')

# ---- 4.1 Uretici destegi ve NVIDIA (sahte kayitlar)
app.tabs.select('Üretici desteği'); pump(0.2)
app._oem_set({'type': 'oem', 'maker': 'Dell Inc.', 'model': 'Latitude 5420', 'serial': 'ORNEK12', 'sku': '0A12', 'board_maker': 'Dell Inc.', 'board': '0X1Y2Z', 'notebook': True})
vals = {app.oem_tree.item(i, 'text'): app.oem_tree.item(i, 'values')[0] for i in app.oem_tree.get_children()}
check('oem.render', app.oem_title.get() == 'Dell · Latitude 5420' and vals['Açılacak sayfa'].endswith('/servicetag/ORNEK12/drivers') and vals['Tür'] == 'Dizüstü', vals)
tools = [w for w in app.oem_tools.winfo_children()]
check('oem.tools', len(tools) == 2, len(tools))
opened = []
app._open_url = lambda u: opened.append(u)
app.oem_open(); app.oem_open(search=True)
check('oem.open', opened[0].endswith('/servicetag/ORNEK12/drivers') and 'site%3Adell.com' in opened[1], opened)
app._oem_set({'type': 'oem', 'maker': 'HP', 'model': 'HP ProBook 450 G8 Notebook PC', 'serial': '5CDORNEK', 'notebook': True})
app.oem_open()
check('oem.copy_serial', app.clipboard_get() == '5CDORNEK' and opened[-1].startswith('https://support.hp.com/'), opened[-1])
app.tabs.select('NVIDIA'); pump(0.2)
NVI = {'type': 'nvinfo', 'gpus': [{'name': 'Intel(R) UHD Graphics', 'driver': '31.0.101.4502', 'nvidia': False},
                                  {'name': 'NVIDIA GeForce RTX 4060 Laptop GPU', 'driver': '32.0.15.6094', 'date': '2024-09-10', 'nvidia': True}],
       'notebook': True, 'dch': True, 'build': 26100, 'x64': True, 'nvi2': True, 'sevenzip': '', 'ddu': '',
       'apps': [{'name': 'NVIDIA Graphics Driver 560.94', 'version': '560.94'}], 'packages': [{'inf': 'oem12.inf', 'name': 'NVIDIA GeForce RTX 4060 Laptop GPU', 'cls': 'DISPLAY', 'ver': '32.0.15.6094'}]}
app._nv_set_info(NVI)
check('nv.current', app.nv_state.get() == 'Kurulu: 560.94', app.nv_state.get())
app._nv_set_latest({'version': '581.57', 'url': 'https://us.download.nvidia.com/x.exe', 'name': 'GeForce Game Ready Driver', 'date': '2025-10-16', 'details': ''})
check('nv.update_available', app.nv_state.get() == 'Güncelleme var: 560.94 → 581.57', app.nv_state.get())
secs = [app.nv_tree.item(i, 'text') for i in app.nv_tree.get_children()]
check('nv.tree', secs == ['Ekran kartları', 'Durum', 'Kurulu NVIDIA yazılımları', 'NVIDIA sürücü paketleri (Windows deposu)'], secs)
captured = []
real_start = app.start
app.start = lambda jobs, quiet=False: captured.extend(jobs) or True
app.nv_uninstall('packages')
check('nv.uninstall_cmd', captured and 'nvidia-remove-packages' in captured[0].cmd, captured and captured[0].cmd)
captured.clear(); app.nv_minimal.set(True); app.nv_install()
check('nv.minimal_needs_7zip', captured and '7zip.7zip' in captured[0].cmd, captured and captured[0].cmd)
captured.clear(); app.nv_minimal.set(False); app.nv_install()
check('nv.install_chain', [j.title for j in captured] == ['NVIDIA sürücüsünü indir', 'İmza denetimi'] and 'sig-check' in captured[1].cmd, [j.title for j in captured])
captured.clear(); app.nv_ddu()
check('nv.ddu_install', captured and 'Wagnardsoft.DisplayDriverUninstaller' in captured[0].cmd)
# 4.7.2 fare tekerlegi: alt widget uzerindeyken de kaydirir; liste kendi kaydirir, ucta sayfa kayar
import types as _types
import sc_base as _scb
_top = _scb.tk.Toplevel(app); _top.geometry('400x300+0+0')
_inner = _scb.make_scroll(_top, 'white')
_rows = [_scb.tk.Label(_inner, text='satir %d' % i) for i in range(60)]
for _r in _rows:
    _r.pack(anchor='w')
_tv = _scb.ttk.Treeview(_inner, height=4); _tv.pack()
for _i in range(40):
    _tv.insert('', 'end', text='kayit %d' % _i)
_top.update(); _top.update_idletasks()
_cv = _inner._scroll_canvas

def _ev(w, up=False):
    return _types.SimpleNamespace(x_root=w.winfo_rootx() + 5, y_root=w.winfo_rooty() + 5, num=0, delta=120 if up else -120)

_got = _scb.wheel_route(_top, _ev(_rows[2]))
_top.update()
check('wheel.over_label_scrolls_page', _got is _cv and _cv.yview()[0] > 0, (_got, _cv.yview()))
_cv.yview_moveto(1.0); _top.update()
_tv.yview_moveto(0.0); _top.update()
_got = _scb.wheel_route(_top, _ev(_tv))
check('wheel.tree_scrolls_itself', _got is _tv, _got)
_y0 = _cv.yview()[0]
_got = _scb.wheel_route(_top, _ev(_tv, up=True))                    # liste en ustte -> sayfa yukari kayar
_top.update()
check('wheel.tree_edge_chains_to_page', _got is _cv and _cv.yview()[0] < _y0, (_got, _y0, _cv.yview()))
check('wheel.router_once', getattr(app, '_wheel_router', False) and app.bind_all('<MouseWheel>'), app.bind_all('<MouseWheel>'))
check('wheel.nav_marked', getattr(app.tabs.navcanvas, '_wheel_units', 0) == 2)
_top.destroy()
# 4.7 nvlog bekcisi
check('nvlog.idle_state', app.nvlog_state.get() == 'Ölçülmedi', app.nvlog_state.get())
captured.clear(); app.nvlog_scan()
check('nvlog.scan_cmd', captured and 'nvlog-status' in captured[0].cmd and '15' in captured[0].cmd, captured and captured[0].cmd)
app._nvlog_set({'type': 'nvlog', 'service': {'exists': True, 'status': 'Running'}, 'seconds': 15, 'rate_mb_h': 30000.0, 'readable': True,
                'file': {'exists': True, 'size': 2147483648, 'mtime': '2026-12-05 09:00:00'}, 'blocked': False, 'guard': {'installed': False},
                'log': [{'t': '2026-12-05 08:30', 'ev': 'measure', 'mbh': 3.0}], 'driver': '32.0.16.2124'})
nvl_rows = [app.nvlog_tree.item(i, 'text') for i in app.nvlog_tree.get_children()]
check('nvlog.render', nvl_rows[0] == 'Sürücü 621.24: sorunlu sürüm' and nvl_rows[-1] == 'Bekçi günlüğü' and app.nvlog_state.get().startswith('Çok yazıyor'), (nvl_rows, app.nvlog_state.get()))
import sc_vendor as _scv
_ask = _scv.messagebox.askyesno
_scv.messagebox.askyesno = lambda *a, **k: True
try:
    captured.clear(); app.nvlog_block()
    check('nvlog.block_cmd', captured and 'nvlog-block' in captured[0].cmd, captured and captured[0].cmd)
    captured.clear(); app.nvlog_threshold.set('1000'); app.nvlog_guard_on()
    check('nvlog.guard_cmd', captured and 'nvlog-guard-on' in captured[0].cmd and '1000' in captured[0].cmd, captured and captured[0].cmd)
    captured.clear(); app.nvlog_guard_off(); app.nvlog_unblock()
    check('nvlog.off_unblock', [c for j in captured for c in j.cmd if c.startswith('nvlog-')] == ['nvlog-guard-off', 'nvlog-unblock'], [j.cmd for j in captured])
finally:
    _scv.messagebox.askyesno = _ask
app.start = real_start
shot('nvidia')

# ---- 4.1.1 Uretici otomatik guncelleme (Lenovo / Dell / diger)
app.tabs.select('Üretici desteği'); pump(0.2)
app._oem_set({'type': 'oem', 'maker': 'LENOVO', 'model': '82XF', 'family': 'IdeaPad Slim 5 16IAH8', 'serial': 'PFORNEK1', 'notebook': True})
check('auto.lenovo_mode', 'LSUClient' in app.oem_auto_note.get() and app.oem_scan_btn.cget('text') == 'Lenovo güncellemelerini tara')
LSU = [{'type': 'lsu', 'id': 'n3xyz01w', 'title': 'Intel Graphics Driver', 'category': 'Display and Video Graphics', 'ptype': 'Driver', 'version': '31.0.101.5', 'severity': 'Recommended', 'unattended': True},
       {'type': 'lsu', 'id': 'kycn40ww', 'title': 'BIOS Update', 'category': 'BIOS/UEFI', 'ptype': 'BIOS', 'version': 'KYCN40WW', 'severity': 'Critical', 'unattended': True},
       {'type': 'lsu', 'id': 'manual1', 'title': 'Lenovo Hotkeys', 'category': 'Software', 'ptype': 'Application', 'version': '1.0', 'severity': 'Optional', 'unattended': False}]
app._oem_set_updates(LSU, 'lenovo')
checked = [p['id'] for p in app.oem_upd.checked_payloads() if p]
check('auto.lenovo_default_selection', checked == ['n3xyz01w'], checked)
captured = []
real_start = app.start
app.start = lambda jobs, quiet=False: captured.extend(jobs) or True
app.oem_auto_install()
check('auto.lenovo_install_cmd', captured and 'lenovo-install' in captured[0].cmd and 'n3xyz01w' in captured[0].cmd and captured[0].cmd[-1] == 'no', captured and captured[0].cmd)
captured.clear()
app._oem_set({'type': 'oem', 'maker': 'Dell Inc.', 'model': 'Latitude 5420', 'serial': 'ORNEK12'})
app.oem_auto_scan()
check('auto.dell_scan', captured and 'dell-scan' in captured[0].cmd)
captured.clear(); app.oem_bios.set(True); app.oem_auto_install()
check('auto.dell_install', captured and 'dell-install' in captured[0].cmd and captured[0].cmd[-1] == 'yes', captured and captured[0].cmd)
app.oem_bios.set(False)
app.start = real_start
app._oem_set({'type': 'oem', 'maker': 'HP', 'model': 'HP ProBook 450 G8', 'serial': '5CDORNEK'})
check('auto.other_mode', app.oem_scan_btn.cget('text') == 'Windows Update sürücülerini tara')
shot('oem-auto')

# ---- 4.2 Calisan uygulamalar / Servisler / Baslangic (sahte kayitlar)
app.tabs.select('Çalışan uygulamalar'); pump(0.2)
PROCS = [{'type': 'proc', 'pid': 4120, 'name': 'chrome', 'cpu': 4.5, 'mem': 734003200, 'title': 'Google Chrome', 'company': 'Google LLC', 'path': 'C:\\Program Files\\Google\\Chrome\\chrome.exe', 'session': 1},
         {'type': 'proc', 'pid': 880, 'name': 'lsass', 'cpu': 0.1, 'mem': 20971520, 'title': '', 'company': '', 'path': '', 'session': 0},
         {'type': 'proc', 'pid': 5000, 'name': 'notepad', 'cpu': 0.0, 'mem': 15728640, 'title': 'Adsız - Not Defteri', 'company': 'Microsoft', 'path': 'C:\\Windows\\notepad.exe', 'session': 1}]
app._pc_set(PROCS)
check('pc.windowed', [app.pc_tree.item(i, 'text') for i in app.pc_tree.get_children()] == ['chrome'], [app.pc_tree.item(i, 'text') for i in app.pc_tree.get_children()])
app.pc_hide_sys.set(False); app.pc_windowed.set(False); app._pc_render()
check('pc.all', len(app.pc_tree.get_children()) == 3 and app.pc_tree.item('p880', 'tags') == ('crit',))
captured = []
real_start = app.start
app.start = lambda jobs, quiet=False: captured.extend(jobs) or True
app.pc_tree.selection_set(('p4120', 'p880')); app.pc_kill(False)
import base64 as _b64, json as _json
sent = _json.loads(_b64.b64decode(captured[0].cmd[captured[0].cmd.index('-ItemsB64') + 1])) if captured else []
check('pc.kill_skips_critical', sent == [{'pid': 4120, 'name': 'chrome'}] and captured[0].cmd[-1] == 'kill' and not captured[0].admin, sent)
captured.clear()
app.tabs.select('Servisler'); pump(0.2)
app._sv_set([{'type': 'svc', 'name': 'Spooler', 'display': 'Yazdırma Biriktiricisi', 'state': 'Running', 'start': 'Auto', 'account': 'LocalSystem', 'path': 'C:\\Windows\\System32\\spoolsv.exe'},
             {'type': 'svc', 'name': 'RpcSs', 'display': 'Uzak Yordam Çağrısı (RPC)', 'state': 'Running', 'start': 'Auto', 'path': 'C:\\Windows\\system32\\svchost.exe -k rpcss'},
             {'type': 'svc', 'name': 'OrnekGuncelleme', 'display': 'Ornek Updater', 'state': 'Stopped', 'start': 'Auto', 'delayed': True, 'path': '"C:\\Program Files\\Ornek\\upd.exe"'}])
check('sv.render', app.sv_count.get() == '3 gösteriliyor · 2 çalışıyor / 3' and app.sv_tree.set('s2', 'start') == 'Otomatik (gecikmeli)', (app.sv_count.get(), app.sv_tree.set('s2', 'start')))
app.sv_tree.selection_set(('s0', 's1')); app.sv_action('disabled')
svs = _json.loads(_b64.b64decode(captured[0].cmd[captured[0].cmd.index('-ItemsB64') + 1])) if captured else []
check('sv.disable_skips_critical', svs == [{'name': 'Spooler'}] and 'svc-action' in captured[0].cmd and captured[0].cmd[-1] == 'disabled', svs)
captured.clear()
app.sv_third.set(True); app._sv_render()
check('sv.third_party', [app.sv_tree.set(i, 'name') for i in app.sv_tree.get_children()] == ['OrnekGuncelleme'])
app.tabs.select('Başlangıç'); pump(0.2)
app._st_set([{'type': 'startup', 'scope': 'hkcu-run', 'name': 'OneDrive', 'command': '"C:\\Users\\u\\OneDrive.exe" /background', 'enabled': True},
             {'type': 'startup', 'scope': 'hklm-run', 'name': 'OrnekTray', 'command': 'C:\\Program Files\\Ornek\\tray.exe', 'enabled': True},
             {'type': 'startup', 'scope': 'user-folder', 'name': 'Eski.lnk', 'command': 'C:\\Eski\\e.exe', 'enabled': False}])
check('st.render', app.st_count.get() == '3 öğe · 2 etkin' and app.st_tree.set('st2', 'state') == 'Devre dışı', app.st_count.get())
app.st_tree.selection_set(('st0', 'st1')); app.st_set('disable')
check('st.split_admin', len(captured) == 2 and not captured[0].admin and captured[1].admin and all(j.cmd[-1] == 'disable' for j in captured), [(j.title, j.admin) for j in captured])
app.start = real_start
shot('services')

# ---- 4.4 Internet hizi + DNS yonetimi (sahte tarama kayitlari; PowerShell yok)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from net_fixture import NET_SCAN  # noqa: E402
import base64 as _b64x
app.tabs.select('İnternet hızı'); pump(0.2)
app._ns_render(NET_SCAN, [{'enabled': True}] * 3)
NP = app.ns_tree.payload
ids = {NP[i]['id']: i for i in NP}
check('ns.findings', {'dns', 'nic-Ethernet', 'do', 'ping-internet', 'startup', 'procs', 'wu'} <= set(ids) and 'uygulanabilir' in app.ns_state.get(), list(ids))
check('ns.default_checked', sorted(NP[i]['id'] for i in app.ns_tree.checked) == ['dns', 'do'])
app.ns_tree.tree.selection_set((ids['dns'],)); pump(0.1)
check('ns.detail', 'Test (ortanca' in app.ns_detail.get('1.0', 'end'))
runs, started = [], []
real_tw, real_start2 = app._tw_run, app.start
app._tw_run = lambda plan, title, rp=False, undo_sid=None, after=None: runs.append((plan, title, after))
app.start = lambda jobs, quiet=False: started.extend(jobs) or True
import tkinter.messagebox as _mbx
_ask2 = _mbx.askyesno
sys.modules['sc_netopt'].messagebox.askyesno = lambda *a, **k: True
app.ns_tree.set_checked(ids['nic-Ethernet'], True)
app.ns_apply()
plan, title, after = runs[0] if runs else ([], '', None)
dns_ops = [o for o in plan if o.get('t') == 'dns']
check('ns.apply_plan', dns_ops and dns_ops[0]['alias'] == 'Ethernet' and dns_ops[0]['servers'] == ['1.1.1.1', '1.0.0.1']
      and any(o.get('item') == 'tweak-delivery-opt' for o in plan) and [o['ref'] for o in plan] == list(range(len(plan)))
      and not m.tweaks.validate_ops(plan) and 'İnternet hızı' in title, (plan, title))
check('ns.nic_after_tweaks', after is not None and not started)
if after:
    after()
nic = started[0] if started else None
check('ns.nic_job', nic is not None and nic.admin and 'nic-speed-set' in nic.cmd
      and json.loads(_b64x.b64decode(nic.cmd[nic.cmd.index('-ItemsB64') + 1])) == [{'alias': 'Ethernet', 'value': '0'}])
runs.clear(); started.clear()
shot('netspeed')
# DNS yonetimi
app.tabs.select('DNS yönetimi'); pump(0.2)
app.dn_adapters = [{'type': 'dns-adapter', 'alias': 'Ethernet', 'guid': '{A}', 'desc': 'Realtek', 'servers': [], 'current': ['192.168.1.1']}]
app.dn_tree.clear(); app.dn_tree.add('d0', 'Ethernet', values=('otomatik (DHCP)', '192.168.1.1', 'Realtek'), payload=app.dn_adapters[0], checked=True)
app._dn_render_bench([r for r in NET_SCAN if r['type'] == 'dns-probe'])
check('dns.bench_best', app.dn_choice.get() == 'Cloudflare 1.1.1.1' and 'En hızlı' in app.dn_state.get()
      and len(app.dn_btree.payload) == 4)
app.dn_apply()
check('dns.apply', runs and runs[0][0][0]['servers'] == ['1.1.1.1', '1.0.0.1'] and runs[0][0][0]['alias'] == 'Ethernet' and runs[0][2] is not None, runs)
runs.clear()
app.dn_apply(dhcp=True)
check('dns.dhcp', runs and runs[0][0][0]['servers'] == [] and 'DHCP' in runs[0][1])
sys.modules['sc_netopt'].messagebox.askyesno = _ask2
app._tw_run, app.start = real_tw, real_start2
shot('dns')

# ---- 4.5 AMD tanisi ve onarim (sahte tani kaydi; PowerShell yok)
from amd_fixture import AMD_DIAG, AMD_FIXED  # noqa: E402
app.tabs.select('AMD'); pump(0.2)
app._amd_render(AMD_DIAG)
T = app.amd_tree
kids = [T.item(i, 'text') for i in T.get_children('f')]
check('amd.render', 'Sorun var' in app.amd_state.get() and any('kod 43' in k for k in kids) and any('çökmesi' in k for k in kids)
      and len(T.get_children('p')) == 3 and 'bad' in T.item(T.get_children('f')[0], 'tags'), (app.amd_state.get(), kids))
started3, runs3 = [], []
real_start3, real_tw3 = app.start, app._tw_run
app.start = lambda jobs, quiet=False: started3.extend(jobs) or True
app._tw_run = lambda plan, title, rp=False, undo_sid=None, after=None: runs3.append((plan, title))
_sam = sys.modules['sc_amd']
_ask3 = _sam.messagebox.askyesno
_sam.messagebox.askyesno = lambda *a, **k: True
app.amd_backup()
bj = started3[-1] if started3 else None
check('amd.backup_job', bj is not None and 'amd-backup' in bj.cmd and '-BackupPath' in bj.cmd and 'driver-backup' in bj.cmd[bj.cmd.index('-BackupPath') + 1])
app.amd_remove()
check('amd.remove_job', 'amd-remove-packages' in started3[-1].cmd)
app.amd_ddu()
check('amd.ddu_job', started3[-1].admin and '-cleanamd' in started3[-1].cmd and '-restart' in started3[-1].cmd)
app.amd_tweak('tweak-disable-mpo')
check('amd.mpo_plan', runs3 and any(o.get('name') == 'OverlayTestMode' and o.get('value') == '5' for o in runs3[-1][0]))
app.amd_tweak('tweak-wu-no-drivers')
check('amd.wu_plan', any(o.get('name') == 'ExcludeWUDriversInQualityUpdate' for o in runs3[-1][0]))
app.settings['amd_backup'] = str(pathlib.Path(os.environ['LOCALAPPDATA']))
app.amd_restore()
check('amd.restore_job', 'amd-restore' in started3[-1].cmd and started3[-1].cmd[started3[-1].cmd.index('-BackupPath') + 1] == app.settings['amd_backup'])
app.settings.pop('amd_backup', None)
# 4.5.1: eski AMD paketlerini sil (once yedek, sonra zorlamasiz silme), dogrulama, duzeltme ani
started3.clear()
app._amd_render(AMD_FIXED)
app.amd_delete_stale()
ex = started3[-1] if started3 else None
items = json.loads(_b64x.b64decode(ex.cmd[ex.cmd.index('-ItemsB64') + 1])) if ex else []
check('amd.stale_export_first', ex is not None and 'driverstore-export' in ex.cmd and sorted(i['inf'] for i in items) == ['oem16.inf', 'oem31.inf', 'oem56.inf', 'oem61.inf'])
ex.code = 0; ex.data = []
ex.on_done(ex)
check('amd.stale_delete_after_backup', 'driverstore-delete' in started3[-1].cmd)
started3.clear()
app._amd_render(AMD_DIAG)
app.amd_delete_stale()
check('amd.stale_blocked_when_broken', not started3)
app.settings['amd_fixed_at'] = '2026-12-01 12:00'
app.amd_verify_mode = True
app._amd_render(AMD_FIXED)
check('amd.verify_ok', app.amd_tree.exists('v') and 'Doğrulandı' in app.amd_state.get(), app.amd_state.get())
app.settings.pop('amd_fixed_at', None)
app.amd_mark_fixed()
check('amd.mark_fixed', bool(app.settings.get('amd_fixed_at')) and 'sonrası' in app.amd_tree.item('v', 'text'))
app.settings.pop('amd_fixed_at', None)
# genel Surucu deposu sayfasi
app.tabs.select('Sürücü deposu'); pump(0.2)
app.ds_set([dict(r, type='dstore') for r in AMD_DIAG['all_packages']] + [{'type': 'dstore-updater', 'name': 'HP Support Assistant'}])
check('ds.render', sorted(app.ds_tree.payload) == ['oem16.inf', 'oem31.inf', 'oem56.inf', 'oem61.inf'] and len(app.ds_tree.checked) == 4
      and 'HP Support Assistant' in app.ds_state.get(), (sorted(app.ds_tree.payload), app.ds_state.get()))
app.ds_filter.set('all'); app._ds_render()
check('ds.all_inuse_locked', len(app.ds_tree.payload) == 7 and 'oem90.inf' not in app.ds_tree.checked)
sys.modules['sc_dstore'].messagebox.askyesno = lambda *a, **k: True
started3.clear()
app.ds_delete()
check('ds.delete_backup_first', started3 and 'driverstore-export' in started3[-1].cmd)
sys.modules['sc_dstore'].messagebox.askyesno = _ask3
app.ds_filter.set('cand')
_sam.messagebox.askyesno = _ask3
app.start, app._tw_run = real_start3, real_tw3
shot('amd')

# ---- 4.6 Windows ozellikleri (ViVeTool) — sahte arac klasoru; PowerShell / UAC yok
import care_vive as _vv
_vd = _vv.tool_dir(m.core.APP_DATA_DIR); _vd.mkdir(parents=True, exist_ok=True)
(_vd / 'ViVeTool.exe').write_bytes(b'MZ')
(_vd / 'FeatureDictionary.pfs').write_text('StartMenuRecommendedSectionToggle,41415841\nFileExplorerTabs,39145991\nTaskbarEndTask,42592269\n', encoding='utf-8')
app.vv_dict = []
app.tabs.select('Windows özellikleri'); pump(0.2)
app._vv_refresh_state()
check('vive.ready', app.vv_exe is not None and 'sözlükte 3' in app.vv_state.get(), app.vv_state.get())
app.vv_q.set('taskbar'); app.vv_search()
check('vive.search', list(app.vv_found.payload) == ['f42592269'] and app.vv_found.payload['f42592269']['id'] == '42592269'
      and app.vv_found.tree.item('f42592269', 'text').strip().endswith('Taskbar End Task')
      and app.vv_found.tree.set('f42592269', 'area') == 'Görev çubuğu')
app.vv_found.tree.selection_set(('f42592269',)); app._vv_pick(app.vv_found)
check('vive.pick_checks', app.vv_sel == {'42592269'} and '1 özellik seçili' in app.vv_selinfo.get())
app.vv_q.set(''); app.vv_search()
check('vive.empty_search_lists_all', len(app.vv_found.payload) == 3 and 'f42592269' in app.vv_found.checked)
app.vv_found.set_checked('f39145991', True)
check('vive.multi_select', app.vv_sel == {'42592269', '39145991'} and app._vv_selected_ids() == ['39145991', '42592269'])
app._vv_set_configs(_vv.parse_query("""[41415841] (StartMenuRecommendedSectionToggle)
Priority        : User (8)
State           : Enabled (2)
Type            : Override (0)
[39809531]
Priority        : Service (4)
State           : Disabled (1)
Type            : Experiment (1)""".splitlines()))
app.vv_mine.set(True); app._vv_render()
check('vive.mine_filter', list(app.vv_tree.payload) == ['c41415841'])
_keep = app.vv_configs; app._vv_set_configs([c_ for c_ in _keep if c_['id'] != '41415841'])
check('vive.empty_filter_hint', 'süzgeci kaldırın' in app.vv_tree.tree.item('empty', 'values')[0] and app.vv_tree.payload == {'empty': None})
app._vv_set_configs(_keep)
app.vv_mine.set(False); app._vv_render()
check('vive.all', len(app.vv_tree.payload) == 2 and app.vv_tree.tree.set('c41415841', 'name') == 'Start Menu Recommended Section Toggle')
app.vv_tree.set_checked('c41415841', True)
check('vive.sync_between_lists', '41415841' in app.vv_sel and 'f41415841' in app.vv_found.checked)
app.vv_found.set_checked('f41415841', False)
check('vive.sync_back', '41415841' not in app.vv_sel and 'c41415841' not in app.vv_tree.checked)
app.vv_found.tree.selection_set(('f39145991',)); pump(0.1)
check('vive.detail', 'File Explorer Tabs' in app.vv_detail.get() and 'Dosya Gezgini' in app.vv_detail.get(), app.vv_detail.get())
shot('vive-secim')
started4 = []
real_start4 = app.start
app.start = lambda jobs, quiet=False: started4.extend(jobs) or True
_svv = sys.modules['sc_vive']
_ask4 = _svv.messagebox.askyesno
_svv.messagebox.askyesno = lambda *a, **k: True
app.vv_set('enable')
j4 = started4[-1] if started4 else None
argv4 = json.loads(_b64x.b64decode(j4.cmd[j4.cmd.index('-ItemsB64') + 1])) if j4 else []
check('vive.enable_backup_first', j4 is not None and 'vive-run' in j4.cmd and argv4[0][1] == '/export' and argv4[0][2].startswith('/filename:')
      and argv4[1][1:] == ['/enable', '/id:39145991,42592269'] and argv4[1][0].endswith('ViVeTool.exe'), argv4)
app.vv_fullreset()
argv5 = json.loads(_b64x.b64decode(started4[-1].cmd[started4[-1].cmd.index('-ItemsB64') + 1]))
check('vive.fullreset', [a[1] for a in argv5] == ['/export', '/fullreset'])
app.vv_variant.set('99'); _err4 = _svv.messagebox.showerror; _svv.messagebox.showerror = lambda *a, **k: None
n4 = len(started4); app.vv_set('enable')
check('vive.bad_variant_blocked', len(started4) == n4)
_svv.messagebox.showerror = _err4; app.vv_variant.set('')
_svv.messagebox.askyesno = _ask4
app.vv_clear_sel()
check('vive.clear_sel', not app.vv_sel and not app.vv_found.checked and not app.vv_tree.checked)
app.start = real_start4
shot('vive')

# ---- 4.9: guc ve performans, zamanlanmis bakim, cift dosyalar, gizlilik paketi, CMX Flex temalari, menu simgeleri
_b9 = __import__('base64')
_st9 = []
_real9 = app.start
app.start = lambda jobs, quiet=False: _st9.extend(jobs) or True
def _items9(j):
    return json.loads(_b9.b64decode(j.cmd[j.cmd.index('-ItemsB64') + 1]))
for _mod in ('sc_power', 'sc_sched', 'sc_dupes', 'sc_tweaks'):
    sys.modules[_mod].messagebox.askyesno = lambda *a, **k: True
    sys.modules[_mod].messagebox.showinfo = lambda *a, **k: None
    sys.modules[_mod].messagebox.showwarning = lambda *a, **k: _st9.append('warn')
# guc planlari
_pl = ('Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Dengeli) *\n'
       'Power Scheme GUID: 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c  (Yüksek performans)\n')
class _J9:
    def __init__(self, data, code=0): self.data, self.code, self.lines = data, code, []
app.tabs.select('Güç ve performans'); pump(0.2)
app.pw_list()
_st9[-1].on_done(_J9([{'type': 'power', 'text': _pl}]))
check('power.list', set(app.pw_tree.get_children()) == {'381b4222-f694-41f0-9685-ff5bb260df2e', '8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c'}
      and 'Dengeli' in app.pw_state.get())
app.pw_set(sys.modules['care_power'].ULTIMATE)
check('power.set', 'power-set' in _st9[-1].cmd and _items9(_st9[-1]) == ['e9a42b02-d5df-448d-aa00-03f14749eb61'])
app.pw_procs.set('Teams, explorer, OneDrive.exe, kötü ad')
app.pw_perf_on()
_pj = _st9[-1]
check('perf.on_cmd', 'perf-on' in _pj.cmd and _items9(_pj) == ['8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c', 'Teams', 'OneDrive'], _items9(_pj))
_pj.on_done(_J9([{'type': 'perf-before', 'scheme': '381b4222-f694-41f0-9685-ff5bb260df2e', 'allow': '', 'auto': '0'},
                 {'type': 'perf-on', 'closed': ['Teams']}]))
_pm = app.settings.get('perf_mode') or {}
check('perf.saved_before', _pm.get('active') and _pm.get('scheme') == '381b4222-f694-41f0-9685-ff5bb260df2e' and _pm.get('auto') == '0' and _pm.get('closed') == ['Teams'])
app.pw_perf_off()
_po = _st9[-1]
check('perf.off_restores', 'perf-off' in _po.cmd and _items9(_po) == ['381b4222-f694-41f0-9685-ff5bb260df2e', '', '0'])
_po.on_done(_J9([], 0))
check('perf.off_clears', not (app.settings.get('perf_mode') or {}).get('active'))
shot('power')
# zamanlanmis bakim
app.tabs.select('Zamanlanmış bakım'); pump(0.2)
app.settings['bb_selected'] = ['system.tmp', 'firefox.cookies', 'system.free_disk_space', 'chrome.cache']
_ssc = sys.modules['sc_sched']
_fb = _ssc.core.find_bleachbit
_ssc.core.find_bleachbit = lambda: r'C:\BB\bleachbit_console.exe'
app.ms_time.set('9:05')
app.ms_day.set('Çarşamba')
app.ms_save()
_ssc.core.find_bleachbit = _fb
_sj = _st9[-1]
_si = _items9(_sj)
_scr = (m.core.APP_DATA_DIR / 'scheduled' / 'maint.ps1').read_text(encoding='utf-8-sig')
check('sched.save', 'maint-sched-set' in _sj.cmd and _si[0].endswith('maint.ps1') and _si[1:3] == ['Wednesday', '09:05'], _si)
check('sched.script', "--clean 'system.tmp' 'chrome.cache'" in _scr and 'cookies' not in _scr and 'free_disk_space' not in _scr
      and 'upgrade --all' in _scr and 'AddDays(-7)' in _scr, _scr[:400])
_sj.on_done(_J9([]))
_st9[-1].on_done(_J9([{'type': 'maint-sched', 'installed': True, 'day': 'Wednesday', 'time': '09:05', 'next_run': '2026-12-16 09:05'}]))
check('sched.status', app.ms_state.get().startswith('Açık · Çarşamba 09:05'), app.ms_state.get())
(m.core.APP_DATA_DIR / 'scheduled' / 'last.json').write_text(json.dumps({'finished': '2026-12-13 11:02', 'steps': [
    {'name': 'temp', 'ok': True, 'text': '12 dosya'}, {'name': 'update', 'ok': False, 'text': 'hata'}]}), encoding='utf-8')
app._ms_render()
check('sched.last', '✓ Geçici dosyalar: 12 dosya' in app.ms_last.get() and '✗ Uygulama güncellemeleri' in app.ms_last.get())
shot('sched')
# cift dosyalar
app.tabs.select('Çift dosyalar'); pump(0.2)
_dj = {'1048576': [[{'path': '/d/a.bin', 'size': 1048576, 'modified_date': 10, 'hash': 'h'}, {'path': '/e/a.bin', 'size': 1048576, 'modified_date': 20, 'hash': 'h'}]],
       '5000000': [[{'path': '/v1.mp4', 'size': 5000000, 'modified_date': 1, 'hash': 'k'}, {'path': '/v2.mp4', 'size': 5000000, 'modified_date': 2, 'hash': 'k'},
                    {'path': '/c/v3.mp4', 'size': 5000000, 'modified_date': 3, 'hash': 'k'}]]}
app.dp_groups = sys.modules['care_dupes'].parse_json(json.dumps(_dj))
app._dp_render()
check('dupes.render', sum(1 for _p in app.dp_tree.payload.values() if _p) == 5 and '3 kopya' in app.dp_tree.tree.item('g0', 'text'), app.dp_tree.tree.item('g0', 'text'))
app.dp_autosel('newest')
_dsel = sorted(p['path'] for p in app.dp_tree.checked_payloads() if p)
check('dupes.autosel', _dsel == ['/d/a.bin', '/v1.mp4', '/v2.mp4'] and 'seçili 3 dosya' in app.dp_state.get(), _dsel)
for _iid, _p in app.dp_tree.payload.items():
    if _p and _p['path'] == '/c/v3.mp4':
        app.dp_tree.set_checked(_iid, True)
_n9 = len(_st9)
app.dp_recycle()
check('dupes.keeps_one', len(_st9) == _n9 + 1 and _st9[-1] == 'warn')
app.dp_autosel('oldest')
app.dp_recycle()
_rj = _st9[-1]
check('dupes.recycle', 'recycle-paths' in _rj.cmd and sorted(_rj.cmd[_rj.cmd.index('-Paths') + 1].split('|')) == ['/c/v3.mp4', '/e/a.bin', '/v2.mp4'])
_rj.on_done(_J9([{'type': 'recycle', 'path': '/c/v3.mp4', 'ok': True}, {'type': 'recycle', 'path': '/e/a.bin', 'ok': True},
                 {'type': 'recycle', 'path': '/v2.mp4', 'ok': False}]))
check('dupes.after_recycle', len(app.dp_groups) == 1 and len(app.dp_groups[0]['files']) == 2, app.dp_groups)
shot('dupes')
# gizlilik paketi
app.tabs.select('İnce ayarlar'); pump(0.2)
_n9 = len(_st9)
app.tw_privacy_pack()
_names = [p['id'] for p in app.tw_tree.checked_payloads() if p]
check('privacy.pack', 'tweak-advertising-id' in _names and 'tweak-cross-device-clipboard' in _names and not any(n.startswith('svc-') for n in _names)
      and len(_st9) > _n9, _names)
app.start = _real9
# CMX Flex temalari ve renkli menu simgeleri
check('theme.cmx', {'agfo-cmx-flex', 'agfo-cmx-bordo'} <= set(theme.theme_keys()))
_ico = [p.get('img') for p in app.tabs.pages]
check('nav.icons', all(_ico) and len(_ico) == 34, sum(1 for i in _ico if i))   # PNG: Pillow olmasa da Tk okur
_cur9 = m.THEME_KEY
app.apply_theme('agfo-cmx-bordo'); pump(0.2); shot('cmx-bordo')
app.apply_theme('agfo-cmx-flex'); pump(0.2); shot('cmx-flex')
app.apply_theme(_cur9); pump(0.2)
# 4.8 Store kipi: guncelleyici acilmaz, GitHub denetimi calismaz
_scm = sys.modules['sc_common']; _inf = _scm.messagebox.showinfo; _said = []
_scm.messagebox.showinfo = lambda *a, **k: _said.append(a)
m.core.STORE = True
_had = getattr(app, 'upd_win', None)
app.open_updater(); app.gh_check(force=True)
check('store.no_updater', getattr(app, 'upd_win', None) is _had and _said and 'Microsoft Store' in _said[0][1])
m.core.STORE = False; _scm.messagebox.showinfo = _inf
check('busy_free', not app.busy)
app.destroy()
fails = [n for n, ok in RESULTS if not ok]
print('%s gui-nav (%s): %d/%d' % ('PASS' if not fails else 'FAIL', MODE, len(RESULTS) - len(fails), len(RESULTS)))
sys.exit(1 if fails else 0)
