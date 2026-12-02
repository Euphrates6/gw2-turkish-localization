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

## Oyun İçi Ekran Görüntüleri

| NPC Diyalog Penceresi | Hikâye Günlüğü |
| :---: | :---: |
| ![NPC Diyalog Penceresi](assets/screenshots/dialogue.jpg) | ![Hikâye Günlüğü](assets/screenshots/story_journal.jpg) |
| **Oyun İçi Posta** | **Kahraman ve Başarılar** |
| ![Oyun İçi Posta](assets/screenshots/mail.jpg) | ![Kahraman ve Başarılar](assets/screenshots/achievements.jpg) |

---

## Bileşenler

Proje dört ana bileşenden oluşmaktadır:

* **Mod Yöneticisi (`GW2_TR_Hub.zip`):** Oyun dizinini otomatik tespit eder; ilk kurulumda Raidcore Nexus (`d3d11.dll`), çeviri motoru, dil modeli, font enjektörü ve diyalog yenileyiciyi SHA-256 doğrulamalı olarak indirip kurar. Sonraki güncellemelerde yalnızca değişen bileşenleri indirir.
* **Türkçe Font Enjektörü (`turkish_font.dll`):** Oyun dosyalarını (`Gw2.dat`) değiştirmeden, çalışma anında oyun belleğine (RAM) müdahale ederek Türkçe karakterlerin (`ç, ğ, ı, ö, ş, ü`) render edilmesini sağlar.
* **NPC Diyalog Yenileme (`dialogue_refresh.dll`):** İlk kez karşılaşılan NPC konuşma balonlarını ve NPC sohbet kutusu satırlarını çevrimdışı çeviri tamamlandığında otomatik olarak Türkçeye tazeler; oyuncu sohbetine dokunmaz. Büyük bir GW2 yamasında imzalar değişirse oyunu çökertmeden güvenli şekilde devre dışı kalır.
* **Yerel Çeviri Motoru (`Local_Translator_TR.exe`):** CTranslate2 altyapısı ve OPUS-MT dil modeli ile arka planda yerel (çevrimdışı) olarak çalışır.

---

## Ne Çevrilir / Ne Çevrilmez? (Kapsam Sınırları)

* **Çevrilenler:** Hikâye ve NPC diyalogları, görev metinleri, arayüz/menü metinleri, NPC konuşma balonları ve NPC sohbet kutusu satırları.
* **Çevrilmeyenler / Kapsam Dışı:**
  * **Oyuncu sohbeti:** Diğer oyuncuların yazdığı sohbet mesajları bilinçli olarak çevrilmez.
  * **Seslendirmeler ve sinematik altyazılar (`GmcDialog`):** Ses dosyaları değiştirilmez; ara sahne (cutscene) altyazıları henüz kapsam dışıdır.
  * **Eşya, harita ve nitelik adları (varsayılan):** Ekonomi, wiki ve rehber uyumu için eşya isimleri, bölge adları ve `stats / boons / conditions` terimleri varsayılan olarak İngilizce korunur (Hub ayarlarından kapatılabilir).

---

## Hızlı Başlangıç (Kurulum)

> **Özet:** `GW2_TR_Hub.zip` indir → klasöre çıkar → oyunu kapat → **TÜMÜNÜ KUR / GÜNCELLE** → oyunu aç → **`ALT+T`**

