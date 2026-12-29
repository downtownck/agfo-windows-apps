# -*- coding: utf-8 -*-
"""SSH baglantisi ve PuTTY uyumu: kayitli PuTTY oturumlari, .ppk anahtarlari (surum 2 ve 3), Pageant / ssh-agent.

Parola, anahtar parolasi ve cozulmus anahtar diske, komut satirina ya da gunluge yazilmaz.
Sunucu anahtari denetimi ssh_password_transport ile ayni dosyayi ve ayni kurallari kullanir.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
from urllib.parse import unquote_to_bytes

import ssh_password_transport as base
from ssh_profiles import SSHProfile, clean_profile, new_profile

PUTTY_KEY = r'Software\SimonTatham\PuTTY\Sessions'


class NeedPassword(Exception):
    """Sunucu parola istiyor ya da verilen parola kabul edilmedi."""


class NeedPassphrase(Exception):
    """Ozel anahtar parolayla korunuyor ya da verilen anahtar parolasi yanlis."""


# ---------------------------------------------------------------------- .ppk
def _s(b):
    return len(b).to_bytes(4, 'big') + b


class _Reader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def string(self):
        n = int.from_bytes(self.data[self.pos:self.pos + 4], 'big')
        out = self.data[self.pos + 4:self.pos + 4 + n]
        if len(out) != n:
            raise ValueError('PPK anahtarı eksik ya da bozuk.')
        self.pos += 4 + n
        return out

    def mpint(self):
        return int.from_bytes(self.string(), 'big')


def is_ppk(data):
    return data.lstrip()[:20].startswith(b'PuTTY-User-Key-File-')


def parse_ppk(data, passphrase=''):
    """PuTTY .ppk (surum 2 / 3) -> cryptography ozel anahtari. Butunluk (MAC) denetlenir."""
    lines = [ln.rstrip(b'\r') for ln in data.strip().split(b'\n')]
    head, blob, i = {}, {}, 0
    while i < len(lines):
        k, _, v = lines[i].partition(b': ')
        i += 1
        if k in (b'Public-Lines', b'Private-Lines'):
            n = int(v)
            blob[k] = base64.b64decode(b''.join(lines[i:i + n]))
            i += n
        else:
            head[k.decode('ascii', 'replace')] = v
    ver = next((int(k[-1]) for k in head if k.startswith('PuTTY-User-Key-File-') and k[-1] in '23'), 0)
    if not ver or len(blob) != 2:
        raise ValueError('Bu PPK sürümü desteklenmiyor. PuTTYgen ile yeniden kaydedin.')
    algo, enc = head['PuTTY-User-Key-File-%d' % ver], head.get('Encryption', b'none')
    public, private = blob[b'Public-Lines'], blob[b'Private-Lines']
    pw = passphrase.encode('utf-8') if enc != b'none' else b''
    if enc not in (b'none', b'aes256-cbc'):
        raise ValueError('PPK şifreleme türü desteklenmiyor.')
    if enc != b'none' and not pw:
        raise NeedPassphrase()
    key = iv = mac_key = b''
    if ver == 2:
        key = (hashlib.sha1(b'\0\0\0\0' + pw).digest() + hashlib.sha1(b'\0\0\0\1' + pw).digest())[:32]
        iv, mac_key = bytes(16), hashlib.sha1(b'putty-private-key-file-mac-key' + pw).digest()
    elif enc != b'none':
        if head.get('Key-Derivation') != b'Argon2id':
            raise ValueError('PPK anahtar türetme yöntemi desteklenmiyor. PuTTYgen ile yeniden kaydedin.')
        try:                                                         # hazir calisma ortaminda ust modul gomulu olmayabilir
            from cryptography.hazmat.bindings._rust import openssl as rust
            Argon2id = rust.kdf.Argon2id
        except (ImportError, AttributeError) as exc:
            raise ValueError('Bu PPK sürümü için PuTTYgen\'de "PPK file version: 2" seçip yeniden kaydedin.') from exc
        mem, passes, lanes = (int(head['Argon2-' + k]) for k in ('Memory', 'Passes', 'Parallelism'))
        if mem > 1 << 20 or passes > 200 or lanes > 64:
            raise ValueError('PPK anahtar türetme ayarları çok yüksek.')
        raw = Argon2id(salt=bytes.fromhex(head['Argon2-Salt'].decode()), length=80, iterations=passes, lanes=lanes, memory_cost=mem).derive(pw)
        key, iv, mac_key = raw[:32], raw[32:48], raw[48:]
    if enc != b'none':
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        if not private or len(private) % 16:
            raise ValueError('PPK anahtarı eksik ya da bozuk.')
        d = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        private = d.update(private) + d.finalize()
    signed = _s(algo) + _s(enc) + _s(head.get('Comment', b'')) + _s(public) + _s(private)
    mac = hmac.new(mac_key, signed, hashlib.sha1 if ver == 2 else hashlib.sha256).hexdigest()
    if not hmac.compare_digest(mac, head.get('Private-MAC', b'').decode('ascii', 'replace').strip().lower()):
        if enc != b'none':
            raise NeedPassphrase()
        raise ValueError('PPK anahtarı bozuk (bütünlük denetimi).')
    pub, prv = _Reader(public), _Reader(private)
    pub.string()
    if algo == b'ssh-rsa':
        from cryptography.hazmat.primitives.asymmetric import rsa
        e, n = pub.mpint(), pub.mpint()
        d, p, q, iqmp = prv.mpint(), prv.mpint(), prv.mpint(), prv.mpint()
        return rsa.RSAPrivateNumbers(p, q, d, rsa.rsa_crt_dmp1(d, p), rsa.rsa_crt_dmq1(d, q), iqmp, rsa.RSAPublicNumbers(e, n)).private_key()
    if algo == b'ssh-ed25519':
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return Ed25519PrivateKey.from_private_bytes(prv.string()[:32].ljust(32, b'\0'))
    if algo.startswith(b'ecdsa-sha2-nistp'):
        from cryptography.hazmat.primitives.asymmetric import ec
        curve = {b'256': ec.SECP256R1, b'384': ec.SECP384R1, b'521': ec.SECP521R1}[algo[-3:]]
        return ec.derive_private_key(prv.mpint(), curve())
    raise ValueError('PPK anahtar türü desteklenmiyor: ' + algo.decode('ascii', 'replace'))


def load_key(path, passphrase=''):
    """.ppk, OpenSSH ya da PEM ozel anahtarini paramiko anahtari olarak yukler."""
    import paramiko
    from cryptography.hazmat.primitives import serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa
    file = Path(path).expanduser()
    if not file.is_file() or file.stat().st_size > 256 * 1024:
        raise ValueError('SSH özel anahtar dosyası bulunamadı: ' + str(file))
    data = file.read_bytes()
    if is_ppk(data):
        key = parse_ppk(data, passphrase)
    else:
        if data.lstrip().startswith((b'ssh-', b'ecdsa-', b'---- BEGIN SSH2 PUBLIC')):
            raise ValueError('Seçilen dosya açık anahtar (.pub). Özel anahtar dosyasını seçin.')
        loader = ser.load_ssh_private_key if b'BEGIN OPENSSH' in data else ser.load_pem_private_key
        try:
            key = loader(data, passphrase.encode('utf-8') if passphrase else None)
        except TypeError as exc:                         # parola gerekli / gereksiz
            if passphrase:
                key = loader(data, None)
            else:
                raise NeedPassphrase() from exc
        except ValueError as exc:
            if passphrase or 'password' in str(exc).lower() or b'ENCRYPTED' in data:
                raise NeedPassphrase() from exc
            raise ValueError('Özel anahtar okunamadı: ' + str(exc)[:160]) from exc
    kinds = ((rsa.RSAPrivateKey, paramiko.RSAKey), (ec.EllipticCurvePrivateKey, paramiko.ECDSAKey), (ed25519.Ed25519PrivateKey, paramiko.Ed25519Key))
    for kind, cls in kinds:
        if isinstance(key, kind):
            text = key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.OpenSSH, ser.NoEncryption()).decode('ascii')
            return cls.from_private_key(io.StringIO(text))
    raise ValueError('Bu anahtar türü desteklenmiyor. Ed25519, ECDSA ya da RSA kullanın.')


# ---------------------------------------------------------------------- PuTTY kayitli oturumlari
def _registry_sessions():
    import winreg
    out = []
    try:
        root = winreg.OpenKey(winreg.HKEY_CURRENT_USER, PUTTY_KEY)
    except OSError:
        return out
    with root:
        for i in range(winreg.QueryInfoKey(root)[0]):
            raw = winreg.EnumKey(root, i)
            values = {}
            with winreg.OpenKey(root, raw) as k:
                for name in ('HostName', 'PortNumber', 'UserName', 'Protocol', 'PublicKeyFile'):
                    try:
                        values[name] = winreg.QueryValueEx(k, name)[0]
                    except OSError:
                        pass
            out.append((raw, values))
    return out


def _session_name(raw):
    b = unquote_to_bytes(raw)
    for enc in ('utf-8', 'mbcs', 'latin-1'):
        try:
            return b.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw


def putty_profiles(existing=(), sessions=None):
    """PuTTY'deki SSH oturumlari -> (yeni profiller, kullanici adi yazilmamis olanlarin adlari, atlanan sayisi)."""
    known = {(p.host.lower(), p.port, p.username) for p in existing}
    names = {p.name for p in existing}
    fresh, no_user, skipped = [], [], 0
    for raw, v in (_registry_sessions() if sessions is None else sessions):
        host = str(v.get('HostName') or '').strip()
        if not host or str(v.get('Protocol') or 'ssh').lower() != 'ssh':
            continue
        user, _, addr = host.rpartition('@')
        user = user or str(v.get('UserName') or '').strip()
        name = _session_name(raw).strip()[:80] or addr
        try:
            p = new_profile(name, addr, int(v.get('PortNumber') or 22), user or 'root', str(v.get('PublicKeyFile') or ''), '')
        except (ValueError, TypeError, RuntimeError):
            skipped += 1
            continue
        if (p.host.lower(), p.port, p.username) in known:
            skipped += 1
            continue
        if name in names:
            p = clean_profile(SSHProfile(p.id, (name[:70] + ' (PuTTY)'), p.host, p.port, p.username, p.key_file, p.note))
        known.add((p.host.lower(), p.port, p.username))
        names.add(p.name)
        fresh.append(p)
        if not user:
            no_user.append(p.name)
    return fresh, no_user, skipped


