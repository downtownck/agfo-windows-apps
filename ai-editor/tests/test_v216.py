"""2.16.0: System Care ile ayni gorunum teknolojisi (ttkbootstrap) ve ortak fare tekerlegi."""
from __future__ import annotations

import os
import pathlib
import sys
import tempfile
import types
import unittest

SRC = pathlib.Path(__file__).resolve().parents[1] / 'src'
sys.path.insert(0, str(SRC))
os.environ['LOCALAPPDATA'] = tempfile.mkdtemp(prefix='agfo-216-')

import agfo_theme as th  # noqa: E402


class WheelUnitTests(unittest.TestCase):
    def test_step(self):
        self.assertEqual(th.wheel_step(types.SimpleNamespace(num=4, delta=0)), -1)
        self.assertEqual(th.wheel_step(types.SimpleNamespace(num=5, delta=0)), 1)
        self.assertEqual(th.wheel_step(types.SimpleNamespace(num=0, delta=120)), -1)
        self.assertEqual(th.wheel_step(types.SimpleNamespace(num=0, delta=-240)), 1)

    def test_bootstrap_colors(self):
        pal = dict(BG='#000001', PANEL='#000002', PANEL2='#000003', FG='#000004', MUTED='#000005', ACCENT='#000006',
                   WARN='#000007', OK_C='#000008', BAD_C='#000009', SEL_BG='#00000a', PRIMARY='#00000b', LINE='#00000c',
                   SEL_FG='#00000d', HOVER='#00000e')
        c = th.bootstrap_colors(pal)
        self.assertEqual(len(c), 16)
        self.assertEqual((c['bg'], c['fg'], c['primary'], c['selectbg']), ('#000002', '#000004', '#00000b', '#00000a'))


def _display():
    return sys.platform == 'win32' or bool(os.environ.get('DISPLAY'))


