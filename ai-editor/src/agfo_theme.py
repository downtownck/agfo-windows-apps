# -*- coding: utf-8 -*-
"""AGFO AI Editor 2.16 - modern gorunum (ttkbootstrap, System Care ile ayni teknoloji) ve ortak fare tekerlegi.

Gorunum: editorun kendi iki paleti (Koyu / Acik) ttkbootstrap temasi olarak kaydedilir; ttk bilesenleri (sekme, liste,
acilir kutu, onay kutusu, kaydirma cubugu, dugme) onun cizimiyle gelir. ttkbootstrap yoksa ya da uygulanamazsa ayni
renklerle tkinter'in 'clam' temasina dusulur (uygulama her durumda acilir).

Tekerlek: tek bir yonlendirici imlecin altindaki widget'tan yukari dogru ilk kaydirilabilir alani kaydirir; alt bilesenin
(etiket, dugme, cerceve) uzerindeyken de calisir. Kendi tekerlek baglantisi olan widget'lara (PDF tuvali, sayfa seritleri)
dokunmaz; metin kutusu ve listeler kendileri kayar, uca gelince sayfa kayar. Acilir kutular tekerlekle deger degistirmez.
"""
from __future__ import annotations

import sys

TB_VERSION = '2.2.7'
TB_MIN_PYTHON = (3, 10)

_STATE = {'engine': 'classic', 'status': 'denenmedi', 'module': None}


# --------------------------------------------------------------------------- ttkbootstrap
def load_ttkbootstrap(enabled=True):
    """(modul | None, durum metni)."""
    if not enabled:
        return None, 'kapalı (ayarlarda kapatıldı)'
    if tuple(sys.version_info[:2]) < TB_MIN_PYTHON:
        return None, 'Python %d.%d+ gerekir' % TB_MIN_PYTHON
    try:
        import ttkbootstrap  # noqa: F401
        from ttkbootstrap.themes.legacy import theme_from_legacy_dict  # noqa: F401  (2.x API)
        return ttkbootstrap, 'etkin (ttkbootstrap %s)' % getattr(ttkbootstrap, '__version__', '?')
    except Exception as e:                                        # kurulu degil ya da uyumsuz surum
        return None, 'kurulu değil' if isinstance(e, ImportError) else 'yüklenemedi: %s' % e


def bootstrap_colors(t: dict) -> dict:
    """Editor paletinden (BG, PANEL, PANEL2, FG, ...) ttkbootstrap'in 16 renklik paleti."""
    return {
        'primary': t['PRIMARY'], 'secondary': t['MUTED'], 'success': t['OK_C'], 'info': t['ACCENT'],
        'warning': t['WARN'], 'danger': t['BAD_C'], 'light': t['PANEL2'], 'dark': t['BG'],
        'bg': t['PANEL'], 'fg': t['FG'], 'selectbg': t['SEL_BG'], 'selectfg': t['SEL_FG'], 'border': t['LINE'],
        'inputfg': t['FG'], 'inputbg': t['PANEL2'], 'active': t['HOVER'],
    }


def apply_style(root, theme_name: str, palette: dict, enabled=True):
    """Stil nesnesini dondurur. ttkbootstrap uygulanamazsa 'clam'. Cagiran ttk ayarlarini bunun ustune yapar."""
    from tkinter import ttk
    mod, status = load_ttkbootstrap(enabled)
    _STATE.update(module=None, engine='classic', status=status)
    if mod is not None:
        try:
            from ttkbootstrap.themes.legacy import theme_from_legacy_dict
            _reset_singleton(mod, root)
            style = mod.Style()
            name = 'agfo-editor-' + theme_name
            if name not in style.theme_names():
                style.register_theme(theme_from_legacy_dict(name, {'type': 'dark' if theme_name == 'dark' else 'light',
                                                                   'colors': bootstrap_colors(palette)}))
            style.theme_use(name)
            _STATE.update(module=mod, engine='ttkbootstrap')
            return style
        except Exception as e:                                    # beklenmeyen surum farki: klasige dus
            _STATE['status'] = 'yüklendi ama uygulanamadı: %s' % e
    style = ttk.Style(root)
    try:
        style.theme_use('clam')
    except Exception:
        pass
    return style


