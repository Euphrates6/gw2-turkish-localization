<p align="center">
  <b>Türkçe</b> • <a href="README.en.md">English</a>
</p>

# GW2-TR: Guild Wars 2 Türkçe Yerelleştirme ve Mod Yöneticisi

[![Game](https://img.shields.io/badge/Game-Guild%20Wars%202-red)](https://www.guildwars2.com/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20x64-blue)]()
[![Framework](https://img.shields.io/badge/Addon%20Loader-Raidcore%20Nexus-orange)](https://raidcore.gg/Nexus)
[![Release](https://img.shields.io/github/v/release/Euphrates6/gw2-turkish-localization?label=Release)](https://github.com/Euphrates6/gw2-turkish-localization/releases/latest)
[![License](https://img.shields.io/badge/License-MIT-gray)](LICENSE)

Guild Wars 2 için yerel (çevrimdışı) sinirsel çeviri motoru, bellek üzerinden Türkçe font desteği ve mod yönetim arayüzü sağlayan açık kaynaklı bir eklenti projesidir.

---

## Bileşenler

Proje üç ana bileşenden oluşmaktadır:

* **Mod Yöneticisi (`GW2_TR_Hub.zip`):** Oyun dizinini otomatik tespit eder; ilk kurulumda Raidcore Nexus (`d3d11.dll`), çeviri motoru, dil modeli ve font enjektörünü SHA-256 doğrulamalı olarak indirip kurar. Sonraki güncellemelerde yalnızca değişen bileşenleri indirir.
* **Türkçe Font Enjektörü (`turkish_font.dll`):** Oyun dosyalarını (`Gw2.dat`) değiştirmeden, çalışma anında oyun belleğine (RAM) müdahale ederek Türkçe karakterlerin (`ç, ğ, ı, ö, ş, ü`) render edilmesini sağlar.
* **Yerel Çeviri Motoru (`Local_Translator_TR.exe`):** CTranslate2 altyapısı ve OPUS-MT dil modeli ile arka planda yerel (çevrimdışı) olarak çalışır. Oyun içi ekonomi, wiki ve rehber uyumluluğunu korumak amacıyla eşya adları, harita/bölge adları ve nitelik terimleri (stats, boons, conditions) orijinal İngilizce biçiminde tutulur; diyaloglar ve görev metinleri Türkçeye aktarılır.

---

## Hızlı Başlangıç (Kurulum)

> **Özet:** `GW2_TR_Hub.zip` indir → klasöre çıkar → oyunu kapat → **TÜMÜNÜ KUR / GÜNCELLE** → oyunu aç → **`ALT+T`**

1. [Releases](https://github.com/Euphrates6/gw2-turkish-localization/releases/latest) sayfasından **`GW2_TR_Hub.zip`** (~14 MB) dosyasını indirin ve bir klasöre çıkartın *(doğrudan ZIP içinden çalıştırmayın)*.
2. **Guild Wars 2'yi kapatın** ve `GW2_TR_Hub/GW2_TR_Hub.exe` dosyasını açın.
   *(Windows SmartScreen "Bilinmeyen yayımcı" gösterirse **Ek bilgi → Yine de çalıştır** seçin.)*
3. Hub oyun klasörünü otomatik algılar (algılamazsa `Gw2-64.exe`'nin bulunduğu klasörü seçin).
4. **"TÜMÜNÜ KUR / GÜNCELLE"** butonuna tıklayın. İlk kurulumda çeviri motoru ve dil modeli (~310 MB) tek seferlik SHA-256 doğrulamasıyla indirilir.
5. Kurulum bitince oyunu başlatın ve oyun içinde **`ALT+T`** ile çeviriyi açıp kapatın.

Kurulum sonrası çeviri **tamamen çevrimdışı** çalışır.

### Güncelleme ve Kaldırma

* **Oyun bileşenlerini güncelleme:** Oyunu kapatın. v0.13.x Hub’da **BİLEŞENLERİ GÜNCELLE** düğmesine basın. Yalnızca eksik veya değişmiş bileşenler indirilir. Ayarlarınız, özel sözlüğünüz ve önbelleğiniz korunur.
* **Hub uygulamasını güncelleme:** [Son sürümden](https://github.com/Euphrates6/gw2-turkish-localization/releases/latest) `GW2_TR_Hub.zip` dosyasını indirip yeni bir klasöre çıkartın. v0.12.0 Hub kullanıyorsanız önce bu adımı yapın.
* **Kaldırma:** Hub içindeki **MODU KALDIR** butonunu kullanın (`Gw2.dat` oyun dosyalarına dokunulmaz; modül klasörü temizlenir). Güncelleme sırasında üzerine yazılan dosyaların yedekleri `%LOCALAPPDATA%\GW2_TR_Hub\backups` altında tutulur.

### Sorun Giderme

| Belirti | Çözüm |
|---|---|
| "You don't have any translation modules installed" | Text Translator panelinde **Reload Modules**'a tıklayın; olmazsa Hub'da tekrar **TÜMÜNÜ KUR / GÜNCELLE** çalıştırın. |
| Çeviri görünmüyor | Oyun içinde **`ALT+T`** ile açık olduğundan emin olun; Hub'da motorun `offline` seçili olduğunu kontrol edin. |
| Türkçe karakterler (`ş, ğ, İ, ı`) bozuk | Nexus'ta `turkish_font.dll` eklentisinin aktif olduğunu ve `addons/turkish_font.disabled` dosyasının bulunmadığını doğrulayın. |
| Kurulum yarıda kaldı | Oyunu tamamen kapatıp Hub'da **TÜMÜNÜ KUR / GÜNCELLE** işlemini tekrarlayın (veya **Kaldır** → temiz kurulum). |

---

## Kullanım ve Kısayollar

* **`ALT + T`**: Oyun içerisinde çeviriyi anlık olarak açar veya kapatır. Kısayol tuşu `GW2_TR_Hub` arayüzünden değiştirilebilir.
* **Çeviri Düzenleyici:** Oyun açıkken tarayıcıdan `http://127.0.0.1:8770` adresine girerek veya `GW2_TR_Hub` içerisindeki "Düzenleyici" sekmesinden veritabanındaki çeviriler doğrudan düzenlenebilir.

---

## Kaynak Koddan Derleme

Gereksinimler: Python 3.10+, Visual Studio C++ Build Tools (veya MinGW `g++`), Rust toolchain (`cargo`).

```powershell
# Bağımlılıklar (yalnızca çeviri motoru için src/requirements.txt, Hub + derleme için hub/requirements.txt):
pip install -r hub/requirements.txt

# Testler:
python test_gw2_tr.py
python test_protocol.py

# Derleme:
python build_all.py
python tools/assemble_manual_zip.py
```

[Yayın ve atlas yeniden üretimi](docs/RELEASING.md)

---

## Katkıda Bulunma

Hata bildirimleri, sözlük (`TR/glossary_tr.json`) iyileştirmeleri ve Pull Request'ler memnuniyetle karşılanır:

1. Depoyu fork edin ve yeni bir dal oluşturun (`git checkout -b fix/aciklama`).
2. Değişikliklerinizden sonra testleri çalıştırın (`python test_gw2_tr.py` ve `python test_protocol.py`).
3. Açıklayıcı bir Pull Request gönderin.

---

## Gizlilik ve Kullanım Koşulları (ToS)

* **Gizlilik:** Çeviri motoru varsayılan olarak yerel (**çevrimdışı**) çalışır; oyun metinleri dışarı gönderilmez (`map_upload.py` kapalıdır). Yalnızca isteğe bağlı bir bulut motoru seçerseniz çevrilecek metinler ilgili sağlayıcıya gider. Arka planda sözlük/yama güncelleme kontrolü GitHub üzerinden yapılır (`TR/config.json` içine `"auto_update": false` ekleyerek tamamen kapatabilirsiniz).
* **ArenaNet ToS Uyarısı:** Bu proje üçüncü parti Raidcore Nexus eklenti yükleyicisini ve çalışma anında bellek (RAM) üzerinden Türkçe font enjeksiyonunu kullanır. Oyun dosyalarını (`Gw2.dat`) değiştirmez ve oynanış avantajı sağlamaz; ancak tüm üçüncü parti eklentilerde olduğu gibi **kullanım tamamen kendi sorumluluğunuzdadır**.

---

## Katkıda Bulunanlar ve Teşekkürler

* **[Euphrates6 (Fırat)](https://github.com/Euphrates6)**: Proje mimarisi, RAM-Hook C++ Font Enjektörü, GW2-TR Hub arayüzü ve yerelleştirme koordinasyonu. (Discord: `https://discord.com/users/287714928410755072`)
* **[NikeGipple](https://github.com/NikeGipple)**: [gw2-nexus-local-translator](https://github.com/NikeGipple/gw2-nexus-local-translator) temel yerel çeviri motoru mimarisi ve IPC protokolü.
* **[ideka](https://github.com/ideka)**: Guild Wars 2 için [Text Translator](https://github.com/ideka/text-translator-public) Nexus eklentisi ve [modulep](https://github.com/ideka/modulep) IPC protokolü.
* **[nourlie](https://github.com/nourlie)**: [GlyphCore](https://github.com/nourlie/GlyphCore) projesi ile `Gw2.dat` AFNT font analizi ve bellek enjeksiyonu temelleri.
* **[morluto](https://github.com/morluto)**: [REA (Reverse Engineering Assistant)](https://github.com/morluto/rea) analiz araçları.
* **[Raidcore Ekibi](https://raidcore.gg/Nexus)**: Guild Wars 2 Nexus Addon Loader altyapısı.
* **[Helsinki-NLP](https://github.com/Helsinki-NLP)** & **[OpenNMT CTranslate2](https://github.com/OpenNMT/CTranslate2)**: Çevrimdışı sinirsel makine çevirisi kütüphanesi ve OPUS-MT dil modelleri.

---

## Lisans

Bu proje [MIT Lisansı](LICENSE) kapsamında sunulmaktadır.

*Yasal Uyarı: Guild Wars 2, ArenaNet ve NCSoft ticari markaları ilgili şirketlere aittir. Bu proje ArenaNet veya NCSoft ile ilişkili değildir; topluluk tarafından geliştirilmiş açık kaynaklı bir yerelleştirme aracıdır.*
