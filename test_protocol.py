import queue
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def put_string(text: str) -> bytes:
    raw = text.encode("utf-8")
    return struct.pack("<H", len(raw)) + raw


def send_msg(proc, payload: bytes):
    proc.stdin.write(struct.pack("<I", len(payload)) + payload)
    proc.stdin.flush()


def read_msg(proc, timeout: float = 15.0):
    q: queue.Queue[bytes | None] = queue.Queue(maxsize=1)

    def _reader() -> None:
        try:
            head = proc.stdout.read(4)
            if not head or len(head) < 4:
                q.put(None)
                return
            (size,) = struct.unpack("<I", head)
            data = proc.stdout.read(size)
            q.put(data if data and len(data) == size else None)
        except Exception:
            q.put(None)

    t = threading.Thread(target=_reader, daemon=True)
    t.start()
    try:
        return q.get(timeout=timeout)
    except queue.Empty as exc:
        raise TimeoutError(f"Timed out waiting {timeout}s for IPC message") from exc


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    print("Testing protocol handshake with lt_module...")
    with tempfile.TemporaryDirectory() as tmp:
        lang_dir = Path(tmp) / "TR"
        lang_dir.mkdir(parents=True, exist_ok=True)
        for name in ("glossary_tr.json", "config.json", "contributor.json"):
            src = ROOT / "TR" / name
            if src.is_file():
                shutil.copy2(src, lang_dir / name)

        proc = subprocess.Popen(
            [sys.executable, "src/lt_module.py", "--lang", "tr", "--no-update", "--lang-dir", str(lang_dir), "--fake"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(ROOT),
        )

        try:
            # 1. Read handshake from module
            handshake = read_msg(proc)
            if not handshake:
                err = proc.stderr.read().decode("utf-8", "ignore")
                print(f"Failed to read handshake. Stderr: {err}")
                return 1

            proto, src_lang, res_ver = struct.unpack_from("<IiI", handshake, 0)
            str_len = struct.unpack_from("<H", handshake, 12)[0]
            cache_key = handshake[14:14+str_len].decode("utf-8")
            print(f"Handshake received: proto={proto}, src_lang={src_lang}, res_ver={res_ver}, cache_key={cache_key}")
            assert proto == 2
            assert src_lang == 0
            assert res_ver >= 1
            assert cache_key == "tr"

            # 2. Send test game strings
            test_cases = [
                (1001, 12345678, "Defeat the enemy champion to earn rewards."),
                (1002, 87654321, "Waypoint"),
                (1003, 99999999, "Queensdale"),
            ]

            for key, h, text in test_cases:
                msg = bytes([0]) + struct.pack("<IQ", key, h) + put_string(text)
                print(f"Sending [{key}]: {text}")
                send_msg(proc, msg)

            # 3. Read responses (must receive all replies with matching key, hash, and content)
            answers: dict[int, tuple[int, str]] = {}
            for _ in range(len(test_cases)):
                resp = read_msg(proc)
                if not resp:
                    print("Missing response from lt_module!")
                    return 1
                kind = resp[0]
                assert kind == 0, f"Unexpected non-text response kind={kind}"
                key, h = struct.unpack_from("<IQ", resp, 1)
                n = struct.unpack_from("<H", resp, 13)[0]
                translated = resp[15:15+n].decode("utf-8", "replace")
                print(f"Received answer for [{key}]: {translated}")
                answers[key] = (h, translated)
            assert set(answers.keys()) == {1001, 1002, 1003}, answers
            for key, h, _ in test_cases:
                assert answers[key][0] == h, f"Hash mismatch for key {key}"
            assert answers[1001][1].startswith("[TR] "), answers[1001]
            assert "Waypoint" in answers[1002][1], answers[1002]
            assert answers[1003][1] == "Queensdale", answers[1003]
        finally:
            proc.terminate()
            proc.wait(timeout=5)
    print("Protocol test passed successfully!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
