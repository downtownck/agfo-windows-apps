# -*- coding: utf-8 -*-
"""Terminal cekirdegi (xterm-256color'un gunluk kullanilan bolumu). Arayuz ve ag icermez; yalnizca standart kutuphane.

feed(metin) ekrani gunceller. Arayuz: take_history() ekrandan yukari cikan satirlar, dirty degisen satirlar,
replies sunucuya gonderilecek yanitlar. Hucre = (karakter, stil); genis karakterin ikinci hucresi ('', stil).
Stil = (yazi, zemin, bayrak); renk None, 0-255 ya da '#rrggbb'.
"""
from __future__ import annotations

import re
import unicodedata

BOLD, DIM, ITALIC, UNDER, INVERSE, STRIKE, HIDDEN = 1, 2, 4, 8, 16, 32, 64
PLAIN = (None, None, 0)
BLANK = (' ', PLAIN)
MAX_PENDING = 65536
_PRINT = re.compile(r'[^\x00-\x1f\x7f-\x9f]+')
_CSI = re.compile(r'\x1b\[([<=>?]?)([0-9;:]*)([ -/]*)([@-~])')
_CSI_PART = re.compile(r'\x1b\[[0-?]*[ -/]*\Z')
_LINES = dict(zip('`afgjklmnopqrstuvwxyz{|}~', '◆▒°±┘┐┌└┼⎺⎻─⎼⎽├┤┴┬│≤≥π≠£·'))
_SGR_ON = {1: BOLD, 2: DIM, 3: ITALIC, 4: UNDER, 7: INVERSE, 8: HIDDEN, 9: STRIKE, 21: UNDER}
_SGR_OFF = {22: BOLD | DIM, 23: ITALIC, 24: UNDER, 27: INVERSE, 28: HIDDEN, 29: STRIKE}


def char_width(ch):
    if ch < '\u0300':
        return 1
    if unicodedata.category(ch) in ('Mn', 'Me', 'Cf'):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in 'WF' else 1


