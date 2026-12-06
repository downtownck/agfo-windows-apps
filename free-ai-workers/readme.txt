=== AGFO Free AI Workers ===
Contributors: agfocert
Requires at least: 6.0
Requires PHP: 8.0
Stable tag: 1.0.0

AGFO AI Manager üzerinden ücretsiz modellerle arka planda çalışan işçiler.

== Açıklama ==

Varsayılan model sırası: FreeLLMAPI (auto) → OpenRouter (openrouter/free). Ayarlar'dan AI Manager'daki başka bir sağlayıcı/model elle seçilebilir. Bir model yanıt vermezse sıradaki denenir.

Modül 1 — İçerik uyum denetimi (agfo ile başlayan siteler):
* "BRC" yerine "BRCGS" (sertifika adı "BRC GLOBAL STANDARD …" ve "BRC Trading" hariç)
* Danışmanlık / hazırlık / uygulama desteği ifadeleri
* Bırakılan hizmetler (ASC çiftlik/yem, Helal, laboratuvar; ASC/MSC CoC hariç)
* Eski adres (Altayçeşme / DAP Royal Center)
* BRCGS/IFS sayfalarında "surveillance audit / gözetim denetimi" hatası

Bu site doğrudan, diğer siteler herkese açık REST API'leri üzerinden okunur. Bulgular "İncele" listesine düşer; bu sitedeki sayfalara düzeltme tek tıkla uygulanır (önceki hâli revizyonda kalır), diğer sitelerde düzenleyici bağlantısı verilir. Hiçbir değişiklik onaysız yapılmaz.

== Changelog ==

= 1.0.0 =
* İlk sürüm: ortak çekirdek (model zinciri, kuyruk, inceleme listesi) ve İçerik uyum denetimi modülü.
