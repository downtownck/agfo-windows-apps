/* AGFO Free AI Workers — admin. */
(function () {
    'use strict';
    var cfg = window.agfoFaw || {};

    function post(action) {
        var fd = new FormData();
        fd.append('action', action);
        fd.append('nonce', cfg.nonce);
        return fetch(cfg.ajax, { method: 'POST', body: fd, credentials: 'same-origin' }).then(function (r) { return r.json(); });
    }

    var run = document.getElementById('agfo-faw-run');
    if (run) {
        var out = document.getElementById('agfo-faw-progress');
        var stop = false;
        run.addEventListener('click', function () {
            if (run.dataset.busy) { stop = true; run.textContent = 'Durduruluyor…'; return; }
            run.dataset.busy = '1'; stop = false; run.textContent = 'Durdur';
            var loop = function () {
                post('agfo_faw_tick').then(function (j) {
                    if (!j || !j.success) { throw new Error((j && j.data) || 'Hata'); }
                    var s = j.data;
                    ['done', 'total', 'left', 'new', 'ai'].forEach(function (k) {
                        var el = document.querySelector('#agfo-faw-state [data-k="' + k + '"]');
                        if (el) { el.textContent = s[k] || 0; }
                    });
                    out.textContent = s.left ? 'İşleniyor…' : 'Bitti.';
                    if (s.left && !stop) { setTimeout(loop, 800); } else { delete run.dataset.busy; run.textContent = 'Şimdi işle'; run.disabled = !s.left; }
                }).catch(function (e) { out.textContent = e.message; delete run.dataset.busy; run.textContent = 'Şimdi işle'; });
            };
            loop();
        });
    }

    var test = document.getElementById('agfo-faw-test');
    if (test) {
        test.addEventListener('click', function () {
            var o = document.getElementById('agfo-faw-test-out');
            o.textContent = '…';
            post('agfo_faw_test').then(function (j) { o.textContent = (j && j.data) || 'Hata'; }).catch(function (e) { o.textContent = e.message; });
        });
    }

    document.querySelectorAll('.agfo-faw-provider').forEach(function (sel) {
        sel.addEventListener('change', function () {
            var input = sel.parentNode.querySelector('.agfo-faw-model');
            if (input) { input.setAttribute('list', 'agfo-faw-models-' + sel.value); }
        });
    });
})();