class Terminal:
    def __init__(self, cols=80, rows=24):
        self.cols, self.rows = max(2, cols), max(2, rows)
        self.replies = []
        self.history = []
        self.title = ''
        self.bell = False
        self.clear_history = False
        self._rest = ''
        self.reset()

    # ------------------------------------------------------------------ durum
    def reset(self):
        self.style = PLAIN
        self.main = [self._line() for _ in range(self.rows)]
        self.other = None                               # tam ekran uygulama acikken ana ekran burada bekler
        self.lines = self.main
        self.x = self.y = 0
        self.top, self.bottom = 0, self.rows - 1
        self.pending = False
        self.autowrap, self.insert, self.origin, self.newline = True, False, False, False
        self.cursor_on, self.app_cursor, self.app_keypad, self.bracketed = True, False, False, False
        self.g = ['B', 'B']
        self.shift = 0
        self.last = ' '
        self.saved = {}
        self.tabs = set(range(8, 1000, 8))
        self.dirty = set(range(self.rows))

    @property
    def alt(self):
        return self.other is not None

    def _blank(self):
        return (' ', (None, self.style[1], 0)) if self.style[1] is not None else BLANK

    def _line(self):
        return [self._blank()] * self.cols

    def take_history(self):
        out, self.history = self.history, []
        return out

    def resize(self, cols, rows):
        cols, rows = max(2, cols), max(2, rows)
        if (cols, rows) == (self.cols, self.rows):
            return
        for main in (True, False):
            buf = (self.other if self.alt else self.lines) if main else (self.lines if self.alt else None)
            if buf is None:
                continue
            live = buf is self.lines
            y = self.y if live else self.saved.get('alt', (0, 0))[1]
            while len(buf) > rows:
                if y < len(buf) - 1:                    # imlecin altindaki bos satirlar once gider
                    buf.pop()
                else:
                    gone = buf.pop(0)
                    y -= 1
                    if main:
                        self.history.append(gone)
            while len(buf) < rows:
                buf.append([BLANK] * cols)
            for row in buf:
                if len(row) < cols:
                    row.extend([BLANK] * (cols - len(row)))
            if live:
                self.y = max(0, y)
            elif 'alt' in self.saved:
                s = self.saved['alt']
                self.saved['alt'] = (min(s[0], cols - 1), max(0, y)) + s[2:]
        self.cols, self.rows = cols, rows
        self.x, self.y = min(self.x, cols - 1), min(self.y, rows - 1)
        self.top, self.bottom, self.pending = 0, rows - 1, False
        self.dirty = set(range(rows))

    # ------------------------------------------------------------------ giris
    def feed(self, data):
        s = self._rest + data
        self._rest = ''
        i, n = 0, len(s)
        while i < n:
            m = _PRINT.match(s, i)
            if m:
                self._text(m.group())
                i = m.end()
                continue
            ch = s[i]
            if ch != '\x1b':
                self._control(ch)
                i += 1
                continue
            j = self._escape(s, i, n)
            if j is None:                               # yarim kalan dizi: sonraki paketi bekle
                self._rest = s[i:] if n - i <= MAX_PENDING else ''
                return
            i = j

    def _control(self, ch):
        if ch == '\r':
            self.x, self.pending = 0, False
        elif ch in '\n\x0b\x0c':
            self._index()
            if self.newline:
                self.x = 0
        elif ch == '\b':
            self.x, self.pending = max(0, self.x - 1), False
        elif ch == '\t':
            self.x = min([t for t in self.tabs if t > self.x] + [self.cols - 1], default=self.cols - 1)
            self.x = min(self.x, self.cols - 1)
        elif ch == '\x07':
            self.bell = True
        elif ch in '\x0e\x0f':
            self.shift = int(ch == '\x0e')

    def _escape(self, s, i, n):
        if i + 1 >= n:
            return None
        c = s[i + 1]
        if c == '[':
            m = _CSI.match(s, i)
            if m:
                self._csi(m.group(1), m.group(2), m.group(3), m.group(4))
                return m.end()
            return None if _CSI_PART.match(s, i) else i + 2
        if c in ']PX^_':
            ends = [(p, w) for p, w in ((s.find('\x1b\\', i + 2), 2), (s.find('\x07', i + 2) if c == ']' else -1, 1)) if p >= 0]
            if not ends:
                return None
            p, w = min(ends)
            if c == ']' and s[i + 2:i + 4] in ('0;', '2;'):
                self.title = ''.join(x for x in s[i + 4:p] if x.isprintable())[:120]
            return p + w
        if c in '()*+#% ':
            if i + 2 >= n:
                return None
            if c in '()':
                self.g['()'.index(c)] = s[i + 2]
            elif c == '#' and s[i + 2] == '8':
                self.lines[:] = [[('E', PLAIN)] * self.cols for _ in range(self.rows)]
                self._all()
            return i + 3
        if c == '7':
            self._save('dec')
        elif c == '8':
            self._restore('dec')
        elif c == 'D':
            self._index()
        elif c == 'E':
            self.x = 0
            self._index()
        elif c == 'M':
            self.pending = False
            if self.y == self.top:
                self._scroll_down(1)
            else:
                self.y = max(0, self.y - 1)
        elif c == 'H':
            self.tabs.add(self.x)
        elif c == 'c':
            self.reset()
        elif c in '=>':
            self.app_keypad = c == '='
        return i + 2

    # ------------------------------------------------------------------ yazma ve kaydirma
    def _text(self, run):
        if self.g[self.shift] == '0':
            run = ''.join(_LINES.get(c, c) for c in run)
        self.last = run[-1]
        st = self.style
        if run.isascii() or max(run) < '\u0300':
            while run:
                if self.pending:
                    self.x = 0
                    self._index()
                part, run = run[:self.cols - self.x], run[self.cols - self.x:]
                row, x = self.lines[self.y], self.x
                self._split_wide(row, x)
                self._split_wide(row, x + len(part))
                cells = [(c, st) for c in part]
                if self.insert:
                    row[x:x] = cells
                    del row[self.cols:]
                else:
                    row[x:x + len(part)] = cells
                self.dirty.add(self.y)
                self.x += len(part)
                if self.x >= self.cols:
                    self.x = self.cols - 1
                    self.pending = self.autowrap
                    if not self.autowrap and run:
                        row[self.x] = (run[-1], st)
                        return
            return
        for c in run:
            w = char_width(c)
            if w == 0:
                row, x = self.lines[self.y], self.x if self.pending else self.x - 1
                while x > 0 and row[x][0] == '':
                    x -= 1
                if x >= 0 and len(row[x][0]) < 8:
                    row[x] = (row[x][0] + c, row[x][1])
                    self.dirty.add(self.y)
                continue
            if self.pending or self.x + w > self.cols:
                if not self.autowrap:
                    continue
                self.x = 0
                self._index()
            row, x = self.lines[self.y], self.x
            self._split_wide(row, x)
            self._split_wide(row, x + w)
            cells = [(c, st)] + [('', st)] * (w - 1)
            if self.insert:
                row[x:x] = cells
                del row[self.cols:]
            else:
                row[x:x + w] = cells
            self.dirty.add(self.y)
            self.x += w
            if self.x >= self.cols:
                self.x, self.pending = self.cols - 1, self.autowrap

    @staticmethod
    def _split_wide(row, x):
        if 0 < x < len(row) and row[x][0] == '':
            row[x - 1], row[x] = (' ', row[x - 1][1]), (' ', row[x][1])

    def _all(self):
        self.dirty.update(range(self.rows))

    def _index(self):
        self.pending = False
        if self.y == self.bottom:
            self._scroll_up(1)
        elif self.y < self.rows - 1:
            self.y += 1

    def _scroll_up(self, n, top=None):
        keep = top is None
        top = self.top if keep else top
        for _ in range(min(n, self.bottom - top + 1)):
            gone = self.lines.pop(top)
            if keep and top == 0 and not self.alt:
                self.history.append(gone)
            self.lines.insert(self.bottom, self._line())
        self.dirty.update(range(top, self.bottom + 1))

    def _scroll_down(self, n, top=None):
        top = self.top if top is None else top
        for _ in range(min(n, self.bottom - top + 1)):
            del self.lines[self.bottom]
            self.lines.insert(top, self._line())
        self.dirty.update(range(top, self.bottom + 1))

    def _save(self, key):
        self.saved[key] = (self.x, self.y, self.style, list(self.g), self.shift, self.origin)

    def _restore(self, key):
        x, y, self.style, g, self.shift, self.origin = self.saved.get(key, (0, 0, PLAIN, ['B', 'B'], 0, False))
        self.g, self.pending = list(g), False
        self.x, self.y = min(x, self.cols - 1), min(y, self.rows - 1)

    # ------------------------------------------------------------------ CSI
    def _csi(self, mark, raw, mid, fin):
        if mid:
            if mid == '!' and fin == 'p':
                self.style, self.insert, self.origin, self.autowrap = PLAIN, False, False, True
                self.cursor_on, self.app_cursor, self.top, self.bottom = True, False, 0, self.rows - 1
            return
        if mark == '?' and fin in 'hl':
            for p in raw.split(';'):
                self._private(p, fin == 'h')
            return
        if fin == 'm' and not mark:
            self._sgr(raw)
            return
        p = [int(v) if v.isdigit() else 0 for v in raw.replace(':', ';').split(';')]
        a = p[0]
        n = min(max(1, a), 9999)
        if mark:
            if mark == '>' and fin == 'c':
                self.replies.append('\x1b[>0;10;1c')
            return
        row = self.lines[self.y]
        if fin in 'ABCDEFGHdf`aeIZ':
            self.pending = False
            lo, hi = (self.top, self.bottom) if self.top <= self.y <= self.bottom else (0, self.rows - 1)
            base, last = (self.top, self.bottom) if self.origin else (0, self.rows - 1)
            if fin in 'AF':
                self.y = max(lo, self.y - n)
            elif fin in 'BEe':
                self.y = min(hi, self.y + n)
            elif fin in 'Ca':
                self.x = min(self.cols - 1, self.x + n)
            elif fin == 'D':
                self.x = max(0, self.x - n)
            elif fin in 'G`':
                self.x = min(self.cols, n) - 1
            elif fin == 'd':
                self.y = min(last, base + n - 1)
            elif fin in 'Hf':
                self.y = min(last, base + n - 1)
                self.x = min(self.cols, max(1, p[1] if len(p) > 1 else 1)) - 1
            elif fin == 'I':
                for _ in range(min(n, self.cols)):
                    self._control('\t')
            elif fin == 'Z':
                for _ in range(min(n, self.cols)):
                    self.x = max([t for t in self.tabs if t < self.x] + [0])
            if fin in 'EF':
                self.x = 0
        elif fin == 'J':
            if a in (0, 1):
                self._erase(self.y, self.x if a == 0 else 0, self.cols if a == 0 else self.x + 1)
                for y in range(self.y + 1, self.rows) if a == 0 else range(self.y):
                    self._erase(y, 0, self.cols)
            elif a == 2:
                if not self.alt and any(c[0].strip() for r in self.lines for c in r):
                    end = max(i for i, r in enumerate(self.lines) if any(c[0].strip() for c in r))
                    self.history.extend([list(r) for r in self.lines[:end + 1]])   # "clear" ekrani silse de gecmis kalir
                for y in range(self.rows):
                    self._erase(y, 0, self.cols)
            elif a == 3:
                self.history, self.clear_history = [], True
            self.pending = False
        elif fin == 'K':
            self._erase(self.y, 0 if a else self.x, self.x + 1 if a == 1 else self.cols)
            self.pending = False
        elif fin == 'X':
            self._erase(self.y, self.x, min(self.cols, self.x + n))
        elif fin == 'P':
            n = min(n, self.cols - self.x)
            self._split_wide(row, self.x)
            self._split_wide(row, self.x + n)
            del row[self.x:self.x + n]
            row[self.cols - n:self.cols - n] = [self._blank()] * n
            self.dirty.add(self.y)
        elif fin == '@':
            n = min(n, self.cols - self.x)
            self._split_wide(row, self.x)
            row[self.x:self.x] = [self._blank()] * n
            del row[self.cols:]
            self.dirty.add(self.y)
        elif fin in 'LM':
            if self.top <= self.y <= self.bottom:
                (self._scroll_down if fin == 'L' else self._scroll_up)(n, self.y)
                self.x, self.pending = 0, False
        elif fin == 'S':
            self._scroll_up(n)
        elif fin == 'T':
            if len(p) == 1:
                self._scroll_down(n)
        elif fin == 'r':
            top, bottom = max(1, a), (p[1] if len(p) > 1 and p[1] else self.rows)
            if top < min(bottom, self.rows):
                self.top, self.bottom = top - 1, min(bottom, self.rows) - 1
                self.x, self.y, self.pending = 0, self.top if self.origin else 0, False
        elif fin in 'hl':
            for v in p:
                if v == 4:
                    self.insert = fin == 'h'
                elif v == 20:
                    self.newline = fin == 'h'
        elif fin == 'b':
            self._text(self.last * min(n, self.cols * self.rows))
        elif fin == 's':
            self._save('ansi')
        elif fin == 'u':
            self._restore('ansi')
        elif fin == 'g':
            if a == 3:
                self.tabs = set()
            else:
                self.tabs.discard(self.x)
        elif fin == 'c':
            self.replies.append('\x1b[?62;22c')
        elif fin == 'n':
            if a == 5:
                self.replies.append('\x1b[0n')
            elif a == 6:
                self.replies.append('\x1b[%d;%dR' % (self.y + 1 - (self.top if self.origin else 0), self.x + 1))

    def _erase(self, y, a, b):
        row = self.lines[y]
        self._split_wide(row, a)
        self._split_wide(row, b)
        if b >= self.cols:
            del row[a:]
            row.extend([self._blank()] * (self.cols - a))
        else:
            row[a:b] = [self._blank()] * (b - a)
        self.dirty.add(y)

    def _private(self, code, on):
        if code == '1':
            self.app_cursor = on
        elif code == '6':
            self.origin = on
            self.x, self.y, self.pending = 0, self.top if on else 0, False
        elif code == '7':
            self.autowrap = on
            self.pending = self.pending and on
        elif code == '25':
            self.cursor_on = on
        elif code == '2004':
            self.bracketed = on
        elif code == '1048':
            (self._save if on else self._restore)('dec')
        elif code in ('47', '1047', '1049') and on != self.alt:
            if on:
                self._save('alt')
                self.other = self.lines
                self.lines = [[BLANK] * self.cols for _ in range(self.rows)]
            else:
                self.lines, self.other = self.other, None
                if code == '1049':
                    self._restore('alt')
                self.saved.pop('alt', None)
            self.top, self.bottom = 0, self.rows - 1
            self.pending = False
            self._all()

    def _sgr(self, raw):
        fg, bg, fl = self.style
        parts = raw.split(';') if raw else ['0']
        i = 0
        while i < len(parts):
            sub = parts[i].split(':')
            i += 1
            v = int(sub[0]) if sub[0].isdigit() else 0
            if v == 0:
                fg = bg = None
                fl = 0
            elif v == 4 and len(sub) > 1:
                fl = fl & ~UNDER if sub[1] == '0' else fl | UNDER
            elif v in _SGR_ON:
                fl |= _SGR_ON[v]
            elif v in _SGR_OFF:
                fl &= ~_SGR_OFF[v]
            elif v in (38, 48, 58):
                if len(sub) > 1:
                    args = sub[1:]
                    if args[0] == '2' and len(args) > 4:            # 38:2:<renk uzayi>:r:g:b
                        args = ['2'] + args[-3:]
                else:
                    k = {'5': 2, '2': 4}.get(parts[i] if i < len(parts) else '', 0)
                    args = parts[i:i + k]
                    i += k
                col = self._color(args)
                if col is not None:
                    if v == 38:
                        fg = col
                    elif v == 48:
                        bg = col
            elif v == 39:
                fg = None
            elif v == 49:
                bg = None
            elif 30 <= v <= 37:
                fg = v - 30
            elif 40 <= v <= 47:
                bg = v - 40
            elif 90 <= v <= 97:
                fg = v - 82
            elif 100 <= v <= 107:
                bg = v - 92
        self.style = (fg, bg, fl)

    @staticmethod
    def _color(args):
        try:
            v = [int(x or 0) for x in args]
        except ValueError:
            return None
        if len(v) >= 2 and v[0] == 5 and v[1] < 256:
            return v[1]
        if len(v) >= 4 and v[0] == 2 and max(v[1:4]) < 256:
            return '#%02x%02x%02x' % tuple(v[1:4])
        return None


