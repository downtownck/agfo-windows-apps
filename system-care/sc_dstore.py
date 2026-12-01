# -*- coding: utf-8 -*-
"""AGFO System Care — 4.5.1 Donanim > Surucu deposu: Windows'taki ucuncu taraf surucu paketleri (oemNN.inf), kullanimda olanlar,
yerine baskasi gecmis eski surumler ve yinelenenler; secilenleri once yedekleyip zorlamadan silme. Mixin."""
from sc_base import *  # noqa: F401,F403
import care_dstore as ds  # noqa: E402

FILTERS = [('cand', 'Eski / yinelenen'), ('unused', 'Kullanılmayan'), ('all', 'Tümü')]


class DriverStorePage:
    def _tab_dstore(self, f):
        self.ds_records, self.ds_updaters, self.ds_loaded = [], [], False
        self.label(f, 'Windows sürücü deposundaki üçüncü taraf paketler. Yerine başka sürüm geçmiş eski paketler silinirse Windows onları bir daha seçemez '
                      '(örneğin sorun çıkaran bir üretici paketi). Silmeden önce yedeklenir; kullanımdaki paketi Windows zaten silmez.',
                   wraplength=int(900 * self.scale)).pack(fill='x', padx=16, pady=(12, 4))
        bar = tk.Frame(f, bg=PANEL); bar.pack(fill='x', padx=16)
        self.btn(bar, 'Tara', self.ds_scan, 'go')
        self.btn(bar, 'Seçilenleri sil…', self.ds_delete, 'danger')
        self.ds_backup = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text='Önce yedekle', variable=self.ds_backup).pack(side='left', padx=(10, 0))
        self.ds_filter = tk.StringVar(value='cand')
        for key, title in FILTERS:
            ttk.Radiobutton(bar, text=title, value=key, variable=self.ds_filter, command=self._ds_render).pack(side='right', padx=(8, 0))
        self.ds_state = tk.StringVar(value='"Tara" depodaki paketleri listeler (yalnız okur).')
        tk.Label(f, textvariable=self.ds_state, fg=ACCENT, bg=PANEL, font=('Segoe UI', 9, 'bold'), anchor='w', justify='left',
                 wraplength=int(900 * self.scale)).pack(fill='x', padx=16, pady=(6, 0))
        self.ds_tree = CheckTree(f, [('prov', 'Sağlayıcı', 200, 'w'), ('cls', 'Sınıf', 120, 'w'), ('ver', 'Sürüm', 140, 'w'), ('date', 'Tarih', 90, 'w'),
                                     ('state', 'Durum', 260, 'w'), ('used', 'Kullanan aygıt', 260, 'w')],
                                 first=('Paket', int(100 * self.scale)), height=14)
        self.ds_tree.pack(fill='both', expand=True, padx=16, pady=(6, 12))

    def _dstore_on_tab(self, _e=None):
        try:
            title = self.tabs.tab(self.tabs.current, 'text')
        except Exception:
            return
        if title == 'Sürücü deposu' and not getattr(self, 'ds_loaded', True) and IS_WIN and not self.busy:
            self.ds_scan(quiet=True)

    def ds_scan(self, quiet=False):
        def done(job):
            self.ds_set(job.data)
        self.start([Job('Sürücü deposu', cmd=ps_cmd('driverstore-list'), on_done=done, show_output=False)], quiet=quiet)

    def ds_set(self, records):
        self.ds_records = ds.analyze([r for r in records if r.get('type') == 'dstore'])
        self.ds_updaters = [r for r in records if r.get('type') == 'dstore-updater']
        self.ds_loaded = True
        self._ds_render()

    def _ds_render(self):
        t = self.ds_tree
        t.clear()
        mode = self.ds_filter.get()
        rows = [d for d in self.ds_records if mode == 'all' or (mode == 'cand' and d['candidate']) or (mode == 'unused' and not d['in_use'])]
        rows.sort(key=lambda d: (d['pkey'], d['ckey'], ds.version_tuple(d.get('version'))))
        for d in rows:
            tags = ('risky',) if d['candidate'] else (('st_ok',) if d['in_use'] else ())
            t.add(d['inf'], d['inf'], values=(d.get('provider') or '', d.get('cls') or '', d.get('version') or '', d.get('date') or '', d['state'],
                                              ', '.join(d['used_by'])[:120]), tags=tags, payload=d, checked=d['candidate'], checkable=not d['in_use'])
        n_c = sum(1 for d in self.ds_records if d['candidate'])
        notes = ds.updater_notes(self.ds_updaters)
        msg = '%d paket · %d kullanımda · %d silinebilir aday (eski / yinelenen).' % (len(self.ds_records), sum(1 for d in self.ds_records if d['in_use']), n_c)
        if notes:
            msg += '  Sürücüleri değiştirebilecek güncelleyiciler: ' + '; '.join(a for _n, a in notes)
        self.ds_state.set(msg)

    def ds_delete(self):
        sel = [p for p in self.ds_tree.checked_payloads() if p and not p.get('in_use')]
        if not sel:
            messagebox.showinfo('Sürücü deposu', 'Silinecek paket işaretlenmedi (önce "Tara").'); return
        lines = '\n'.join('• %s — %s %s %s' % (d['inf'], d.get('provider') or '', d.get('cls') or '', d.get('version') or '') for d in sel[:20])
        risky = [d for d in sel if not d['candidate']]
        warn = ('\n\nUYARI: %d paket "eski" değil, yalnız şu an kullanılmıyor (ör. takılı olmayan bir aygıtın sürücüsü). O aygıtı takınca sürücüyü '
                'yeniden kurmanız gerekebilir.' % len(risky)) if risky else ''
        if not messagebox.askyesno('Sürücü paketlerini sil', '%d paket silinecek:\n%s%s\n\n%sZorlama yapılmaz: kullanımdaki paketi Windows reddeder. Yönetici onayı '
                                   '(UAC) istenecek. Devam?' % (len(sel), lines + ('\n…' if len(sel) > 20 else ''), warn,
                                                               'Önce yedeklenir. ' if self.ds_backup.get() else '')):
            return
        import care_procs as pr
        items = pr.b64_items([{'inf': d['inf']} for d in sel])

        def deleted(j):
            gone = [r['inf'] for r in j.data if r.get('type') == 'dstore-deleted']
            refused = [r['inf'] for r in j.data if r.get('type') == 'dstore-refused']
            self.write('Sürücü deposu: silinen %d%s.\n' % (len(gone), (', reddedilen: ' + ', '.join(refused)) if refused else ''))
            self.ds_scan(quiet=True)
        delete_job = Job('Sürücü paketlerini sil', cmd=ps_cmd('driverstore-delete', ItemsB64=items), cancel_ok=False, on_done=deleted)
        if not self.ds_backup.get():
            self.start([delete_job]); return
        dest = core.APP_DATA_DIR / 'driver-backup' / ('depo-' + datetime.datetime.now().strftime('%Y%m%d-%H%M'))

        def exported(j):
            if j.code != 0:
                self.write('Yedek alınamadı; silme yapılmadı.\n'); return
            self.write('Yedek: %s\n' % dest)
            self.start([delete_job])
        self.start([Job('Sürücü paketlerini yedekle', cmd=ps_cmd('driverstore-export', ItemsB64=items, BackupPath=str(dest)), cancel_ok=False,
                        on_done=exported)])


register_palette_module(globals())
