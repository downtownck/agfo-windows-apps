## AGFO AI Manager 17.20.0

- **FreeLLMAPI auto:** `auto`, `auto:fast`, `auto:smart` model listesinde her zaman en üstte ve önerilen seçim (ücretsiz). FreeLLMAPI kotası biten ya da hata veren ücretsiz modeli atlayıp sıradakini kullanır.
- **Request Guard:** router modellerinde ret öğrenmez, modeli değiştirmez. Belirli bir FreeLLMAPI modeli reddedilirse istek `auto`'ya yönlenir; ret 1 saat sonra unutulur.
- FreeLLMAPI seçili ve model boşsa `auto` kullanılır.
- Kurulumdan sonra AI Kontrol Merkezi'nde FreeLLMAPI modellerini bir kez yenileyin.