@unittest.skipUnless(_display(), 'ekran gerekli')
class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import importlib.machinery
        import importlib.util
        loader = importlib.machinery.SourceFileLoader('agfo_ai_editor_216', str(SRC / 'agfo_ai_editor.pyw'))
        spec = importlib.util.spec_from_loader('agfo_ai_editor_216', loader)
        cls.m = importlib.util.module_from_spec(spec)
        loader.exec_module(cls.m)
        try:
            import ttkbootstrap  # noqa: F401
            cls.tb = True
        except ImportError:
            cls.tb = False

    def setUp(self):
        self.app = self.m.App(smoke=True)
        self.app.geometry('1100x660+0+0')
        self.app.update()

    def tearDown(self):
        self.app.destroy()

    def ev(self, w, delta=-120):
        w.update_idletasks()
        return types.SimpleNamespace(x_root=w.winfo_rootx() + max(2, w.winfo_width() // 2),
                                     y_root=w.winfo_rooty() + max(2, w.winfo_height() // 2), delta=delta, num=0)

    def test_modern_engine_and_buttons(self):
        if not self.tb:
            self.skipTest('ttkbootstrap kurulu degil')
        self.assertEqual(th.engine(), 'ttkbootstrap')
        self.assertTrue(self.app.tk.call('ttk::style', 'theme', 'use').startswith('agfo-editor-'))
        b = self.app.btn(self.app, 'Deneme', lambda: None, 'ghost', padx=4, font=('Segoe UI', 9))
        self.assertEqual(b.winfo_class(), 'TButton')
        b.configure(bg='#ff0000', text='Yeni', state='disabled', padx=8)          # eski tk.Button secenekleri yutulur
        b['fg'] = '#000000'
        self.assertEqual((b['text'], str(b['state'])), ('Yeni', 'disabled'))

    def test_classic_fallback(self):
        self.app.destroy()
        self.app = self.m.App.__new__(self.m.App)
        try:
            self.m.core.load_settings_orig = self.m.core.load_settings
            self.m.core.load_settings = lambda: dict(self.m.core.load_settings_orig(), modern_ui=False)
            self.app.__init__(smoke=True)
        finally:
            self.m.core.load_settings = self.m.core.load_settings_orig
        self.app.update()
        self.assertEqual(th.engine(), 'classic')
        b = self.app.btn(self.app, 'x', lambda: None)
        self.assertEqual(b.winfo_class(), 'Button')

    def test_ai_tabs_scroll_with_wheel(self):
        app = self.app
        app.geometry('1100x420')
        app.update()
        for idx in range(len(app.ai_nb.tabs())):
            app.ai_nb.select(idx)
            app.update()
            outer = app.nametowidget(app.ai_nb.select())
            cv = outer.canvas
            if not outer.scrollbar.winfo_manager():
                continue                                                     # bu sekme sigiyor
            # icerikteki bir etiketin uzerindeyken bile sayfa kayar
            target = next(w for w in self._walk(outer.inner) if w.winfo_class() in ('Label', 'TLabel') and w.winfo_viewable())
            before = cv.yview()[0]
            hit = th.wheel_route(app, self.ev(target))
            app.update()
            self.assertIs(hit, cv, app.ai_nb.tab(idx, 'text'))
            self.assertGreater(cv.yview()[0], before)
            th.wheel_route(app, self.ev(target, 120))
            app.update()
            return
        self.fail('dar pencerede kayan sekme bulunamadi')

    def _walk(self, w):
        for c in w.winfo_children():
            yield c
            yield from self._walk(c)

    def test_tab_fills_when_it_fits(self):
        app = self.app
        app.geometry('1300x980')
        app.update()
        app.ai_nb.select(2)                                                    # Sohbet: genisleyen metin kutusu
        app.update()
        outer = app.nametowidget(app.ai_nb.select())
        self.assertFalse(outer.scrollbar.winfo_manager())
        self.assertGreaterEqual(outer.inner.winfo_height(), outer.canvas.winfo_height() - 2)

    def test_combobox_wheel_keeps_value(self):
        app = self.app
        app.ai_nb.select(0)
        app.update()
        cb = next(w for w in self._walk(app.nametowidget(app.ai_nb.select())) if w.winfo_class() == 'TCombobox'
                  and len(w.cget('values')) > 1)
        cb.current(0)
        val = cb.get()
        cb.event_generate('<MouseWheel>', delta=-120, x=5, y=5)
        cb.event_generate('<Button-5>', x=5, y=5)
        app.update()
        self.assertEqual(cb.get(), val)

    def test_word_view_canvas_scrolls(self):
        import tkinter as tk
        import agfo_wordview as WV
        top = tk.Toplevel(self.app)
        top.geometry('500x300')
        v = WV.WordView(top, self.app.colors)
        v.pack(fill='both', expand=True)
        v.canvas.configure(scrollregion=(0, 0, 400, 3000))
        lbl = tk.Label(v.canvas, text='alan')
        v.canvas.create_window(50, 50, window=lbl, anchor='nw')
        top.update()
        calls = []
        orig = v._scroll
        v.canvas._wheel_scroll = lambda n: (calls.append(n), orig(n))
        hit = th.wheel_route(self.app, self.ev(lbl))
        top.update()
        self.assertIs(hit, v.canvas)
        self.assertEqual(calls, [3])
        self.assertGreater(v.canvas.yview()[0], 0.0)
        # BRCGS raporundaki gibi kendi kaydi varsa yonlendirici dokunmaz (iki kez kaymasin)
        v2 = WV.WordView(top, self.app.colors, wheel_register=lambda cv, fn: None)
        self.assertFalse(hasattr(v2.canvas, '_wheel_scroll'))
        top.destroy()

    def test_own_binding_untouched(self):
        import tkinter as tk
        top = tk.Toplevel(self.app)
        cv = tk.Canvas(top, width=200, height=100, scrollregion=(0, 0, 200, 2000))
        cv.pack()
        cv._wheel_units = 3
        cv.bind('<MouseWheel>', lambda e: 'break')
        top.update()
        self.assertIsNone(th.wheel_route(self.app, self.ev(cv)))
        top.destroy()


if __name__ == '__main__':
    unittest.main()
