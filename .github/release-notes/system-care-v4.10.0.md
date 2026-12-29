## AGFO System Care 4.10.0 — Gerçek SSH terminali ve PuTTY uyumu

- **SSH oturumları artık gerçek terminal:** komutu doğrudan ekrana yazarsınız. Renkler, ok tuşları, Tab ile tamamlama, `nano`, `vim`, `htop`, `less` çalışır. Türkçe klavyede AltGr ile yazılan `@ # { [ ] } \ |` sorunsuz gider.
- **PuTTY gibi:** fareyle seçmek kopyalar, sağ tık yapıştırır. Ctrl+V ve Shift+Insert de yapıştırır, Ctrl+tekerlek yazıyı büyütür, Shift+PageUp geçmişte gezer (5000 satır).
- **PuTTY'den al:** PuTTY'de kayıtlı SSH oturumlarını listeye ekler. **PuTTY ile aç** seçili sunucuyu PuTTY'de açar.
- **.ppk anahtarları** dönüştürmeden kullanılır (sürüm 2 ve 3; RSA, Ed25519, ECDSA; parolalı olanlar da). Pageant ve Windows ssh-agent'taki anahtarlar kendiliğinden denenir; parola yalnızca gerekirse sorulur.
- **Hızlı bağlan:** `kullanıcı@adres:port` yazıp Enter. Kayıt gerekmez.
- **Büyüt:** terminal bütün pencereyi kaplar. **Alt alta iki:** iki sunucu aynı anda görünür. Bağlantı koparsa Enter aynı sekmede yeniden bağlar.
- **Sunucu listesi sadeleşti:** Bağlan, Kaydet, PuTTY ile aç; port denemesi, Windows Terminal ve parola unutma **Diğer** menüsünde. Kayıtlı sunucularınız ve hatırlanan parolalar olduğu gibi kalır.
