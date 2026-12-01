# -*- coding: utf-8 -*-
"""4.5 AMD tanisi testleri icin ortak sahte kayit (test_core ve test_gui_nav)."""
AMD_DIAG = {
    'type': 'amd-diag', 'maker': 'HP', 'model': 'HP Laptop 15s-eq2xxx', 'build': 22631,
    'gpus': [{'name': 'AMD Radeon(TM) Graphics', 'driver': '30.0.13025.1000', 'date': '2022-03-01', 'pnp': 'PCI\\VEN_1002&DEV_1638&SUBSYS_8A2F103C',
              'inf': 'oem42.inf', 'status': 'Error', 'err': 43, 'amd': True, 'ram': 536870912}],
    'devices': [{'name': 'AMD Radeon(TM) Graphics', 'pnp': 'PCI\\VEN_1002&DEV_1638&SUBSYS_8A2F103C', 'cls': 'Display', 'err': 43, 'status': 'Error'}],
    'packages': [{'inf': 'oem42.inf', 'driver_ver': '03/01/2022,30.0.13025.1000'}, {'inf': 'oem17.inf', 'driver_ver': '05/10/2021,27.20.21026.2006'},
                 {'inf': 'oem88.inf', 'driver_ver': '10/02/2023,31.0.21001.45002'}],
    'apps': [{'name': 'AMD Software', 'version': '22.3.1'}],
    'services': [{'name': 'AMD External Events Utility', 'display': 'AMD External Events Utility', 'state': 'Running', 'start': 'Automatic'}],
    'tdr': 4, 'driver_events': 2, 'live_kernel': {'141': 3, '1abc': 1}, 'app_crashes': 2, 'last_event': '2026-11-30 21:14',
    'samples': [{'time': '2026-11-30 21:14', 'id': 4101, 'source': 'Display', 'msg': 'Display driver amdkmdag stopped responding and has successfully recovered.'}],
    'wu': {'exclude': None, 'search_order': None}, 'mpo': None, 'ddu': 'C:\\Program Files\\Display Driver Uninstaller\\Display Driver Uninstaller.exe',
    'hpia': '',
    'kernel_drivers': [{'name': 'amdwddmg', 'state': 'Running', 'start': 'Manual', 'display': 'AMD Windows Display Driver'}],
    'dumps': [{'name': 'WATCHDOG-20261130-2114.dmp', 'folder': 'WATCHDOG', 'time': '2026-11-30 21:14', 'mb': 412.0}],
    'lke_events': [{'code': '1b0', 'time': '2026-11-30 21:15'}, {'code': '141', 'time': '2026-11-29 10:02'}],
    'updaters': [{'name': 'HP Support Assistant', 'version': '9.40', 'icon': ''}],
    # gercek vaka: HP paketi 31.0.21923.3003 (oem16 ekran + oem31/56/61 yardimci) kullanilmiyor; AMD genel surucusu 31.0.21924.61 calisiyor
    'all_packages': [
        {'inf': 'oem16.inf', 'provider': 'Advanced Micro Devices, Inc.', 'cls': 'Display', 'version': '31.0.21923.3003', 'date': '06/10/2025', 'catalog': 'u0412345.cat', 'used_by': []},
        {'inf': 'oem31.inf', 'provider': 'Advanced Micro Devices, Inc.', 'cls': 'SoftwareComponent', 'version': '31.0.21923.3003', 'date': '06/10/2025', 'catalog': 'a.cat', 'used_by': []},
        {'inf': 'oem56.inf', 'provider': 'Advanced Micro Devices', 'cls': 'Extension', 'version': '31.0.21923.3003', 'date': '06/10/2025', 'catalog': 'b.cat', 'used_by': []},
        {'inf': 'oem61.inf', 'provider': 'Advanced Micro Devices, Inc.', 'cls': 'SoftwareComponent', 'version': '31.0.21923.3003', 'date': '06/10/2025', 'catalog': 'c.cat', 'used_by': []},
        {'inf': 'oem90.inf', 'provider': 'Advanced Micro Devices, Inc.', 'cls': 'Display', 'version': '31.0.21924.61', 'date': '07/15/2025', 'catalog': 'u0499999.cat', 'used_by': ['AMD Radeon(TM) Graphics']},
        {'inf': 'oem91.inf', 'provider': 'Advanced Micro Devices, Inc.', 'cls': 'Extension', 'version': '31.0.21924.61', 'date': '07/15/2025', 'catalog': 'd.cat', 'used_by': []},
        {'inf': 'oem92.inf', 'provider': 'Advanced Micro Devices, Inc.', 'cls': 'Display', 'version': '31.0.21924.61', 'date': '07/15/2025', 'catalog': 'u0499999.cat', 'used_by': []},
    ],
}
AMD_FIXED = dict(AMD_DIAG, gpus=[dict(AMD_DIAG['gpus'][0], err=0, status='OK', driver='31.0.21924.61', date='2025-07-15', inf='oem90.inf')], devices=[],
                 tdr=0, driver_events=0, live_kernel={}, app_crashes=0, samples=[])
