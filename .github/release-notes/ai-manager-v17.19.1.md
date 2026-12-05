## AGFO AI Manager 17.19.1

- **FreeLLMAPI:** model listesi yalnız kullanılabilir modelleri getirir (`/v1/models?available=true`). Anahtarı girilmemiş sağlayıcıların modelleri (OpenAI, Claude, Gemini… `available=false`) artık listede görünmez ve seçilip hata vermez.
- Model yenilemede `available=false` gelen modeller her sağlayıcıda atlanır.
- Kurulumdan sonra AI Kontrol Merkezi'nde FreeLLMAPI modellerini bir kez yenileyin.
