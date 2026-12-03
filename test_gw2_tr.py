"""Comprehensive verification suite for GW2-TR (v0.12.0 Turkish-Only Hub & Engine)."""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "hub"))

import lt_server as lt  # noqa: E402
from patch_db import CachePatch, sync_key_tags  # noqa: E402
import editor  # noqa: E402
import app as hub_app  # noqa: E402


def test_turkish_only_and_case() -> None:
    assert list(lt.LANGUAGES.keys()) == ["tr"], f"Expected only 'tr', got {list(lt.LANGUAGES.keys())}"
    assert lt.tr_lower("İKSİR IŞIK") == "iksir ışık"
    assert "\u0307" not in lt.tr_lower("İ")
    assert lt.tr_upper("iksir ışık") == "İKSİR IŞIK"
    print("[PASS] 1. Turkish-only language & Turkish case conversion (no U+0307 box bug)")


def test_font_injector_6_char_fallback() -> None:
    sample = "Şifalı Ğırtlak İksiri ve Çöl Örümceği Üzümü"
    off_out = lt.fix_turkish_chars(sample, "off")
    smart_out = lt.fix_turkish_chars(sample, "smart")
    ascii6_out = lt.fix_turkish_chars(sample, "ascii_6")
    full_out = lt.fix_turkish_chars(sample, "full")
    assert off_out == sample
    assert smart_out == "Sifalı Gırtlak Iksiri ve Çöl Örümcegi Üzümü", f"Got: {smart_out}"
    assert ascii6_out == "Sifali Girtlak Iksiri ve Çöl Örümcegi Üzümü", f"Got: {ascii6_out}"
    assert full_out == "Sifali Girtlak Iksiri ve Col Orumcegi Uzumu", f"Got: {full_out}"
    print("[PASS] 2. Turkish char modes: off, smart (native GW2 font), ascii_6, full ASCII")


def test_item_and_location_protection() -> None:
    g = lt.Glossary()
    g.load_file(ROOT / "TR" / "glossary_tr.json")

    # 1. Exact UI terms should still translate to Turkish
    assert g.lookup("Inventory", keep_items=True) == g.exact.get("Inventory")

    # 2. Item & location names should stay in English when keep_items=True
    items_and_locations = [
        "Berserker's Pearl Greatsword",
        "Superior Sigil of Force",
        "Pile[s] of Bloodstone Dust",
        "Queensdale",
        "Divinity's Reach",
        "Shaemoor Waypoint",
        "Lion's Arch",
    ]
    for name in items_and_locations:
        res = g.lookup(name, keep_items=True)
        assert res == name, f"Expected item/location {name!r} to stay in English, got {res!r}"

    # 3. Sentences / descriptions should require translation (lookup returns None so Engine translates them)
    sentences = [
        "Speak with the scout to learn more about this area.",
        "Gain might when you critically hit an enemy.",
        "Double-click to consume.",
    ]
    for s in sentences:
        assert not lt.is_item_or_location_name(s), f"Sentence {s!r} wrongly detected as item/location"
    print("[PASS] 3. Item & Location Name Protection (3-layer filter keeps items/maps in English, translates sentences & UI)")


def test_cache_db_sync_and_editor() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        cache_db = tmp_path / "cache.db"
        map_db = tmp_path / "map_tr.db"
        patch_db = tmp_path / "patch_tr.db"

        con = sqlite3.connect(str(cache_db))
        con.execute(
            "CREATE TABLE translations (id INTEGER, cache_key TEXT, src_hash INTEGER, "
            "version INTEGER, timestamp INTEGER, text TEXT, PRIMARY KEY (id, cache_key))"
        )
        con.execute(
            "INSERT INTO translations VALUES (101, 'tr', 12345, 1, 1000, 'Şifalı Çöl İksiri')"
        )
        con.commit()
        con.close()

        km = lt.KeyMap(map_db)
        km.save([(101, "Healing Desert Potion", "Şifalı Çöl İksiri", "live")])

        # Switch Font Injector OFF -> ascii_6
        changed_off = sync_key_tags(cache_db, "tr", None, "ascii_6", map_db=map_db)
        assert changed_off == 1
        con = sqlite3.connect(str(cache_db))
        txt_off = con.execute("SELECT text FROM translations WHERE id = 101").fetchone()[0]
        con.close()
        assert txt_off == "Sifali Çöl Iksiri", f"Got {txt_off!r}"

        # Switch Font Injector back ON -> off (restored authentic Turkish from map_tr.db!)
        changed_on = sync_key_tags(cache_db, "tr", None, "off", map_db=map_db)
        assert changed_on == 1
        con = sqlite3.connect(str(cache_db))
        txt_on = con.execute("SELECT text FROM translations WHERE id = 101").fetchone()[0]
        con.close()
        assert txt_on == "Şifalı Çöl İksiri", f"Got {txt_on!r}"

        # Test Live/Offline Editor search, save, and undo
        patch = CachePatch(patch_db, "tr", 1)
        patch.map_path = map_db
        patch.suggestion_of = km.suggestion
        ed = editor.Editor(patch, km, cache_db, "tr", "Firat")

        found = ed.search("Şifalı")
        assert len(found) == 1 and found[0]["key"] == 101

        saved_row = ed.save(101, "Kutsal Çöl İksiri (Özel)")
        assert saved_row["suggestion"]["text"] == "Kutsal Çöl İksiri (Özel)"
        assert saved_row["undo"] == 1

        con = sqlite3.connect(str(cache_db))
        txt_edited = con.execute("SELECT text FROM translations WHERE id = 101").fetchone()[0]
        con.close()
        assert txt_edited == "Kutsal Çöl İksiri (Özel)"

        undone_row = ed.undo(101)
        assert undone_row["undo"] == 0
        patch.close()
        km.close()
        print("[PASS] 4. Cache.db Font Injector char_mode sync & Translation Editor (search/save/undo)")


def test_hub_keybind_and_config() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        gw2_dir = Path(tmp)
        (gw2_dir / "Gw2-64.exe").write_bytes(b"MZ")
        api = hub_app.HubAPI()
        api._game_dir = gw2_dir

        res = api.set_keybind({"alt": True, "ctrl": False, "shift": False, "key": "T", "scancode": 20})
        assert res["ok"]
        binds = json.loads((gw2_dir / "addons" / "Nexus" / "InputBinds.json").read_text(encoding="utf-8"))
        assert binds[0]["Identifier"] == "TEXTTRANSLATOR_TOGGLE_SHOW_TRANSLATED"
        assert binds[0]["Alt"] is True and binds[0]["Code"] == 20
        assert res["status"]["keybind"]["label"] == "ALT + T"
        print("[PASS] 5. Hub API Nexus InputBinds.json (ALT + T) & AddonConfig integration")


