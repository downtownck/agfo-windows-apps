# AGFO System Care — Windows bakım, temizlik, sürücü ve ağ araçları

## Kurulum
**Önerilen (Python gerekmez):** `AGFO-System-Care-v4.x.x-Windows.zip` dosyasını indirip açın, klasördeki `Kur-ve-Baslat.cmd`'yi çalıştırın. Python, tkinter ve gerekli kütüphaneler pakette hazır gelir. Uygulama `%LOCALAPPDATA%\Programs\AGFO System Care` klasörüne kurulur ve Başlat menüsüne kısayol eklenir.

**Python ile:** `AGFO-System-Care-v4.x.x.zip` paketini açıp `agfo-care/Kur-ve-Baslat.cmd` ile de kurabilirsiniz. Bunun için Python 3.10+ ve tkinter gerekir. Bu paket aynı zamanda uygulama içi güncelleme paketidir.

İlk açılışta **Motorlar** sekmesindeki "Eksik motorları kur" düğmesine basın.

## 4.10'da ne değişti — Gerçek SSH terminali ve PuTTY uyumu
- **SSH oturumları artık gerçek terminal:** komutu doğrudan ekrana yazarsınız. Renkler, ok tuşları, Tab ile tamamlama, `nano`, `vim`, `htop`, `less` çalışır. Türkçe klavyede AltGr ile yazılan `@ # { [ ] } \ |` sorunsuz gider.
- **PuTTY gibi:** fareyle seçmek kopyalar, sağ tık yapıştırır. Ctrl+V ve Shift+Insert de yapıştırır, Ctrl+tekerlek yazıyı büyütür, Shift+PageUp geçmişte gezer (5000 satır).
- **PuTTY'den al:** PuTTY'de kayıtlı SSH oturumlarını listeye ekler. **PuTTY ile aç** seçili sunucuyu PuTTY'de açar.
- **.ppk anahtarları** dönüştürmeden kullanılır (sürüm 2 ve 3; RSA, Ed25519, ECDSA; parolalı olanlar da). Pageant ve Windows ssh-agent'taki anahtarlar kendiliğinden denenir; parola yalnızca gerekirse sorulur.
- **Hızlı bağlan:** `kullanıcı@adres:port` yazıp Enter. Kayıt gerekmez.
- **Büyüt:** terminal bütün pencereyi kaplar. **Alt alta iki:** iki sunucu aynı anda görünür. Bağlantı koparsa Enter aynı sekmede yeniden bağlar.
- **Sunucu listesi sadeleşti:** Bağlan, Kaydet, PuTTY ile aç; port denemesi, Windows Terminal ve parola unutma **Diğer** menüsünde. Kayıtlı sunucularınız ve hatırlanan parolalar olduğu gibi kalır.

## 4.9'da ne değişti — Bakım otomasyonu, performans, çift dosyalar, CMX Flex görünümü
- **Sistem › Zamanlanmış bakım:** haftalık (gün ve saat sizin) temizlik ve "tüm uygulamaları güncelle" Windows Görev Zamanlayıcı ile çalışır; System Care açık olmasa da olur. Adımlar: 7 günden eski geçici dosyalar, Temizlik sayfasında seçtiğiniz riskli olmayan BleachBit maddeleri, WinGet güncellemesi. Son çalışmanın sonucu sayfada görünür; "Şimdi çalıştır" ve "Kapat" düğmeleri vardır.
- **Sistem › Güç ve performans:** güç planlarını listeleme, tek tıkla değiştirme, gizli "Nihai Performans" planını açma. **Performans modu:** yüksek performans planı + Oyun Modu + seçtiğiniz arka plan uygulamalarını kapatma; **Normale dön** önceki planı ve Oyun Modu'nu birebir geri alır.
- **Temizlik › Çift dosyalar:** açık kaynak Czkawka (MIT) ile aynı içerikli dosyaları bulur, boşa giden alana göre sıralar. "En yeniyi / en eskiyi koru" ile seçip Geri Dönüşüm Kutusu'na taşır; her gruptan en az bir dosya kalır. Windows ve program klasörleri aranmaz.
- **İnce ayarlar › Gizlilik paketi:** güvenli gizlilik ayarlarının tamamı tek onayla (telemetri, reklam kimliği, etkinlik geçmişi, konum, Bing araması, Başlat/Ayarlar/kilit ekranı önerileri, güncelleme sonrası tanıtım, "kurmayı bitirin" hatırlatması, Gezgin eşitleme reklamları, pano bulut eşitlemesi). Hizmetlere dokunmaz; Geçmiş'ten birebir geri alınır.
- **Görünüm:** CMX Flex temasının renkleri — **CMX Flex (AGFO)** (açık, lacivert) ve **CMX Flex Bordo** (koyu, bordo-altın); sol menüde renkli simgeler.