def runs(row, upto=0):
    """Satiri (metin, stil) parcalarina boler; sondaki duz bosluklar atilir, en az 'upto' hucre korunur."""
    end = len(row)
    while end > upto and row[end - 1] == BLANK:
        end -= 1
    out, buf, cur = [], [], None
    for ch, st in row[:end]:
        if st != cur:
            if buf:
                out.append((''.join(buf), cur))
            buf, cur = [], st
        buf.append(ch)
    if buf:
        out.append((''.join(buf), cur))
    return out


def screen_text(term):
    return '\n'.join(''.join(c for c, _s in r).rstrip() for r in term.lines)


# ---------------------------------------------------------------------- klavye
_ARROWS = {'Up': 'A', 'Down': 'B', 'Right': 'C', 'Left': 'D', 'Home': 'H', 'End': 'F'}
_TILDE = {'Insert': 2, 'Delete': 3, 'Prior': 5, 'Next': 6, 'F5': 15, 'F6': 17, 'F7': 18, 'F8': 19, 'F9': 20, 'F10': 21, 'F11': 23, 'F12': 24}
_SS3 = {'F1': 'P', 'F2': 'Q', 'F3': 'R', 'F4': 'S'}
_KP = {'KP_Up': 'Up', 'KP_Down': 'Down', 'KP_Left': 'Left', 'KP_Right': 'Right', 'KP_Home': 'Home', 'KP_End': 'End', 'KP_Prior': 'Prior',
       'KP_Next': 'Next', 'KP_Insert': 'Insert', 'KP_Delete': 'Delete', 'KP_Enter': 'Return'}


