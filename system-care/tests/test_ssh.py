# -*- coding: utf-8 -*-
"""SSH terminali testleri: terminal cekirdegi, .ppk anahtarlari, PuTTY oturumlari ve (Linux + Xvfb) gercek bir SSH sunucusuyla arayuz.
Kullanim: xvfb-run -a python -I tests/test_ssh.py <system-care klasoru>"""
import base64
import hashlib
import hmac
import os
import pathlib
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(sys.argv[1]).resolve()
TMP = pathlib.Path(tempfile.mkdtemp())
os.environ.update(LOCALAPPDATA=str(TMP / 'lad'), HOME=str(TMP), USERPROFILE=str(TMP))
os.environ.pop('SSH_AUTH_SOCK', None)
sys.path.insert(0, str(ROOT))
import ssh_term as T  # noqa: E402

FAIL = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' - %r' % (detail,)), flush=True)
    if not ok:
        FAIL.append(name)


def scr(data, cols=20, rows=5, step=0):
    t = T.Terminal(cols, rows)
    for i in range(0, len(data), step or len(data)):
        t.feed(data[i:i + (step or len(data))])
    return t


# ---- terminal cekirdegi
t = scr('bir\r\niki\x1b[31mK\x1b[0m\x1b[1;1Hx')
check('term.basic', T.screen_text(t).split('\n')[:2] == ['xir', 'ikiK'] and t.lines[1][3] == ('K', (1, None, 0)))
s = 'a\x1b[2;3Hb\x1b]0;Başlık\x07\x1b[?25l\x1b[38;5;200mc\x1b[48;2;1;2;3md\x1b(0q\x1b(B'
check('term.split_packets', T.screen_text(scr(s, step=1)) == T.screen_text(scr(s)) and scr(s, step=1).title == 'Başlık' and not scr(s).cursor_on)
check('term.colors', scr(s).lines[1][3][1] == (200, None, 0) and scr(s).lines[1][4][1] == (200, '#010203', 0) and scr(s).lines[1][5][0] == '─')
t = scr(''.join('%d\r\n' % i for i in range(9)))
check('term.history', [''.join(c for c, _ in r).strip() for r in t.take_history()] == ['0', '1', '2', '3', '4'] and T.screen_text(t).startswith('5'))
t = scr('ana\x1b[?1049hTAM\x1b[2J'); inside = t.alt
t.feed('\x1b[?1049l')
check('term.alt_screen', inside and not t.alt and T.screen_text(t).startswith('ana') and not t.history)
check('term.wrap_wide', T.screen_text(scr('x' * 19 + '漢y')).split('\n')[:2] == ['x' * 19, '漢y'] and scr('漢').x == 2 and scr('e\u0301').lines[0][0][0] == 'e\u0301')
t = scr('\x1b[6n\x1b[c\x1b[5n')
check('term.reports', t.replies == ['\x1b[1;1R', '\x1b[?62;22c', '\x1b[0n'])
t = scr('1\r\n2\r\n3\r\n4\r\n5\x1b[2;4r\x1b[4;1H\n\x1b[r')
check('term.region', T.screen_text(t).split('\n') == ['1', '3', '4', '', '5'] and not t.history)
t = scr('\r\n'.join('abcde')); t.resize(10, 3)
check('term.resize', T.screen_text(t) == 'c\nd\ne' and len(t.history) == 2 and t.y == 2)
import random  # noqa: E402
rnd = random.Random(7)
t = T.Terminal(30, 8)
for _ in range(4000):                                                  # rastgele / bozuk diziler cokertmemeli, ekran boyutu bozulmamali
    t.feed(''.join(rnd.choice(['\x1b[', '\x1b', ';', '9', '4', 'h', 'r', 'J', 'P', '@', 'L', 'M', '?', '漢', 'a', '\n', '\r', '\t', '\b', 'm', ':', ']', '\x07', 'H', 'S', 'T', 'X', '1049']) for _ in range(12)))
    if rnd.random() < .02:
        t.resize(rnd.randint(2, 60), rnd.randint(2, 20))
check('term.fuzz', len(t.lines) == t.rows and all(len(r) >= t.cols for r in t.lines) and 0 <= t.x < t.cols and 0 <= t.y < t.rows)
k = T.key_bytes
check('keys', [k('Up', ''), k('Up', '', app_cursor=True), k('Left', '', ctrl=True), k('Next', ''), k('F5', ''), k('BackSpace', '\x08'), k('Return', '\r'), k('c', '\x03', ctrl=True), k('Tab', '\t', shift=True)]
      == ['\x1b[A', '\x1bOA', '\x1b[1;5D', '\x1b[6~', '\x1b[15~', '\x7f', '\r', '\x03', '\x1b[Z'])
