"""Sandbox entrypoint: copy the bind receipt to /output byte-identical."""
import os
import shutil
import sys


def main() -> int:
    src = "/bot/PREDICTED.json"
    if not os.path.exists(src):
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json")
    os.makedirs("/output", exist_ok=True)
    dst = "/output/PREDICTED.json"
    shutil.copyfile(src, dst)
    with open(src, "rb") as fh:
        original = fh.read()
    with open(dst, "rb") as fh:
        copied = fh.read()
    if original != copied:
        print("copy mismatch", file=sys.stderr)
        return 1
    print(f"copied {len(copied)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
