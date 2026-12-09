# -*- coding: utf-8 -*-
"""AGFO AI Editor - Word gorunumu: DOCX'in Word'de cizilmis sayfalari (PDF -> resim), surekli kaydirma, yakinlastirma,
tiklanan yerdeki alana gitme.

Sayfalar yalniz gorunur olanlar icin cizilir (uzun raporda bellek ve hiz). Fare tekerlegi kaydirir, Ctrl+tekerlek
yakinlastirir. Tiklama: on_pick(hedef) - hedef, anchors() ile bulunan alan/kutu.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

PAD = 14


class WordView(tk.Frame):
    def __init__(self, master, colors, on_pick=None, on_hover=None, wheel_register=None):
        self.c = colors
        super().__init__(master, bg=colors['PANEL2'])
        self.on_pick = on_pick
        self.on_hover = on_hover
        self.doc = None
        self.pdf = None
        self.found = []
        self.zoom = 1.0
        self.fit_width = True
        self.sizes = []            # sayfa boyutlari (nokta)
        self.tops = []             # tuvaldeki sayfa ust konumlari (piksel)
        self.images = {}           # sayfa -> PhotoImage
        self.items = {}
        self.canvas = tk.Canvas(self, bg=colors['PANEL2'], highlightthickness=0, bd=0, cursor='hand2')
        self.vs = ttk.Scrollbar(self, orient='vertical', command=self._yview)
        self.canvas.configure(yscrollcommand=self.vs.set)
        self.vs.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)
        self.canvas.bind('<Configure>', self._on_resize)
        self.canvas.bind('<Button-1>', self._click)
        self.canvas.bind('<Motion>', self._motion)
        self.canvas.bind('<Control-MouseWheel>', self._ctrl_wheel)
        # 2.16: rapor disinda (Word belgesi gorunumu) duz tekerlek ortak yonlendiriciyle kaydirir; once hic kaymiyordu.
        # BRCGS raporunda kendi kayitli tekerlegi (wheel_register) kullanilir, iki kez kaymasin.
        if not wheel_register:
            self.canvas._wheel_scroll = self._scroll
            self.canvas._wheel_units = 3
        for seq, n in (('<Next>', 1), ('<Prior>', -1)):
            self.canvas.bind(seq, lambda e, d=n: self.scroll_to(max(0, min(len(self.tops) - 1, self.current_page() + d))))
        self.canvas.bind('<Control-Button-4>', lambda e: self.set_zoom(self.zoom * 1.1))
        self.canvas.bind('<Control-Button-5>', lambda e: self.set_zoom(self.zoom / 1.1))
        self.msg = None
        self.editor = None
        self.editor_widget = None
        self.on_editor_click_away = None
        self.on_scroll = None
        self.on_undo = None
        for seq in ('<Control-z>', '<Control-Z>'):
            self.canvas.bind(seq, lambda e: (self.on_undo() if self.on_undo else None, 'break')[1])
        if wheel_register:
            wheel_register(self.canvas, lambda n: self._scroll(n))
        self._resize_job = None
        self._last_width = 0

    # ---------------------------------------------------------------- belge
    def message(self, text):
        self.canvas.delete('all')
        self.images.clear()
        self.items.clear()
        w = max(300, self.canvas.winfo_width())
        self.msg = self.canvas.create_text(w // 2, 80, text=text, fill=self.c['MUTED'], font=('Segoe UI', 10), width=w - 80,
                                           justify='center')

    def set_document(self, pdf_bytes, found=()):
        import pypdfium2 as pdfium
        keep = self.canvas.yview()[0] if self.doc is not None else 0.0
        self.close_doc()
        self.pdf = pdf_bytes
        self.doc = pdfium.PdfDocument(pdf_bytes)
        self.sizes = [self.doc[i].get_size() for i in range(len(self.doc))]
        self.found = list(found)
        self._layout()
        self.canvas.yview_moveto(keep)
        self._draw_visible()

    def close_doc(self):
        self.close_editor()
        self.images.clear()
        self.items.clear()
        self.canvas.delete('all')
        if self.doc is not None:
            try:
                self.doc.close()
            except Exception:
                pass
        self.doc = None

    def destroy(self):
        self.close_doc()
        super().destroy()

    # ---------------------------------------------------------------- yerlesim
    def scale(self):
        if not self.sizes:
            return 1.0
        if self.fit_width:
            w = max(200, self.canvas.winfo_width() - 2 * PAD)
            return w / max(s[0] for s in self.sizes)
        return self.zoom * 96 / 72.0

    def _layout(self):
        self.canvas.delete('all')
        self.images.clear()
        self.items.clear()
        k = self.scale()
        y = PAD
        self.tops = []
        width = max(int(s[0] * k) for s in self.sizes) + 2 * PAD if self.sizes else 0
        for i, (pw, ph) in enumerate(self.sizes):
            self.tops.append(y)
            x = max(PAD, (max(width, self.canvas.winfo_width()) - int(pw * k)) // 2)
            self.canvas.create_rectangle(x + 3, y + 3, x + int(pw * k) + 3, y + int(ph * k) + 3, fill='#000000', outline='',
                                         stipple='gray50', tags=('shadow',))
            self.canvas.create_rectangle(x, y, x + int(pw * k), y + int(ph * k), fill='#ffffff', outline='#c8c8c8', tags=('page%d' % i,))
            y += int(ph * k) + PAD
        self.canvas.configure(scrollregion=(0, 0, max(width, self.canvas.winfo_width()), y))
        self._k = k

    def _page_x(self, i):
        pw = self.sizes[i][0] * self._k
        width = max(int(s[0] * self._k) for s in self.sizes) + 2 * PAD
        return max(PAD, (max(width, self.canvas.winfo_width()) - int(pw)) // 2)

    def current_page(self):
        if not self.tops:
            return 0
        if self.canvas.yview()[1] >= 0.999 and self.canvas.yview()[0] > 0:
            return len(self.tops) - 1                    # son sayfa en uste gelemez: dipteyse son sayfa
        y = self.canvas.canvasy(0) + 80                  # scroll_to sayfayi 60 piksel bosluk birakarak getirir
        cur = 0
        for i, t in enumerate(self.tops):
            if t <= y:
                cur = i
        return cur

    def scroll_to(self, page, y_pdf=0.0):
        """Sayfa (ve PDF noktasi y) gorunur alanin ustune gelir."""
        if not (0 <= page < len(self.tops)):
            return
        total = float(self.canvas.cget('scrollregion').split()[3] or 1)
        self.canvas.yview_moveto(max(0, self.tops[page] + y_pdf * self._k - 60) / total)
        self._draw_visible()

    def _draw_visible(self):
        if self.on_scroll is not None and self.tops:
            try:
                self.on_scroll(self.current_page(), len(self.tops))
            except tk.TclError:
                pass
        if self.doc is None:
            return
        top = self.canvas.canvasy(0)
        bot = top + self.canvas.winfo_height()
        want = set()
        for i, t in enumerate(self.tops):
            h = self.sizes[i][1] * self._k
            if t + h >= top - 600 and t <= bot + 600:
                want.add(i)
        for i in list(self.images):
            if i not in want:
                self.canvas.delete(self.items.pop(i, None) or '')
                del self.images[i]
        from PIL import ImageTk
        for i in sorted(want):
            if i in self.images:
                continue
            page = self.doc[i]
            try:
                pil = page.render(scale=self._k, may_draw_forms=True).to_pil()
            finally:
                page.close()
            img = ImageTk.PhotoImage(pil)
            self.images[i] = img
            self.items[i] = self.canvas.create_image(self._page_x(i), self.tops[i], image=img, anchor='nw')

    def _on_resize(self, e):
        if self.fit_width and self.doc is not None and abs(e.width - self._last_width) > 4:
            self._last_width = e.width
            if self._resize_job:
                self.after_cancel(self._resize_job)
            self._resize_job = self.after(150, self._relayout)
        elif self.doc is not None:
            self._draw_visible()

    def _relayout(self):
        self._resize_job = None
        frac = self.canvas.yview()[0]
        self._layout()
        self.canvas.yview_moveto(frac)
        self._draw_visible()

    def _yview(self, *a):
        self.canvas.yview(*a)
        self._draw_visible()

    def _scroll(self, n):
        self.canvas.yview_scroll(n, 'units')
        self._draw_visible()

    def set_zoom(self, z):
        self.fit_width = False
        self.zoom = max(0.4, min(3.0, z))
        self._relayout()

    def fit(self):
        self.fit_width = True
        self._relayout()

    def _ctrl_wheel(self, e):
        self.set_zoom(self.zoom * (1.1 if e.delta > 0 else 1 / 1.1))
        return 'break'

    # ---------------------------------------------------------------- tiklama
    def point_at(self, e):
        """Ekran noktasi -> (sayfa, x, y) PDF noktasi."""
        if self.doc is None:
            return None
        cy, cx = self.canvas.canvasy(e.y), self.canvas.canvasx(e.x)
        for i, t in enumerate(self.tops):
            h = self.sizes[i][1] * self._k
            if t <= cy <= t + h:
                return i, (cx - self._page_x(i)) / self._k, (cy - t) / self._k
        return None

    def target_at(self, e):
        import agfo_docrender as R
        pt = self.point_at(e)
        if pt is None:
            return None
        return R.nearest_anchor(self.found, *pt)

    def region_at(self, e):
        """Tiklanan nokta bir alanin kutusundaysa o alanin kaydi (hedef, sayfa, x, y, kutu, tamami)."""
        import agfo_docrender as R
        pt = self.point_at(e)
        return R.hit(self.found, *pt) if pt else None

    def region_of(self, target):
        return next((a for a in self.found if a[0] == target and len(a) >= 5), None)

    def _click(self, e):
        self.canvas.focus_set()                          # Ctrl+Z ve PageUp/PageDown icin
        if self.editor is not None and self.on_editor_click_away:
            self.on_editor_click_away()
        reg = self.region_at(e)
        t = reg[0] if reg else self.target_at(e)
        if t is not None and self.on_pick:
            self.on_pick(t, reg)

    # ---------------------------------------------------------------- yerinde duzenleyici
    def page_rect(self, page, rect):
        """PDF noktasi kutusu -> tuval koordinati (x, y, w, h)."""
        x0, y0, x1, y1 = rect
        k = self._k
        return (self._page_x(page) + x0 * k, self.tops[page] + y0 * k, (x1 - x0) * k, (y1 - y0) * k)

    def show_editor(self, widget, page, rect, min_w=280, min_h=0, max_h=420):
        """widget'i sayfadaki alanin uzerine yerlestirir; alan gorunur degilse kaydirir."""
        self.close_editor()
        x, y, w, h = self.page_rect(page, rect)
        pw = self.sizes[page][0] * self._k
        left = self._page_x(page)
        w = max(min_w, w + 16)
        x = max(left + 4, min(x - 8, left + pw - w - 4))
        h = min(max_h, max(min_h, h + 16))
        self.editor = self.canvas.create_window(x, y - 30, window=widget, anchor='nw', width=w, height=h + 34)
        self.editor_widget = widget
        top = self.canvas.canvasy(0)
        vh = self.canvas.winfo_height()
        if y - 40 < top or y + h + 10 > top + vh:
            total = float(self.canvas.cget('scrollregion').split()[3] or 1)
            self.canvas.yview_moveto(max(0, y - 120) / total)
            self._draw_visible()

    def close_editor(self):
        if self.editor is not None:
            self.canvas.delete(self.editor)
            try:
                self.editor_widget.destroy()
            except tk.TclError:
                pass
        self.editor = None
        self.editor_widget = None

    def patch(self, page, rect, text):
        """Yeniden cizim gelene kadar degistirilen alanin uzerine yeni metni gosterir."""
        x, y, w, h = self.page_rect(page, rect)
        w = max(w, 120)
        tid = self.canvas.create_text(x + 1, y, text=text, anchor='nw', fill='#1a1a1a', width=w,
                                      font=('Segoe UI', max(7, int(9 * self._k / 1.3))), tags=('patch',))
        bx = self.canvas.bbox(tid)
        rid = self.canvas.create_rectangle(x - 2, y - 2, max(x + w, bx[2]) + 2, max(y + h, bx[3]) + 2, fill='#fffbe6',
                                           outline='#e2b356', tags=('patch',))
        self.canvas.tag_lower(rid, tid)
        self.canvas.tag_raise('patch')

    def _motion(self, e):
        if self.on_hover:
            self.on_hover(self.target_at(e))

    def scroll_to_page(self, i):
        if 0 <= i < len(self.tops):
            total = float(self.canvas.cget('scrollregion').split()[3] or 1)
            self.canvas.yview_moveto(max(0, self.tops[i] - PAD) / total)
            self._draw_visible()
