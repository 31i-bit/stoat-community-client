#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# License: https://31i-bit.github.io/stoat-community-client/tools/LICENSE
"""Redirect eight Stoat for-web sound events to self-hosted WAV files."""
from pathlib import Path
import argparse
import hashlib
import re
import shutil

SOUNDS = {
    "mute": "mute.wav",
    "unmute": "unmute.wav",
    "deafen": "deafen.wav",
    "undeafen": "undeafen.wav",
    "userJoinVoice": "joined.wav",
    "userLeaveVoice": "left.wav",
    "streamStart": "start.wav",
    "streamEnd": "end.wav",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontend", nargs="?", default="web-custom",
                        help="Persistent served frontend directory (default: web-custom)")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    web = root / args.frontend

    for wav in SOUNDS.values():
        if not (root / "sounds" / wav).is_file():
            raise SystemExit(f"Missing: sounds/{wav}")

    html = (web / "index.html").read_text(encoding="utf-8")
    names = set(re.findall(r'<script\b[^>]*\bsrc=["\'][^"\']*?(index-[\w-]+\.js)["\']', html))
    if len(names) != 1:
        raise SystemExit("Aborted: main bundle is not unique.")

    name = names.pop()
    js = web / "assets" / name
    sw = web / "serviceWorker.js"

    old_js = js.read_bytes()
    code = old_js.decode("utf-8")
    for event, wav in SOUNDS.items():
        pattern = rf'(case"{event}":\{{this\.node=new Audio\()[^)]*(\);break\}})'
        code, count = re.subn(
            pattern, lambda m: m[1] + f'"/sounds/{wav}"' + m[2], code
        )
        if count != 1:
            raise SystemExit(f"Aborted: {event}: {count} matches (expected 1).")

    new_js = code.encode("utf-8")
    revision = hashlib.sha256(new_js).hexdigest()
    old_sw = sw.read_bytes()
    pattern = (rb'("revision":)(?:"[0-9a-fA-F]+"|null)'
               rb'(,"url":"assets/' + re.escape(name.encode()) + rb'")')
    new_sw, count = re.subn(
        pattern, lambda m: m[1] + b'"' + revision.encode() + b'"' + m[2], old_sw
    )
    if count != 1:
        raise SystemExit("Aborted: service worker revision is not unique.")

    # Validate everything before writing; keep a rollback copy for this bundle.
    # Each file is replaced atomically. Do not restart or alter the backend.
    changes = [
        (js, old_js, new_js, js.name + ".before-sound-patch"),
        (sw, old_sw, new_sw, sw.name + ".before-sound-patch." + name),
    ]
    for path, old, new, backup_name in changes:
        if old != new:
            backup = path.with_name(backup_name)
            if not backup.exists():
                shutil.copy2(path, backup)
    for path, old, new, _ in changes:
        if old != new:
            tmp = path.with_name(path.name + ".sound-patch.tmp")
            tmp.write_bytes(new)
            shutil.copymode(path, tmp)
            tmp.replace(path)

    print(f"{name}: 8 sound references configured; revision {revision}")


if __name__ == "__main__":
    main()
