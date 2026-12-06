# AGFO Free AI Workers

**Version:** 1.0.0

WordPress eklentisi. AGFO AI Manager üzerinden ücretsiz modellerle (varsayılan: FreeLLMAPI `auto` → OpenRouter `openrouter/free`) arka planda çalışan işçiler. Başka bir AI Manager modeli Ayarlar'dan elle seçilebilir.

## Modüller

| Modül | Durum |
|---|---|
| İçerik uyum denetimi | 1.0.0 |
| Standart değişiklik izleyici (Doc Tracker / QM-LS-03) | planlı |
| Alt metin ve SEO açıklamaları (CMX Plus) | planlı |
| AGFO Academy soru üretici | planlı |
| agfocert.es İspanyolca taslaklar (AGFO Multilingual) | planlı |

## Çalışma şekli

- Kuyruk 5 dakikada bir birkaç sayfa işler (Ayarlar › Tarama); kota dolarsa yalnız bekler.
- Basit kurallar aday cümleyi bulur, model yalnız sınırdaki adayları değerlendirir ve düzeltme önerir.
- Bulgular "İncele" listesinde: Uygula (bu site) / Onayla / Reddet. Reddedilen cümle tekrar listelenmez.
- Güncellemeler GitHub sürümlerinden gelir (`free-ai-workers-vX.Y.Z`, SHA-256 doğrulamalı).