def _reset_singleton(mod, root):
    """ttkbootstrap.Style tekildir ve ilk pencereye baglanir; o pencere kapanip yenisi acildiysa (testler, yeniden
    baslatma) eski ornek birakilir."""
    try:
        cls = mod.Style
        inst = getattr(cls, 'instance', None)
        if inst is None:
            return
        master = getattr(inst, 'master', None)
        alive = master is not None and str(master.tk.call('winfo', 'exists', '.')) == '1' and master.tk is root.tk
        if not alive:
            cls.instance = None
    except Exception:
        try:
            mod.Style.instance = None
        except Exception:
            pass


def engine() -> str:
    return _STATE['engine']


def status() -> str:
    return _STATE['status']


def module():
    return _STATE['module']


# dugme turu -> ttkbootstrap bootstyle
BOOTSTYLE = {'normal': 'info', 'primary': 'primary', 'ghost': 'secondary-outline', 'go': 'success', 'danger': 'danger'}
_TK_ONLY = ('bg', 'background', 'fg', 'foreground', 'activebackground', 'activeforeground', 'relief', 'bd', 'borderwidth',
            'highlightthickness', 'highlightbackground', 'highlightcolor', 'disabledforeground', 'font', 'anchor', 'justify',
            'wraplength', 'overrelief')


def make_button(parent, text, cmd, kind='normal', **kw):
    """ttkbootstrap dugmesi; tk.Button'a ozgu secenekler (bg, relief, padx...) zararsizca yutulur."""
    mod = _STATE['module']
    padx, pady = kw.pop('padx', 11), kw.pop('pady', 5)
    b = TBButton(parent, mod, text=text, command=cmd, bootstyle=BOOTSTYLE.get(kind, 'info'), cursor='hand2',
                 padding=(padx, pady), **{k: v for k, v in kw.items() if k not in _TK_ONLY})
    return b


class TBButton:
    """ttkbootstrap.Button'u saran ince katman: eski kodun tk.Button icin verdigi secenekleri (bg, fg, relief, font,
    padx, pady) configure/cget'te yutar ya da cevirir; geri kalan her sey dugmenin kendisine gider."""

    def __new__(cls, parent, mod, **kw):
        base = mod.Button

        class _B(base):                                           # her ttkbootstrap surumu icin bir kez
            def configure(self, cnf=None, **o):
                if cnf:
                    o.update(cnf)
                if 'padx' in o or 'pady' in o:
                    o['padding'] = (o.pop('padx', 11), o.pop('pady', 5))
                for k in _TK_ONLY:
                    o.pop(k, None)
                return super().configure(**o) if o else super().configure()
            config = configure

            def cget(self, key):
                if key in ('bg', 'background', 'fg', 'foreground', 'activebackground'):
                    return ''
                return super().cget(key)

            def __setitem__(self, key, value):
                self.configure(**{key: value})

            def __getitem__(self, key):
                return self.cget(key)
        cls_ = getattr(mod, '_agfo_btn_cls', None)
        if cls_ is None:
            mod._agfo_btn_cls = cls_ = _B
        return cls_(parent, **kw)


# --------------------------------------------------------------------------- ortak fare tekerlegi
WHEEL_SEQS = ('<MouseWheel>', '<Button-4>', '<Button-5>')
_LISTS = ('Text', 'Treeview', 'Listbox')
_OWN = ('TCombobox', 'Combobox', 'TSpinbox', 'Spinbox', 'TScale', 'Scale')


def wheel_step(e) -> int:
    """-1 yukari, +1 asagi (Windows delta, X11 Button-4/5)."""
    num = getattr(e, 'num', 0)
    if num == 4:
        return -1
    if num == 5:
        return 1
    return -1 if getattr(e, 'delta', 0) > 0 else 1


