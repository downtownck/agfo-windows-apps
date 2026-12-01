# -*- coding: utf-8 -*-
"""AGFO System Care — 4.6 Sistem > Windows özellikleri: ViVeTool ile gizli / kademeli açılan Windows özelliklerini (feature ID)
açma, kapatma, sıfırlama; ada göre arama; her değişiklikten önce otomatik yedek ve birebir geri alma. Mixin."""
from sc_base import *  # noqa: F401,F403
import webbrowser  # noqa: E402
import care_vive as vive  # noqa: E402


class VivePage:
    def _tab_vive(self, f):
        self.vv_exe, self.vv_dict, self.vv_configs, self.vv_loaded = None, [], [], False
        head = tk.Frame(f, bg=PANEL); head.pack(fill='x', padx=16, pady=(12, 2))
        tk.Label(head, text='Windows özellikleri (ViVeTool)', fg=FG, bg=PANEL, font=('Segoe UI', 12, 'bold')).pack(side='left')
        self.vv_state = tk.StringVar(value='')
        tk.Label(head, textvariable=self.vv_state, fg=ACCENT, bg=PANEL2, font=('Segoe UI', 9, 'bold'), padx=10, pady=3).pack(side='left', padx=(10, 0))
        self.label(f, 'Windows\'un kademeli açtığı ya da gizli tuttuğu özellikleri kimlik numarasıyla (ID) açar / kapatır. Deneysel özellikler sorun '
                      'çıkarabilir: her değişiklikten önce mevcut ayarlar otomatik yedeklenir, "Yedekten geri yükle" birebir geri alır. Değişiklikler '
                      'yeniden başlatınca etkinleşir. Araç: açık kaynak ViVeTool (GPL-3.0), resmi GitHub sürümünden indirilir.',
                   wraplength=int(900 * self.scale)).pack(fill='x', padx=16, pady=(2, 4))
        r0 = tk.Frame(f, bg=PANEL); r0.pack(fill='x', padx=16)
        self.btn(r0, 'ViVeTool\'u indir / denetle', self.vv_setup, 'go')
        self.btn(r0, 'Ayarlı özellikleri listele', self.vv_query, 'normal')
        self.btn(r0, 'Yedekten geri yükle…', self.vv_restore, 'ghost')
        self.btn(r0, 'Tümünü sıfırla…', self.vv_fullreset, 'danger')
        self.btn(r0, 'LKG durumu', lambda: self._vv_run(['lkgstatus'], 'ViVeTool LKG durumu', backup=False), 'ghost')
        self.btn(r0, 'Kaynak', lambda: webbrowser.open(vive.REPO_URL), 'ghost', action=False)
        r1 = tk.Frame(f, bg=PANEL2, padx=10, pady=8); r1.pack(fill='x', padx=16, pady=(8, 0))
        tk.Label(r1, text='ID', fg=ACCENT, bg=PANEL2, font=('Segoe UI', 9, 'bold')).pack(side='left')
        self.vv_ids = tk.StringVar()
        ttk.Entry(r1, textvariable=self.vv_ids, width=34).pack(side='left', padx=6)
        tk.Label(r1, text='Varyant', fg=FG, bg=PANEL2).pack(side='left', padx=(6, 0))
        self.vv_variant = tk.StringVar()
        ttk.Entry(r1, textvariable=self.vv_variant, width=5).pack(side='left', padx=6)
        self.mkbtn(r1, 'Aç', lambda: self.vv_set('enable'), 'go', small=True).pack(side='left', padx=4)
        self.mkbtn(r1, 'Kapat', lambda: self.vv_set('disable'), 'ghost', small=True).pack(side='left', padx=4)
        self.mkbtn(r1, 'Sıfırla (varsayılana dön)', lambda: self.vv_set('reset'), 'ghost', small=True).pack(side='left', padx=4)
        body = tk.Frame(f, bg=PANEL); body.pack(fill='both', expand=True, padx=16, pady=8)
        left = tk.Frame(body, bg=PANEL); left.pack(side='left', fill='both', expand=True, padx=(0, 8))
        sr = tk.Frame(left, bg=PANEL); sr.pack(fill='x')
        tk.Label(sr, text='Ada göre ara', fg=FG, bg=PANEL, font=('Segoe UI', 9, 'bold')).pack(side='left')
        self.vv_q = tk.StringVar()
        e = ttk.Entry(sr, textvariable=self.vv_q, width=26); e.pack(side='left', padx=6, fill='x', expand=True)
        e.bind('<Return>', lambda _e: self.vv_search())
        self.mkbtn(sr, 'Ara', self.vv_search, 'ghost', small=True).pack(side='left')
        self.vv_found = CheckTree(left, [('id', 'ID', 100, 'w')], first=('Özellik adı (çift tık: ID kutusuna ekle)', int(300 * self.scale)), height=10)
        self.vv_found.pack(fill='both', expand=True, pady=(4, 0))
        self.vv_found.tree.bind('<Double-1>', lambda _e: self._vv_pick(self.vv_found), add=True)
        right = tk.Frame(body, bg=PANEL); right.pack(side='left', fill='both', expand=True)
        rr = tk.Frame(right, bg=PANEL); rr.pack(fill='x')
        tk.Label(rr, text='Ayarlı özellikler', fg=FG, bg=PANEL, font=('Segoe UI', 9, 'bold')).pack(side='left')
        self.vv_mine = tk.BooleanVar(value=False)
        ttk.Checkbutton(rr, text='Yalnız elle değiştirilenler', variable=self.vv_mine, command=self._vv_render).pack(side='left', padx=8)
        self.vv_tree = CheckTree(right, [('name', 'Ad', 230, 'w'), ('state', 'Durum', 80, 'w'), ('prio', 'Öncelik', 80, 'w')],
                                 first=('ID', int(90 * self.scale)), height=10)
        self.vv_tree.pack(fill='both', expand=True, pady=(4, 0))
        self.vv_tree.tree.bind('<Double-1>', lambda _e: self._vv_pick(self.vv_tree), add=True)
        self._vv_refresh_state()

    def _vive_on_tab(self, _e=None):
        try:
            title = self.tabs.tab(self.tabs.current, 'text')
        except Exception:
            return
        if title == 'Windows özellikleri' and not getattr(self, 'vv_loaded', True):
            self.vv_loaded = True
            self._vv_refresh_state()

    # ------------------------------------------------------------------ kurulum / sözlük
    def _vv_refresh_state(self):
        self.vv_exe = vive.find_exe(core.APP_DATA_DIR)
        if self.vv_exe and not self.vv_dict:
            self.vv_dict = vive.load_dictionary(self.vv_exe.parent / vive.DICT)
            if self.vv_dict and hasattr(self, 'vv_found'):
                self.vv_search()
        bk = self.settings.get('vive_backup')
        self.vv_state.set(('ViVeTool %s hazır · sözlükte %d özellik' % (vive.VERSION, len(self.vv_dict)) if self.vv_exe else 'ViVeTool indirilmedi')
                          + (' · son yedek %s' % pathlib.Path(bk).stem if bk else ''))

    def vv_setup(self):
        if self.vv_exe:
            self._vv_refresh_state()
            messagebox.showinfo('ViVeTool', 'ViVeTool %s kurulu:\n%s' % (vive.VERSION, self.vv_exe)); return

        def work(runner, job):
            runner.say('İndiriliyor: ViVeTool %s (%s) — %s' % (vive.VERSION, vive.arch(), vive.ASSETS[vive.arch()][0]))
            try:
                job.result = vive.install(core.APP_DATA_DIR, core, progress=runner.progress_cb('ViVeTool'), should_stop=runner.stop.is_set)
            except Exception as e:                                  # noqa: BLE001
                runner.say('İndirme başarısız: %s' % e)
                return 1
            runner.say('ViVeTool indirildi, SHA-256 doğrulandı: %s' % job.result)
            return 0
        self.start([Job('ViVeTool indir', func=work, on_done=lambda j: self._vv_refresh_state(), cancel_ok=True)])

    def vv_search(self):
        if not self.vv_dict:
            messagebox.showinfo('ViVeTool', 'Önce "ViVeTool\'u indir" (özellik adı sözlüğü onunla gelir).'); return
        res = vive.search(self.vv_dict, self.vv_q.get())
        t = self.vv_found
        t.clear()
        for i, (name, fid) in enumerate(res):
            t.add('s%d' % i, name, values=(fid,), payload={'id': fid, 'name': name}, checkable=False)

    def _vv_pick(self, tree):
        sel = tree.tree.selection()
        p = tree.payload.get(sel[0]) if sel else None
        if not p:
            return
        ids = vive.clean_ids(self.vv_ids.get())
        if p['id'] not in ids:
            ids.append(p['id'])
        self.vv_ids.set(', '.join(ids))

    # ------------------------------------------------------------------ sorgu
    def vv_query(self):
        if not self._vv_need():
            return

        def admin_done(j):
            c = vive.parse_query(j.lines)
            if not c:
                self._vv_dump(j)
            self._vv_set_configs(c)

        def done(job):
            cfgs = vive.parse_query(job.lines)
            if not cfgs:
                self._vv_dump(job)
                if messagebox.askyesno('ViVeTool', 'Sorgu sonuç döndürmedi (çıkış kodu %s). Yönetici olarak (UAC) yeniden denensin mi?' % job.code):
                    self._vv_run(['query'], 'ViVeTool sorgu (yönetici)', backup=False, on_done=admin_done)
                    return
            self._vv_set_configs(cfgs)
        self.start([Job('ViVeTool: ayarlı özellikler', cmd=vive.cmd(self.vv_exe, 'query'), on_done=done, show_output=False)])

    def _vv_dump(self, job):
        out = [str(l) for l in (job.lines or []) if str(l).strip()]
        self.write('ViVeTool sorgu çıktısı (kod %s, %d satır):\n%s\n' % (job.code, len(out), '\n'.join('  ' + l for l in out[:15]) or '  (boş)'))

    def _vv_set_configs(self, cfgs):
        self.vv_configs = cfgs
        self._vv_render()

    def _vv_render(self):
        t = self.vv_tree
        t.clear()
        rows = [c for c in self.vv_configs if not self.vv_mine.get() or vive.is_user_override(c)]
        names = {fid: n for n, fid in self.vv_dict}
        if not rows:
            msg = ('Elle değiştirilmiş özellik yok · %d Windows yapılandırması var: süzgeci kaldırın' % len(self.vv_configs)) if self.vv_configs \
                else 'Liste boş · ayrıntı işlem günlüğünde'
            t.add('empty', '—', values=(msg, '', ''), checkable=False)
        for c in rows:
            t.add('c' + c['id'], c['id'], values=(c.get('name') or names.get(c['id'], ''), vive.state_tr(c.get('state')), c.get('priority') or ''), payload=c,
                  tags=('st_ok',) if c.get('state', '').lower() == 'enabled' else (), checkable=False)
        n_user = sum(1 for c in self.vv_configs if vive.is_user_override(c))
        self._vv_refresh_state()
        self.vv_state.set(self.vv_state.get() + ' · %d yapılandırma, %d elle' % (len(self.vv_configs), n_user))

    # ------------------------------------------------------------------ değişiklik
    def _vv_need(self):
        if not self.vv_exe:
            messagebox.showinfo('ViVeTool', 'Önce "ViVeTool\'u indir / denetle".')
            return False
        return True

    def _vv_backup_path(self):
        return core.APP_DATA_DIR / 'vivetool-backups' / ('ozellikler-%s.bin' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))

    def _vv_run(self, actions, title, backup=True, on_done=None):
        """actions: [('enable', ids, variant) | 'fullreset' | ('import', file) ...]; once yedek (export), hepsi tek UAC ile."""
        if not self._vv_need():
            return
        import care_procs as pr
        argv = []
        bk = None
        if backup:
            bk = self._vv_backup_path()
            bk.parent.mkdir(parents=True, exist_ok=True)
            argv.append(vive.cmd(self.vv_exe, 'export', filename=bk))
        for a in actions:
            if isinstance(a, str):
                argv.append(vive.cmd(self.vv_exe, a))
            elif a[0] == 'import':
                argv.append(vive.cmd(self.vv_exe, 'import', filename=a[1], replace=True))
            else:
                argv.append(vive.cmd(self.vv_exe, a[0], ids=a[1], variant=a[2] if len(a) > 2 else None))

        def done(job):
            if bk and job.code == 0:
                self.settings['vive_backup'] = str(bk)
                core.save_settings(self.settings)
                self.write('ViVeTool yedeği: %s (geri almak için "Yedekten geri yükle")\n' % bk)
            if on_done:
                on_done(job)
            elif job.code == 0 and backup:
                self.vv_query()
            self._vv_refresh_state()
        self.start([Job(title, cmd=ps_cmd('vive-run', ItemsB64=pr.b64_items(argv)), cancel_ok=False, on_done=done)])

    def vv_set(self, action):
        ids = vive.clean_ids(self.vv_ids.get())
        if not ids:
            messagebox.showinfo('ViVeTool', 'Özellik kimliğini (ID) yazın ya da aramadan / listeden çift tıklayarak ekleyin. Birden çok ID virgülle.'); return
        var = self.vv_variant.get().strip()
        if var and not (var.isdigit() and 0 <= int(var) <= 63):
            messagebox.showerror('ViVeTool', 'Varyant 0-63 arası bir sayı olmalı (çoğu özellik için boş bırakın).'); return
        names = {fid: n for n, fid in self.vv_dict}
        label = {'enable': 'AÇILACAK', 'disable': 'KAPATILACAK', 'reset': 'VARSAYILANA DÖNECEK'}[action]
        lines = '\n'.join('• %s %s' % (i, names.get(i, '(adı sözlükte yok)')) for i in ids[:15])
        if not messagebox.askyesno('Windows özellikleri', 'Şu özellikler %s:\n%s\n\nÖnce mevcut ayarlar yedeklenir. Yönetici onayı (UAC) istenecek; '
                                   'değişiklik yeniden başlatınca etkinleşir. Devam?' % (label, lines)):
            return
        self._vv_run([(action, ids, var if action == 'enable' else None)], 'ViVeTool: %s %s' % (action, ','.join(ids)))

    def vv_fullreset(self):
        if not self._vv_need():
            return
        if not messagebox.askyesno('Tümünü sıfırla', 'ViVeTool ile (ya da başka araçlarla) elle yapılmış TÜM özellik ayarları silinecek, Windows varsayılanına '
                                   'dönülecek. Önce yedeklenir. Devam?'):
            return
        self._vv_run(['fullreset'], 'ViVeTool: tümünü sıfırla')

    def vv_restore(self):
        if not self._vv_need():
            return
        start = core.APP_DATA_DIR / 'vivetool-backups'
        last = self.settings.get('vive_backup')
        path = last if last and os.path.isfile(last) else ''
        if path and not messagebox.askyesno('Yedekten geri yükle', 'Son yedek geri yüklensin mi?\n%s\n\nHayır: başka yedek seçersiniz.' % path):
            path = ''
        if not path:
            path = filedialog.askopenfilename(title='ViVeTool yedeği', initialdir=str(start) if start.is_dir() else None,
                                              filetypes=[('ViVeTool yedeği', '*.bin'), ('Tümü', '*.*')])
        if not path:
            return
        if not messagebox.askyesno('Yedekten geri yükle', 'Mevcut özellik ayarları silinip yedekteki duruma dönülecek (/import /replace). Bu işlemden önce de '
                                   'yedek alınır. Devam?'):
            return
        self._vv_run([('import', path)], 'ViVeTool: yedekten geri yükle')


register_palette_module(globals())