1. [Releases](https://github.com/Euphrates6/gw2-turkish-localization/releases/latest) sayfasından **`GW2_TR_Hub.zip`** (~14 MB) dosyasını indirin. İsterseniz açmadan önce PowerShell ile Release sayfasındaki SHA-256 özetiyle doğrulayabilirsiniz:
   ```powershell
   Get-FileHash .\GW2_TR_Hub.zip -Algorithm SHA256
   ```
   Ardından bir klasöre çıkartın *(doğrudan ZIP içinden çalıştırmayın)*.
2. **Guild Wars 2'yi kapatın** ve `GW2_TR_Hub/GW2_TR_Hub.exe` dosyasını açın.
   *(Açık kaynaklı ikili dosyalarımız ticari kod imzası taşımadığı için Windows SmartScreen "Bilinmeyen yayımcı" uyarısı gösterebilir; Release SHA-256 değerini doğruladıktan sonra **Ek bilgi → Yine de çalıştır** seçin.)*
3. Hub oyun klasörünü otomatik algılar (algılamazsa `Gw2-64.exe`'nin bulunduğu klasörü seçin).
4. **"TÜMÜNÜ KUR / GÜNCELLE"** butonuna tıklayın. İlk kurulumda toplam ~312 MB tek seferlik SHA-256 doğrulamalı indirme yapılır: `Local_Translator_TR.exe` (~227 MB gömülü çevrimdışı motor) + `opus-mt-en-tr-ct2.zip` (~64 MB OPUS-MT modeli) + Nexus ve eklenti DLL'leri (~21 MB).
5. Kurulum bitince oyunu başlatın ve oyun içinde **`ALT+T`** ile çeviriyi açıp kapatın.

Kurulum sonrası çeviri **tamamen çevrimdışı** çalışır.

### Güncelleme ve Kaldırma

* **Oyun bileşenlerini güncelleme:** Oyunu kapatın. v0.13.x Hub’da **BİLEŞENLERİ GÜNCELLE** düğmesine basın. Yalnızca eksik veya değişmiş bileşenler indirilir. Ayarlarınız, özel sözlüğünüz ve önbelleğiniz korunur.
* **Hub uygulamasını güncelleme:** [Son sürümden](https://github.com/Euphrates6/gw2-turkish-localization/releases/latest) `GW2_TR_Hub.zip` dosyasını indirip yeni bir klasöre çıkartın. v0.12.0 Hub kullanıyorsanız önce bu adımı yapın.
* **Kaldırma:** Hub içindeki **MODU KALDIR** butonunu kullanın (`Gw2.dat` oyun dosyalarına dokunulmaz; mod ikilileri kaldırılırken kişisel sözlüğünüz `glossary_tr.json`, önbelleğiniz `cache.db` ve ayarlarınız `config.json` korunur; başka Text Translator modülleri varsa `text_translator.dll` de silinmez). Güncelleme sırasında üzerine yazılan dosyaların yedekleri `%LOCALAPPDATA%\GW2_TR_Hub\backups` altında tutulur.

### Sorun Giderme

| Belirti | Çözüm |
|---|---|
| "You don't have any translation modules installed" | Text Translator panelinde **Reload Modules**'a tıklayın; olmazsa Hub'da tekrar **TÜMÜNÜ KUR / GÜNCELLE** çalıştırın. |
| Çeviri görünmüyor | Oyun içinde **`ALT+T`** ile açık olduğundan emin olun; Hub'da motorun `offline` seçili olduğunu kontrol edin. |
| Türkçe karakterler (`ş, ğ, İ, ı`) bozuk | Nexus'ta `turkish_font.dll` eklentisinin aktif olduğunu ve `addons/turkish_font.disabled` dosyasının bulunmadığını doğrulayın. |
| GW2 yaması sonrası ilk karşılaşma NPC balonları yenilenmiyor | `dialogue_refresh.dll` imza eşleşmediğinde oyunu çökertmemek için kendini devre dışı bırakır; güncel sürümü bekleyin veya `addons/Nexus/Nexus.log` dosyasını kontrol edin. |
| Windows SmartScreen / Defender uyarısı | Açık kaynaklı PyInstaller EXE ve bellek kancası DLL'leri kod imzası taşımadığı için uyarı çıkabilir. Release sayfasındaki SHA-256 tablosuyla dosyaları doğrulayıp gerekirse kurulum klasörüne istisna ekleyin. |
| Kurulum yarıda kaldı | Oyunu tamamen kapatıp Hub'da **TÜMÜNÜ KUR / GÜNCELLE** işlemini tekrarlayın (dosya hash'leri diskte doğrulanıp onarılır). |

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

Hata bildirimleri için [GitHub Issues](https://github.com/Euphrates6/gw2-turkish-localization/issues) sayfasını kullanabilirsiniz (lütfen GW2 build numarasını, GW2-TR sürümünü ve varsa `addons/Nexus/Nexus.log` veya Hub günlüğünü ekleyin). Sözlük (`TR/glossary_tr.json`) iyileştirmeleri ve Pull Request'ler memnuniyetle karşılanır:

1. Depoyu fork edin ve yeni bir dal oluşturun (`git checkout -b fix/aciklama`).
2. Değişikliklerinizden sonra testleri çalıştırın (`python test_gw2_tr.py` ve `python test_protocol.py`).
3. Açıklayıcı bir Pull Request gönderin.

---

## Gizlilik, Ban Riski ve Kullanım Koşulları (ToS)

* **Gizlilik:** Çeviri motoru varsayılan olarak yerel (**çevrimdışı**) çalışır; oyun metinleri dışarı gönderilmez (`map_upload.py` kapalıdır). Yalnızca isteğe bağlı bir bulut motoru seçerseniz çevrilecek metinler ilgili sağlayıcıya gider. Arka planda sözlük/yama güncelleme kontrolü GitHub üzerinden yapılır (`TR/config.json` içine `"auto_update": false` ekleyerek tamamen kapatabilirsiniz).
* **Ban riski var mı? (ArenaNet ToS):** Bu proje otomasyon, bot veya oynanış/rekabet avantajı sağlamaz ve `Gw2.dat` dosyasını değiştirmez. Ancak yalnızca okuma/yerelleştirme amaçlı bile olsa bellek (RAM) kancası kullanan tüm üçüncü parti programlarda nihai takdir ArenaNet'e aittir ([Third-Party Programs Policy](https://help.guildwars2.com/hc/en-us/articles/360013625034-Policy-Third-Party-Programs)); **kullanım tamamen kendi sorumluluğunuzdadır.**

---

## Katkıda Bulunanlar ve Teşekkürler

* **[Euphrates6 (Fırat)](https://github.com/Euphrates6)**: Proje mimarisi, RAM-Hook C++ Font Enjektörü, GW2-TR Hub arayüzü ve yerelleştirme koordinasyonu. (Discord: `https://discord.com/users/287714928410755072`)
* **[NikeGipple](https://github.com/NikeGipple)**: [gw2-nexus-local-translator](https://github.com/NikeGipple/gw2-nexus-local-translator) temel yerel çeviri motoru mimarisi ve IPC protokolü.
* **[ideka](https://github.com/ideka)**: Guild Wars 2 için [Text Translator](https://github.com/ideka/text-translator-public) Nexus eklentisi ve [modulep](https://github.com/ideka/modulep) IPC protokolü.
* **[nourlie](https://github.com/nourlie)**: [GlyphCore](https://github.com/nourlie/GlyphCore) projesi ile `Gw2.dat` AFNT font analizi ve bellek enjeksiyonu temelleri.
* **[morluto](https://github.com/morluto)**: [REA (Reverse Engineering Assistant)](https://github.com/morluto/rea) analiz araçları.
* **[Raidcore Ekibi](https://raidcore.gg/Nexus)**: Guild Wars 2 Nexus Addon Loader altyapısı.
* **[TsudaKageyu / MinHook](https://github.com/TsudaKageyu/minhook)**: x64 API/fonksiyon kancalama kütüphanesi (Nexus MinHook API üzerinden; BSD-2-Clause).
* **[Helsinki-NLP](https://github.com/Helsinki-NLP)** & **[OpenNMT CTranslate2](https://github.com/OpenNMT/CTranslate2)**: Çevrimdışı sinirsel makine çevirisi kütüphanesi ve OPUS-MT dil modelleri.

---

## Lisans

Bu proje [MIT Lisansı](LICENSE) kapsamında sunulmaktadır.

*Yasal Uyarı: Guild Wars 2, ArenaNet ve NCSoft ticari markaları ilgili şirketlere aittir. Bu proje ArenaNet veya NCSoft ile ilişkili değildir; topluluk tarafından geliştirilmiş açık kaynaklı bir yerelleştirme aracıdır.*
