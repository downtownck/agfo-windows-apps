# AGFO Windows Uygulamaları ve AI Manager

| Uygulama | Klasör | Sürüm etiketi | Yayınlanan dosya |
|---|---|---|---|
| AGFO System Care | `system-care/` | `system-care-vX.Y.Z` | `AGFO-System-Care-vX.Y.Z.zip` (kurulum + uygulama içi güncelleme paketi) |
| AGFO SuperTools | `supertools/` | `supertools-vX.Y.Z` | `AGFO-SuperTools-vX.Y.Z.update.zip` (Güncelleme Merkezi) + `-Kurulum.zip` |
| AGFO BackupSync | `backupsync/` | `backupsync-vX.Y.Z` | `AGFO-BackupSync-Setup.exe` (Windows'ta GitHub Actions derler) |
| AGFO AI Editor | `ai-editor/` | `ai-editor-vX.Y.Z` | `AGFO-AI-Editor.exe` (tek dosya; ilk açılışta kullanıcı klasörüne kurulur) |
| AGFO Phantom Shot | `phantom-shot/` | `phantom-shot-vX.Y.Z` | `AGFO-Phantom-Shot-vX.Y.Z-Kurulum.zip` (`Derle-ve-Kur.cmd`: EXE kullanıcının bilgisayarında derlenip kurulur) + `AGFO-Phantom-Shot.exe` (uygulama içi güncelleme) |
| AGFO Mic Monitor | `mic-monitor/` | `mic-monitor-vX.Y.Z` | `AGFO-Mic-Monitor-vX.Y.Z-Kurulum.zip` (`Derle-ve-Kur.cmd`: EXE kullanıcının bilgisayarında derlenip kurulur) + `AGFO-Mic-Monitor.exe` (uygulama içi güncelleme) |
| AGFO Subscription Manager | `subscription-manager/` | `subscription-manager-vX.Y.Z` | `AGFO-Subscription-Manager-vX.Y.Z-Kurulum.zip` (`Derle-ve-Kur.cmd`: EXE kullanıcının bilgisayarında derlenip kurulur; uygulama içi güncelleme aynı paketi SHA-256 doğrulamasıyla kullanır) |
| AGFO Router Connect | `router-connect/` | `router-connect-vX.Y.Z` | `AGFO-Router-Connect-vX.Y.Z-Kurulum.zip` (`Derle-ve-Kur.cmd`: EXE kullanıcının bilgisayarında derlenip kurulur; uygulama içi güncelleme aynı paketi SHA-256 doğrulamasıyla kullanır) |
| AGFO Mihenk | `mihenk/` | `mihenk-vX.Y.Z` | `AGFO-Mihenk-vX.Y.Z-Kurulum.zip` (`Derle-ve-Kur.cmd`: EXE kullanıcının bilgisayarında derlenip kurulur; uygulama içi SESSİZ güncelleme `AGFO-Mihenk.exe` dosyasını indirir) |
| AGFO AI Manager (WordPress) | `ai-manager/` | `ai-manager-vX.Y.Z` | `agfo-ai-manager-X.Y.Z.zip` (siteler Eklentiler ekranından GitHub'dan günceller; `data/data.json` korunur) |
| AGFO Free AI Workers (WordPress) | `free-ai-workers/` | `free-ai-workers-vX.Y.Z` | `agfo-free-ai-workers-X.Y.Z.zip` (AI Manager ile ücretsiz modellerle arka plan işçileri; GitHub'dan güncellenir) |

## Güncelleme nasıl yayılır
1. Kod değişir, uygulamadaki sürüm numarası yükseltilir (System Care: `care_core.py` `VERSION`; SuperTools: `scanner_core.py` `APP_VERSION`; BackupSync: tüm dosyalardaki sürüm, test ile denetlenir; AI Editor: `agfo_editor_core.py` `VERSION`; AI Manager: eklenti başlığı `Version` + `AGFO_AIM_VERSION`; Phantom Shot: `phantom_core.py` `VERSION`; Mic Monitor: `mic_core.py` `VERSION`; Subscription Manager: `subscription_core.py` `VERSION`; Router Connect: `router_core.py` `VERSION`; Mihenk: `mihenk_core.py` `VERSION`).
2. İsteğe bağlı sürüm notu: `.github/release-notes/<etiket>.md`.
3. Değişiklik `main` dalına gönderilir. Elle etiket gerekmez.
4. **Release** iş akışı, sürüm numarası yükselmiş ve henüz yayınlanmamış her uygulama için: ortak modül kopyalarını denetler, testleri çalıştırır, paketi üretir, `SHA256SUMS.txt` ekler ve etiketiyle birlikte GitHub Release yayınlar (BackupSync EXE'leri Windows makinesinde derlenir). Sürümü değişmeyen uygulama yeniden yayınlanmaz.
5. Kurulu uygulamalar açılışta (System Care / SuperTools 6 saatte, BackupSync 12 saatte bir) yeni sürümü görür; kullanıcı **tek tıkla** günceller.

## Güvenlik
- Uygulamalar yalnızca `https://api.github.com/repos/downtownck/agfo-windows-apps/releases` adresini sorgular ve yalnızca `github.com` / `*.githubusercontent.com` üzerinden indirir (yönlendirmeler de denetlenir).
- İndirilen dosya GitHub'ın sürüm dosyası SHA-256 özetiyle ve/veya `SHA256SUMS.txt` ile doğrulanır; özet yoksa dosya kullanılmaz. Ardından her uygulamanın kendi paket doğrulaması (MANIFEST / update-manifest / setup manifest) ve yedek + otomatik geri alma mekanizması çalışır.
- Güven kökü bu GitHub hesabıdır: hesapta iki adımlı doğrulama açık olmalı, depoya yazma yetkisi sınırlı tutulmalıdır. Kod imzası yoktur; Windows SmartScreen uyarı gösterebilir.
- Ortak denetleyici: `shared/agfo_github_update.py` (her uygulamada birebir kopyası bulunur; CI kopyaların aynı olduğunu denetler).