def _own_binding(w) -> bool:
    try:
        return bool(w.bind('<MouseWheel>') or w.bind('<Button-4>'))
    except Exception:
        return False


def _can_scroll(w, step) -> bool:
    try:
        a, b = (float(x) for x in w.yview())
    except Exception:
        return False
    return (step < 0 and a > 0.0) or (step > 0 and b < 1.0)


def wheel_route(root, e):
    """Imlecin altindaki ilk kaydirilabilir alani kaydirir. Donus: kaydirilan widget ya da None (test icin)."""
    try:
        w = root.winfo_containing(e.x_root, e.y_root)
    except Exception:                                             # acilir liste penceresi vb.
        return None
    step = wheel_step(e)
    first = True
    while w is not None:
        try:
            cls = w.winfo_class()
        except Exception:
            return None
        if first and _own_binding(w):
            return None                                           # widget'in kendi tekerlek isleyicisi var
        first = False
        if cls in _LISTS and _can_scroll(w, step):
            return w                                              # Tk'nin kendi baglantisi kaydirir
        fn = getattr(w, '_wheel_scroll', None)
        units = getattr(w, '_wheel_units', None)
        if fn or units:
            if not _can_scroll(w, step):
                w = getattr(w, 'master', None)                    # ucta: bir ust alan kaysin
                continue
            if fn:
                fn(step * (units or 3))
            else:
                w.yview_scroll(step * units, 'units')
            return w
        w = getattr(w, 'master', None)
    return None


def install_wheel_router(root):
    """Uygulama basina bir kez."""
    if getattr(root, '_agfo_wheel_router', False):
        return
    root._agfo_wheel_router = True
    for seq in WHEEL_SEQS:
        root.bind_all(seq, lambda e, r=root: wheel_route(r, e), add='+')

    def combo(e):
        # acilir kutu tekerlekle deger degistirmez; bulundugu sayfa kayar
        wheel_route(root, e)
        return 'break'
    for cls in ('TCombobox', 'TSpinbox'):
        for seq in WHEEL_SEQS:
            root.bind_class(cls, seq, combo)


def scroll_area(parent, bg, padding=0, frame_factory=None):
    """Gerekince kayan alan: icerik sigdiginda alanin tamamini kaplar (genisleyen metin kutulari calisir), sigmadiginda
    dikey kaydirma cubugu cikar ve tekerlek kaydirir. (dis cerceve, ic cerceve) dondurur."""
    import tkinter as tk
    from tkinter import ttk
    outer = tk.Frame(parent, bg=bg, highlightthickness=0, bd=0)
    cv = tk.Canvas(outer, bg=bg, highlightthickness=0, bd=0)
    sb = ttk.Scrollbar(outer, orient='vertical', command=cv.yview)
    cv.configure(yscrollcommand=sb.set)
    cv.pack(side='left', fill='both', expand=True)
    inner = frame_factory(cv) if frame_factory else tk.Frame(cv, bg=bg, padx=padding, pady=padding)
    win = cv.create_window(0, 0, window=inner, anchor='nw')
    cv._wheel_units = 3
    state = {'sb': False}

    def fit(_e=None):
        try:
            rw = inner.winfo_reqwidth()
            if rw > 1 and rw != state.get('rw'):              # dogal genislik isteklenir (panel daralmasin)
                state['rw'] = rw
                cv.configure(width=rw)
            h, need = cv.winfo_height(), inner.winfo_reqheight()
            cv.itemconfigure(win, width=cv.winfo_width(), height=max(h, need))
            cv.configure(scrollregion=(0, 0, cv.winfo_width(), max(h, need)))
            show = need > h + 1
            if show != state['sb']:
                state['sb'] = show
                if show:
                    sb.pack(side='right', fill='y', before=cv)
                else:
                    sb.pack_forget()
                    cv.yview_moveto(0)
        except tk.TclError:
            pass
    inner.bind('<Configure>', fit, add='+')
    cv.bind('<Configure>', fit, add='+')
    outer.canvas, outer.inner, outer.scrollbar = cv, inner, sb
    return outer, inner
