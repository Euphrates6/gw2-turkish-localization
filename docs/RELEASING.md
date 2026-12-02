# Release maintenance

## Package an incremental release

Set VERSION, run CI, and tag the source commit with the matching v-prefixed
version. Run **Release package** in GitHub Actions with that tag and the
previous published tag, or build locally via `build_all.py --release --reuse-from`.
`build_all.py --release --reuse-from <prev>` reuses unchanged third-party and
model binaries (`d3d11.dll`, `text_translator.dll`, `opus-mt-en-tr-ct2.zip`),
while rebuilding `Local_Translator_TR.exe`, `dialogue_refresh.dll`, and
`GW2_TR_Hub.zip` from source (pass `--reuse-font` to also keep `turkish_font.dll`
byte for byte). The verified package contains **nine files** (6 components:
`d3d11.dll`, `Local_Translator_TR.exe`, `opus-mt-en-tr-ct2.zip`,
`text_translator.dll`, `turkish_font.dll`, `dialogue_refresh.dll`, plus
`GW2_TR_Hub.zip`, `manifest.json`, and `manifest.json.sha256`).

Attach all nine files to the GitHub release for the same tag, then mark it
Latest. Users on a manifest-enabled Hub will receive the component update
through that release.

    python build_all.py --release --reuse-from path/to/previous-release --reuse-font
    python tools/verify_release.py release_v0.13.7 v0.13.7

## Rebuild the v0.13.4 font atlas

Use the decompressed Range 2 data from your own Gw2.dat for file IDs
439866, 439874, and 439882. Save them as 439866.bin, 439874.bin, and
439882.bin in one folder. On the archive used for v0.13.4, their MFT indices
were 30501, 30517, and 30542. Resolve the IDs again if the archive differs.
GlyphCore's gw2-dat-tool can extract those entries without writing to Gw2.dat.

    python tools/rebuild_turkish_atlases.py path/to/stock rebuilt-atlases.bin

The tool requires the v0.13.3 commit in local Git history. It applies the
recorded RLE glyphs to the three stock files and retains all other records
from the previous atlas. It checks the inputs and final output against the
release hashes. Composing glyphs for a different game archive requires an
updated recipe.

See [GlyphCore's archive tooling](https://github.com/nourlie/GlyphCore/tree/main/gw2-dat-tool).