def test_stats_boons_and_conditions_protection() -> None:
    # 1. Standalone stat lines, boons, conditions, and stat-sets
    stat_samples = [
        "+120 Power",
        "+%num1% Condition Damage",
        "+5% Critical Chance",
        "Power",
        "Toughness",
        "+10 Agony Resistance",
        "Might",
        "Might (5 stacks)",
        "Quickness",
        "Berserker's",
        "Viper's",
        "Celestial",
        "+150 Healing Power",
        "Armor: 1050",
        "+%num1% Boon Duration",
    ]
    for sample in stat_samples:
        assert lt.is_stat_or_mechanic_line(sample), f"Expected {sample!r} to be recognized as stat/mechanic line"

    # Sentences are NOT standalone lines (they get protected at the word/term level)
    assert not lt.is_stat_or_mechanic_line("Increases Power by 100.")
    assert not lt.is_stat_or_mechanic_line("Grants Might and Fury to nearby allies.")

    # 2. End-to-end Translator test with stats, boons, conditions
    g = lt.Glossary()
    g.load_file(ROOT / "TR" / "glossary_tr.json")

    class DummyTranslator:
        def translate(self, texts: list[str]) -> list[str]:
            return [f"[TR] {t}" for t in texts]

    t = lt.Engine(DummyTranslator(), g, keep_items_english=True)

    lines = [
        "+120 Power",
        "+%num1% Condition Damage",
        "Might",
        "Berserker's",
        "Grants Might and Fury to nearby allies.",
        "Increases Power by 100.",
    ]
    res = t._translate_lines(lines)

    # Standalone stat lines remain 100% original English
    assert res["+120 Power"] == "+120 Power"
    assert res["+%num1% Condition Damage"] == "+%num1% Condition Damage"
    assert res["Might"] == "Might"
    assert res["Berserker's"] == "Berserker's"

    # In sentences, Might, Fury, Power are preserved via _protect masking
    assert "Might" in res["Grants Might and Fury to nearby allies."]
    assert "Fury" in res["Grants Might and Fury to nearby allies."]
    assert "Power" in res["Increases Power by 100."]

    print("[PASS] 6. GW2 Stats, Boons, Conditions & Stat-Set Name Protection (Standalone & Sentences)")


def test_hub_font_injector_api_key_and_gemini() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        gw2_dir = tmp_path / "gw2"
        res_dir = tmp_path / "res"
        (gw2_dir / "addons").mkdir(parents=True)
        (gw2_dir / "Gw2-64.exe").write_bytes(b"MZ")
        (res_dir / "TR").mkdir(parents=True)

        # Dynamic glossary_count test
        (res_dir / "TR" / "glossary_tr.json").write_text(
            json.dumps({"exact": {"Play": "Oyna", "Quit": "Çık"}, "terms": {"Hero": "Kahraman"}}, ensure_ascii=False),
            encoding="utf-8",
        )

        api = hub_app.HubAPI()
        api._game_dir = gw2_dir
        api._res_dir = res_dir

        # 1. Dynamic glossary_count
        st0 = api.get_status()
        assert st0["glossary_count"] == 3, f"Expected dynamic glossary_count=3, got {st0['glossary_count']}"

        # 2. Font Injector ON -> char_mode must be 'off' (full Turkish glyphs)
        res_on = api.set_font_injector(True)
        assert res_on["ok"]
        cfg_on = api._read_tr_config()
        assert cfg_on["font_injector"] is True
        assert cfg_on["char_mode"] == "off", f"Expected char_mode='off', got {cfg_on['char_mode']!r}"

        # 3. Font Injector OFF -> char_mode must be 'ascii_6'
        res_off = api.set_font_injector(False)
        assert res_off["ok"]
        cfg_off = api._read_tr_config()
        assert cfg_off["font_injector"] is False
        assert cfg_off["char_mode"] == "ascii_6", f"Expected char_mode='ascii_6', got {cfg_off['char_mode']!r}"

        # 4. Toggle back ON -> char_mode must return to 'off'
        api.set_font_injector(True)
        assert api._read_tr_config()["char_mode"] == "off"

        # 5. API key masking & preservation across save_settings
        api.save_settings({
            "font_injector": True,
            "keep_items_english": True,
            "backend": "gemini",
            "threads": 2,
            "api_key": "AIzaSySecretKey1234567890",
            "model_name": "gemini-2.5-flash",
            "author": "Tester",
            "show_keys": "off",
        })
        st_key = api.get_status()
        assert st_key["api_key"] == "", "Raw API key must not be exposed in get_status()"
        assert st_key["api_key_set"] is True
        assert "SecretKey" not in st_key["api_key_masked"]
        assert st_key["char_mode"] == "off"

        # Re-saving settings with blank api_key preserves existing key
        api.save_settings({
            "font_injector": True,
            "keep_items_english": False,
            "backend": "gemini",
            "threads": 4,
            "api_key": "",
            "model_name": "gemini-2.5-flash",
            "author": "Tester",
            "show_keys": "off",
        })
        assert api._read_tr_config()["api_key"] == "AIzaSySecretKey1234567890"

        # 6. GeminiTranslator: API key not in URL + model parameter respected
        gem = lt.GeminiTranslator("AIzaSySecretKey1234567890", "gemini-2.5-flash")
        assert "AIzaSySecretKey1234567890" not in gem.endpoint, "API key must not be in URL query string"
        assert "gemini-2.5-flash:generateContent" in gem.endpoint
        assert gem.target_lang == "Turkish"

        print("[PASS] 7. Hub Font Injector char_mode ('off'/'ascii_6'), dynamic glossary_count, masked API key & Gemini header")


def test_safe_install_and_version_consistency() -> None:
    import lt_module  # noqa: E402
    from version import VERSION  # noqa: E402

    # 1. Single VERSION source consistency
    file_ver = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert VERSION == file_ver
    assert lt_module.VERSION == VERSION
    assert hub_app.VERSION == VERSION
    assert f"v{VERSION}/" in lt.LANG.model

    # 2. PE DLL validation rejects HTML/garbage and accepts valid PE header
    assert not hub_app._validate_pe_dll(b"<html>404 Not Found</html>")
    assert not hub_app._validate_pe_dll(b"MZ" + b"\x00" * 100)  # too small
    valid_pe = bytearray(70_000)
    valid_pe[0:2] = b"MZ"
    valid_pe[0x3C:0x40] = (0x80).to_bytes(4, "little")
    valid_pe[0x80:0x84] = b"PE\x00\x00"
    assert hub_app._validate_pe_dll(bytes(valid_pe))

    # 3. settings.toml merge preserves existing user settings and creates .bak
    with tempfile.TemporaryDirectory() as tmp:
        settings_path = Path(tmp) / "settings.toml"
        settings_path.write_text(
            'active_module = { Windows = [1, 2, 3] }\n'
            'show_translated = false\n'
            'pause_refreshes = true\n'
            'custom_flag = 42\n',
            encoding="utf-8",
        )
        folder_bytes = list("local_translator_tr".encode("utf-8"))
        hub_app._merge_settings_toml(settings_path, folder_bytes)
        merged = settings_path.read_text(encoding="utf-8")
        assert f"active_module = {{ Windows = {folder_bytes} }}" in merged
        assert "show_translated = false" in merged
        assert "pause_refreshes = true" in merged
        assert "custom_flag = 42" in merged
        assert settings_path.with_name("settings.toml.bak").is_file()

    print("[PASS] 8. Single VERSION source, PE DLL validation, and safe settings.toml merge + backup")