check('keys.altgr_tr', k('at', '@', ctrl=True, alt=True) == '@' and k('ccedilla', 'ç') == 'ç' and k('b', 'b', alt=True) == '\x1bb' and k('Shift_L', '') == '')
check('paste', T.paste_bytes('a\r\nb\x1b[201~c', True) == '\x1b[200~a\rb[201~c\x1b[201~' and T.paste_bytes('ls\n') == 'ls\r')

# ---- PuTTY
import ssh_profiles as SP  # noqa: E402
import ssh_putty as P  # noqa: E402
fresh, no_user, skipped = P.putty_profiles([SP.new_profile('Var', '10.0.0.1', 22, 'root')], [
    ('Ofis%20NAS', {'HostName': 'admin@nas.ornek', 'PortNumber': 2222, 'Protocol': 'ssh', 'PublicKeyFile': 'C:\\a.ppk'}), ('Default%20Settings', {'HostName': ''}),
    ('tel', {'HostName': 'x', 'Protocol': 'telnet'}), ('Ayni', {'HostName': '10.0.0.1', 'UserName': 'root'}), ('Var', {'HostName': '10.0.0.9'}), ('Bozuk', {'HostName': 'a b;c'})])
check('putty.sessions', [(p.name, p.host, p.port, p.username) for p in fresh] == [('Ofis NAS', 'nas.ornek', 2222, 'admin'), ('Var (PuTTY)', '10.0.0.9', 22, 'root')]
      and no_user == ['Var (PuTTY)'] and skipped == 2, (fresh, no_user, skipped))
check('putty.argv', P.putty_argv(fresh[0], 'putty.exe') == ['putty.exe', '-ssh', '-P', '2222', '-l', 'admin', '-i', 'C:\\a.ppk', 'nas.ornek'] and '-i' not in P.putty_argv(fresh[1], 'p'))
check('putty.find', P.find_putty({'ProgramFiles': 'C:\\PF'}, lambda p: 'PF' in p).endswith('putty.exe') and P.find_putty({}, lambda p: True) == '')

try:
    import paramiko
except ImportError:
    paramiko = None
    print('ATLANDI paramiko yok: anahtar ve baglanti testleri')


def ss(b):
    return len(b).to_bytes(4, 'big') + b


