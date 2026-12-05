## AGFO AI Manager 17.19.0

- **Yeni sağlayıcı: FreeLLMAPI** ([freellmapi.co](https://freellmapi.co/)). Kendi sunucunda çalışan, OpenAI-uyumlu ücretsiz model yönlendiricisi; tek anahtarla birçok sağlayıcının ücretsiz modelleri.
- Ayarlar'da FreeLLMAPI satırı: anahtar (`freellmapi-…`) ve sunucu adresi (varsayılan `http://127.0.0.1:3001/v1`). `wp-config.php` içinde `AGFO_FREELLMAPI_URL` tanımlanırsa adres oradan gelir.
- Model listesi sunucudan yenilenir; `auto` modeli seçimi router'a bırakır. Şimdilik yalnız metin (chat); zaman aşımı 90 sn.
- Depo, agfo.app'teki 17.18.3 ile eşitlendi (İçerik Stüdyosu / Yazım Atölyesi, iddia doğrulama, Claude düşünme bloğu düzeltmesi dahil).
