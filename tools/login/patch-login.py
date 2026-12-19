#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Install a custom login page into an already served web-custom directory."""
import argparse
import html as markup
import re
import subprocess
import tempfile
from pathlib import Path

def abort(message):
    raise SystemExit("ABORT: " + message)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--title", default="Private Community")
    args = parser.parse_args()
    project = Path(__file__).resolve().parent.parent
    target = project / "web-custom"

    for name in ("custom.css", "custom.js", "logo.jpg"):
        if not (target / "assets/custom" / name).is_file():
            abort("Missing file: " + name)
    try:
        html = subprocess.check_output(
            ["docker", "compose", "exec", "-T", "web",
             "cat", "/app/dist/index.html"], cwd=project
        ).decode("utf-8")
    except (OSError, subprocess.CalledProcessError, UnicodeError) as error:
        abort(str(error))

    for asset in re.findall(r'(?:src|href)="(/assets/[^"]+)"', html):
        if not (target / asset.lstrip("/")).is_file():
            abort("Missing asset: " + asset)

    html, count = re.subn(r"<title>[^<]*</title>",
                          lambda _: "<title>" + markup.escape(args.title) + "</title>", html)
    if count != 1 or html.count("</head>") != 1 or html.count("</body>") != 1:
        abort("Unexpected HTML structure")
    if "/assets/custom/" in html:
        abort("Source HTML already contains custom assets")
    html = html.replace("</head>",
        '<link rel="stylesheet" href="/assets/custom/custom.css"></head>')
    html = html.replace("</body>",
        '<script src="/assets/custom/custom.js" defer></script></body>')

    if args.check:
        print("All checks passed. Production files unchanged.")
        return
    index = target / "index.html"
    backup = target / "index.html.before-login-patch"
    if index.is_file() and not backup.exists():
        with backup.open("xb") as f:
            f.write(index.read_bytes())
    with tempfile.NamedTemporaryFile(dir=target, delete=False) as f:
        temp = Path(f.name)
        f.write(html.encode("utf-8"))
    try:
        temp.chmod(0o644)
        temp.replace(index)
    finally:
        temp.unlink(missing_ok=True)
    print("Custom login page installed.")

if __name__ == "__main__":
    main()
