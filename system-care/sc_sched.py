# -*- coding: utf-8 -*-
"""AGFO System Care — 4.9 Sistem > Zamanlanmış bakım: haftalık temizlik ve "tümünü güncelle" Windows Görev Zamanlayıcı ile
(System Care açık olmasa da çalışır). Mixin."""
from sc_base import *  # noqa: F401,F403
import care_procs as pr  # noqa: E402
import care_sched as sched  # noqa: E402


class SchedPage:
    def _tab_sched(self, f):
        self.ms_status, self.ms_loaded = None, False
        cfg = self.settings.get('maint_sched') or {}
        head = tk.Frame(f, bg=PANEL); head.pack(fill='x', padx=16, pady=(12, 2))
        tk.Label(head, text='Zamanlanmış bakım', fg=FG, bg=PANEL, font=('Segoe UI', 12, 'bold')).pack(side='left')
        self.ms_state = tk.StringVar(value='')
        tk.Label(head, textvariable=self.ms_state, fg=ACCENT, bg=PANEL2, font=('Segoe UI', 9, 'bold'), padx=10, pady=3).pack(side='left', padx=(10, 0))
        box = tk.Frame(f, bg=PANEL2, padx=12, pady=10); box.pack(fill='x', padx=16, pady=(8, 4))
        self.ms_temp = tk.BooleanVar(value=cfg.get('temp', True))
        self.ms_bb = tk.BooleanVar(value=cfg.get('bleachbit', True))
        self.ms_update = tk.BooleanVar(value=cfg.get('update', True))
        for var, text in ((self.ms_temp, '7 günden eski geçici dosyaları sil'),
                          (self.ms_bb, 'BleachBit temizliği (Temizlik sayfasında seçtikleriniz; riskli maddeler hariç)'),
                          (self.ms_update, 'Tüm uygulamaları güncelle (WinGet)')):
            ttk.Checkbutton(box, text=text, variable=var).pack(anchor='w', pady=1)
        r = tk.Frame(box, bg=PANEL2); r.pack(fill='x', pady=(8, 0))
        tk.Label(r, text='Gün', fg=FG, bg=PANEL2).pack(side='left')
        self.ms_day = ttk.Combobox(r, state='readonly', width=12, values=[tr for _en, tr in sched.DAYS])
        self.ms_day.set(sched.DAY_TR.get(cfg.get('day', 'Sunday'), 'Pazar'))
        self.ms_day.pack(side='left', padx=6)
        tk.Label(r, text='Saat', fg=FG, bg=PANEL2).pack(side='left', padx=(10, 0))
        self.ms_time = tk.StringVar(value=cfg.get('time', '11:00'))
        ttk.Entry(r, textvariable=self.ms_time, width=7).pack(side='left', padx=6)
        bar = tk.Frame(f, bg=PANEL); bar.pack(fill='x', padx=16, pady=(8, 0))
        self.btn(bar, 'Kaydet ve etkinleştir', self.ms_save, 'go')
        self.btn(bar, 'Şimdi çalıştır', self.ms_run_now, 'normal')
        self.btn(bar, 'Durumu yenile', self.ms_refresh, 'ghost')
        self.btn(bar, 'Kapat', self.ms_remove, 'danger')
        self.ms_last = tk.StringVar(value='')
        tk.Label(f, textvariable=self.ms_last, fg=FG, bg=PANEL, font=('Segoe UI', 9), justify='left', anchor='nw',
                 wraplength=int(900 * self.scale)).pack(fill='both', expand=True, padx=16, pady=(12, 0))
        self._ms_render()

    def _sched_on_tab(self, _e=None):
        try:
            title = self.tabs.tab(self.tabs.current, 'text')
        except Exception:
            return
        if title == 'Zamanlanmış bakım' and not getattr(self, 'ms_loaded', True) and IS_WIN:
            self.ms_loaded = True
            self.ms_refresh(quiet=True)

    def _ms_render(self):
        s = self.ms_status or {}
        if not s:
            self.ms_state.set('Durum okunmadı')
        elif not s.get('installed'):
            self.ms_state.set('Kapalı')
        else:
            day = ', '.join(sched.DAY_TR.get(d.strip(), d.strip()) for d in str(s.get('day') or '').split(',') if d.strip())
            self.ms_state.set('Açık · %s %s · sonraki: %s' % (day, s.get('time') or '', s.get('next_run') or '?'))
        self.ms_last.set(sched.last_text(sched.read_last(core.APP_DATA_DIR)))

    def ms_refresh(self, quiet=False):
        def done(job):
            got = [d for d in job.data if isinstance(d, dict) and d.get('type') == 'maint-sched']
            self.ms_status = got[-1] if got else None
            self._ms_render()
        self.start([Job('Zamanlanmış bakım durumu', cmd=ps_cmd('maint-sched-status'), on_done=done, show_output=not quiet)], quiet=quiet)

    def _ms_config(self):
        try:
            t = sched.clean_time(self.ms_time.get())
        except ValueError as e:
            messagebox.showerror('Zamanlanmış bakım', str(e)); return None
        bb_exe = core.find_bleachbit() if self.ms_bb.get() else None
        opts = sched.safe_bb_options(self.settings.get('bb_selected') or [], core.bb_is_risky) if bb_exe else []
        cfg = {'temp': self.ms_temp.get(), 'bleachbit': str(bb_exe) if bb_exe and opts else '', 'bb_options': opts,
               'update': self.ms_update.get(), 'day': sched.DAY_EN.get(self.ms_day.get(), 'Sunday'), 'time': t}
        if not (cfg['temp'] or cfg['bleachbit'] or cfg['update']):
            messagebox.showinfo('Zamanlanmış bakım', 'En az bir adım seçin.'); return None
        if self.ms_bb.get() and not cfg['bleachbit']:
            self.write('Zamanlanmış bakım: BleachBit adımı atlandı (BleachBit kurulu değil ya da Temizlik sayfasında güvenli madde seçilmedi).\n')
        return cfg

    def ms_save(self):
        cfg = self._ms_config()
        if not cfg:
            return
        p = sched.write_script(cfg, core.APP_DATA_DIR)
        self.settings['maint_sched'] = {k: cfg[k] for k in ('day', 'time', 'update', 'temp')}
        self.settings['maint_sched']['bleachbit'] = self.ms_bb.get()
        core.save_settings(self.settings)
        user = ('%s\\%s' % (os.environ.get('USERDOMAIN', ''), os.environ.get('USERNAME', ''))).strip('\\')
        self.start([Job('Zamanlanmış bakımı kaydet', cmd=ps_cmd('maint-sched-set', ItemsB64=pr.b64_items([str(p), cfg['day'], cfg['time'], user])),
                        cancel_ok=False, on_done=lambda j: self.ms_refresh(quiet=True))])

    def ms_run_now(self):
        if not (self.ms_status or {}).get('installed'):
            messagebox.showinfo('Zamanlanmış bakım', 'Önce "Kaydet ve etkinleştir".'); return
        self.start([Job('Zamanlanmış bakımı şimdi çalıştır', cmd=ps_cmd('maint-sched-run'), on_done=lambda j: self.after(5000, lambda: self.ms_refresh(quiet=True)))])

    def ms_remove(self):
        if not messagebox.askyesno('Zamanlanmış bakım', 'Zamanlanmış bakım kapatılsın mı? (Görev Zamanlayıcı\'dan silinir.)'):
            return
        self.start([Job('Zamanlanmış bakımı kapat', cmd=ps_cmd('maint-sched-remove'), cancel_ok=False, on_done=lambda j: self.ms_refresh(quiet=True))])


register_palette_module(globals())