def find_putty(env=None, exists=os.path.isfile):
    env = os.environ if env is None else env
    found = shutil.which('putty.exe') if env is os.environ else None
    if found:
        return found
    for var, tail in (('ProgramFiles', 'PuTTY'), ('ProgramFiles(x86)', 'PuTTY'), ('LOCALAPPDATA', os.path.join('Programs', 'PuTTY'))):
        if env.get(var):
            path = os.path.join(env[var], tail, 'putty.exe')
            if exists(path):
                return path
    return ''


def putty_argv(profile, exe):
    p = clean_profile(profile)
    args = [exe, '-ssh', '-P', str(p.port), '-l', p.username]
    if p.key_file.lower().endswith('.ppk'):                          # PuTTY yalnizca .ppk okur
        args += ['-i', p.key_file]
    return args + [p.host]


def open_putty(profile):
    exe = find_putty()
    if not exe:
        raise FileNotFoundError('PuTTY bu bilgisayarda bulunamadı.')
    subprocess.Popen(putty_argv(profile, exe), close_fds=True)


# ---------------------------------------------------------------------- oturum
class LiveSession:
    """Tek bir terminal kanali. Yazma ayri is parcacigindadir: buyuk yapistirma arayuzu dondurmaz."""

    def __init__(self, client, channel, profile_id):
        self.client, self.channel, self.profile_id = client, channel, profile_id
        self.closed = threading.Event()
        self._out = queue.Queue()
        threading.Thread(target=self._writer, name='agfo-ssh-write', daemon=True).start()

    def _writer(self):
        while True:
            data = self._out.get()
            if data is None:
                return
            try:
                self.channel.sendall(data)
            except Exception:  # noqa: BLE001 — kanal kapandi; alici is parcacigi durumu bildirir
                return

    def send(self, text):
        if self.closed.is_set() or getattr(self.channel, 'closed', False):
            raise base.SSHTransportError('SSH oturumu kapalı.')
        self._out.put(text.encode('utf-8'))

    def resize(self, cols, rows):
        if not self.closed.is_set():
            try:
                self.channel.resize_pty(width=cols, height=rows)
            except Exception:  # noqa: BLE001
                pass

    def run_receiver(self, callback):
        try:
            while not self.closed.is_set():
                part = self.channel.recv(32768)
                if not part:
                    break
                callback(part)
        except (OSError, EOFError):
            pass
        finally:
            self.close()

    def close(self):
        if self.closed.is_set():
            return
        self.closed.set()
        self._out.put(None)

        def shut():                                                   # ag beklemesi arayuzu durdurmasin
            for x in (self.channel, self.client):
                try:
                    x.close()
                except Exception:  # noqa: BLE001
                    pass
        threading.Thread(target=shut, name='agfo-ssh-close', daemon=True).start()


