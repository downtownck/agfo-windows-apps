# -*- coding: utf-8 -*-
"""AGFO System Care — 4.9 Temizlik > Çift dosyalar: açık kaynak Czkawka ile aynı içerikli dosyaları bulur, boşa giden alana göre
sıralar; kullanıcının seçtiği kopyalar Geri Dönüşüm Kutusu'na taşınır (geri alınabilir). Mixin."""
from sc_base import *  # noqa: F401,F403
import webbrowser  # noqa: E402
import care_dupes as dp  # noqa: E402


class DupesPage:
    def _tab_dupes(self, f):
        self.dp_groups, self.dp_dirs = [], list(self.settings.get('dupe_dirs') or dp.default_dirs())
        head = tk.Frame(f, bg=PANEL); head.pack(fill='x', padx=16, pady=(12, 2))
        tk.Label(head, text='Çift dosyalar', fg=FG, bg=PANEL, font=('Segoe UI', 12, 'bold')).pack(side='left')
        self.dp_state = tk.StringVar(value='')
        tk.Label(head, textvariable=self.dp_state, fg=ACCENT, bg=PANEL2, font=('Segoe UI', 9, 'bold'), padx=10, pady=3).pack(side='left', padx=(10, 0))
        r0 = tk.Frame(f, bg=PANEL2, padx=10, pady=8); r0.pack(fill='x', padx=16, pady=(8, 0))
        tk.Label(r0, text='Klasörler', fg=FG, bg=PANEL2).pack(side='left')
        self.dp_dirs_var = tk.StringVar()
        tk.Label(r0, textvariable=self.dp_dirs_var, fg=MUTED, bg=PANEL2, anchor='w', justify='left',
                 wraplength=int(560 * self.scale)).pack(side='left', fill='x', expand=True, padx=8)
        self.mkbtn(r0, 'Klasör ekle…', self.dp_add_dir, 'ghost', small=True).pack(side='left', padx=2)
        self.mkbtn(r0, 'Varsayılan', self.dp_reset_dirs, 'ghost', small=True).pack(side='left', padx=2)
        r1 = tk.Frame(f, bg=PANEL); r1.pack(fill='x', padx=16, pady=(8, 0))
        tk.Label(r1, text='En küçük boyut', fg=FG, bg=PANEL).pack(side='left')
        self.dp_min = ttk.Combobox(r1, state='readonly', width=8, values=[t for t, _b in dp.MIN_SIZES])
        self.dp_min.set(self.settings.get('dupe_min', '1 MB'))
        self.dp_min.pack(side='left', padx=6)
        self.btn(r1, 'Tara', self.dp_scan, 'go')
        tk.Label(r1, text='Seç:', fg=FG, bg=PANEL).pack(side='left', padx=(12, 0))
        self.btn(r1, 'En yeniyi koru', lambda: self.dp_autosel('newest'), 'ghost', action=False)
        self.btn(r1, 'En eskiyi koru', lambda: self.dp_autosel('oldest'), 'ghost', action=False)
        self.btn(r1, 'Seçimi kaldır', lambda: self.dp_tree.set_all(False), 'ghost', action=False)
        self.btn(r1, 'Geri Dönüşüm\'e taşı…', self.dp_recycle, 'danger')
        self.btn(r1, 'Kaynak', lambda: webbrowser.open(dp.REPO_URL), 'ghost', action=False)
        self.dp_tree = CheckTree(f, [('size', 'Boyut', 90, 'e'), ('date', 'Değiştirilme', 130, 'w')],
                                 first=('Dosya', int(620 * self.scale)), height=14, on_change=self._dp_count)
        self.dp_tree.pack(fill='both', expand=True, padx=16, pady=8)
        self.dp_tree.tree.bind('<Double-1>', lambda _e: self._dp_open())
        self._dp_render_dirs()
        self._dp_count()

    def _dp_render_dirs(self):
        self.dp_dirs_var.set('; '.join(self.dp_dirs) or '(klasör yok)')

    def dp_add_dir(self):
        d = filedialog.askdirectory(title='Aranacak klasör')
        if not d:
            return
        d = os.path.normpath(d)
        if dp.is_system_path(d):
            messagebox.showinfo('Çift dosyalar', 'Windows ve program klasörleri aranmaz.'); return
        if d not in self.dp_dirs:
            self.dp_dirs.append(d)
            self.settings['dupe_dirs'] = self.dp_dirs
            core.save_settings(self.settings)
        self._dp_render_dirs()

    def dp_reset_dirs(self):
        self.dp_dirs = dp.default_dirs()
        self.settings.pop('dupe_dirs', None)
        core.save_settings(self.settings)
        self._dp_render_dirs()

    def _dp_count(self):
        sel = [p for p in self.dp_tree.checked_payloads() if p]
        if not self.dp_groups:
            self.dp_state.set('Taranmadı' if not getattr(self, 'dp_scanned', False) else 'Çift dosya bulunamadı')
            return
        wasted = sum(g['wasted'] for g in self.dp_groups)
        self.dp_state.set('%d grup · boşa giden %s · seçili %d dosya (%s)' % (
            len(self.dp_groups), dp.human(wasted), len(sel), dp.human(sum(p['size'] for p in sel))))

    def _dp_render(self):
        t = self.dp_tree
        t.clear()
        for gi, g in enumerate(self.dp_groups):
            gid = 'g%d' % gi
            t.add(gid, '%d kopya · %s · boşa giden %s' % (len(g['files']), dp.human(g['size']), dp.human(g['wasted'])),
                  values=('', ''), checkable=False, open_=True)
            for fi, fl in enumerate(g['files']):
                dt = datetime.datetime.fromtimestamp(fl['mtime']).strftime('%Y-%m-%d %H:%M') if fl['mtime'] else ''
                t.add('%s-%d' % (gid, fi), fl['path'], values=(dp.human(fl['size']), dt), parent=gid, payload=fl)
        self._dp_count()

    def dp_autosel(self, keep):
        if not self.dp_groups:
            return
        want = set(dp.auto_select(self.dp_groups, keep))
        self.dp_tree.set_all(False)
        for iid, p in self.dp_tree.payload.items():
            if p and p['path'] in want:
                self.dp_tree.set_checked(iid, True)
        self._dp_count()

    def _dp_open(self):
        sel = self.dp_tree.tree.selection()
        p = self.dp_tree.payload.get(sel[0]) if sel else None
        if p and IS_WIN:
            subprocess.Popen(['explorer.exe', '/select,', p['path']])

    def dp_scan(self):
        dirs = [d for d in self.dp_dirs if os.path.isdir(d) and not dp.is_system_path(d)]
        if not dirs:
            messagebox.showinfo('Çift dosyalar', 'Aranacak klasör yok: "Klasör ekle…".'); return
        size = dict(dp.MIN_SIZES).get(self.dp_min.get(), 1024 * 1024)
        self.settings['dupe_min'] = self.dp_min.get()
        core.save_settings(self.settings)
        out = core.APP_DATA_DIR / 'dupes-last.json'
        exe = dp.find_exe(core.APP_DATA_DIR)

        def scan():
            try:
                out.unlink()
            except OSError:
                pass
            ex = dp.find_exe(core.APP_DATA_DIR)
            if not ex:
                return

            def done(job):
                self.dp_scanned = True
                try:
                    self.dp_groups = dp.parse_json(out.read_text(encoding='utf-8'))
                except OSError:
                    self.dp_groups = []
                    self.write('Çift dosya sonucu okunamadı (kod %s).\n' % job.code)
                self._dp_render()
                self.write('Çift dosyalar: %d grup, boşa giden %s.\n' % (len(self.dp_groups), dp.human(sum(g['wasted'] for g in self.dp_groups))))
            self.start([Job('Çift dosya taraması', cmd=dp.cmd(ex, dirs, size, out), on_done=done, show_output=False)])

        if exe:
            scan(); return
        if not messagebox.askyesno('Çift dosyalar', 'Tarama için açık kaynak Czkawka (%s, MIT) resmi GitHub sürümünden indirilecek '
                                   '(yaklaşık 50 MB, SHA-256 doğrulanır). Devam edilsin mi?' % dp.VERSION):
            return

        def work(runner, job):
            runner.say('İndiriliyor: Czkawka %s — %s' % (dp.VERSION, dp.URL))
            try:
                dp.install(core.APP_DATA_DIR, core, progress=runner.progress_cb('Czkawka'), should_stop=runner.stop.is_set)
            except Exception as e:                                  # noqa: BLE001
                runner.say('İndirme başarısız: %s' % e)
                return 1
            runner.say('Czkawka indirildi, SHA-256 doğrulandı.')
            return 0
        self.start([Job('Czkawka indir', func=work, on_done=lambda j: scan() if j.code == 0 else None, cancel_ok=True)])

    def dp_recycle(self):
        sel = [p for p in self.dp_tree.checked_payloads() if p]
        if not sel:
            messagebox.showinfo('Çift dosyalar', 'Önce taşınacak kopyaları işaretleyin ("En yeniyi koru" gibi).'); return
        chosen = {p['path'] for p in sel}
        for g in self.dp_groups:                                     # her grupta en az bir dosya kalmali
            if all(f['path'] in chosen for f in g['files']):
                messagebox.showwarning('Çift dosyalar', 'Bir grubun tüm kopyaları seçili:\n%s\n\nHer gruptan en az bir dosya kalmalı.' % g['files'][0]['path'])
                return
        if not messagebox.askyesno('Çift dosyalar', '%d dosya (%s) Geri Dönüşüm Kutusu\'na taşınsın mı? Gerekirse oradan geri alınır.' %
                                   (len(sel), dp.human(sum(p['size'] for p in sel)))):
            return
        paths = [p['path'] for p in sel]
        parts = dp.chunks(paths)
        moved = set()

        def collect(job, last):
            moved.update(d.get('path') for d in job.data if isinstance(d, dict) and d.get('type') == 'recycle' and d.get('ok'))
            if last:
                self.dp_groups = [dict(g, files=[f for f in g['files'] if f['path'] not in moved]) for g in self.dp_groups]
                self.dp_groups = [dict(g, wasted=g['size'] * (len(g['files']) - 1)) for g in self.dp_groups if len(g['files']) >= 2]
                self._dp_render()
                self.write('Çift dosyalar: %d / %d dosya Geri Dönüşüm Kutusu\'na taşındı.\n' % (len(moved), len(paths)))
        self.start([Job('Çift dosyaları Geri Dönüşüm Kutusu\'na taşı (%d/%d)' % (i + 1, len(parts)), cmd=ps_cmd('recycle-paths', Paths='|'.join(c)),
                        cancel_ok=False, on_done=lambda j, last=(i == len(parts) - 1): collect(j, last)) for i, c in enumerate(parts)])


register_palette_module(globals())