def mp(n):
    return ss(n.to_bytes(n.bit_length() // 8 + 1, 'big'))


def make_ppk(key, version, password):
    """PuTTYgen bicimi (test icin). Gercek PuTTYgen dosyalariyla gelistirme sirasinda ayrica karsilastirildi."""
    from cryptography.hazmat.primitives import serialization as S
    from cryptography.hazmat.primitives.asymmetric import ec, rsa
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    pub = base64.b64decode(key.public_key().public_bytes(S.Encoding.OpenSSH, S.PublicFormat.OpenSSH).split()[1])
    algo = pub[4:4 + int.from_bytes(pub[:4], 'big')]
    if isinstance(key, rsa.RSAPrivateKey):
        n = key.private_numbers()
        prv = mp(n.d) + mp(n.p) + mp(n.q) + mp(n.iqmp)
    elif isinstance(key, ec.EllipticCurvePrivateKey):
        prv = mp(key.private_numbers().private_value)
    else:
        prv = ss(key.private_bytes(S.Encoding.Raw, S.PrivateFormat.Raw, S.NoEncryption()))
    pw, enc, extra = password.encode(), b'aes256-cbc' if password else b'none', ''
    if password:
        prv += hashlib.sha1(prv).digest()[:-len(prv) % 16]
    if version == 2:
        k = (hashlib.sha1(b'\0\0\0\0' + pw).digest() + hashlib.sha1(b'\0\0\0\1' + pw).digest())[:32]
        iv, mk, h = bytes(16), hashlib.sha1(b'putty-private-key-file-mac-key' + pw).digest(), hashlib.sha1
    else:
        k = iv = mk = b''
        h = hashlib.sha256
        if password:
            from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
            raw = Argon2id(salt=b'0123456789abcdef', length=80, iterations=3, lanes=1, memory_cost=8192).derive(pw)
            k, iv, mk = raw[:32], raw[32:48], raw[48:]
            extra = 'Key-Derivation: Argon2id\r\nArgon2-Memory: 8192\r\nArgon2-Passes: 3\r\nArgon2-Parallelism: 1\r\nArgon2-Salt: %s\r\n' % b'0123456789abcdef'.hex()
    mac = hmac.new(mk, ss(algo) + ss(enc) + ss('açıklama'.encode()) + ss(pub) + ss(prv), h).hexdigest()
    if password:
        e = Cipher(algorithms.AES(k), modes.CBC(iv)).encryptor()
        prv = e.update(prv) + e.finalize()

    def block(name, b):
        b = base64.b64encode(b).decode()
        rows = [b[i:i + 64] for i in range(0, len(b), 64)]
        return '%s: %d\r\n' % (name, len(rows)) + ''.join(r + '\r\n' for r in rows)
    return ('PuTTY-User-Key-File-%d: %s\r\nEncryption: %s\r\nComment: açıklama\r\n' % (version, algo.decode(), enc.decode()) + block('Public-Lines', pub) + extra +
            block('Private-Lines', prv) + 'Private-MAC: %s\r\n' % mac).encode('utf-8')


if paramiko:
    from cryptography.hazmat.primitives import serialization as S
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa
    keys = {'rsa': rsa.generate_private_key(65537, 2048), 'ed25519': ed25519.Ed25519PrivateKey.generate(), 'ec256': ec.generate_private_key(ec.SECP256R1()), 'ec521': ec.generate_private_key(ec.SECP521R1())}
    try:
        from cryptography.hazmat.primitives.kdf.argon2 import Argon2id  # noqa: F401
        combos = [(2, ''), (2, 'gizli ç'), (3, ''), (3, 'gizli ç')]
    except ImportError:
        combos = [(2, ''), (2, 'gizli ç'), (3, '')]
    bad = []
    for name, key in keys.items():
        want = key.public_key().public_bytes(S.Encoding.OpenSSH, S.PublicFormat.OpenSSH).split()[1].decode()
        for ver, pw in combos:
            f = TMP / 'anahtar'
            f.write_bytes(make_ppk(key, ver, pw))
            if P.load_key(f, pw).get_base64() != want:
                bad.append((name, ver, pw))
            for wrong in ('', 'yanlis') if pw else ():
                try:
                    P.load_key(f, wrong)
                    bad.append((name, ver, 'parolasiz acildi'))
                except P.NeedPassphrase:
                    pass
        for pw in (b'', b'gizli'):
            f.write_bytes(key.private_bytes(S.Encoding.PEM, S.PrivateFormat.OpenSSH, S.BestAvailableEncryption(pw) if pw else S.NoEncryption()))
            if P.load_key(f, pw.decode()).get_base64() != want:
                bad.append((name, 'openssh', pw))
    check('ppk.formats', not bad, bad)
    broken = make_ppk(keys['ed25519'], 3, '').replace(b'Comment: a', b'Comment: b')
    f.write_bytes(broken)
    try:
        P.load_key(f)
        check('ppk.integrity', False)
    except ValueError as exc:
        check('ppk.integrity', 'bozuk' in str(exc))

# ---- arayuz: bu surecteki gercek SSH sunucusuna baglanir
if paramiko and sys.platform.startswith('linux') and os.environ.get('DISPLAY'):
    import fcntl
    import pty
    import signal
    import socket
    import struct
    import termios
    HOST = paramiko.RSAKey(key=rsa.generate_private_key(65537, 2048))
    ppk = TMP / 'sunucu-anahtari'
    ppk.write_bytes(make_ppk(keys['ed25519'], 3, ''))
    good = P.load_key(ppk).get_base64()
    LOG = []

    class Server(paramiko.ServerInterface):
        size, fd = (80, 24), None

        def get_allowed_auths(self, _u): return 'publickey,password'
        def check_auth_publickey(self, _u, key): return paramiko.AUTH_SUCCESSFUL if key.get_base64() == good else paramiko.AUTH_FAILED

        def check_auth_password(self, _u, p):
            LOG.append(('parola', p))
            return paramiko.AUTH_SUCCESSFUL if p == 'dogru' else paramiko.AUTH_FAILED

        def check_channel_request(self, _k, _i): return paramiko.OPEN_SUCCEEDED

        def check_channel_pty_request(self, _c, name, w, h, *_a):
            LOG.append(('pty', name.decode() if isinstance(name, bytes) else name))
            self.size = (w, h)
            return True

        def check_channel_window_change_request(self, _c, w, h, *_a):
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack('HHHH', h, w, 0, 0))
            return True

        def check_channel_shell_request(self, chan):
            pid, self.fd = pty.fork()
            if pid == 0:
                os.execvpe('bash', ['bash', '--norc', '-i'], {'PATH': os.environ['PATH'], 'TERM': 'xterm-256color', 'PS1': '$ ', 'LANG': 'C.UTF-8', 'HOME': str(TMP)})
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack('HHHH', self.size[1], self.size[0], 0, 0))

            def out():
                try:
                    while True:
                        chan.sendall(os.read(self.fd, 32768))
                except (OSError, EOFError):
                    pass
                try:
                    os.waitpid(pid, 0)
                except OSError:
                    pass
                try:
                    chan.close()
                except (OSError, EOFError):
                    pass

            def inp():
                try:
                    while True:
                        b = chan.recv(4096)
                        if not b:
                            break
                        while b:
                            b = b[os.write(self.fd, b):]
                except OSError:
                    pass
                try:
                    os.kill(pid, signal.SIGHUP)
                except OSError:
                    pass
            for fn in (out, inp):
                threading.Thread(target=fn, daemon=True).start()
            return True

    lst = socket.socket()
    lst.bind(('127.0.0.1', 0))
    lst.listen(5)
    port = lst.getsockname()[1]

    def serve():
        while True:
            c, _ = lst.accept()
            tr = paramiko.Transport(c)
            tr.add_server_key(HOST)
            try:
                tr.start_server(server=Server())
                threading.Thread(target=lambda tr=tr: [tr.accept(1) for _ in iter(tr.is_active, False)], daemon=True).start()
            except (paramiko.SSHException, EOFError):
                pass
    threading.Thread(target=serve, daemon=True).start()

    (TMP / 'lad' / 'AGFO' / 'SystemCare').mkdir(parents=True)
    (TMP / 'lad' / 'AGFO' / 'SystemCare' / 'settings.json').write_text('{"auto_update_check": false}', encoding='utf-8')
    import importlib.machinery
    import importlib.util
    ld = importlib.machinery.SourceFileLoader('care_app', str(ROOT / 'app.pyw'))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader('care_app', ld))
    ld.exec_module(m)
    asked = []
    m.messagebox.askyesno = lambda title, text='', **k: asked.append(text) or True
    m.messagebox.showinfo = m.messagebox.showwarning = m.messagebox.showerror = lambda *a, **k: asked.append(a)
    app = m.App()
    app.geometry('1200x800')
    net = app.net

    def pump(until, limit=12.0):
        end = time.time() + limit
        while time.time() < end:
            app.update()
            if until():
                return True
            time.sleep(0.004)
        return False

    def wait(s):
        end = time.time() + s
        pump(lambda: time.time() > end, s + 1)

    wait(.5)
    net._ssh_import_putty([('Deneme', {'HostName': '127.0.0.1', 'PortNumber': port, 'UserName': 'biri', 'PublicKeyFile': str(ppk)})])
    check('gui.import', len(net.ssh_profiles) == 1 and SP.load_profiles() == net.ssh_profiles)
    ws = net.ssh_workspace
    net.ssh_tree.selection_set(net.ssh_profiles[0].id)
    wait(.2)
    net._ssh_open_password()
    sid = ws.book.order[0]
    v = ws.views[sid]

    def text():
        return T.screen_text(v.em)
    check('gui.connect_ppk', pump(lambda: '\n$' in text()) and ws.get(sid).status == 'Bağlı' and ('pty', 'xterm-256color') in LOG, text())
    check('gui.hostkey_once', sum('Parmak izi' in str(a) for a in asked) == 1, asked)
    v.text.focus_force()
    wait(.2)
    for key in ('e', 'c', 'h', 'o', 'space', 't', 'u', 's', 'at', 'Return'):
        v.text.event_generate('<Key-%s>' % key)
    check('gui.typing', pump(lambda: '\ntus@' in text()), text())
    ws.send_callback(sid, 'stty size\r')
    check('gui.size', pump(lambda: '%d %d' % (v.em.rows, v.em.cols) in text()) and v.em.rows > 10, (text(), v.em.rows, v.em.cols))
    app.clipboard_clear()
    app.clipboard_append('echo pano$((40+2))\n')
    v.text.event_generate('<Button-3>', x=40, y=40)
    check('gui.right_click_paste', pump(lambda: 'pano42' in text() or v.em.bracketed) and (ws.send_callback(sid, '\r') or pump(lambda: 'pano42' in text())), text())
    row = next(i for i, ln in enumerate(text().split('\n')) if ln.startswith('pano42'))
    v.refresh()
    line = v.nh + row + 1
    v.text.tag_add('sel', '%d.0' % line, '%d.6' % line)
    v._released()
    check('gui.select_copies', app.clipboard_get() == 'pano42', app.clipboard_get())
    before = (v.em.cols, v.em.rows)
    ws.toggle_big()
    check('gui.big', pump(lambda: v.em.rows > before[1] + 5 and v.em.cols > before[0]) and not app._chrome[0].winfo_ismapped(), (before, v.em.rows))
    ws.send_callback(sid, 'stty size\r')
    check('gui.big_size_sent', pump(lambda: '%d %d' % (v.em.rows, v.em.cols) in text()), text())
    app.tabs.select('SSH sunucularım')
    check('gui.big_leaves', pump(lambda: app._chrome[0].winfo_ismapped() and app._chrome[2].winfo_ismapped() and not ws.big))
    app.tabs.select('SSH oturumları')
    t0 = time.time()
    ws.send_callback(sid, 'clear; seq 1 40000; echo BIT""TI\r')
    check('gui.flood', pump(lambda: '40000\nBITTI' in text(), 30) and v.nh == 5000, (v.nh, time.time() - t0))
    v.refresh()
    top = int(v.text.index('@0,0').split('.')[0])
    check('gui.text_matches_screen', v.text.get('%d.0' % (v.nh + 1), 'end-1c').rstrip() == text().rstrip() and top == v.nh + 1, top)
    ws.send_callback(sid, 'exit\r')
    check('gui.closed', pump(lambda: ws.get(sid).closed) and 'Enter: yeniden bağlan' in text())
    v.text.focus_force()
    wait(.1)
    v.text.event_generate('<Return>')
    check('gui.reconnect', pump(lambda: ws.get(sid).status == 'Bağlı' and text().rstrip().endswith('$')) and len(ws.book.order) == 1, text())
    # parola: anahtarsiz hizli baglanti, once yanlis sonra dogru
    answers = [('yanlis', 0), ('dogru', 0)]
    flags = []
    net._ssh_password_dialog = lambda p, failed=False: flags.append(failed) or answers.pop(0)
    net.ssh_quick_var.set('ssh baska@127.0.0.1:%d' % port)
    net._ssh_quick()
    sid2 = ws.book.order[1]
    check('gui.password', pump(lambda: ws.get(sid2).status == 'Bağlı') and flags == [False, True] and [x for x in LOG if x[0] == 'parola'] == [('parola', 'yanlis'), ('parola', 'dogru')], (flags, LOG))
    ws.toggle_split()
    wait(.4)
    check('gui.split', ws.views[sid].winfo_ismapped() and ws.views[sid2].winfo_ismapped())
    net._ssh_remove_session(sid2)
    check('gui.remove', ws.book.order == [sid] and pump(lambda: v.winfo_ismapped()))
    saved = '\n'.join(p.read_text(encoding='utf-8', errors='replace') for p in (TMP / 'lad').rglob('*') if p.is_file())
    check('gui.no_secret_on_disk', 'dogru' not in saved and 'yanlis' not in saved)
    net._ssh_disconnect_session(sid)
    spare = socket.socket()
    spare.bind(('127.0.0.1', 0))                                       # dinlemeyen port: baglanti reddedilir
    net.ssh_quick_var.set('baska@127.0.0.1:%d' % spare.getsockname()[1])
    net._ssh_quick()
    sid3 = ws.book.order[1]
    check('gui.refused', pump(lambda: ws.get(sid3).status == 'Bağlanamadı') and 'reddedildi' in T.screen_text(ws.views[sid3].em), T.screen_text(ws.views[sid3].em))
    net.close()
else:
    print('ATLANDI arayuz testi (Linux + DISPLAY + paramiko gerekir)')

print('%s: %d hata' % ('BASARISIZ' if FAIL else 'TAMAM', len(FAIL)), flush=True)
os._exit(1 if FAIL else 0)