def connect(profile, approve_host_key, password='', passphrase='', size=(100, 30), trust_file=None, use_agent=True):
    """Once anahtar (profil anahtari ya da Pageant / ssh-agent / %USERPROFILE%\\.ssh), sonra parola.
    Parola gerekirse NeedPassword, anahtar parolasi gerekirse NeedPassphrase verir. Arayuz is parcaciginda cagrilmaz."""
    import paramiko
    p = clean_profile(profile)
    pkey = load_key(p.key_file, passphrase) if p.key_file and not password else None
    auto = use_agent and not pkey and not password
    trust = Path(trust_file) if trust_file else base.known_hosts_path()
    client = paramiko.SSHClient()

    class Ask(paramiko.MissingHostKeyPolicy):
        def missing_host_key(self, ssh_client, hostname, key):
            with base._HOST_KEY_LOCK:
                if trust.is_file():
                    ssh_client.load_host_keys(str(trust))
                    known = ssh_client.get_host_keys().lookup(hostname)
                    if known and key.get_name() in known:
                        if known[key.get_name()] != key:
                            raise paramiko.BadHostKeyException(hostname, key, known[key.get_name()])
                        return
                if not approve_host_key(hostname, key.get_name(), base.fingerprint(key)):
                    raise paramiko.SSHException('Sunucu anahtarı onaylanmadı.')
                ssh_client.get_host_keys().add(hostname, key.get_name(), key)
                trust.parent.mkdir(parents=True, exist_ok=True)
                ssh_client.save_host_keys(str(trust))
                try:
                    os.chmod(trust, 0o600)
                except OSError:
                    pass

    try:
        try:
            client.load_system_host_keys()
        except (OSError, paramiko.SSHException):
            pass
        if trust.is_file():
            client.load_host_keys(str(trust))
        client.set_missing_host_key_policy(Ask())
        try:
            client.connect(p.host, port=p.port, username=p.username, password=password or None, pkey=pkey, timeout=12,
                           auth_timeout=25, banner_timeout=20, allow_agent=auto, look_for_keys=auto)
        except paramiko.BadHostKeyException:
            raise
        except paramiko.AuthenticationException as exc:
            raise NeedPassword(str(exc)[:200]) from exc
        except paramiko.SSHException as exc:
            t = str(exc)
            if 'No authentication methods' in t or 'Too many authentication' in t:
                raise NeedPassword(t[:200]) from exc
            raise
        client.get_transport().set_keepalive(30)
        channel = client.invoke_shell(term='xterm-256color', width=size[0], height=size[1])
        channel.settimeout(None)
        return LiveSession(client, channel, p.id)
    except BaseException:
        client.close()
        raise
