# -*- coding: utf-8 -*-
"""AGFO System Care — 4.9 Sistem > Güç ve performans: güç planları (listele / değiştir / Nihai Performans) ve tek tık performans modu
(yüksek plan + Oyun Modu + seçilen arka plan uygulamalarını kapat; "Normale dön" önceki planı ve Oyun Modu değerlerini geri yazar). Mixin."""
from sc_base import *  # noqa: F401,F403
import care_procs as pr  # noqa: E402
import care_power as pw  # noqa: E402


class PowerPage:
    def _tab_power(self, f):
        self.pw_plans, self.pw_loaded = [], False
        head = tk.Frame(f, bg=PANEL); head.pack(fill='x', padx=16, pady=(12, 2))
        tk.Label(head, text='Güç ve performans', fg=FG, bg=PANEL, font=('Segoe UI', 12, 'bold')).pack(side='left')
        self.pw_state = tk.StringVar(value='')
        tk.Label(head, textvariable=self.pw_state, fg=ACCENT, bg=PANEL2, font=('Segoe UI', 9, 'bold'), padx=10, pady=3).pack(side='left', padx=(10, 0))
        # --- performans modu
        box = tk.Frame(f, bg=PANEL2, padx=12, pady=10); box.pack(fill='x', padx=16, pady=(8, 4))
        tk.Label(box, text='Performans modu', fg=FG, bg=PANEL2, font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        r = tk.Frame(box, bg=PANEL2); r.pack(fill='x', pady=(6, 0))
        tk.Label(r, text='Kapatılacak uygulamalar', fg=FG, bg=PANEL2).pack(side='left')
        self.pw_procs = tk.StringVar(value=', '.join(self.settings.get('perf_procs') or []))
        ttk.Entry(r, textvariable=self.pw_procs, width=48).pack(side='left', padx=8)
        self.mkbtn(r, 'Önerileri ekle', self.pw_suggest, 'ghost', small=True).pack(side='left', padx=4)
        r2 = tk.Frame(box, bg=PANEL2); r2.pack(fill='x', pady=(8, 0))
        self.mkbtn(r2, 'Performans modunu aç', self.pw_perf_on, 'go', small=True).pack(side='left')
        self.mkbtn(r2, 'Normale dön', self.pw_perf_off, 'normal', small=True).pack(side='left', padx=8)
        # --- planlar
        bar = tk.Frame(f, bg=PANEL); bar.pack(fill='x', padx=16, pady=(10, 0))
        self.btn(bar, 'Planları listele', self.pw_list, 'ghost')
        self.btn(bar, 'Seçili planı etkinleştir', self.pw_set_selected, 'go')
        self.btn(bar, 'Nihai Performans\'ı aç', lambda: self.pw_set(pw.ULTIMATE), 'normal')
        self.btn(bar, 'Dengeli', lambda: self.pw_set(pw.BALANCED), 'ghost')
        tf = ttk.Frame(f, style='Card.TFrame'); tf.pack(fill='both', expand=True, padx=16, pady=8)
        self.pw_tree = ttk.Treeview(tf, columns=('state', 'guid'), show='tree headings', height=8, selectmode='browse')
        self.pw_tree.heading('#0', text='Güç planı'); self.pw_tree.column('#0', width=int(320 * self.scale))
        self.pw_tree.heading('state', text='Durum'); self.pw_tree.column('state', width=int(110 * self.scale))
        self.pw_tree.heading('guid', text='GUID'); self.pw_tree.column('guid', width=int(300 * self.scale))
        self.pw_tree.pack(fill='both', expand=True)
        self.pw_tree.bind('<Double-1>', lambda _e: self.pw_set_selected())
        self._pw_render()

    def _power_on_tab(self, _e=None):
        try:
            title = self.tabs.tab(self.tabs.current, 'text')
        except Exception:
            return
        if title == 'Güç ve performans' and not getattr(self, 'pw_loaded', True) and IS_WIN:
            self.pw_loaded = True
            self.pw_list(quiet=True)

    def _pw_render(self):
        t = self.pw_tree
        t.delete(*t.get_children())
        for p in self.pw_plans:
            name = p['name'] + ('  (%s)' % p['known'] if p['known'] and p['known'].lower() not in p['name'].lower() else '')
            t.insert('', 'end', iid=p['guid'], text=name, values=('Etkin' if p['active'] else '', p['guid']))
        a = pw.active(self.pw_plans)
        st = self.settings.get('perf_mode') or {}
        self.pw_state.set(('Performans modu AÇIK · ' if st.get('active') else '') + ('Etkin plan: %s' % a['name'] if a else 'Planlar okunmadı'))

    def pw_list(self, quiet=False):
        def done(job):
            got = [d for d in job.data if isinstance(d, dict) and d.get('type') == 'power']
            self.pw_plans = pw.parse_list(got[-1].get('text', '')) if got else []
            self._pw_render()
        self.start([Job('Güç planları', cmd=ps_cmd('power-list'), on_done=done, show_output=not quiet)], quiet=quiet)

    def pw_set_selected(self):
        sel = self.pw_tree.selection()
        if not sel:
            messagebox.showinfo('Güç planı', 'Listeden bir plan seçin.'); return
        self.pw_set(sel[0])

    def pw_set(self, guid):
        if not pw.valid_guid(guid):
            return
        self.start([Job('Güç planı: %s' % pw.KNOWN.get(guid, guid), cmd=ps_cmd('power-set', ItemsB64=pr.b64_items([guid])),
                        on_done=lambda j: self.pw_list(quiet=True))])

    def pw_suggest(self):
        cur = pw.clean_procs(self.pw_procs.get())
        for s in pw.SUGGESTED:
            if s.lower() not in (c.lower() for c in cur):
                cur.append(s)
        self.pw_procs.set(', '.join(cur))

    def pw_perf_on(self):
        st = self.settings.get('perf_mode') or {}
        if st.get('active'):
            messagebox.showinfo('Performans modu', 'Performans modu zaten açık. Önce "Normale dön".'); return
        procs = pw.clean_procs(self.pw_procs.get())
        self.settings['perf_procs'] = procs
        core.save_settings(self.settings)
        target = pw.perf_target(self.pw_plans)
        msg = ('Performans modu:\n  • Güç planı: %s\n  • Oyun Modu açılır\n  • Kapatılacak: %s\n\nKaydedilmemiş işleri olan uygulamaları önce kendiniz '
               'kapatın. "Normale dön" planı ve Oyun Modu\'nu geri alır; kapatılan uygulamalar yeniden açılmaz.' %
               (pw.KNOWN.get(target, target), ', '.join(procs) or '(yok)'))
        if not messagebox.askyesno('Performans modu', msg + '\n\nDevam edilsin mi?'):
            return

        def done(job):
            before = [d for d in job.data if isinstance(d, dict) and d.get('type') == 'perf-before']
            after = [d for d in job.data if isinstance(d, dict) and d.get('type') == 'perf-on']
            if before:
                b = before[-1]
                self.settings['perf_mode'] = {'active': True, 'scheme': b.get('scheme') or '', 'allow': b.get('allow') or '',
                                              'auto': b.get('auto') or '', 'closed': (after[-1].get('closed') if after else []) or [],
                                              'at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}
                core.save_settings(self.settings)
            self.pw_list(quiet=True)
        self.start([Job('Performans modu', cmd=ps_cmd('perf-on', ItemsB64=pr.b64_items([target] + procs)), cancel_ok=False, on_done=done)])

    def pw_perf_off(self):
        st = self.settings.get('perf_mode') or {}
        if not st.get('active'):
            messagebox.showinfo('Performans modu', 'Performans modu açık değil.'); return
        scheme = st.get('scheme') if pw.valid_guid(st.get('scheme')) else pw.BALANCED

        def done(job):
            if job.code == 0:
                self.settings['perf_mode'] = {'active': False}
                core.save_settings(self.settings)
            self.pw_list(quiet=True)
        self.start([Job('Normale dön', cmd=ps_cmd('perf-off', ItemsB64=pr.b64_items([scheme, str(st.get('allow') or ''), str(st.get('auto') or '')])),
                        cancel_ok=False, on_done=done)])


register_palette_module(globals())
