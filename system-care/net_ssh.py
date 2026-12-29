# -*- coding: utf-8 -*-
"""System Care > Ag > SSH: gercek terminal, sekmeler ve PuTTY uyumlu sunucu listesi.

supertools_ui.SuperToolsMixin'in SSH bolumunun yerine gecer (profil dosyasi, parola kasasi ve bilinen sunucu
anahtarlari ayni kalir). Widget'lara yalnizca arayuz is parcaciginda dokunulur; ag verisi record.inbox'ta bekler.
"""
from __future__ import annotations

import codecs
from collections import deque
import os
import threading
import time
import tkinter as tk
from tkinter import font as tkfont, messagebox, scrolledtext, simpledialog, ttk

import ssh_password_transport as sshtransport
import ssh_password_vault as sshvault
import ssh_profiles as sshdata
import ssh_putty as putty
import ssh_term as term
from ssh_workspace import SessionBook

HISTORY = 5000                 # ekranin ustunde tutulan satir
INBOX_LIMIT = 512 * 1024       # arayuz yetisemezse ag tarafi bekler
CHUNK = 48 * 1024              # bir turda islenen veri
DARK16 = ('#1c1c1c', '#e05561', '#7ec16e', '#d8a657', '#5aa2f0', '#c678dd', '#4fc1cf', '#c8ccd4',
          '#767c88', '#ff7a85', '#9ee28c', '#f2c97d', '#86c0ff', '#e0a3f0', '#7fe0ea', '#ffffff')
LIGHT16 = ('#1c1c1c', '#b3202c', '#2c7a1f', '#8a5a00', '#1a56b0', '#8a2fa0', '#0b7285', '#5c6370',
           '#6b7280', '#d02f3c', '#38892a', '#9c6a00', '#2468cf', '#a03dba', '#0c8599', '#2b2f36')


def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _is_dark(c):
    r, g, b = _rgb(c)
    return r * 299 + g * 587 + b * 114 < 128000


