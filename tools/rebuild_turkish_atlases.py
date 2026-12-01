"""Rebuild the v0.13.4 atlas from the v0.13.3 atlas and stock Range 2 files."""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECIPE = ROOT / "font-injector" / "atlas-recipe-v0.13.4.json"


def checked_sha256(data: bytes, expected: str, label: str) -> None:
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"{label} does not match the recipe SHA-256")


def glyph_records(data: bytes) -> list[bytes]:
    records = []
    pos = 0
    for codepoint in range(0x100, 0x180):
        start = pos
        try:
            _, width, height, rle = data[pos:pos + 4]
            pos += 4
            pixels_left = (width + 1) * (height + 1)
            if rle not in (0, 1, 255):
                raise ValueError("unknown RLE type")
            while pixels_left:
                run = 1
                literal = rle == 1
                value = data[pos] if literal else 0
                pos += int(literal)
                if value in (0, 255):
                    while True:
                        chunk = data[pos]
                        pos += 1
                        run += chunk
                        if chunk != 255:
                            break
                if run > pixels_left:
                    raise ValueError("RLE run overruns glyph")
                pixels_left -= run
        except (ValueError, IndexError) as exc:
            raise ValueError(f"invalid Range 2 record U+{codepoint:04X}") from exc
        records.append(data[start:pos])
    if pos != len(data):
        raise ValueError("trailing bytes after the 128 Range 2 records")
    return records


def rebuild(stock_dir: Path) -> bytes:
    recipe = json.loads(RECIPE.read_text(encoding="utf-8"))
    baseline = subprocess.check_output(
        ["git", "show", f"{recipe['baseline_commit']}:font-injector/turkish_atlases.bin"], cwd=ROOT
    )
    checked_sha256(baseline, recipe["baseline_sha256"], "Baseline atlas")

    replacements = {}
    for file_id, spec in recipe["files"].items():
        stock = (stock_dir / f"{file_id}.bin").read_bytes()
        checked_sha256(stock, spec["stock_sha256"], f"Stock atlas {file_id}")
        records = glyph_records(stock)
        for codepoint, record in spec["glyph_records"].items():
            records[int(codepoint, 16) - 0x100] = bytes.fromhex(record)
        replacement = b"".join(records)
        glyph_records(replacement)
        replacements[int(file_id)] = replacement

    count, = struct.unpack_from("<I", baseline)
    result = bytearray(baseline[:4])
    pos = 4
    for _ in range(count):
        file_id, size = struct.unpack_from("<II", baseline, pos)
        pos += 8
        payload = replacements.get(file_id, baseline[pos:pos + size])
        pos += size
        result.extend(struct.pack("<II", file_id, len(payload)))
        result.extend(payload)
    if pos != len(baseline):
        raise ValueError("baseline atlas length does not match its record count")
    checked_sha256(result, recipe["result_sha256"], "Rebuilt atlas")
    return bytes(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock_dir", type=Path, help="Directory with decompressed stock files named by fileId")
    parser.add_argument("output", type=Path, help="Path for the rebuilt atlas")
    args = parser.parse_args()
    atlas = rebuild(args.stock_dir)
    with args.output.open("xb") as target:
        target.write(atlas)
    print(f"{hashlib.sha256(atlas).hexdigest()}  {args.output}")