def test_atlas_blob_integrity() -> None:
    import struct

    blob_path = ROOT / "font-injector" / "turkish_atlases.bin"
    if not blob_path.is_file():
        print("[SKIP] 9. Atlas blob integrity check (turkish_atlases.bin not present locally)")
        return
    data = blob_path.read_bytes()
    assert len(data) > 4
    (count,) = struct.unpack_from("<I", data, 0)
    assert count == 156, f"Expected 156 atlas entries, got {count}"
    offset = 4
    seen_ids: set[int] = set()
    for _ in range(count):
        assert offset + 8 <= len(data)
        file_id, length = struct.unpack_from("<II", data, offset)
        offset += 8
        assert length > 0 and offset + length <= len(data)
        seen_ids.add(file_id)
        offset += length
    assert offset == len(data), f"Trailing bytes in atlas blob: {len(data) - offset}"
    assert len(seen_ids) == 53, f"Expected 53 unique atlas fileIds, got {len(seen_ids)}"
    print(f"[PASS] 9. Atlas blob integrity ({count} entries / {len(seen_ids)} unique fileIds, {len(data):,} bytes consumed cleanly)")


def test_hub_update_checker() -> None:
    from unittest.mock import patch as mock_patch

    assert hub_app._parse_semver("v0.13.0") > hub_app._parse_semver("0.12.0")
    assert hub_app._parse_semver("v0.12.0-TR") == hub_app._parse_semver("0.12.0")
    assert hub_app._parse_semver("1.0.0") > hub_app._parse_semver("0.99.9")

    class _FakeResp:
        def __init__(self, payload: dict) -> None:
            self._raw = json.dumps(payload).encode("utf-8")

        def read(self) -> bytes:
            return self._raw

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    api = hub_app.HubAPI()

    # 1. Newer release available (mock manifest 404 -> fallback to GitHub Releases API)
    newer_payload = {
        "tag_name": "v9.9.9",
        "name": "GW2-TR v9.9.9",
        "html_url": "https://github.com/Euphrates6/gw2-turkish-localization/releases/tag/v9.9.9",
        "assets": [
            {"name": "GW2_TR_Hub.exe", "browser_download_url": "https://example.com/GW2_TR_Hub.exe"},
        ],
    }
    with mock_patch.object(hub_app.manifest_mod, "fetch_manifest", side_effect=OSError("404")):
        with mock_patch("urllib.request.urlopen", return_value=_FakeResp(newer_payload)):
            res = api.check_for_updates()
            assert res["ok"] is True
            assert res["update_available"] is True
            assert res["latest_version"] == "9.9.9"
            assert res["download_url"] == "https://example.com/GW2_TR_Hub.exe"

        # 2. Same version -> no update
        same_payload = {"tag_name": f"v{hub_app.VERSION}", "html_url": "https://example.com/rel", "assets": []}
        with mock_patch("urllib.request.urlopen", return_value=_FakeResp(same_payload)):
            res_same = api.check_for_updates()
            assert res_same["ok"] is True
            assert res_same["update_available"] is False

        # 3. Network failure -> graceful fallback
        with mock_patch("urllib.request.urlopen", side_effect=OSError("offline")):
            res_err = api.check_for_updates()
            assert res_err["ok"] is False
            assert res_err["update_available"] is False

    print("[PASS] 10. Hub GitHub Releases update checker (newer, up-to-date, offline fallback)")


