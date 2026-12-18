"""Make a portable .agentes package from reviewed Markdown or plain-text role instructions."""
import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from hq import profiles


def pack(name, handle, role, text, dest):
    # Front matter often includes tool permissions and model settings from another provider.
    text = text.lstrip("\ufeff").strip()
    if text.split("\n", 1)[0].strip() == "---":
        lines = text.splitlines()
        if "---" not in lines[1:]:
            raise ValueError("Unterminated front matter")
        text = "\n".join(lines[lines.index("---", 1) + 1:]).strip()
    data = {"version": 1, "name": name, "agents": [
        {"handle": handle, "name": name, "role": role, "instructions": text},
    ]}
    profiles(data)
    with ZipFile(dest, "x", compression=ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--handle", required=True)
    parser.add_argument("--role", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    pack(args.name, args.handle, args.role, args.source.read_text(encoding="utf-8"), args.out)
