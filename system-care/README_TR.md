# AGFO System Care — Windows bakım, temizlik, sürücü ve ağ araçları

## Kurulum
**Önerilen (Python gerekmez):** `AGFO-System-Care-v4.x.x-Windows.zip` dosyasını indirip açın, klasördeki `Kur-ve-Baslat.cmd`'yi çalıştırın. Python, tkinter ve gerekli kütüphaneler pakette hazır gelir. Uygulama `%LOCALAPPDATA%\Programs\AGFO System Care` klasörüne kurulur ve Başlat menüsüne kısayol eklenir.

**Python ile:** `AGFO-System-Care-v4.x.x.zip` paketini açıp `agfo-care/Kur-ve-Baslat.cmd` ile de kurabilirsiniz. Bunun için Python 3.10+ ve tkinter gerekir. Bu paket aynı zamanda uygulama içi güncelleme paketidir.

İlk açılışta **Motorlar** sekmesindeki "Eksik motorları kur" düğmesine basın.

## 4.9'da ne değişti — Bakım otomasyonu, performans, çift dosyalar, CMX Flex görünümü
- **Sistem › Zamanlanmış bakım:** haftalık (gün ve saat sizin) temizlik ve "tüm uygulamaları güncelle" Windows Görev Zamanlayıcı ile çalışır; System Care açık olmasa da olur. Adımlar: 7 günden eski geçici dosyalar, Temizlik sayfasında seçtiğiniz riskli olmayan BleachBit maddeleri, WinGet güncellemesi. Son çalışmanın sonucu sayfada görünür; "Şimdi çalıştır" ve "Kapat" düğmeleri vardır.
- **Sistem › Güç ve performans:** güç planlarını listeleme, tek tıkla değiştirme, gizli "Nihai Performans" planını açma. **Performans modu:** yüksek performans planı + Oyun Modu + seçtiğiniz arka plan uygulamalarını kapatma; **Normale dön** önceki planı ve Oyun Modu'nu birebir geri alır.
- **Temizlik › Çift dosyalar:** açık kaynak Czkawka (MIT) ile aynı içerikli dosyaları bulur, boşa giden alana göre sıralar. "En yeniyi / en eskiyi koru" ile seçip Geri Dönüşüm Kutusu'na taşır; her gruptan en az bir dosya kalır. Windows ve program klasörleri aranmaz.
- **İnce ayarlar › Gizlilik paketi:** güvenli gizlilik ayarlarının tamamı tek onayla (telemetri, reklam kimliği, etkinlik geçmişi, konum, Bing araması, Başlat/Ayarlar/kilit ekranı önerileri, güncelleme sonrası tanıtım, "kurmayı bitirin" hatırlatması, Gezgin eşitleme reklamları, pano bulut eşitlemesi). Hizmetlere dokunmaz; Geçmiş'ten birebir geri alınır.
- **Görünüm:** CMX Flex temasının renkleri — **CMX Flex (AGFO)** (açık, lacivert) ve **CMX Flex Bordo** (koyu, bordo-altın); sol menüde renkli simgeler.

## 4.8'de ne değişti — Genel kullanım ve Microsoft Store hazırlığı
- **VPN › çıkış sunucuları artık sizin tanımladıklarınız:** "Ekle…" ile ad, Tailscale makine adı, tür (Linux sunucu / NAS Docker) ve isteğe bağlı konum etiketi girin; listeden seçip **Kur / onar**: Linux sunucu için tek satırlık komut (SSH ile doğrudan da çalıştırılabilir), NAS için Docker Compose ayarı. **Profil kaydet / yükle** listeyi bir dosyayla başka bilgisayara taşır. Sunucu bilgileri yalnız bu bilgisayardaki ayarlarda durur.
- **AI asistan kaldırıldı** (sayfa ve diğer sayfalardaki AI düğmeleri). Dosya düzenindeki yerel AI (Ollama) yerinde.
- **Microsoft Store kipi:** Store paketinden çalışırken uygulama içi GitHub güncelleyicisi kapanır (güncellemeyi Store yapar). `packaging/store/` MSIX paket bildirimi ve derleme betiği içerir.
- Ağ testlerinde örnek alan adı `example.com`.

Önceki sürümlerin değişiklikleri: `docs/DEGISIKLIKLER.md`.

