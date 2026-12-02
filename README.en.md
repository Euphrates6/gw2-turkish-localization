<p align="center">
  <a href="README.md">Türkçe</a> • <b>English</b>
</p>

# GW2-TR: Guild Wars 2 Turkish Localization & Mod Manager

[![Game](https://img.shields.io/badge/Game-Guild%20Wars%202-red)](https://www.guildwars2.com/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20x64-blue)]()
[![Framework](https://img.shields.io/badge/Addon%20Loader-Raidcore%20Nexus-orange)](https://raidcore.gg/Nexus)
[![Release](https://img.shields.io/github/v/release/Euphrates6/gw2-turkish-localization?label=Release)](https://github.com/Euphrates6/gw2-turkish-localization/releases/latest)
[![License](https://img.shields.io/badge/License-MIT-gray)](LICENSE)

An open-source mod project for Guild Wars 2 providing an offline neural machine translation engine, in-memory font injection for Turkish characters, and a desktop mod management hub.

---

## In-Game Screenshots

| NPC Dialogue | Story Journal |
| :---: | :---: |
| ![NPC Dialogue](assets/screenshots/dialogue.jpg) | ![Story Journal](assets/screenshots/story_journal.jpg) |
| **In-Game Mail** | **Hero & Achievements** |
| ![In-Game Mail](assets/screenshots/mail.jpg) | ![Hero & Achievements](assets/screenshots/achievements.jpg) |

---

## Components

The project consists of four core components:

* **Mod Manager (`GW2_TR_Hub.zip`):** Detects game installations, downloads and verifies Raidcore Nexus (`d3d11.dll`), the local translation engine, language model, font injector, and dialogue refresher via SHA-256 manifest, and applies incremental updates.
* **Turkish Font Injector (`turkish_font.dll`):** Injects Turkish character rendering (`ç, ğ, ı, ö, ş, ü`) into game memory (RAM) at runtime without altering game data files (`Gw2.dat`).
* **NPC Dialogue Refresher (`dialogue_refresh.dll`):** Automatically refreshes first-encounter NPC speech bubbles and NPC chatbox lines once offline translation finishes, without touching player chat. Fails closed safely if a GW2 game patch changes signatures.
* **Local Translation Engine (`Local_Translator_TR.exe`):** Runs locally offline via CTranslate2 and OPUS-MT models.

---

## What Is / Isn't Translated? (Scope)

* **Translated:** Story and NPC dialogues, quest text, UI/menu text, NPC speech bubbles, and NPC chatbox lines.
* **Not Translated / Out of Scope:**
  * **Player chat:** Messages sent by other players are intentionally untouched.
  * **Voiceovers and cinematic subtitles (`GmcDialog`):** Audio is untouched; cutscene subtitles are not yet supported.
  * **Item, location, and attribute names (default):** Item names, map/region names, and gameplay terms (`stats / boons / conditions`) stay in English by default for wiki and economy compatibility (toggleable in Hub).

---

## Quick Start (Installation)

> **Short version:** Download `GW2_TR_Hub.zip` → extract → close game → **TÜMÜNÜ KUR / GÜNCELLE** → launch game → **`ALT+T`**

1. Download **`GW2_TR_Hub.zip`** (~14 MB) from [Releases](https://github.com/Euphrates6/gw2-turkish-localization/releases/latest). Before extracting, you can verify it against the release SHA-256 table in PowerShell:
   ```powershell
   Get-FileHash .\GW2_TR_Hub.zip -Algorithm SHA256
   ```
   Then extract it into a folder *(do not launch directly from inside the ZIP)*.
2. **Close Guild Wars 2** and run `GW2_TR_Hub/GW2_TR_Hub.exe`.
   *(Because these open-source binaries do not carry a commercial code-signing certificate, Windows SmartScreen may show "Unknown publisher"; after verifying the release SHA-256 digest, click **More info → Run anyway**.)*
3. The Hub detects your game folder automatically (if not, select the folder containing `Gw2-64.exe`).
4. Click **"TÜMÜNÜ KUR / GÜNCELLE"** *(Install All / Update)*. The first install downloads ~312 MB once with SHA-256 verification: `Local_Translator_TR.exe` (~227 MB embedded offline engine) + `opus-mt-en-tr-ct2.zip` (~64 MB OPUS-MT model) + Nexus and addon DLLs (~21 MB).
5. Launch the game and press **`ALT+T`** to toggle translation on/off.

After installation, translation runs **fully offline**.

### Updating & Uninstalling

* **Update game components:** Close the game and click **BİLEŞENLERİ GÜNCELLE** (Update Components) in the v0.13.x Hub. The Hub downloads missing or changed components and preserves your settings, custom glossary, and cache.
* **Update the Hub application:** Download `GW2_TR_Hub.zip` from the [latest release](https://github.com/Euphrates6/gw2-turkish-localization/releases/latest) and extract it into a new folder. Start here if you use the v0.12.0 Hub.
* **Uninstalling:** Use the **MODU KALDIR** *(Uninstall)* button inside the Hub (`Gw2.dat` is never modified; mod binaries are removed while preserving your personal `glossary_tr.json`, `cache.db`, and `config.json`, as well as `text_translator.dll` if other Text Translator modules are present). Backups of files overwritten during updates are stored under `%LOCALAPPDATA%\GW2_TR_Hub\backups`.

### Troubleshooting

| Symptom | Fix |
|---|---|
| "You don't have any translation modules installed" | Click **Reload Modules** in Text Translator; if that does not resolve it, run **TÜMÜNÜ KUR / GÜNCELLE** again in the Hub. |
| Translation not showing | Make sure translation is toggled on with **`ALT+T`** and the backend is set to `offline` in the Hub. |
| Turkish characters (`ş, ğ, İ, ı`) broken | Verify `turkish_font.dll` is enabled in Nexus and `addons/turkish_font.disabled` does not exist. |
| First-encounter NPC bubbles do not refresh after a GW2 patch | `dialogue_refresh.dll` disables itself instead of crashing if signatures change; wait for an updated release or check `addons/Nexus/Nexus.log`. |
| Windows SmartScreen / Defender warning | Unsigned PyInstaller EXEs and runtime hook DLLs can trigger reputation/heuristic warnings. Verify hashes against the Release SHA-256 table and exclude your install folder if needed. |
| Install interrupted | Close the game completely and re-run **TÜMÜNÜ KUR / GÜNCELLE** in the Hub (local disk hashes are verified and repaired automatically). |

---

## Usage & Hotkeys

* **`ALT + T`**: Toggles translation on/off in-game. The hotkey can be remapped via `GW2_TR_Hub`.
* **Translation Editor:** Access `http://127.0.0.1:8770` in your web browser while the game is running, or use the Editor tab in `GW2_TR_Hub` to inspect and modify translation entries.

---

## Building from Source

Requirements: Python 3.10+, Visual Studio C++ Build Tools (or MinGW `g++`), Rust toolchain (`cargo`).

```powershell
# Dependencies (src/requirements.txt for translator only, hub/requirements.txt for Hub + packaging):
pip install -r hub/requirements.txt

# Run tests:
python test_gw2_tr.py
python test_protocol.py

# Build binaries:
python build_all.py
python tools/assemble_manual_zip.py
```

[Release packaging and atlas rebuild](docs/RELEASING.md)

---

## Contributing

For bug reports, please open an issue on [GitHub Issues](https://github.com/Euphrates6/gw2-turkish-localization/issues) with your GW2 build, GW2-TR version, and `addons/Nexus/Nexus.log` or Hub logs. Glossary (`TR/glossary_tr.json`) improvements and Pull Requests are welcome:

1. Fork the repository and create a branch (`git checkout -b fix/description`).
2. Run the test suite after your changes (`python test_gw2_tr.py` and `python test_protocol.py`).
3. Open a clear Pull Request describing your changes.

---

## Privacy, Ban Risk & Terms of Service

* **Privacy:** The translation engine runs locally (**offline**) by default; game text is never uploaded (`map_upload.py` is disabled). Text is only sent externally if you explicitly configure a cloud backend. Optional background glossary/patch checks query GitHub (disable with `"auto_update": false` in `TR/config.json`).
* **Is there a ban risk? (ArenaNet ToS):** This project does not automate gameplay, act as a bot, provide competitive advantages, or modify `Gw2.dat`. However, as with any third-party tool using runtime memory hooks, final discretion rests with ArenaNet ([Third-Party Programs Policy](https://help.guildwars2.com/hc/en-us/articles/360013625034-Policy-Third-Party-Programs)); **use at your own risk.**

---

## Credits & Acknowledgments

* **[Euphrates6 (Fırat)](https://github.com/Euphrates6)**: Project architecture, RAM-Hook C++ Font Injector, GW2-TR Hub interface, and localization coordination. (Discord: `https://discord.com/users/287714928410755072`)
* **[NikeGipple](https://github.com/NikeGipple)**: Upstream [gw2-nexus-local-translator](https://github.com/NikeGipple/gw2-nexus-local-translator) translation engine architecture and IPC protocol.
* **[ideka](https://github.com/ideka)**: Original [Text Translator](https://github.com/ideka/text-translator-public) Nexus addon and [modulep](https://github.com/ideka/modulep) IPC protocol for Guild Wars 2.
* **[nourlie](https://github.com/nourlie)**: [GlyphCore](https://github.com/nourlie/GlyphCore) project for `Gw2.dat` AFNT font chunk analysis and memory injection research.
* **[morluto](https://github.com/morluto)**: [REA (Reverse Engineering Assistant)](https://github.com/morluto/rea) reverse-engineering tools.
* **[Raidcore Team](https://raidcore.gg/Nexus)**: The Nexus D3D11 Addon Framework for Guild Wars 2.
* **[TsudaKageyu / MinHook](https://github.com/TsudaKageyu/minhook)**: Minimalistic x64 API hooking library (via Nexus MinHook API; BSD-2-Clause).
* **[Helsinki-NLP](https://github.com/Helsinki-NLP)** & **[OpenNMT CTranslate2](https://github.com/OpenNMT/CTranslate2)**: Offline neural machine translation framework and OPUS-MT models.

---

## License

Distributed under the [MIT License](LICENSE).

*Legal Notice: Guild Wars 2, ArenaNet, and NCSoft are registered trademarks of their respective owners. This project is not affiliated with ArenaNet or NCSoft.*
