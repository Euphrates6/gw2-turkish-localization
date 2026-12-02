"""Verify a release directory or its four reusable assets."""
from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

from build_manifest import manifest_mod, sha256_bytes, sha256_file

REUSED = {"d3d11.dll", "Local_Translator_TR.exe", "opus-mt-en-tr-ct2.zip", "text_translator.dll"}
STANDARD_5 = REUSED | {"turkish_font.dll"}
STANDARD_6 = STANDARD_5 | {"dialogue_refresh.dll"}


def verify_release(directory: Path, tag: str, reuse_only: bool = False, reuse_font: bool = False) -> None:
    raw = (directory / "manifest.json").read_bytes()
    checksum = (directory / "manifest.json.sha256").read_text(encoding="utf-8").split()
    if checksum != [sha256_bytes(raw), "manifest.json"]:
        raise ValueError("manifest.json checksum does not match")
    manifest = manifest_mod.parse_manifest_bytes(raw)
    expected_url = f"https://github.com/{manifest_mod.GITHUB_REPO}/releases/download/{tag}/"
    if tag != f"v{manifest.version}" or manifest.base_url != expected_url:
        raise ValueError(f"manifest does not describe {tag}")

    specs = {spec.asset: spec for comp in manifest.components for spec in comp.files}
    if reuse_only:
        if specs.keys() not in (STANDARD_5, STANDARD_6):
            raise ValueError("previous manifest does not list the five or six standard components")
        assets = STANDARD_5 if reuse_font else REUSED
    else:
        if specs.keys() != STANDARD_6:
            raise ValueError("manifest does not list the six standard components")
        assets = specs.keys()
    for name in sorted(assets):
        spec = specs[name]
        path = directory / name
        if path.stat().st_size != spec.size or sha256_file(path) != spec.sha256:
            raise ValueError(f"{name} does not match the manifest")
        print(f"{spec.sha256}  {name}")

    if not reuse_only:
        hub = directory / "GW2_TR_Hub.zip"
        with zipfile.ZipFile(hub) as archive:
            archive.getinfo("GW2_TR_Hub/GW2_TR_Hub.exe")
            version = archive.read("GW2_TR_Hub/_internal/VERSION").decode("utf-8").strip()
            if version != manifest.version or archive.testzip() is not None:
                raise ValueError("Hub ZIP version or integrity check failed")
        print(f"{sha256_file(hub)}  {hub.name}")
    print(f"{sha256_bytes(raw)}  manifest.json")
    print(f"{sha256_file(directory / 'manifest.json.sha256')}  manifest.json.sha256")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("tag")
    parser.add_argument("--reuse-only", action="store_true")
    parser.add_argument("--reuse-font", action="store_true")
    args = parser.parse_args()
    verify_release(args.directory, args.tag, args.reuse_only, args.reuse_font)
