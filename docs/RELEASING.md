# Release maintenance

## Package an incremental release

Set VERSION, run CI, and tag the source commit with the matching v-prefixed
version. Run **Release package** in GitHub Actions with that tag and the
previous published tag. Use this workflow for releases that reuse the
translator executable, offline model, Nexus, and Text Translator binaries.
The workflow verifies the four previous assets, builds the Hub and font DLL,
and uploads the verified eight-file package as an Actions artifact. For a
Hub-only release, enable **reuse_font** to keep the previous font DLL byte
for byte. Add the matching release notes from this folder, and record the
hashes printed by the verification step.

Attach the eight files to the GitHub release for the same tag, then mark it
Latest. Users on a manifest-enabled Hub will receive the component update
through that release. For a manual build, use the same inputs.

    python build_all.py --release --reuse-from path/to/previous-release
    python tools/verify_release.py release_v0.13.5 v0.13.5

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
