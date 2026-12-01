#!/usr/bin/env python3
"""把 Mika 瑞幸插件打成可安装的 zip（manifest.json + skills/）。"""

import json
import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "dist"


def main():
    OUT.mkdir(exist_ok=True)
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    target = OUT / ("%s-%s.zip" % (manifest["id"], manifest["version"]))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(ROOT / "manifest.json", "manifest.json")
        for f in sorted((ROOT / "skills").rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                zf.write(f, f.relative_to(ROOT).as_posix())
    print(target)


if __name__ == "__main__":
    main()
