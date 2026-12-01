# -*- coding: utf-8 -*-
"""AGFO System Care — 4.5 Donanim > AMD: AMD ekran surucusu tanisi ve onarimi (yedekle -> kaldir -> yeniden kur). Mixin."""
from sc_base import *  # noqa: F401,F403
import webbrowser  # noqa: E402
import care_amd as amd  # noqa: E402
import care_oem as oem  # noqa: E402

SEV_TAG = {'sorun': 'bad', 'dikkat': 'warn', 'bilgi': '', 'tamam': 'ok'}
SEV_ICON = {'sorun': '✖', 'dikkat': '!', 'bilgi': 'i', 'tamam': '✓'}


class AmdPage:
    def _tab_amd(self, f):
        self.amd_rec, self.amd_loaded, self.amd_verify_mode = None, False, False
        head = tk.Frame(f, bg=PANEL); head.pack(fill='x', padx=16, pady=(12, 2))
        tk.Label(head, text='AMD ekran sürücüsü', fg=FG, bg=PANEL, font=('Segoe UI', 12, 'bold')).pack(side='left')
        self.amd_state = tk.StringVar(value='')
        tk.Label(head, textvariable=self.amd_state, fg=ACCENT, bg=PANEL2, font=('Segoe UI', 9, 'bold'), padx=10, pady=3).pack(side='left', padx=(10, 0))
        self.label(f, 'Tanı: aygıt durumu ve hata kodu, sürücü sürümü, depodaki eski paketler, son 14 günün sürücü çökmeleri. Onarım sırası: '
                      '1 yedekle → 2 kaldır → 3 yeniden kur. HP dizüstülerinde önce HP\'nin sürücüsü önerilir.',
                   wraplength=int(900 * self.scale)).pack(fill='x', padx=16, pady=(2, 4))
        r0 = tk.Frame(f, bg=PANEL); r0.pack(fill='x', padx=16)
        self.btn(r0, 'Tanıla', self.amd_scan, 'go')
        self.btn(r0, 'Doğrula', self.amd_verify, 'normal')
        self.btn(r0, 'Düzeltildi olarak işaretle', self.amd_mark_fixed, 'ghost', action=False)
        self.btn(r0, 'AI ile yorumla', self.amd_ask_ai, 'ghost', action=False)
        r1 = tk.Frame(f, bg=PANEL); r1.pack(fill='x', padx=16, pady=(8, 0))
        tk.Label(r1, text='1 ·', fg=FG, bg=PANEL, font=('Segoe UI', 9, 'bold')).pack(side='left', padx=(0, 6))
        self.btn(r1, 'Sürücüyü yedekle', self.amd_backup, 'normal')
        tk.Label(r1, text='2 ·', fg=FG, bg=PANEL, font=('Segoe UI', 9, 'bold')).pack(side='left', padx=(14, 6))
        self.btn(r1, 'Paketleri kaldır', self.amd_remove, 'ghost')
        self.btn(r1, 'DDU ile derin temizlik…', self.amd_ddu, 'danger')
        self.btn(r1, 'Eski AMD paketlerini sil…', self.amd_delete_stale, 'ghost')
        r2 = tk.Frame(f, bg=PANEL); r2.pack(fill='x', padx=16, pady=(6, 0))
        tk.Label(r2, text='3 ·', fg=FG, bg=PANEL, font=('Segoe UI', 9, 'bold')).pack(side='left', padx=(0, 6))
        self.btn(r2, 'Yedekten kur', self.amd_restore, 'normal')
        self.btn(r2, 'HP Image Assistant ile kur', self.amd_hpia, 'ghost')
        self.btn(r2, 'Windows Update\'ten', self.amd_wu, 'ghost', action=False)
        self.btn(r2, 'Üretici sayfası', lambda: self.tabs.select('Üretici desteği'), 'ghost', action=False)
        self.btn(r2, 'AMD sitesi', lambda: webbrowser.open(amd.AMD_DRIVER_PAGE), 'ghost', action=False)
        r3 = tk.Frame(f, bg=PANEL); r3.pack(fill='x', padx=16, pady=(6, 0))
        tk.Label(r3, text='Düzeltme:', fg=FG, bg=PANEL, font=('Segoe UI', 9, 'bold')).pack(side='left', padx=(0, 6))
        self.btn(r3, 'MPO kapat (titreme / siyah ekran)', lambda: self.amd_tweak('tweak-disable-mpo'), 'ghost')
        self.btn(r3, 'Windows Update sürücü kurmasın', lambda: self.amd_tweak('tweak-wu-no-drivers'), 'ghost')
        self.btn(r3, 'Geçmiş / geri al', self.tw_history, 'ghost', action=False)
        tf = ttk.Frame(f, style='Card.TFrame'); tf.pack(fill='both', expand=True, padx=16, pady=8)
        self.amd_tree = ttk.Treeview(tf, columns=('val',), show='tree', selectmode='browse')
        self.amd_tree.column('#0', width=int(320 * self.scale), stretch=False); self.amd_tree.column('val', width=int(720 * self.scale))
        ys = ttk.Scrollbar(tf, orient='vertical', command=self.amd_tree.yview)
        self.amd_tree.configure(yscrollcommand=ys.set)
        self.amd_tree.pack(side='left', fill='both', expand=True); ys.pack(side='right', fill='y')
        self.amd_detail = tk.StringVar(value='')
        tk.Label(f, textvariable=self.amd_detail, fg=FG, bg=PANEL, font=('Segoe UI', 9), anchor='w', justify='left',
                 wraplength=int(900 * self.scale)).pack(fill='x', padx=16, pady=(0, 10))
        self.amd_tree.bind('<<TreeviewSelect>>', lambda _e: self._amd_show(), add=True)
        self._amd_tags()
        self.theme_hooks.append(self._amd_tags)

    def _amd_show(self):
        sel = self.amd_tree.selection()
        if sel:
            self.amd_detail.set('%s — %s' % (self.amd_tree.item(sel[0], 'text').lstrip('✖!i✓ '), self.amd_tree.set(sel[0], 'val')))

    def _amd_tags(self):
        t = self.amd_tree
        t.tag_configure('sec', font=('Segoe UI', 10, 'bold'))
        t.tag_configure('bad', foreground=BAD_C)
        t.tag_configure('warn', foreground=WARN)
        t.tag_configure('ok', foreground=OK_C)

    def _amd_on_tab(self, _e=None):
        try:
            title = self.tabs.tab(self.tabs.current, 'text')
        except Exception:
            return
        if title == 'AMD' and not getattr(self, 'amd_loaded', True) and IS_WIN and not self.busy:
            self.amd_scan(quiet=True)

    # ------------------------------------------------------------------ tanı
    def amd_scan(self, quiet=False):
        self.amd_state.set('Taranıyor…')

        def done(job):
            recs = [r for r in job.data if r.get('type') == 'amd-diag']
            if recs:
                self._amd_render(recs[0])
            else:
                self.amd_state.set('Tanı tamamlanamadı (günlüğe bakın)')
        self.start([Job('AMD sürücü tanısı', cmd=ps_cmd('amd-diag'), on_done=done, show_output=True)], quiet=quiet)

    def _amd_render(self, rec):
        self.amd_rec, self.amd_loaded = rec, True
        t = self.amd_tree
        t.delete(*t.get_children())
        finds = amd.analyze(rec)
        worst = 'sorun' if any(x[0] == 'sorun' for x in finds) else 'dikkat' if any(x[0] == 'dikkat' for x in finds) else 'tamam'
        self.amd_state.set({'sorun': 'Sorun var', 'dikkat': 'Dikkat', 'tamam': 'Sorun görünmüyor'}[worst] + ' · ' + amd.summary(rec))
        since = self.settings.get('amd_fixed_at')
        if self.amd_verify_mode or since:
            checks = amd.verify(rec, since)
            good = all(c[0] for c in checks)
            t.insert('', 'end', iid='v', text='Doğrulama' + (' (%s sonrası)' % since if since else ' (son 14 gün)'),
                     values=('Tümü tamam' if good else 'Sorun var',), open=True, tags=('sec',))
            for i, (ok, title, detail) in enumerate(checks):
                t.insert('v', 'end', iid='v%d' % i, text='%s  %s' % ('✓' if ok else '✖', title), values=(detail,), tags=('ok',) if ok else ('bad',))
            if self.amd_verify_mode:
                self.amd_state.set(('Doğrulandı: sorun yok' if good else 'Doğrulama: sorun var') + ' · ' + amd.summary(rec))
                self.amd_verify_mode = False
                finds_open = False
            else:
                finds_open = True
        else:
            finds_open = True
        t.insert('', 'end', iid='f', text='Bulgular', values=('',), open=finds_open, tags=('sec',))
        for i, (sev, title, detail) in enumerate(finds):
            t.insert('f', 'end', iid='f%d' % i, text='%s  %s' % (SEV_ICON[sev], title), values=(detail,), tags=(SEV_TAG[sev],) if SEV_TAG[sev] else ())
        t.insert('', 'end', iid='g', text='Ekran kartları', values=('',), open=True, tags=('sec',))
        for i, g in enumerate(rec.get('gpus') or []):
            t.insert('g', 'end', iid='g%d' % i, text=g.get('name') or '?',
                     values=('sürücü %s · %s · %s%s' % (g.get('driver') or '—', g.get('date') or '—', g.get('inf') or '—',
                                                        (' · hata kodu %d' % g['err']) if g.get('err') else ''),))
        pk = rec.get('packages') or []
        t.insert('', 'end', iid='p', text='Depodaki AMD sürücü paketleri (%d)' % len(pk), values=('',), open=bool(pk), tags=('sec',))
        for i, p in enumerate(pk):
            t.insert('p', 'end', iid='p%d' % i, text=p.get('inf'), values=(p.get('driver_ver') or '',))
        apps = rec.get('apps') or []
        t.insert('', 'end', iid='a', text='AMD yazılımları (%d)' % len(apps), values=('',), open=False, tags=('sec',))
        for i, a in enumerate(apps):
            t.insert('a', 'end', iid='a%d' % i, text=a.get('name'), values=(a.get('version') or '',))
        sm = rec.get('samples') or []
        t.insert('', 'end', iid='e', text='Son sürücü olayları (%d TDR, %d günlük kaydı)' % (rec.get('tdr') or 0, rec.get('driver_events') or 0),
                 values=('',), open=bool(sm), tags=('sec',))
        for i, e in enumerate(sm):
            t.insert('e', 'end', iid='e%d' % i, text='%s · %s %s' % (e.get('time'), e.get('source'), e.get('id')), values=(e.get('msg') or '',))
        bk = self.settings.get('amd_backup')
        t.insert('', 'end', iid='b', text='Son yedek', values=(bk or 'yok (önce adım 1)',), tags=('sec',))

    def amd_verify(self):
        """Onarimdan sonra: hata kodu 0, amdwddmg calisiyor, yeni WATCHDOG dokumu / 141-117-1b0 / 4101 yok."""
        self.amd_verify_mode = True
        self.amd_scan()

    def amd_mark_fixed(self):
        now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
        if not messagebox.askyesno('Düzeltildi olarak işaretle', 'Doğrulama bundan sonra yalnız %s sonrasındaki çökme ve dökümlere bakacak. '
                                   'Önümüzdeki günlerde "Doğrula"ya basarak sorunun geri gelip gelmediğini görürsünüz.\n\nİşaretlensin mi?' % now):
            return
        self.settings['amd_fixed_at'] = now
        core.save_settings(self.settings)
        if self.amd_rec:
            self._amd_render(self.amd_rec)

    def amd_delete_stale(self):
        if not self._amd_need():
            return
        import care_dstore as ds
        stale = ds.stale_sets(self.amd_rec.get('all_packages') or [], 'amd')
        if not stale:
            messagebox.showinfo('Eski AMD paketleri', 'Silinecek eski AMD paketi yok: depodaki AMD paketlerinin hepsi çalışan sürücüyle aynı sürümde ya da '
                                                      'kullanımda.'); return
        cur = ', '.join('%s %s' % (g.get('name'), g.get('driver')) for g in amd.amd_gpus(self.amd_rec)) or '?'
        bad = [g for g in amd.amd_gpus(self.amd_rec) if g.get('err') or amd.is_basic_display(g)]
        if bad:
            messagebox.showwarning('Eski AMD paketleri', 'Ekran kartı şu an hatalı ya da sürücüsüz görünüyor. Önce çalışan bir sürücü kurun ve '
                                                         '"Doğrula" ile hata kodunun 0 olduğunu görün; sonra eski paketleri silin.'); return
        lines = '\n'.join('• %s — %s (%s)' % (g['version'], ', '.join(g['infs']), ', '.join(g['classes'])) for g in stale)
        if not messagebox.askyesno('Eski AMD paketlerini sil', 'Çalışan sürücü: %s\n\nŞu kullanılmayan paketler sürücü deposundan silinecek; Windows onları bir '
                                   'daha seçemez:\n%s\n\nÖnce yedeklenir. Zorlama yapılmaz: bir paket hâlâ kullanımdaysa Windows silmeyi reddeder, çalışan '
                                   'sürücüye dokunulmaz. Yönetici onayı (UAC) istenecek. Devam?' % (cur, lines)):
            return
        import care_procs as pr
        items = pr.b64_items([{'inf': i} for g in stale for i in g['infs']])
        dest = core.APP_DATA_DIR / 'driver-backup' / ('amd-eski-' + datetime.datetime.now().strftime('%Y%m%d-%H%M'))
        self.write('Eski AMD paketleri yedekleniyor: %s\n' % dest)
        def exported(j):
            if j.code != 0:
                self.write('Yedek alınamadı; silme yapılmadı.\n'); return
            self.start([Job('Eski AMD paketlerini sil', cmd=ps_cmd('driverstore-delete', ItemsB64=items), cancel_ok=False,
                            on_done=lambda j2: self.amd_scan(quiet=True))])
        self.start([Job('Eski AMD paketlerini yedekle', cmd=ps_cmd('driverstore-export', ItemsB64=items, BackupPath=str(dest)), cancel_ok=False,
                        on_done=exported)])

    def amd_ask_ai(self):
        if not self.amd_rec:
            messagebox.showinfo('AMD', 'Önce "Tanıla"ya basın.'); return
        lines = ['%s: %s — %s' % (s, ti, d) for s, ti, d in amd.analyze(self.amd_rec)]
        r = self.amd_rec
        lines += ['Kart: %s sürücü %s %s' % (g.get('name'), g.get('driver'), g.get('date')) for g in r.get('gpus') or []]
        lines += ['Olay: %s %s %s' % (e.get('time'), e.get('source'), e.get('msg')) for e in r.get('samples') or []]
        lines.append('Üretici/model: %s %s, Windows build %s' % (r.get('maker'), r.get('model'), r.get('build')))
        self._goto_ai()
        self.ai_ask('AMD ekran sürücüsü sorunu yaşıyorum. Tanı sonuçlarına bakarak olası nedeni ve hangi onarım adımını (yedekle / kaldır / '
                    'hangi kaynaktan yeniden kur / MPO) önerdiğini sırayla söyle.', (), ('AMD sürücü tanısı', '\n'.join(lines)))

    # ------------------------------------------------------------------ onarım
    def _amd_need(self):
        if not self.amd_rec:
            messagebox.showinfo('AMD', 'Önce "Tanıla"ya basın.')
            return False
        return True

    def amd_backup(self):
        if not self._amd_need():
            return
        if not self.amd_rec.get('packages'):
            messagebox.showinfo('AMD', 'Depoda yedeklenecek AMD sürücü paketi yok.'); return
        dest = core.APP_DATA_DIR / 'driver-backup' / ('amd-' + datetime.datetime.now().strftime('%Y%m%d-%H%M'))

        def done(job):
            if job.code == 0:
                self.settings['amd_backup'] = str(dest)
                core.save_settings(self.settings)
                self.write('AMD sürücü yedeği: %s\n' % dest)
            self.amd_scan(quiet=True)
        self.start([Job('AMD sürücüsünü yedekle', cmd=ps_cmd('amd-backup', BackupPath=str(dest)), cancel_ok=False, on_done=done)])

    def amd_remove(self):
        if not self._amd_need():
            return
        n = len(self.amd_rec.get('packages') or [])
        if not n:
            messagebox.showinfo('AMD', 'Depoda AMD sürücü paketi yok.'); return
        warn = '' if self.settings.get('amd_backup') else '\n\nHenüz yedek almadınız: aynı sürüme dönmek isterseniz önce adım 1.'
        if not messagebox.askyesno('AMD paketlerini kaldır', '%d AMD ekran sürücü paketi Windows sürücü deposundan silinecek (pnputil). Ekran Microsoft Temel '
                                   'Görüntü Bağdaştırıcısı ile çalışmaya devam eder; çözünürlük düşebilir. Ardından yeniden başlatıp adım 3 ile kurun.%s\n\n'
                                   'Yönetici onayı (UAC) istenecek. Devam?' % (n, warn)):
            return
        self.start([Job('AMD sürücü paketlerini kaldır', cmd=ps_cmd('amd-remove-packages'), cancel_ok=False, on_done=lambda j: self.amd_scan(quiet=True))])

    def amd_ddu(self):
        if not self._amd_need():
            return
        ddu = self.amd_rec.get('ddu')
        if not ddu:
            if messagebox.askyesno('DDU', 'Display Driver Uninstaller (açık kaynak) kurulu değil. WinGet ile kurulsun mu?\n'
                                   'Kurulduktan sonra "Tanıla" ve "DDU ile derin temizlik"e yeniden basın.'):
                wg = self.engines.get('winget', {}).get('path') or core.find_winget()
                if wg:
                    self.start([Job('Kur: Display Driver Uninstaller', cmd=core.winget_install_cmd(wg, oem.DDU_PKG), cancel_ok=False,
                                    on_done=lambda j: self.amd_scan(quiet=True))])
            return
        warn = '' if self.settings.get('amd_backup') else '\n\nHenüz yedek almadınız (adım 1).'
        if not messagebox.askyesno('DDU ile derin temizlik', 'DDU tüm AMD sürücü, AMD Software ve kalıntılarını temizleyecek, önce geri yükleme noktası '
                                   'oluşturacak ve bilgisayarı YENİDEN BAŞLATACAK.\n\nAçık işlerinizi kaydedin. Yeniden başlatmadan sonra System Care > '
                                   'Donanım > AMD > adım 3 ile kurun (Windows Update kendiliğinden bir sürücü kurabilir).%s\n\nDevam?' % warn):
            return
        self.start([Job('DDU: AMD temizliği', cmd=amd.ddu_cmd(ddu, 'amd'), cancel_ok=False, admin=True)])

    def amd_restore(self):
        start = self.settings.get('amd_backup') or str(core.APP_DATA_DIR / 'driver-backup')
        path = start if self.settings.get('amd_backup') and os.path.isdir(start) else ''
        if path and not messagebox.askyesno('Yedekten kur', 'Son yedek kurulsun mu?\n%s\n\nHayır: başka klasör seçersiniz.' % path):
            path = ''
        if not path:
            path = filedialog.askdirectory(title='AMD sürücü yedek klasörü', initialdir=start if os.path.isdir(start) else None)
        if not path:
            return
        self.start([Job('AMD sürücüsünü yedekten kur', cmd=ps_cmd('amd-restore', BackupPath=path), cancel_ok=False, on_done=lambda j: self.amd_scan(quiet=True))])

    def amd_hpia(self):
        if not self._amd_need():
            return
        exe = self.amd_rec.get('hpia')
        if not exe:
            if messagebox.askyesno('HP Image Assistant', 'HP Image Assistant kurulu değil. WinGet ile kurulsun mu?\n\nNot: kurumsal HP modellerini (EliteBook, '
                                   'ProBook, ZBook) destekler. Ev modellerinde (Pavilion, Victus, OMEN, Envy) HP Support Assistant ya da HP destek '
                                   'sayfasını kullanın (Üretici sayfası).'):
                wg = self.engines.get('winget', {}).get('path') or core.find_winget()
                if wg:
                    self.start([Job('Kur: HP Image Assistant', cmd=core.winget_install_cmd(wg, 'HP.ImageAssistant'), cancel_ok=False,
                                    on_done=lambda j: self.amd_scan(quiet=True))])
            return
        if not messagebox.askyesno('HP Image Assistant', 'HP Image Assistant bu model için HP\'nin önerdiği sürücüleri (AMD grafik dahil) indirip sessizce '
                                   'kuracak. Uzun sürebilir; ardından yeniden başlatma gerekebilir.\n\nDevam?'):
            return
        work = core.APP_DATA_DIR / 'hpia'
        self.start([Job('HP Image Assistant: sürücüler', cmd=ps_cmd('hpia-drivers', Paths=exe, BackupPath=str(work)), cancel_ok=False,
                        on_done=lambda j: self.amd_scan(quiet=True))])

    def amd_wu(self):
        messagebox.showinfo('Windows Update', 'Sürücüler sayfasında "Windows Update" işaretli tarama başlatılıyor; AMD ekran kartı için aday sürücü çıkarsa '
                                              'işaretleyip kurun.')
        try:
            self.tabs.select('Sürücüler')
            self.drv_wu.set(True)
        except Exception:
            pass
        if not self.busy:
            self.drv_scan()

    def amd_tweak(self, tid):
        item = tweaks.item_by_id().get(tid)
        if not item:
            return
        if not messagebox.askyesno(item['name'], item.get('desc', '') + '\n\nÖnceki ayar kaydedilir (İnce ayarlar > Geçmiş). Yeniden başlatma gerekebilir. Devam?'):
            return
        plan = tweaks.build_write_plan([item], 'apply')
        for n, op in enumerate(plan):
            op['ref'] = n
        self._tw_run(plan, item['name'], after=lambda: self.amd_scan(quiet=True))


register_palette_module(globals())
