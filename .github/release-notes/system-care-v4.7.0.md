## AGFO System Care 4.7.0 — NVIDIA SSD yazma bekçisi

NVIDIA 621.14 / 621.24 sürücülerinde NVDisplay.Container.exe'nin `nvlog.nvlgstg` dosyasını boşta bile sürekli yeniden yazması (raporlarda saatte ~30 GB) için **Donanım › NVIDIA** sekmesine bekçi eklendi.

- **Ölç:** NVDisplay.Container yazma hızı (15 sn), nvlog dosyası boyutu, sürücü sürümü uyarısı (621.14/621.24 sorunlu, 621.35 hotfix kısmi).
- **Engelle / Geri al:** `_nvtopps` eklentisi `DisableLoad=1` ile yüklenmez, servis yeniden başlatılır, nvlog dosyası silinir; geri al anahtarı kaldırır.
- **Bekçi:** SYSTEM olarak çalışan Windows görevi; açılışta ve 30 dakikada bir ölçer, eşik (100–2000 MB/saat, varsayılan 500) aşılınca engeller, sürücü güncellemesi ayarı silerse yeniden uygular. Günlüğü sekmede görünür.
- `Kaldir.cmd` bekçi görevini ve klasörünü de kaldırır.