def test_process_guard_glossary_preserve_and_perm_error() -> None:
    from unittest.mock import patch as mock_patch
    import process_guard  # noqa: E402

    # 11. Process guard blocks when GW2 or Local_Translator_TR is running, allows unrelated processes
    assert process_guard.blocking_processes({"notepad.exe", "explorer.exe"}) == []
    assert process_guard.blocking_processes({"Gw2-64.exe", "chrome.exe"}) == ["gw2-64.exe"]
    assert process_guard.blocking_processes({"Local_Translator_TR.exe", "GW2.EXE"}) == [
        "gw2.exe",
        "local_translator_tr.exe",
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        gw2_dir = tmp_path / "gw2"
        res_dir = tmp_path / "res"
        (gw2_dir / "addons" / "text_translator" / "modules" / "local_translator_tr" / "TR").mkdir(parents=True)
        (gw2_dir / "Gw2-64.exe").write_bytes(b"MZ")
        (res_dir / "TR").mkdir(parents=True)
        (res_dir / "assets" / "addons").mkdir(parents=True)
        (res_dir / "TR" / "glossary_tr.json").write_text('{"exact": {"Default": "Varsayilan"}, "terms": {}}', encoding="utf-8")
        (res_dir / "assets" / "addons" / "text_translator.dll").write_bytes(b"NEW_DLL_CONTENT")

        api = hub_app.HubAPI()
        api._game_dir = gw2_dir
        api._res_dir = res_dir

        # Blocked when Gw2-64.exe is running
        with mock_patch.object(process_guard, "running_process_names", return_value={"gw2-64.exe"}):
            res_blocked = api.install_all()
            assert res_blocked["ok"] is False
            assert "gw2-64.exe" in res_blocked["blocking_processes"]
            res_nx_blocked = api.install_nexus()
            assert res_nx_blocked["ok"] is False
            assert "gw2-64.exe" in res_nx_blocked["blocking_processes"]

        # 12. User's existing glossary_tr.json is preserved across install_all
        user_glossary = gw2_dir / "addons" / "text_translator" / "modules" / "local_translator_tr" / "TR" / "glossary_tr.json"
        custom_content = '{"exact": {"Custom": "Ozel"}, "terms": {}}'
        user_glossary.write_text(custom_content, encoding="utf-8")

        with mock_patch.object(process_guard, "running_process_names", return_value={"explorer.exe"}):
            res_ok = api.install_all()
            assert res_ok["ok"] is True
            assert user_glossary.read_text(encoding="utf-8") == custom_content

        # 13. PermissionError on locked DLL must fail install_all (ok == False)
        with mock_patch.object(process_guard, "running_process_names", return_value=set()):
            with mock_patch.object(hub_app, "_safe_copy_with_backup", side_effect=PermissionError("locked")):
                res_perm = api.install_all()
                assert res_perm["ok"] is False
                assert len(res_perm["errors"]) >= 1

    print("[PASS] 11-13. Process guard blocking, user glossary preservation, and PermissionError failure handling")


def test_manifest_state_and_incremental_plan() -> None:
    import zipfile
    import manifest as manifest_mod  # noqa: E402
    import state as state_mod  # noqa: E402
    sys.path.insert(0, str(ROOT / "tools"))
    import build_manifest as bm  # noqa: E402

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        assets_dir = tmp_path / "release_assets"
        game_dir = tmp_path / "gw2"
        state_dir = tmp_path / "appdata"
        assets_dir.mkdir()
        game_dir.mkdir()

        # Create sample release assets including a zip model archive
        (assets_dir / "d3d11.dll").write_bytes(b"MZ" + b"N" * 100)
        (assets_dir / "text_translator.dll").write_bytes(b"MZ" + b"T" * 120)
        (assets_dir / "turkish_font.dll").write_bytes(b"MZ" + b"F" * 140)
        with zipfile.ZipFile(assets_dir / "opus-mt-en-tr-ct2.zip", "w") as zf:
            zf.writestr("model.bin", b"MODEL_BYTES_V1")
            zf.writestr("source.spm", b"SPM_BYTES_V1")

        # 1. Build & validate manifest via tools/build_manifest.py
        raw_manifest = bm.build_manifest(assets_dir, version="0.13.1", allow_partial=True)
        m = manifest_mod.validate_schema(raw_manifest)
        assert m.version == "0.13.1"
        assert len(m.components) == 4
        assert [c.id for c in m.components] == [
            "nexus",
            "model.opus_mt_tr",
            "addon.text_translator",
            "addon.font_injector",
        ]

        # 1b. build_manifest must fail-fast when required assets are missing (without allow_partial)
        try:
            bm.build_manifest(assets_dir, version="0.13.1", allow_partial=False)
            raise AssertionError("Expected FileNotFoundError for missing Local_Translator_TR.exe")
        except FileNotFoundError:
            pass

        # 2. Path traversal in file path AND component id AND untrusted base_url must be rejected
        bad_manifest = json.loads(json.dumps(raw_manifest))
        bad_manifest["components"]["addon.text_translator"]["files"][0]["path"] = "../../evil.dll"
        try:
            manifest_mod.validate_schema(bad_manifest)
            raise AssertionError("Expected path traversal rejection")
        except ValueError:
            pass

        bad_comp_id = json.loads(json.dumps(raw_manifest))
        bad_comp_id["components"]["../../../Documents"] = bad_comp_id["components"].pop("nexus")
        try:
            manifest_mod.validate_schema(bad_comp_id)
            raise AssertionError("Expected component id traversal rejection")
        except ValueError:
            pass

        bad_url = json.loads(json.dumps(raw_manifest))
        bad_url["base_url"] = "https://evil.example.com/releases/"
        try:
            manifest_mod.validate_schema(bad_url)
            raise AssertionError("Expected untrusted base_url rejection")
        except ValueError:
            pass

        # 3. Fresh install plan downloads all 4 enabled components
        plan_fresh = manifest_mod.plan_update(m, game_dir, local_state={}, toggles={"font_injector": True})
        assert len(plan_fresh.download) == 4
        assert plan_fresh.total_bytes > 0

        # 4. Simulate installed files: Nexus present, model unchanged, font_injector toggled OFF
        (game_dir / "d3d11.dll").write_bytes(b"USER_CUSTOM_NEXUS")
        mod_dir = game_dir / "addons" / "text_translator" / "modules" / "local_translator_tr"
        (mod_dir / "TR" / "model").mkdir(parents=True)
        (mod_dir / "TR" / "model" / "model.bin").write_bytes(b"MODEL_BYTES_V1")
        (mod_dir / "TR" / "model" / "source.spm").write_bytes(b"SPM_BYTES_V1")
        (game_dir / "addons" / "text_translator.dll").write_bytes(b"OLD_TT_DLL")

        st = state_mod.InstallState(state_dir)
        st.save({
            "version": "0.12.0",
            "files": {
                "addons/text_translator/modules/local_translator_tr/tr/model/model.bin": bm.sha256_bytes(b"MODEL_BYTES_V1"),
                "addons/text_translator/modules/local_translator_tr/tr/model/source.spm": bm.sha256_bytes(b"SPM_BYTES_V1"),
                "addons/text_translator.dll": bm.sha256_bytes(b"OLD_TT_DLL"),
            },
        })
        loaded_state = st.load()
        assert loaded_state["version"] == "0.12.0"

        # Incremental plan: skips Nexus (if_missing), skips unchanged model, skips disabled font_injector, downloads ONLY text_translator.dll!
        plan_inc = manifest_mod.plan_update(m, game_dir, local_state=loaded_state, toggles={"font_injector": False})
        assert [item.component.id for item in plan_inc.download] == ["addon.text_translator"]
        skip_reasons = {comp.id: reason for comp, _, reason in plan_inc.skip}
        assert skip_reasons["nexus"] == "already_present"
        assert skip_reasons["model.opus_mt_tr"] == "up_to_date"
        assert skip_reasons["addon.font_injector"] == "disabled"

        # 5. Journal lifecycle
        st.write_journal({"version": "0.13.0", "step": "apply"})
        assert st.pending_journal() is not None
        st.commit_journal()
        assert st.pending_journal() is None

    print("[PASS] 14. Manifest schema, path traversal guard, InstallState journal, and incremental update planner")


def test_downloader_zip_security_and_atomic_rollback() -> None:
    import zipfile
    from unittest.mock import patch as mock_patch
    import downloader as dl_mod  # noqa: E402
    import applier as app_mod  # noqa: E402
    import manifest as manifest_mod  # noqa: E402
    import state as state_mod  # noqa: E402

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        dl_dir = tmp_path / "downloads"
        ext_dir = tmp_path / "extract"
        game_dir = tmp_path / "gw2"
        state_dir = tmp_path / "state"
        game_dir.mkdir()

        # 1. Zip path traversal must be blocked
        evil_zip = tmp_path / "evil.zip"
        with zipfile.ZipFile(evil_zip, "w") as zf:
            zf.writestr("../escape.txt", b"EVIL")
        try:
            dl_mod.extract_zip_safe(evil_zip, ext_dir)
            raise AssertionError("Expected zip path traversal rejection")
        except dl_mod.DownloadError:
            pass

        # 1b. Undeclared member in ZIP must be rejected when expected_members is specified
        extra_zip = tmp_path / "extra.zip"
        with zipfile.ZipFile(extra_zip, "w") as zf:
            zf.writestr("allowed.bin", b"OK")
            zf.writestr("sneaky.dll", b"UNDECLARED")
        import hashlib
        ok_member = manifest_mod.ArchiveMember(name="allowed.bin", sha256=hashlib.sha256(b"OK").hexdigest(), size=2)
        try:
            dl_mod.extract_zip_safe(extra_zip, ext_dir, expected_members=(ok_member,))
            raise AssertionError("Expected undeclared zip member rejection")
        except dl_mod.DownloadError:
            pass

        # 2. Verified download + content-addressed dedupe
        valid_pe = bytearray(20_000)
        valid_pe[0:2] = b"MZ"
        valid_pe[0x3C:0x40] = (0x80).to_bytes(4, "little")
        valid_pe[0x80:0x84] = b"PE\x00\x00"
        pe_bytes = bytes(valid_pe)
        pe_sha = hashlib.sha256(pe_bytes).hexdigest()

        class _ChunkResp:
            status = 200
            def __init__(self, data: bytes) -> None:
                self._buf = data
                self._pos = 0
            def read(self, n: int = -1) -> bytes:
                if self._pos >= len(self._buf):
                    return b""
                chunk = self._buf[self._pos:self._pos + n]
                self._pos += len(chunk)
                return chunk
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False

        with mock_patch("urllib.request.urlopen", return_value=_ChunkResp(pe_bytes)) as m_open:
            p1 = dl_mod.download_verified("https://example.com/a.dll", pe_sha, len(pe_bytes), dl_dir, validate="pe")
            assert p1.is_file()
            assert m_open.call_count == 1
            # Second call reuses verified cached file without hitting network
            p2 = dl_mod.download_verified("https://example.com/a.dll", pe_sha, len(pe_bytes), dl_dir, validate="pe")
            assert p2 == p1
            assert m_open.call_count == 1

        # 3. Atomic apply + automatic rollback when a later component fails
        existing_dll = game_dir / "addons" / "text_translator.dll"
        existing_dll.parent.mkdir(parents=True)
        existing_dll.write_bytes(b"ORIGINAL_V1_DLL")

        raw_m = {
            "schema_version": 1,
            "version": "0.13.1",
            "base_url": manifest_mod.ALLOWED_BASE_PREFIX + "v0.13.1/",
            "install": {"targets": {"game": "{game_dir}"}},
            "components": {
                "c1": {
                    "label": "First",
                    "target": "game",
                    "order": 1,
                    "files": [{"path": "addons/text_translator.dll", "asset": "a.dll", "sha256": pe_sha, "size": len(pe_bytes)}],
                },
                "c2": {
                    "label": "Missing Staged",
                    "target": "game",
                    "order": 2,
                    "files": [{"path": "addons/turkish_font.dll", "asset": "b.dll", "sha256": "0" * 64, "size": 100}],
                },
            },
        }
        m = manifest_mod.validate_schema(raw_m)
        plan = manifest_mod.plan_update(m, game_dir)
        st = state_mod.InstallState(state_dir)
        try:
            # c1 succeeds, c2 is missing from staged_assets -> must roll back c1!
            app_mod.apply_plan(plan, {pe_sha: p1}, game_dir, st)
            raise AssertionError("Expected ApplyError and rollback")
        except app_mod.ApplyError:
            pass
        assert existing_dll.read_bytes() == b"ORIGINAL_V1_DLL", "Rollback must restore original DLL!"

        # 4. install_from_manifest must write module.toml, settings.toml, and preserve/create glossary_tr.json
        res_dir = tmp_path / "res"
        (res_dir / "TR").mkdir(parents=True)
        (res_dir / "TR" / "glossary_tr.json").write_text('{"exact": {"Play": "Oyna"}, "terms": {}}', encoding="utf-8")
        api = hub_app.HubAPI()
        api._game_dir = game_dir
        api._res_dir = res_dir
        single_m = manifest_mod.validate_schema({
            "schema_version": 1,
            "version": "0.13.1",
            "base_url": manifest_mod.ALLOWED_BASE_PREFIX + "v0.13.1/",
            "install": {"targets": {"game": "{game_dir}"}},
            "components": {
                "c1": {
                    "label": "First",
                    "target": "game",
                    "order": 1,
                    "files": [{"path": "addons/text_translator.dll", "asset": "a.dll", "sha256": pe_sha, "size": len(pe_bytes)}],
                },
            },
        })
        with mock_patch.object(hub_app.process_guard, "blocking_processes", return_value=[]):
            with mock_patch.object(hub_app.manifest_mod, "fetch_manifest", return_value=single_m):
                with mock_patch.object(hub_app.downloader_mod, "download_verified", return_value=p1):
                    res_m = api.install_from_manifest(state_root=tmp_path / "mstate")
                    assert res_m["ok"] is True
        mod_dir = game_dir / "addons" / "text_translator" / "modules" / "local_translator_tr"
        assert (mod_dir / "module.toml").is_file(), "install_from_manifest must create module.toml"
        assert 'command = "Local_Translator_TR.exe"' in (mod_dir / "module.toml").read_text(encoding="utf-8")
        assert (mod_dir / "TR" / "glossary_tr.json").is_file()

    print("[PASS] 15. Verified downloader (dedupe + PE), zip traversal block, and atomic applier rollback")


def test_fresh_config_empty_patch_guard_and_corrupt_json_backup() -> None:
    # 1. Shipped TR/config.json must default to char_mode='off' with font_injector=True
    shipped_cfg = json.loads((ROOT / "TR" / "config.json").read_text(encoding="utf-8-sig"))
    assert shipped_cfg["font_injector"] is True
    assert shipped_cfg["char_mode"] == "off", f"Expected shipped char_mode='off', got {shipped_cfg['char_mode']!r}"

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        # 2. Empty patch index must NOT wipe existing local patches
        p = CachePatch(tmp_path / "patch_tr.db", "tr", 1)
        p.writer.execute("INSERT INTO patch (key, kind, text, src_hash, piece, version) VALUES (42, 0, 'Merhaba', 1, 0, 1)")
        p.writer.commit()
        res = p.update_pieces({"format": 1, "version": 1, "glossary": "", "width": 20000, "pieces": {}}, {}, [], "abc")
        assert res is None
        cnt = p.writer.execute("SELECT COUNT(*) FROM patch").fetchone()[0]
        assert cnt == 1, f"Empty patch index wiped local patch rows! (count={cnt})"
        p.close()

        # 3. Corrupt AddonConfig.json must be backed up to .corrupt.bak before rewrite
        gw2_dir = tmp_path / "gw2"
        nexus_dir = gw2_dir / "addons" / "Nexus"
        nexus_dir.mkdir(parents=True)
        (gw2_dir / "Gw2-64.exe").write_bytes(b"MZ")
        addon_cfg = nexus_dir / "AddonConfig.json"
        addon_cfg.write_text("{corrupt json", encoding="utf-8")
        api = hub_app.HubAPI()
        api._game_dir = gw2_dir
        api._update_addon_config(12345, "TestAddon", True)
        assert (nexus_dir / "AddonConfig.json.corrupt.bak").is_file()

    print("[PASS] 16. Fresh TR/config.json ('off'), empty patch index guard, and corrupt Nexus JSON backup")


def test_settings_toml_table_merge_and_addon_reenable() -> None:
    try:
        import tomllib
    except ImportError:
        tomllib = None

    folder_bytes = list("local_translator_tr".encode("utf-8"))

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        # 1. Text Translator writes [active_module] table format -> merge must NOT create duplicate key
        table_toml = tmp_path / "settings_table.toml"
        table_toml.write_text(
            "show_translated = true\n"
            "pause_refreshes = false\n"
            "pause_translations = false\n\n"
            "[active_module]\n"
            "Windows = [1, 2, 3]\n\n"
            "[refresh_debounce]\n"
            "secs = 0\n"
            "nanos = 500000000\n",
            encoding="utf-8",
        )
        hub_app._merge_settings_toml(table_toml, folder_bytes)
        out1 = table_toml.read_text(encoding="utf-8")
        assert "[active_module]" not in out1, f"Stale [active_module] table remained:\n{out1}"
        assert f"active_module = {{ Windows = {folder_bytes} }}" in out1
        assert "[refresh_debounce]" in out1
        if tomllib is not None:
            parsed1 = tomllib.loads(out1)
            assert parsed1["active_module"] == {"Windows": folder_bytes}
            assert parsed1["show_translated"] is True
            assert parsed1["refresh_debounce"] == {"secs": 0, "nanos": 500000000}

        # 2. Already-corrupted settings.toml (both scalar + [active_module] table) self-heals on update
        dup_toml = tmp_path / "settings_dup.toml"
        dup_toml.write_text(
            f"active_module = {{ Windows = {folder_bytes} }}\n"
            "show_translated = true\n\n"
            "[refresh_debounce]\n"
            "secs = 0\n"
            "nanos = 500000000\n\n"
            "[active_module]\n"
            "Windows = [108, 111, 99]\n",
            encoding="utf-8",
        )
        hub_app._merge_settings_toml(dup_toml, folder_bytes)
        out2 = dup_toml.read_text(encoding="utf-8")
        assert "[active_module]" not in out2
        assert out2.count("active_module") == 1
        if tomllib is not None:
            parsed2 = tomllib.loads(out2)
            assert parsed2["active_module"] == {"Windows": folder_bytes}
            assert parsed2["refresh_debounce"]["nanos"] == 500000000

        # 3. Unparseable settings.toml backs up to .corrupt.bak and writes clean defaults (Python 3.11+)
        if tomllib is not None:
            bad_toml = tmp_path / "settings_bad.toml"
            bad_toml.write_text("show_translated = [unterminated\n", encoding="utf-8")
            hub_app._merge_settings_toml(bad_toml, folder_bytes)
            assert bad_toml.with_name("settings_bad.toml.corrupt.bak").is_file()
            parsed3 = tomllib.loads(bad_toml.read_text(encoding="utf-8"))
            assert parsed3["active_module"] == {"Windows": folder_bytes}
            assert parsed3["show_translated"] is True

        # 4. _update_addon_config clears IsDisabledUntilUpdate and IsPermanentlyDisabled when re-enabling
        gw2_dir = tmp_path / "gw2"
        nexus_dir = gw2_dir / "addons" / "Nexus"
        nexus_dir.mkdir(parents=True)
        (gw2_dir / "Gw2-64.exe").write_bytes(b"MZ")
        addon_cfg = nexus_dir / "AddonConfig.json"
        addon_cfg.write_text(
            json.dumps([{
                "AllowUpdates": True,
                "IsDisabledUntilUpdate": True,
                "IsLoaded": False,
                "IsPermanentlyDisabled": True,
                "Name": "Text Translator",
                "Signature": hub_app.NEXUS_SIG_TEXT_TRANSLATOR,
            }]),
            encoding="utf-8",
        )
        api = hub_app.HubAPI()
        api._game_dir = gw2_dir
        api._update_addon_config(hub_app.NEXUS_SIG_TEXT_TRANSLATOR, "Text Translator", True)
        updated = json.loads(addon_cfg.read_text(encoding="utf-8"))
        assert updated[0]["IsLoaded"] is True
        assert updated[0]["IsDisabledUntilUpdate"] is False
        assert updated[0]["IsPermanentlyDisabled"] is False

    print("[PASS] 17. settings.toml [active_module] table merge / duplicate self-heal & AddonConfig flag reset")


def test_legacy_proxy_ownership() -> None:
    import hashlib
    import tempfile
    from unittest.mock import patch

    from hub import app as hub_app

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        state = hub_app.state_mod.InstallState(root / "state")
        proxy = root / "version.dll"
        proxy.write_bytes(b"another mod")
        assert not hub_app._remove_owned_legacy_proxy(root, state)
        assert proxy.read_bytes() == b"another mod"

        owned = b"previous GW2-TR proxy"
        digest = hashlib.sha256(owned).hexdigest()
        state.save({"files": {"version.dll": digest}})
        assert not hub_app._remove_owned_legacy_proxy(root, state)
        assert proxy.read_bytes() == b"another mod"
        assert "version.dll" not in state.load()["files"]

        state.save({"files": {"version.dll": digest}})
        proxy.write_bytes(owned)
        assert hub_app._remove_owned_legacy_proxy(root, state)
        assert not proxy.exists()
        assert "version.dll" not in state.load()["files"]

        proxy.write_bytes(owned)
        with patch.object(hub_app, "_LEGACY_PROXY_SHA256", digest):
            assert hub_app._remove_owned_legacy_proxy(root, state)
        assert not proxy.exists()
    print("[PASS] 18. Legacy proxy cleanup preserves third-party DLLs and removes verified GW2-TR proxies")


def test_placeholder_retry_and_partial_english_purge() -> None:
    line_315900 = "Mordremoth has already claimed too many victims. Do you think the Pale Tree will recover?"

    class MockTranslator:
        def translate(self, batch: list[str]) -> list[str]:
            out = []
            for s in batch:
                if "QZ00QZ" in s and "victims" in s:
                    # Simulate OPUS-MT corrupting QZ00QZ -> QZOQZ on first pass
                    out.append(s.replace("QZ00QZ", "QZOQZ"))
                elif "QZ10QZ" in s and "victims" in s:
                    out.append("QZ10QZ çoktan fazlasıyla can aldı.")
                elif "QZ00QZ" in s and "recover" in s:
                    out.append("Sence QZ00QZ iyileşecek mi?")
                else:
                    out.append(s)
            return out

    g = lt.Glossary()
    g.terms = [("Mordremoth", "Mordremoth"), ("Pale Tree", "Pale Tree")]
    eng = lt.Engine(MockTranslator(), g)
    eng.char_mode = "off"

    # 1. _protect uses zero-padded QZ00QZ
    prot, restore = eng._protect("Mordremoth has already claimed too many victims.")
    assert prot.startswith("QZ00QZ "), f"Expected QZ00QZ prefix, got {prot!r}"
    assert restore == {"QZ00QZ": "Mordremoth"}

    # 2. Corrupted QZ00QZ -> QZOQZ triggers single retry with QZ10QZ and translates both sentences
    res = eng._translate_lines([line_315900])
    assert res[line_315900] == "Mordremoth çoktan fazlasıyla can aldı. Sence Pale Tree iyileşecek mi?", res

    # 3. _partial_english catches old poisoned 315900 row, ignores valid translations & recipes
    poisoned = "Mordremoth has already claimed too many victims. Sence Pale Tree iyileşecek mi?"
    assert eng._partial_english(line_315900, poisoned) is True
    assert eng._partial_english(line_315900, res[line_315900]) is False
    assert eng._partial_english("Recipe: Superior Sigil of Force", "Tarif: Superior Sigil of Force") is False

    # 4. Persistent placeholder failure & duplicate token do not poison results/cache
    class AlwaysCorruptTranslator:
        def translate(self, batch: list[str]) -> list[str]:
            return [s.replace("QZ00QZ", "QZOQZ").replace("QZ10QZ", "QZ10QZ QZ10QZ") for s in batch]

    eng2 = lt.Engine(AlwaysCorruptTranslator(), g)
    assert line_315900 not in eng2._translate_lines([line_315900])

    # 5. Dispatcher sends Channel.cancel (KIND_CANCEL=1) for given_up lines instead of KIND_TEXT English fallback
    import lt_module
    sent_frames = []

    class DummyChannel:
        def send(self, msgs):
            sent_frames.extend(msgs)

    eng2.given_up.add(line_315900)
    from types import SimpleNamespace
    disp = lt_module.Dispatcher(eng2, SimpleNamespace(show_keys=None, char_mode="off", withdraw=lambda *a: None, ids_ok=lambda *a: None), None, DummyChannel())
    out_rows = []
    assert disp._try(315900, 999, line_315900, out_rows) is False
    disp._send(out_rows)
    assert len(sent_frames) == 1 and sent_frames[0][0] == lt_module.KIND_CANCEL

    # 6. sync_glossary keeps protect < 11 and JSONL intact when SQLite purge fails (database is locked), then purges on retry
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        gl_path = tmp_path / "glossary_tr.json"
        gl_path.write_text('{"exact": {}, "terms": {"Mordremoth": "Mordremoth", "Pale Tree": "Pale Tree"}}', encoding="utf-8")
        cache_path = tmp_path / "cache_tr.jsonl"
        snap_path = tmp_path / "cache_tr.glossary.json"
        single_en = "Speak with the scout right now."
        kept_item = "Superior Sigil of Force"
        cache_path.write_text(
            "\n".join([
                json.dumps({"s": line_315900, "t": poisoned}),
                json.dumps({"s": single_en, "t": single_en}),
                json.dumps({"s": kept_item, "t": kept_item}),
            ]) + "\n",
            encoding="utf-8",
        )
        snap_path.write_text(
            json.dumps({"terms": {"Mordremoth": "Mordremoth", "Pale Tree": "Pale Tree"}, "exact": {}, "protect": 10, "char_mode": "smart"}),
            encoding="utf-8",
        )

        class LockableEngine(lt.Engine):
            def __init__(self, *a, locked: bool = True, **kw):
                self.locked = locked
                self.purged_db = set()
                self.purged_lines = set()
                super().__init__(*a, **kw)

            def _purge_addon_db(self, texts: set[str]) -> bool:
                if self.locked:
                    return False
                self.purged_db.update(texts)
                return True

            def _purge_addon_lines(self, lines: set[str]) -> bool:
                if self.locked:
                    return False
                self.purged_lines.update(lines)
                return True

        g_sync = lt.Glossary()
        g_sync.load_file(gl_path)
        e_lock = LockableEngine(MockTranslator(), g_sync, cache_path=cache_path, locked=True)
        assert json.loads(snap_path.read_text(encoding="utf-8"))["protect"] == 10
        assert line_315900 in cache_path.read_text(encoding="utf-8")

        e_unlock = LockableEngine(MockTranslator(), g_sync, cache_path=cache_path, locked=False)
        assert json.loads(snap_path.read_text(encoding="utf-8"))["protect"] == lt.PROTECT_VERSION
        assert poisoned in e_unlock.purged_db
        assert single_en in e_unlock.purged_lines
        assert kept_item not in e_unlock.purged_lines
        assert kept_item in cache_path.read_text(encoding="utf-8")
        assert line_315900 not in cache_path.read_text(encoding="utf-8")

    print("[PASS] 19. Placeholder QZ00QZ/retry, Channel.cancel, SQLite lock-safe purge (315900 regression)")


def test_dialogue_refresh_manifest_required_and_uninstall() -> None:
    import hashlib
    import zipfile
    from unittest.mock import patch as mock_patch
    import manifest as manifest_mod
    import state as state_mod
    import applier as app_mod

    tools_dir = ROOT / "tools"
    if str(tools_dir) not in sys.path:
        sys.path.insert(0, str(tools_dir))
    import build_manifest as bm
    import verify_release as vr

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        gw2_dir = tmp_path / "gw2"
        addons_dir = gw2_dir / "addons"
        nexus_dir = addons_dir / "Nexus"
        nexus_dir.mkdir(parents=True)
        (gw2_dir / "Gw2-64.exe").write_bytes(b"MZ")
        dr_dll = addons_dir / "dialogue_refresh.dll"
        dr_dll.write_bytes(b"MZ\x90\x00")
        (addons_dir / "text_translator.dll").write_bytes(b"MZ\x90\x00")
        (addons_dir / "turkish_font.dll").write_bytes(b"MZ\x90\x00")

        # User data and sibling module that MUST survive uninstall
        mod_dir = addons_dir / "text_translator" / "modules" / "local_translator_tr"
        tr_dir = mod_dir / "TR"
        model_dir = tr_dir / "model"
        model_dir.mkdir(parents=True)
        (mod_dir / "Local_Translator_TR.exe").write_bytes(b"MZ")
        (mod_dir / "module.toml").write_text('name = "Local Translator TR"\n', encoding="utf-8")
        (model_dir / "model.bin").write_bytes(b"MODEL")
        (mod_dir / "cache.db").write_bytes(b"USER_CACHE")
        (tr_dir / "glossary_tr.json").write_text('{"exact": {"Custom": "Özel"}, "terms": {}}', encoding="utf-8")
        (tr_dir / "config.json").write_text('{"api_key": "secret"}', encoding="utf-8")
        sibling_dir = addons_dir / "text_translator" / "modules" / "other_lang"
        sibling_dir.mkdir(parents=True)

        cfg_path = nexus_dir / "AddonConfig.json"
        cfg_path.write_text(
            json.dumps([
                {"Name": "GW2 TR Dialogue Refresh", "Signature": hub_app.NEXUS_SIG_DIALOGUE_REFRESH, "IsLoaded": False, "IsPermanentlyDisabled": True},
                {"Name": "ArcDPS", "Signature": -617263, "IsLoaded": True},
            ]),
            encoding="utf-8",
        )

        # 1. dialogue_refresh is required (always enabled without toggle)
        valid_pe = bytearray(20_000)
        valid_pe[0:2] = b"MZ"
        valid_pe[0x3C:0x40] = (0x80).to_bytes(4, "little")
        valid_pe[0x80:0x84] = b"PE\x00\x00"
        pe_bytes = bytes(valid_pe)
        pe_sha = hashlib.sha256(pe_bytes).hexdigest()
        m = manifest_mod.validate_schema({
            "schema_version": 1,
            "version": "0.13.7",
            "base_url": f"https://github.com/{lt.GITHUB_REPO}/releases/download/v0.13.7/",
            "components": {
                "addon.dialogue_refresh": {
                    "label": "NPC Diyalog Yenileme",
                    "target": "game",
                    "order": 32,
                    "required": True,
                    "files": [{"path": "addons/dialogue_refresh.dll", "asset": "dialogue_refresh.dll", "sha256": pe_sha, "size": len(pe_bytes)}],
                }
            },
        })
        plan_default = manifest_mod.plan_update(m, gw2_dir, local_state={}, toggles={})
        assert len(plan_default.download) == 1
        assert plan_default.download[0].component.id == "addon.dialogue_refresh"

        # 1b. verify_disk_hash=True detects corrupted DLL on disk even when InstallState matches
        mstate_root = tmp_path / "mstate"
        st = state_mod.InstallState(mstate_root)
        st.save({"version": "0.13.7", "files": {"addons/dialogue_refresh.dll": pe_sha}})
        plan_repair = manifest_mod.plan_update(m, gw2_dir, local_state=st.load(), toggles={}, verify_disk_hash=True)
        assert len(plan_repair.download) == 1 and plan_repair.download[0].reason == "hash_mismatch"

        # 1c. respect_permanent_disable=True preserves Nexus IsPermanentlyDisabled on dialogue_refresh
        staged_pe = tmp_path / "dr_good.dll"
        staged_pe.write_bytes(pe_bytes)
        with mock_patch.object(hub_app.process_guard, "blocking_processes", return_value=[]):
            with mock_patch.object(hub_app.manifest_mod, "fetch_manifest", return_value=m):
                with mock_patch.object(hub_app.downloader_mod, "download_verified", return_value=staged_pe):
                    res_up = hub_app.HubAPI()
                    res_up._game_dir = gw2_dir
                    res_up._res_dir = tmp_path / "res_iso"
                    res_up.install_from_manifest(state_root=mstate_root)
        cfg_after_up = json.loads(cfg_path.read_text(encoding="utf-8"))
        dr_entry = next(x for x in cfg_after_up if x["Signature"] == hub_app.NEXUS_SIG_DIALOGUE_REFRESH)
        assert dr_entry["IsPermanentlyDisabled"] is True and dr_entry["IsLoaded"] is False

        # 1d. Rollback failure records rollback_failed journal and reports failure cleanly
        existing_dr = dr_dll.read_bytes()
        m_rb = manifest_mod.validate_schema({
            "schema_version": 1,
            "version": "0.13.7",
            "base_url": f"https://github.com/{lt.GITHUB_REPO}/releases/download/v0.13.7/",
            "components": {
                "c1": {"label": "C1", "target": "game", "order": 1, "files": [{"path": "addons/dialogue_refresh.dll", "asset": "a.dll", "sha256": pe_sha, "size": len(pe_bytes)}]},
                "c2": {"label": "C2", "target": "game", "order": 2, "files": [{"path": "addons/missing.dll", "asset": "b.dll", "sha256": "0" * 64, "size": 10}]},
            },
        })
        rb_state = state_mod.InstallState(tmp_path / "rbstate")
        with mock_patch.object(app_mod, "_rollback", return_value=["dialogue_refresh.dll: locked"]):
            try:
                app_mod.apply_plan(manifest_mod.plan_update(m_rb, gw2_dir), {pe_sha: staged_pe}, gw2_dir, rb_state)
                raise AssertionError("Expected ApplyError")
            except app_mod.ApplyError as exc:
                assert "geri alınamadı" in str(exc)
        assert rb_state.pending_journal()["status"] == "rollback_failed"
        dr_dll.write_bytes(existing_dr)

        # 2. uninstall_mod preserves user data + sibling text_translator.dll, and deletes tt_dll only when alone
        api = hub_app.HubAPI()
        api._game_dir = gw2_dir
        api._res_dir = tmp_path / "res_iso"
        res = api.uninstall_mod(remove_nexus=False)
        assert res["ok"] is True
        assert not dr_dll.exists()
        assert not (addons_dir / "turkish_font.dll").exists()
        assert not (mod_dir / "Local_Translator_TR.exe").exists()
        assert not model_dir.exists()
        assert (mod_dir / "cache.db").is_file()
        assert (tr_dir / "glossary_tr.json").is_file()
        assert (tr_dir / "config.json").is_file()
        assert (addons_dir / "text_translator.dll").is_file(), "text_translator.dll must remain when sibling module exists"
        sibling_dir.rmdir()
        res2 = api.uninstall_mod(remove_nexus=False)
        assert res2["ok"] is True
        assert not (addons_dir / "text_translator.dll").exists()
        remaining = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert len(remaining) == 1 and remaining[0]["Name"] == "ArcDPS"

        # 3. verify_release supports 6 components & Engine keep_items_english flip + runtime _partial_english check
        rel_dir = tmp_path / "rel6"
        rel_dir.mkdir()
        for name in ("d3d11.dll", "Local_Translator_TR.exe", "text_translator.dll", "turkish_font.dll", "dialogue_refresh.dll"):
            (rel_dir / name).write_bytes(pe_bytes)
        with zipfile.ZipFile(rel_dir / "opus-mt-en-tr-ct2.zip", "w") as zf:
            zf.writestr("model.bin", b"M")
        with zipfile.ZipFile(rel_dir / "GW2_TR_Hub.zip", "w") as zf:
            zf.writestr("GW2_TR_Hub/GW2_TR_Hub.exe", pe_bytes)
            zf.writestr("GW2_TR_Hub/_internal/VERSION", "0.13.7")
        m_raw = bm.build_manifest(rel_dir, "0.13.7")
        m_bytes = (json.dumps(m_raw, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        (rel_dir / "manifest.json").write_bytes(m_bytes)
        (rel_dir / "manifest.json.sha256").write_text(f"{bm.sha256_bytes(m_bytes)}  manifest.json\n", encoding="utf-8")
        vr.verify_release(rel_dir, "v0.13.7")
        vr.verify_release(rel_dir, "v0.13.7", reuse_only=True, reuse_font=True)

        class LeakTranslator:
            def translate(self, batch: list[str]) -> list[str]:
                return [s.replace("Look at", "Bak") if "QZ00QZ" in s else "Tarif: " + s for s in batch]

        g_rt = lt.Glossary()
        g_rt.terms = [("Superior Sigil of Force", "Superior Sigil of Force")]
        cache_p = tmp_path / "rt_cache.jsonl"
        eng_rt = lt.Engine(LeakTranslator(), g_rt, cache_path=cache_p, keep_items_english=True)
        # Multi-piece partial English leak rejected at runtime
        leak_line = "Mordremoth has already claimed too many victims. Look at the damage here."
        assert leak_line not in eng_rt._translate_plain([leak_line], allow_retry=False)
        # keep_items_english flip (True -> False) purges cached item row
        eng_rt.cache["Superior Sigil of Force"] = "Superior Sigil of Force"
        eng_rt._rewrite_cache()
        eng_rt2 = lt.Engine(LeakTranslator(), g_rt, cache_path=cache_p, keep_items_english=False)
        assert "Superior Sigil of Force" not in eng_rt2.cache

        # 4. Dispatcher routes short spoken dialogue into priority_queue ahead of background UI queue
        import lt_module
        from types import SimpleNamespace

        class DummyChannel2:
            def send(self, msgs):
                pass

        disp_q = lt_module.Dispatcher(
            eng_rt2,
            SimpleNamespace(show_keys=None, char_mode="off", withdraw=lambda *a: None, ids_ok=lambda *a: None),
            None,
            DummyChannel2(),
        )
        disp_q._enqueue("Heavy UI tooltip block without sentence ending")
        disp_q._enqueue("I saw a human and a norn. One of them could be entertaining.")
        assert len(eng_rt2.priority_queue) == 1
        assert "I saw a human" in eng_rt2.priority_queue[0]
        assert len(eng_rt2.queue) == 1

    print("[PASS] 20. Dialogue Refresh, safe uninstall, 6-comp verify_release & Engine resilience")


if __name__ == "__main__":
    test_turkish_only_and_case()
    test_font_injector_6_char_fallback()
    test_item_and_location_protection()
    test_cache_db_sync_and_editor()
    test_hub_keybind_and_config()
    test_stats_boons_and_conditions_protection()
    test_hub_font_injector_api_key_and_gemini()
    test_safe_install_and_version_consistency()
    test_atlas_blob_integrity()
    test_hub_update_checker()
    test_process_guard_glossary_preserve_and_perm_error()
    test_manifest_state_and_incremental_plan()
    test_downloader_zip_security_and_atomic_rollback()
    test_fresh_config_empty_patch_guard_and_corrupt_json_backup()
    test_settings_toml_table_merge_and_addon_reenable()
    test_legacy_proxy_ownership()
    test_placeholder_retry_and_partial_english_purge()
    test_dialogue_refresh_manifest_required_and_uninstall()
    print("\nALL 18 TEST SUITES (20 CHECKS) PASSED SUCCESSFULLY!")