def color_hex(n, table):
    if isinstance(n, str):
        return n
    if n < 16:
        return table[n]
    if n < 232:
        n -= 16
        return '#%02x%02x%02x' % tuple(0 if v == 0 else 55 + 40 * v for v in (n // 36, n // 6 % 6, n % 6))
    return '#%02x%02x%02x' % ((8 + 10 * (n - 232),) * 3)


def _mix(a, b, k):
    return '#%02x%02x%02x' % tuple(round(x * (1 - k) + y * k) for x, y in zip(_rgb(a), _rgb(b)))


class TerminalView(tk.Frame):
    """Tek oturumun terminali. Secmek kopyalar, sag tik yapistirir (PuTTY gibi)."""

    def __init__(self, master, workspace, session_id):
        super().__init__(master, bd=0, highlightthickness=2)
        self.ws, self.sid = workspace, session_id
        self.em = term.Terminal(100, 30)
        self.nh = 0
        self.follow, self.selecting, self.focused = True, False, False
        self.cursor_row = None
        self.tags = {}
        self._job = None
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.text = tk.Text(self, wrap='none', undo=False, bd=0, relief='flat', padx=6, pady=4, insertwidth=0, highlightthickness=0,
                            cursor='xterm', font=workspace.font, width=20, height=4, spacing1=0, spacing2=0, spacing3=0)
        self.bar = ttk.Scrollbar(self, orient='vertical', command=self._scrollbar)
        self.text.configure(yscrollcommand=self.bar.set)
        self.text.grid(row=0, column=0, sticky='nsew')
        self.bar.grid(row=0, column=1, sticky='ns')
        self.text.insert('1.0', '\n' * self.em.rows)
        t = self.text
        t.bind('<Key>', self._key)
        for seq in ('<<Paste>>', '<<PasteSelection>>', '<<Cut>>', '<<Clear>>', '<<Undo>>', '<<Redo>>', '<Button-2>', '<ButtonRelease-2>', '<B2-Motion>'):
            t.bind(seq, lambda _e: 'break')
        t.bind('<<Copy>>', lambda _e: self.copy())
        t.bind('<Button-3>', lambda _e: self.paste())
        t.bind('<Control-Button-3>', self._menu)
        t.bind('<Button-1>', self._press)
        t.bind('<ButtonRelease-1>', self._release)
        t.bind('<Configure>', lambda _e: self._later())
        t.bind('<FocusIn>', lambda _e: self._focus(True))
        t.bind('<FocusOut>', lambda _e: self._focus(False))
        t.bind('<MouseWheel>', self._wheel)
        t.bind('<Control-MouseWheel>', lambda e: self.ws.zoom(1 if e.delta > 0 else -1) or 'break')
        for n, d in ((4, 120), (5, -120)):
            t.bind('<Button-%d>' % n, lambda e, d=d: self._wheel(e, d))
        self.retheme()

    # ------------------------------------------------------------------ gorunum
    def retheme(self):
        c = self.ws.colors()
        self.bg, self.fg = c['LOG_BG'], c['LOG_FG']
        self.table = DARK16 if _is_dark(self.bg) else LIGHT16
        self.text.configure(bg=self.bg, fg=self.fg, selectbackground=c['SEL'], selectforeground=c['SEL_FG'], inactiveselectbackground=c['SEL'])
        for st, tag in self.tags.items():
            self._style(tag, st)
        self.text.tag_configure('cur', background=self.fg, foreground=self.bg)
        self.text.tag_configure('cur_off', background=_mix(self.bg, self.fg, 0.35))
        self._border()

    def _border(self):
        c = self.ws.colors()
        on = self.focused and self.ws.split_mode
        self.configure(bg=c['PANEL'], highlightbackground=c['ACCENT'] if on else c['PANEL'], highlightcolor=c['ACCENT'] if on else c['PANEL'])

    def _style(self, tag, st):
        fg, bg, fl = st
        if fl & term.BOLD and isinstance(fg, int) and fg < 8:
            fg += 8
        f = color_hex(fg, self.table) if fg is not None else self.fg
        b = color_hex(bg, self.table) if bg is not None else self.bg
        if fl & term.DIM:
            f = _mix(f, b, 0.4)
        if fl & term.INVERSE:
            f, b = b, f
        if fl & term.HIDDEN:
            f = b
        self.text.tag_configure(tag, foreground=f, background=b, underline=bool(fl & term.UNDER), overstrike=bool(fl & term.STRIKE),
                                font=self.ws.bold if fl & term.BOLD else self.ws.font)
        self.text.tag_raise('sel')

    def _tag(self, st):
        if st == term.PLAIN:
            return ()
        tag = self.tags.get(st)
        if tag is None:
            if len(self.tags) > 4000:                                # 24 bit renk seli: kullanilmayan etiketler birikmesin
                return ()
            tag = self.tags[st] = 's%d' % len(self.tags)
            self._style(tag, st)
            self.text.tag_raise('cur')
            self.text.tag_raise('cur_off')
            self.text.tag_raise('sel')
        return (tag,)

    def _args(self, row, upto=0):
        out = []
        for txt, st in term.runs(row, upto):
            out += [txt, self._tag(st)]
        return out

    def refresh(self):
        """Degisen satirlari cizer. Fareyle secim surerken bekler."""
        e, t = self.em, self.text
        if self.selecting:
            return
        if e.clear_history:
            e.clear_history = False
            if self.nh:
                t.delete('1.0', '%d.0' % (self.nh + 1))
                self.nh = 0
        hist = e.take_history()
        if hist:
            hist = hist[-HISTORY:]
            args = []
            for row in hist:
                args += self._args(row) + ['\n', ()]
            t.insert('%d.0' % (self.nh + 1), *args)
            self.nh += len(hist)
            over = self.nh - HISTORY
            if over > 0:
                t.delete('1.0', '%d.0' % (over + 1))
                self.nh = HISTORY
        have = int(t.index('end-1c').split('.')[0]) - self.nh
        want = e.rows + 1                                            # fazladan bos satir: ekranin ilk satiri tam ustte durabilsin
        if have < want:
            t.insert('end-1c', '\n' * (want - have))
        elif have > want:
            t.delete('%d.end' % (self.nh + want), 'end-1c')
            t.delete('%d.0' % (self.nh + want), 'end-1c')
        dirty = set(e.dirty)
        e.dirty = set()
        if self.cursor_row is not None:
            dirty.add(self.cursor_row)
        dirty.add(e.y)
        for y in sorted(dirty):
            if y < e.rows:
                line = self.nh + y + 1
                t.delete('%d.0' % line, '%d.end' % line)
                a = self._args(e.lines[y], e.x + 1 if y == e.y else 0)
                if a:
                    t.insert('%d.0' % line, *a)
        self.cursor_row = e.y
        if e.cursor_on:
            line, row = self.nh + e.y + 1, e.lines[e.y]
            x = e.x - 1 if e.x and row[e.x][0] == '' else e.x
            col = sum(len(ch) for ch, _s in row[:x])
            t.tag_add('cur' if self.focused else 'cur_off', '%d.%d' % (line, col), '%d.%d' % (line, col + max(1, len(row[x][0]))))
        if self.follow:
            t.yview('%d.0' % (self.nh + 1))

    # ------------------------------------------------------------------ boyut
    def _later(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(60, self.fit)

    def fit(self):
        self._job = None
        if not self.winfo_exists() or not self.text.winfo_ismapped():
            return
        f = self.ws.font
        cols = (self.text.winfo_width() - 12) // max(1, f.measure('0'))
        rows = (self.text.winfo_height() - 8) // max(1, f.metrics('linespace'))
        if cols >= 10 and rows >= 2 and (cols, rows) != (self.em.cols, self.em.rows):
            self.em.resize(cols, rows)
            self.ws.resize_callback(self.sid, cols, rows)
        self.refresh()
        self.ws.show_status()

    # ------------------------------------------------------------------ fare
    def _focus(self, on):
        self.focused = on
        if on:
            self.ws.set_focused(self.sid)
        for tag in ('cur', 'cur_off'):
            self.text.tag_remove(tag, '1.0', 'end')
        self._border()
        self.refresh()

    def _press(self, _e):
        self.selecting = True
        self.text.focus_set()

    def _release(self, _e):
        self.after_idle(self._released)

    def _released(self):
        self.selecting = False
        self.copy()
        self.refresh()

    def copy(self):
        try:
            s = self.text.get('sel.first', 'sel.last')
        except tk.TclError:
            return 'break'
        s = '\n'.join(x.rstrip() for x in s.split('\n'))
        if s.strip():
            self.clipboard_clear()
            self.clipboard_append(s)
        return 'break'

    def copy_all(self):
        self.clipboard_clear()
        self.clipboard_append('\n'.join(x.rstrip() for x in self.text.get('1.0', 'end-1c').split('\n')).rstrip())

    def paste(self):
        self.text.focus_set()
        try:
            s = self.clipboard_get()
        except tk.TclError:
            return 'break'
        if s:
            self._send(term.paste_bytes(s, self.em.bracketed))
        return 'break'

    def _menu(self, e):
        m = tk.Menu(self, tearoff=0)
        for label, cmd in (('Yapıştır', self.paste), ('Tümünü kopyala', self.copy_all), ('Geçmişi temizle', self.clear)):
            m.add_command(label=label, command=cmd)
        m.tk_popup(e.x_root, e.y_root)
        return 'break'

    def clear(self):
        self.em.clear_history = True
        self.follow = True
        self.refresh()

    def _scrollbar(self, *a):
        self.text.yview(*a)
        self._after_scroll()

    def _after_scroll(self):
        self.follow = int(self.text.index('@0,0').split('.')[0]) > self.nh

    def _wheel(self, e, delta=None):
        up = (delta or e.delta) > 0
        if self.em.alt:                                              # less, nano, htop: ok tuslari
            self._send(term.key_bytes('Up' if up else 'Down', '', app_cursor=self.em.app_cursor) * 3)
        else:
            self.text.yview_scroll(-3 if up else 3, 'units')
            self._after_scroll()
        return 'break'

    # ------------------------------------------------------------------ klavye
    def _send(self, data):
        if not data:
            return
        self.follow = True
        if self.text.tag_ranges('sel'):
            self.text.tag_remove('sel', '1.0', 'end')
        self.ws.send_callback(self.sid, data)

    def _key(self, e):
        shift, ctrl = bool(e.state & 0x1), bool(e.state & 0x4)
        alt = bool(e.state & (0x20000 if os.name == 'nt' else 0x8))
        k = e.keysym
        low = k.lower()
        if ctrl and not alt:
            if (low == 'v') or (shift and k == 'Insert'):
                return self.paste()
            if (shift and low == 'c') or k == 'Insert':
                return self.copy()
            if k in ('plus', 'equal', 'KP_Add', 'minus', 'KP_Subtract', '0'):
                self.ws.zoom(0 if k == '0' else -1 if k in ('minus', 'KP_Subtract') else 1)
                return 'break'
        if shift and not ctrl and k == 'Insert':
            return self.paste()
        if shift and not ctrl and k in ('Prior', 'Next') and not self.em.alt:
            self.text.yview_scroll(-1 if k == 'Prior' else 1, 'pages')
            self._after_scroll()
            return 'break'
        if alt and not ctrl and k == 'F4':
            return None                                              # pencereyi kapat
        rec = self.ws.get(self.sid)
        if rec is None:
            return 'break'
        if rec.closed:
            if k in ('Return', 'KP_Enter'):
                self.ws.reconnect_callback(self.sid)
            return 'break'
        self._send(term.key_bytes(k, e.char, shift, ctrl, alt, self.em.app_cursor))
        return 'break'


class TerminalWorkspace(ttk.Frame):
    """Sekmeler + bir ya da alt alta iki terminal."""

    def __init__(self, master, *, colors, send_callback, resize_callback, disconnect_callback, remove_callback, fresh_callback,
                 reconnect_callback, font_size=10, zoom_callback=None, big_callback=None):
        super().__init__(master, style='White.TFrame')
        self.colors = colors
        self.book = SessionBook()
        self.send_callback, self.resize_callback = send_callback, resize_callback
        self.disconnect_callback, self.remove_callback = disconnect_callback, remove_callback
        self.fresh_callback, self.reconnect_callback, self.zoom_callback = fresh_callback, reconnect_callback, zoom_callback
        self.big_callback = big_callback
        self.views, self.chips = {}, {}
        self.focused_id = None
        self.split_mode = False
        self.shown = [None, None]
        size = max(7, min(24, int(font_size)))
        family = 'Consolas'
        try:
            names = set(tkfont.families(self))
            family = next((n for n in ('Cascadia Mono', 'Consolas', 'DejaVu Sans Mono', 'Courier New') if n in names), 'TkFixedFont')
        except tk.TclError:
            pass
        self.font = tkfont.Font(self, family=family, size=size)
        self.bold = tkfont.Font(self, family=family, size=size, weight='bold')
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        head = ttk.Frame(self, style='White.TFrame')
        head.grid(row=0, column=0, sticky='ew', padx=12, pady=(10, 4))
        ttk.Button(head, text='+ Yeni', command=fresh_callback).pack(side='left')
        self.mode_button = ttk.Button(head, text='Alt alta iki', command=self.toggle_split)
        self.mode_button.pack(side='left', padx=(6, 0))
        self.again = ttk.Button(head, text='Yeniden bağlan', command=lambda: self.focused_id and self.reconnect_callback(self.focused_id))
        self.again.pack(side='left', padx=(6, 0))
        ttk.Button(head, text='Bağlantıyı kes', command=lambda: self.focused_id and self.disconnect_callback(self.focused_id)).pack(side='left', padx=(6, 0))
        self.big = False
        self.big_button = ttk.Button(head, text='Büyüt', command=self.toggle_big)
        self.big_button.pack(side='right', padx=(6, 0))
        ttk.Button(head, text='A+', width=3, command=lambda: self.zoom(1)).pack(side='right')
        ttk.Button(head, text='A−', width=3, command=lambda: self.zoom(-1)).pack(side='right', padx=(0, 4))
        self.tabbar = tk.Frame(self)
        self.tabbar.grid(row=1, column=0, sticky='ew', padx=12)
        self.stage = tk.Frame(self)
        self.stage.grid(row=2, column=0, sticky='nsew', padx=12, pady=(2, 4))
        self.stage.columnconfigure(0, weight=1)
        self.stage.rowconfigure(0, weight=1, uniform='t')
        self.empty = ttk.Label(self.stage, text='Açık oturum yok', style='Info.TLabel')
        self.empty.grid(row=0, column=0)
        self.status = tk.StringVar()
        ttk.Label(self, textvariable=self.status, style='Info.TLabel').grid(row=3, column=0, sticky='w', padx=14, pady=(0, 6))
        self.retheme()

    # ------------------------------------------------------------------ gorunum
    def retheme(self):
        c = self.colors()
        self.tabbar.configure(bg=c['PANEL'])
        self.stage.configure(bg=c['PANEL'])
        for v in self.views.values():
            v.retheme()
            v.em.dirty.update(range(v.em.rows))
            v.refresh()
        self._chips()

    def zoom(self, step):
        size = max(7, min(24, 10 if step == 0 else self.font.cget('size') + step))
        self.font.configure(size=size)
        self.bold.configure(size=size)
        for v in self.views.values():
            v._later()
        if self.zoom_callback:
            self.zoom_callback(size)

    def toggle_big(self, on=None):
        """Terminali tum pencereye yayar (ust baslik, menu ve gunluk gizlenir)."""
        on = (not self.big) if on is None else on
        if on == self.big or not self.big_callback:
            return
        self.big = on
        self.big_button.configure(text='Küçült' if on else 'Büyüt')
        self.big_callback(on)

    def _chips(self):
        c = self.colors()
        for sid, chip in self.chips.items():
            rec = self.book.get(sid)
            if rec is None:
                continue
            on = sid == self.focused_id
            bg = c['SEL'] if on else c['PANEL2']
            dot = c['OK_C'] if rec.transport and not rec.closed else c['MUTED'] if rec.closed else c['WARN']
            frame, d, name, x = chip
            frame.configure(bg=bg)
            d.configure(bg=bg, fg=dot)
            name.configure(bg=bg, fg=c['SEL_FG'] if on else c['FG'], text=rec.label if len(rec.label) < 25 else rec.label[:23] + '…')
            x.configure(bg=bg, fg=c['SEL_FG'] if on else c['MUTED'])
        self.show_status()

    def show_status(self):
        rec, v = self.book.get(self.focused_id), self.views.get(self.focused_id)
        self.status.set('' if not rec else '%s  ·  %s@%s:%s  ·  %d×%d' % (rec.status, rec.profile.username, rec.profile.host, rec.profile.port, v.em.cols, v.em.rows))

    def _layout(self):
        order = self.book.order
        a, b = self.shown
        a = a if a in order else None
        b = b if b in order and self.split_mode else None
        f = self.focused_id if self.focused_id in order else (order[-1] if order else None)
        if f not in (a, b):
            a = f
        if self.split_mode and b is None:
            b = next((s for s in order if s != a), None)
        self.shown, self.focused_id = [a, b], f
        self.empty.grid_remove() if order else self.empty.grid()
        for sid, v in self.views.items():
            if sid not in (a, b):
                v.grid_remove()
        self.stage.rowconfigure(1, weight=1 if b else 0, uniform='t' if b else '')
        for i, sid in enumerate((a, b)):
            if sid:
                self.views[sid].grid(row=i, column=0, sticky='nsew')
                self.views[sid]._border()
        self._chips()

    def toggle_split(self):
        self.split_mode = not self.split_mode
        self.mode_button.configure(text='Tek terminal' if self.split_mode else 'Alt alta iki')
        if not self.split_mode:
            self.shown = [self.focused_id, None]
        self._layout()

    def select(self, sid):
        """Sekmeye basinca oturum, odaktaki yarida acilir."""
        if not self.book.get(sid):
            return
        if sid not in self.shown:
            i = self.shown.index(self.focused_id) if self.focused_id in self.shown else 0
            self.shown[i] = sid
        self.focused_id = sid
        self._layout()
        self.views[sid].text.focus_set()

    def set_focused(self, sid):
        if sid and sid != self.focused_id:
            self.focused_id = sid
            self._chips()

    # ------------------------------------------------------------------ oturumlar (supertools_ui ile ayni arayuz)
    def get(self, sid):
        return self.book.get(sid)

    def add_session(self, profile):
        rec = self.book.create(profile)
        self.prepare(rec)
        view = self.views[rec.id] = TerminalView(self.stage, self, rec.id)
        frame = tk.Frame(self.tabbar, cursor='hand2')
        dot, name, x = tk.Label(frame, text='●', font=('Segoe UI', 8)), tk.Label(frame, font=('Segoe UI', 9)), tk.Label(frame, text='✕', font=('Segoe UI', 8))
        for w, pad in ((dot, (8, 2)), (name, (0, 4)), (x, (2, 8))):
            w.pack(side='left', padx=pad, pady=4)
        for w in (frame, dot, name):
            w.bind('<Button-1>', lambda _e, s=rec.id: self.select(s))
        for w in (frame, dot, name, x):
            w.bind('<Button-2>', lambda _e, s=rec.id: self.remove_callback(s))
        x.bind('<Button-1>', lambda _e, s=rec.id: self.remove_callback(s))
        frame.pack(side='left', padx=(0, 4))
        self.chips[rec.id] = (frame, dot, name, x)
        self.select(rec.id)
        view.em.feed('%s@%s:%s\r\n' % (profile.username, profile.host, profile.port))
        view.refresh()
        return rec

    @staticmethod
    def prepare(rec):
        rec.inbox, rec.inbox_size, rec.ended = deque(), 0, False
        rec.transport, rec.closed, rec.cancelled = None, False, False
        rec.decoder = codecs.getincrementaldecoder('utf-8')('replace')
        rec.attempt = getattr(rec, 'attempt', 0) + 1

    def set_status(self, sid, status, *, transport=None, closed=None):
        rec = self.get(sid)
        if rec is None or (rec.cancelled and transport is not None):
            if transport:
                transport.close()
            return False
        rec.status = status
        if transport is not None:
            rec.transport = transport
            em = self.views[sid].em
            self.resize_callback(sid, em.cols, em.rows)
        if closed is not None:
            rec.closed = closed
        self._chips()
        return True

    def append(self, sid, text):
        """Uygulamanin kendi notu (sunucu ciktisi pump ile gelir)."""
        v = self.views.get(sid)
        if v:
            v.em.feed('\x1b[0;2m' + text.strip('\n').replace('\n', '\r\n') + '\x1b[0m\r\n')
            v.refresh()

    def pump(self):
        """Bekleyen veriyi isler; islenen oturum varsa True."""
        busy, ended = False, []
        for sid in list(self.book.order):
            rec, v = self.get(sid), self.views.get(sid)
            if rec is None or v is None:
                continue
            took = 0
            while rec.inbox and took < CHUNK:
                part = rec.inbox.popleft()
                rec.inbox_size -= len(part)
                took += len(part)
                v.em.feed(rec.decoder.decode(part))
            if took:
                busy = True
                for r in v.em.replies:
                    self.send_callback(sid, r)
                v.em.replies = []
                if v.em.bell:
                    v.em.bell = False
                    self.bell()
                if v.winfo_ismapped() or len(v.em.history) > 500:
                    v.refresh()
            elif rec.ended:
                rec.ended = False
                ended.append(sid)
        return busy, ended

    def remove(self, sid):
        rec = self.book.remove(sid)
        if rec is None:
            return None
        self.views.pop(sid).destroy()
        self.chips.pop(sid)[0].destroy()
        self.shown = [None if s == sid else s for s in self.shown]
        if self.focused_id == sid:
            self.focused_id = next((s for s in self.shown if s), None)
        self._layout()
        if self.focused_id:
            self.views[self.focused_id].text.focus_set()
        return rec

    def close_all(self):
        self.book.close_all()


class SshPages:
    """NetTools'a karisan bolum: sunucu listesi sayfasi, baglanma akisi ve terminal sayfasi."""

    # ------------------------------------------------------------------ SSH sunucularim
    def _build_ssh_tab(self):
        page = self.tab_ssh
        page.columnconfigure(1, weight=1)
        page.rowconfigure(1, weight=1)
        head = ttk.Frame(page, style='White.TFrame')
        head.grid(row=0, column=0, columnspan=2, sticky='ew', padx=14, pady=(14, 10))
        ttk.Label(head, text='SSH sunucularım', style='Section.TLabel').pack(side='left')
        ttk.Button(head, text='Bağlan', style='Blue.TButton', command=self._ssh_quick).pack(side='right')
        self.ssh_quick_var = tk.StringVar()
        q = ttk.Entry(head, textvariable=self.ssh_quick_var, width=34)
        q.pack(side='right', padx=(6, 6))
        q.bind('<Return>', lambda _e: self._ssh_quick())
        ttk.Label(head, text='kullanıcı@adres:port', style='Info.TLabel').pack(side='right')

        left = ttk.Frame(page, style='White.TFrame')
        left.grid(row=1, column=0, sticky='nsw', padx=(14, 14))
        left.rowconfigure(0, weight=1)
        self.ssh_tree = ttk.Treeview(left, columns=('name', 'host', 'user', 'port'), show='headings', selectmode='browse', height=11)
        for col, title, width in (('name', 'Ad', 140), ('host', 'Adres', 150), ('user', 'Kullanıcı', 90), ('port', 'Port', 54)):
            self.ssh_tree.heading(col, text=title)
            self.ssh_tree.column(col, width=width, stretch=False)
        self.ssh_tree.grid(row=0, column=0, sticky='nsew')
        sb = ttk.Scrollbar(left, orient='vertical', command=self.ssh_tree.yview)
        sb.grid(row=0, column=1, sticky='ns')
        self.ssh_tree.configure(yscrollcommand=sb.set)
        self.ssh_tree.bind('<<TreeviewSelect>>', lambda _e: self._ssh_selected())
        self.ssh_tree.bind('<Double-Button-1>', lambda e: self.ssh_tree.identify_row(e.y) and self._ssh_open_password())
        self.ssh_tree.bind('<Return>', lambda _e: self._ssh_open_password())
        bar = ttk.Frame(left, style='White.TFrame')
        bar.grid(row=1, column=0, columnspan=2, sticky='ew', pady=(9, 0))
        for text, cmd in (('Yeni', self._ssh_new), ('Sil', self._ssh_delete), ("PuTTY'den al", self._ssh_import_putty), ('Ağdan al', self._ssh_from_selected)):
            ttk.Button(bar, text=text, command=cmd).pack(side='left', padx=(0, 5))

        right = ttk.Frame(page, style='White.TFrame')
        right.grid(row=1, column=1, sticky='nsew', padx=(0, 14))
        right.columnconfigure(1, weight=1)
        right.rowconfigure(9, weight=1)
        self.ssh_form_id = None
        self.ssh_name_var, self.ssh_host_var, self.ssh_key_var, self.ssh_note_var = (tk.StringVar() for _ in range(4))
        self.ssh_port_var, self.ssh_user_var = tk.StringVar(value='22'), tk.StringVar(value='root')
        for i, (name, var) in enumerate((('Ad', self.ssh_name_var), ('Adres', self.ssh_host_var), ('Port', self.ssh_port_var), ('Kullanıcı', self.ssh_user_var),
                                         ('Anahtar (.ppk, OpenSSH)', self.ssh_key_var), ('Not', self.ssh_note_var))):
            ttk.Label(right, text=name, style='White.TLabel').grid(row=i, column=0, sticky='w', pady=(0, 6))
            ttk.Entry(right, textvariable=var).grid(row=i, column=1, sticky='ew', padx=(10, 0), pady=(0, 6))
            if var is self.ssh_key_var:
                ttk.Button(right, text='Seç', command=self._ssh_choose_key).grid(row=i, column=2, padx=(6, 0), pady=(0, 6))
        acts = ttk.Frame(right, style='White.TFrame')
        acts.grid(row=6, column=0, columnspan=3, sticky='ew', pady=(4, 4))
        ttk.Button(acts, text='Bağlan', style='Blue.TButton', command=self._ssh_open_password).pack(side='left')
        ttk.Button(acts, text='Kaydet', command=self._ssh_save).pack(side='left', padx=(6, 0))
        ttk.Button(acts, text='PuTTY ile aç', command=self._ssh_open_in_putty).pack(side='left', padx=(6, 0))
        self.ssh_more = ttk.Button(acts, text='Diğer ▾', command=self._ssh_more_menu)
        self.ssh_more.pack(side='left', padx=(6, 0))
        self.ssh_remember_var = tk.StringVar()
        ttk.Label(right, textvariable=self.ssh_remember_var, style='Info.TLabel').grid(row=7, column=0, columnspan=3, sticky='w', pady=(0, 8))
        self.ssh_command_var = tk.StringVar(value='uptime && df -h')
        ttk.Label(right, text='Tek komut', style='White.TLabel').grid(row=8, column=0, sticky='w')
        ttk.Entry(right, textvariable=self.ssh_command_var).grid(row=8, column=1, sticky='ew', padx=(10, 0))
        ttk.Button(right, text='Çalıştır', command=self._ssh_execute).grid(row=8, column=2, padx=(6, 0))
        self.ssh_output = scrolledtext.ScrolledText(right, wrap='word', font=('Consolas', 9), padx=9, pady=8, height=8, bd=0, relief='flat')
        self.ssh_output.grid(row=9, column=0, columnspan=3, sticky='nsew', pady=(8, 0))
        self.ssh_output.configure(state='disabled')
        self.ssh_live_var, self.ssh_hide_input = tk.StringVar(), tk.BooleanVar(value=False)
        self.ssh_connect_busy = False
        self._ssh_vault_lock = threading.RLock()
        self._ssh_vault = sshvault.SSHPasswordVault()
        self.ssh_status_var = tk.StringVar()
        ttk.Label(page, textvariable=self.ssh_status_var, style='Info.TLabel', wraplength=1000).grid(row=2, column=0, columnspan=2, sticky='w', padx=14, pady=(8, 10))
        self.ssh_corrupt = False
        try:
            self.ssh_profiles = sshdata.load_profiles()
        except ValueError as exc:
            self.ssh_profiles, self.ssh_corrupt = [], True
            self.ssh_status_var.set(str(exc) + ' · Dosya korunuyor; düzelmeden kayıt yapılamaz.')
        self._ssh_refresh()
        try:
            self._ssh_vault.prune()
        except (sshvault.VaultError, OSError) as exc:
            self.ssh_status_var.set('SSH parola kasası okunamadı: ' + str(exc))
        self._ssh_update_remember_status()
        self.after(60000, self._ssh_regular_cleanup)

    def _ssh_new(self):
        super()._ssh_new()
        self.ssh_user_var.set('root')

    def _ssh_more_menu(self):
        m = tk.Menu(self, tearoff=0)
        for label, cmd in (('Portu dene', self._ssh_test_port), ("Windows Terminal'de aç", self._ssh_terminal), (None, None),
                           ('Bu parolayı unut', self._ssh_forget_current), ('Tüm parolaları unut', self._ssh_forget_all)):
            m.add_separator() if label is None else m.add_command(label=label, command=cmd)
        m.tk_popup(self.ssh_more.winfo_rootx(), self.ssh_more.winfo_rooty() + self.ssh_more.winfo_height())

    def _ssh_update_remember_status(self):
        super()._ssh_update_remember_status()
        if 'parola yok' in self.ssh_remember_var.get() or not self.ssh_form_id:
            self.ssh_remember_var.set('')

    def _ssh_import_putty(self, sessions=None):
        if self.ssh_corrupt:
            return
        if sessions is None and os.name != 'nt':
            return
        try:
            fresh, no_user, skipped = putty.putty_profiles(self.ssh_profiles, sessions)
        except OSError as exc:
            messagebox.showerror('PuTTY', str(exc))
            return
        fresh = fresh[:max(0, sshdata.MAX_PROFILES - len(self.ssh_profiles))]
        if not fresh:
            self.ssh_status_var.set("PuTTY'de yeni SSH oturumu yok." + (' %d oturum zaten listede.' % skipped if skipped else ''))
            return
        if not messagebox.askyesno('PuTTY', '%d oturum eklensin mi?\n\n%s' % (len(fresh), '\n'.join('%s  —  %s@%s:%s' % (p.name, p.username, p.host, p.port)
                                                                                                 for p in fresh[:15]) + ('\n…' if len(fresh) > 15 else ''))):
            return
        values = sorted(self.ssh_profiles + fresh, key=lambda x: x.name.lower())
        try:
            sshdata.save_profiles(values)
        except (ValueError, OSError) as exc:
            messagebox.showerror('PuTTY', str(exc))
            return
        self.ssh_profiles = values
        self._ssh_refresh()
        self.ssh_status_var.set('%d oturum eklendi.' % len(fresh) + (' Kullanıcı adı root yazıldı, denetleyin: ' + ', '.join(no_user[:6]) if no_user else ''))

    def _ssh_open_in_putty(self):
        p = self._ssh_current()
        if not p:
            return
        try:
            putty.open_putty(p)
            self.ssh_status_var.set('PuTTY açıldı: ' + p.name)
        except (OSError, ValueError) as exc:
            messagebox.showwarning('PuTTY', str(exc))

    def _ssh_quick(self):
        s = self.ssh_quick_var.get().strip()
        if s.lower().startswith('ssh '):
            s = s[4:].strip()
        if not s:
            return
        user, _, addr = s.rpartition('@')
        host, sep, port = addr.rpartition(':')
        if not sep or not port.isdigit() or ':' in host:
            host, port = addr, '22'
        user = user or 'root'
        found = next((p for p in self.ssh_profiles if p.host.lower() == host.lower() and p.port == int(port) and p.username == user), None)
        if not found:
            try:
                found = sshdata.new_profile(host[:80], host, int(port), user)
            except (ValueError, RuntimeError) as exc:
                messagebox.showwarning('SSH', str(exc))
                return
        self._ssh_open_password(profile_override=found)

    # ------------------------------------------------------------------ baglanma
    def _ssh_saved(self, profile):
        return any(p == profile for p in self.ssh_profiles)

    def _ssh_open_password(self, failed=False, profile_override=None):
        """Adi eski surumden: artik once anahtar / Pageant denenir, gerekirse parola sorulur."""
        if self.ssh_connect_busy:
            return
        profile = profile_override or self._ssh_current()
        if not profile:
            return
        if not sshtransport.available():
            if not messagebox.askyesno('SSH', 'SSH bileşeni (Paramiko) kurulsun mu?'):
                return
            self.ssh_connect_busy = True
            self.ssh_status_var.set('SSH bileşeni kuruluyor…')
            threading.Thread(target=lambda: self.msg_queue.put(('ssh_lib_installed', sshtransport.install_optional_dependency())),
                             daemon=True, name='agfo-paramiko-install').start()
            return
        record = self.ssh_workspace.add_session(profile)
        self._switch_view('ssh_sessions')
        self.ssh_workspace.select(record.id)
        self._ssh_begin(record, ask=failed)

    def _ssh_begin(self, record, ask=False):
        cached = None
        if not ask and os.name == 'nt' and self._ssh_saved(record.profile):
            try:
                with self._ssh_vault_lock:
                    cached = self._ssh_vault.get(record.profile)
            except (sshvault.VaultError, OSError) as exc:
                self.ssh_status_var.set('Parola kasası okunamadı: ' + str(exc))
        if ask:
            self._ssh_ask(record.id, record.attempt, 'password', False)
        else:
            self._ssh_run(record, password=cached or '', cached=bool(cached))

    def _ssh_reconnect(self, session_id):
        record = self.ssh_workspace.get(session_id)
        if not record or not (record.closed or record.transport):
            return
        if record.transport:
            record.transport.close()
        self.ssh_workspace.prepare(record)
        self.ssh_workspace.views[session_id].em.feed('\x1b[?1049l\x1b[!p\x1b[?1l\x1b[?2004l\r\n')
        self.ssh_workspace.set_status(session_id, 'Bağlanıyor…', closed=False)
        self.ssh_workspace.select(session_id)
        self._ssh_begin(record)

    def _ssh_run(self, record, password='', passphrase='', hours=0, cached=False):
        sid, attempt, profile = record.id, record.attempt, record.profile
        em = self.ssh_workspace.views[sid].em
        size = (em.cols, em.rows)
        put = self.msg_queue.put

        def alive():
            r = self.ssh_workspace.get(sid)
            return r is record and r.attempt == attempt and not r.cancelled

        def deliver(data):
            while alive() and record.inbox_size > INBOX_LIMIT:
                time.sleep(0.01)
            if alive():
                record.inbox_size += len(data)
                record.inbox.append(data)

        def work():
            session = None
            try:
                session = putty.connect(profile, self._ssh_approve_host_key, password, passphrase, size)
                if not alive():
                    session.close()
                    return
                kept = False
                if hours and password:
                    try:
                        with self._ssh_vault_lock:
                            self._ssh_vault.remember(profile, password, hours)
                        kept = True
                    except (sshvault.VaultError, OSError, ValueError):
                        put(('ssh_vault_warning', 'Bağlantı kuruldu, parola kasaya kaydedilemedi.'))
                put(('ssh_live_connected', (sid, session, profile.name, kept)))
                session.run_receiver(deliver)
                if alive():
                    record.ended = True
            except putty.NeedPassphrase:
                put(('ssh_need', (sid, attempt, 'passphrase', bool(passphrase))))
            except putty.NeedPassword:
                if cached:
                    try:
                        with self._ssh_vault_lock:
                            self._ssh_vault.forget(profile.id)
                    except (sshvault.VaultError, OSError):
                        pass
                put(('ssh_need', (sid, attempt, 'password', bool(password))))
            except Exception as exc:  # noqa: BLE001
                if session:
                    session.close()
                if exc.__class__.__name__ == 'BadHostKeyException':
                    text = 'Sunucunun SSH anahtarı değişmiş. Güvenlik için bağlanılmadı.'
                elif isinstance(exc, TimeoutError):
                    text = 'Sunucu yanıt vermedi. Adresi ve portu denetleyin; SSH kapalı olabilir.'
                elif isinstance(exc, ConnectionRefusedError) or exc.__class__.__name__ == 'NoValidConnectionsError':
                    text = 'Bağlantı reddedildi. Sunucuda SSH kapalı olabilir ya da port yanlış.'
                else:
                    text = str(exc)[:300] or exc.__class__.__name__
                put(('ssh_failed', (sid, attempt, text)))
        threading.Thread(target=work, name='agfo-ssh-live-' + sid[:8], daemon=True).start()

    def _ssh_ask(self, sid, attempt, kind, failed):
        record = self.ssh_workspace.get(sid)
        if record is None or record.attempt != attempt or record.cancelled:
            return
        if kind == 'passphrase':
            value = simpledialog.askstring('Anahtar parolası', ('Parola yanlış.\n' if failed else '') + 'Anahtar parolası: ' + os.path.basename(record.profile.key_file),
                                           show='*', parent=self.app)
            args = {'passphrase': value} if value else None
        else:
            got = self._ssh_password_dialog(record.profile, failed=failed)
            args = {'password': got[0], 'hours': got[1] if os.name == 'nt' and self._ssh_saved(record.profile) else 0} if got else None
        if self.ssh_workspace.get(sid) is not record or record.cancelled:
            return
        if not args:
            self._pending_cmd.pop(record.profile.id, None)
            self._ssh_stopped(sid, 'Vazgeçildi')
            return
        self.ssh_workspace.views[sid].text.focus_set()
        self._ssh_run(record, **args)

    def _ssh_stopped(self, sid, status, detail=''):
        if self.ssh_workspace.set_status(sid, status, closed=True):
            self.ssh_workspace.append(sid, '\n[%s — Enter: yeniden bağlan]' % (detail or status))

    def _ssh_message(self, kind, payload):
        """NetTools._handle'dan once calisir; tuketilen ileti icin True."""
        if kind == 'ssh_need':
            self._ssh_ask(*payload)
        elif kind == 'ssh_failed':
            sid, attempt, text = payload
            record = self.ssh_workspace.get(sid)
            if record and record.attempt == attempt and not record.cancelled:
                self._pending_cmd.pop(record.profile.id, None)
                self._ssh_stopped(sid, 'Bağlanamadı', text)
                self.ssh_status_var.set(record.label + ': ' + text)
        else:
            return False
        return True

    def _ssh_pump(self):
        """Sunucu ciktisini isler. Donus: sonraki turun beklemesi (ms)."""
        ws = getattr(self, 'ssh_workspace', None)
        if ws is None or not ws.book.order:
            return 100
        busy, ended = ws.pump()
        for sid in ended:
            self._ssh_stopped(sid, 'Kapandı')
        return 5 if busy else 15

    # ------------------------------------------------------------------ SSH oturumlari
    def _build_ssh_workspace_tab(self):
        page = self.tab_ssh_sessions
        page.columnconfigure(0, weight=1)
        page.rowconfigure(0, weight=1)

        def keep_size(size):
            self.options['terminal_font'] = size
        try:
            size = int(self.options.get('terminal_font', 10))
        except (TypeError, ValueError):
            size = 10
        self.ssh_workspace = TerminalWorkspace(
            page, colors=self.colors, send_callback=self._ssh_send_for_session, resize_callback=self._ssh_resize, disconnect_callback=self._ssh_disconnect_session,
            remove_callback=self._ssh_remove_session, fresh_callback=lambda: self._switch_view('ssh'), reconnect_callback=self._ssh_reconnect,
            font_size=size, zoom_callback=keep_size, big_callback=getattr(self.app, 'big_view', None))
        self.ssh_workspace.grid(row=0, column=0, sticky='nsew')

    def _ssh_send_for_session(self, session_id, text):
        record = self.ssh_workspace.get(session_id)
        if not record or not record.transport or record.closed:
            return
        try:
            record.transport.send(text)
        except (sshtransport.SSHTransportError, ValueError, OSError):
            pass                                                      # alici is parcacigi kapanisi bildirir

    def _ssh_resize(self, session_id, cols, rows):
        record = self.ssh_workspace.get(session_id)
        if record and record.transport and not record.closed and hasattr(record.transport, 'resize'):
            record.transport.resize(cols, rows)

    def _ssh_disconnect_session(self, session_id):
        record = self.ssh_workspace.get(session_id)
        if not record or record.closed:
            return
        record.cancelled = True
        if record.transport:
            record.transport.close()
        self._ssh_stopped(session_id, 'Bağlantı kesildi')

    def _ssh_remove_session(self, session_id):
        record = self.ssh_workspace.get(session_id)
        if record and record.transport and not record.closed and not messagebox.askyesno('SSH', '"%s" bağlantısı kesilip sekme kapatılsın mı?' % record.label):
            return
        super()._ssh_remove_session(session_id)
        self.ssh_status_var.set('')