def key_bytes(keysym, char, shift=False, ctrl=False, alt=False, app_cursor=False):
    """Tus -> sunucuya gidecek dizi. AltGr (Ctrl+Alt) ile yazilan @ # { [ ] } \\ | karakterleri oldugu gibi gider."""
    k = _KP.get(keysym, keysym)
    mod = 1 + int(shift) + 2 * int(alt) + 4 * int(ctrl)
    if k in _ARROWS:
        return '\x1b[1;%d%s' % (mod, _ARROWS[k]) if mod > 1 else ('\x1bO' if app_cursor else '\x1b[') + _ARROWS[k]
    if k in _TILDE:
        return '\x1b[%d;%d~' % (_TILDE[k], mod) if mod > 1 else '\x1b[%d~' % _TILDE[k]
    if k in _SS3:
        return '\x1b[1;%d%s' % (mod, _SS3[k]) if mod > 1 else '\x1bO' + _SS3[k]
    esc = '\x1b' if alt and not ctrl else ''
    if k == 'Return':
        return esc + '\r'
    if k == 'BackSpace':
        return esc + ('\x08' if ctrl else '\x7f')
    if k in ('Tab', 'ISO_Left_Tab'):
        return '\x1b[Z' if shift or k == 'ISO_Left_Tab' else '\t'
    if k == 'Escape':
        return '\x1b'
    if ctrl and not alt and k in ('space', '2', 'at'):
        return '\x00'
    if char and (char.isprintable() or len(char) > 1):
        return esc + char
    if char and ctrl and not alt:
        return char
    return ''


def paste_bytes(text, bracketed=False):
    text = re.sub(r'\r\n|\n', '\r', text)
    text = ''.join(c for c in text if c in '\r\t' or c >= ' ' and c != '\x7f')      # panodan kacis dizisi gecemez
    return '\x1b[200~' + text + '\x1b[201~' if bracketed else text
