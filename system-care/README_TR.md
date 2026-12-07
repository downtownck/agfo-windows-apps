# AGFO System Care — Windows bakım, temizlik, sürücü ve ağ araçları

## Kurulum
**Önerilen (Python gerekmez):** `AGFO-System-Care-v4.x.x-Windows.zip` dosyasını indirip açın, klasördeki `Kur-ve-Baslat.cmd`'yi çalıştırın. Python, tkinter ve gerekli kütüphaneler pakette hazır gelir. Uygulama `%LOCALAPPDATA%\Programs\AGFO System Care` klasörüne kurulur ve Başlat menüsüne kısayol eklenir.

**Python ile:** `AGFO-System-Care-v4.x.x.zip` paketini açıp `agfo-care/Kur-ve-Baslat.cmd` ile de kurabilirsiniz. Bunun için Python 3.10+ ve tkinter gerekir. Bu paket aynı zamanda uygulama içi güncelleme paketidir.

İlk açılışta **Motorlar** sekmesindeki "Eksik motorları kur" düğmesine basın.

## 4.8'de ne değişti — Genel kullanım ve Microsoft Store hazırlığı
- **VPN › çıkış sunucuları artık sizin tanımladıklarınız:** "Ekle…" ile ad, Tailscale makine adı, tür (Linux sunucu / NAS Docker) ve isteğe bağlı konum etiketi girin; listeden seçip **Kur / onar**: Linux sunucu için tek satırlık komut (SSH ile doğrudan da çalıştırılabilir), NAS için Docker Compose ayarı. **Profil kaydet / yükle** listeyi bir dosyayla başka bilgisayara taşır. Sunucu bilgileri yalnız bu bilgisayardaki ayarlarda durur.
- **AI asistan kaldırıldı** (sayfa ve diğer sayfalardaki AI düğmeleri). Dosya düzenindeki yerel AI (Ollama) yerinde.
- **Microsoft Store kipi:** Store paketinden çalışırken uygulama içi GitHub güncelleyicisi kapanır (güncellemeyi Store yapar). `packaging/store/` MSIX paket bildirimi ve derleme betiği içerir.
- Ağ testlerinde örnek alan adı `example.com`.

Önceki sürümlerin değişiklikleri: `docs/DEGISIKLIKLER.md`.

