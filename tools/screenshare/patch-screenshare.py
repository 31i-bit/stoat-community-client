#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Patch the configured for-web bundle with additional screenshare profiles."""
import argparse
import shutil
import tempfile
import hashlib
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent


def abort(message):
    raise SystemExit("ABORT: " + message)


def docker(*args, data=None):
    return subprocess.run(
        ["docker", "compose", "exec", "-T", "web", *args],
        cwd=PROJECT,
        input=data,
        stdout=subprocess.PIPE,
        check=True
    ).stdout


def unique(pattern, data):
    matches = list(re.finditer(pattern, data))
    if len(matches) != 1:
        abort(f"Pattern: {len(matches)} matches instead of 1")
    return matches[0]


parser = argparse.ArgumentParser()
parser.add_argument("version")
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
version = args.version

if not re.fullmatch(r"v\d+\.\d+\.\d+", version):
    abort("Invalid version")

target = PROJECT / "web-custom"

if not (target / "assets").is_dir():
    abort("Missing web-custom/assets")

# Read the deliberately limited YAML profile format (no dependency required).
config = (ROOT / "profiles.yml").read_text(encoding="utf-8")
config = " ".join(
    line.strip() for line in config.splitlines()
    if line.strip()
)

profile_pattern = (
    r"- width: (\d+) height: (\d+) "
    r"fps: (\d+) bitrate: (\d+)"
)

if not re.fullmatch(
    r"screenshare: profiles:(?: " + profile_pattern + r")+",
    config
):
    abort("Unknown profile format")

profiles = [
    tuple(map(int, values))
    for values in re.findall(profile_pattern, config)
]

names = {
    (1920, 1080, 45): "high45",
    (1920, 1080, 60): "high60",
    (2560, 1440, 30): "ultra"
}

if (
    len(profiles) != 3
    or {p[:3] for p in profiles} != set(names)
    or any(p[3] <= 0 for p in profiles)
):
    abort("Invalid or unknown streaming profiles")

# Locate JavaScript using the original index.
html = docker("cat", "/app/dist/index.html").decode("utf-8")

main = unique(
    r'<script\b[^>]*\bsrc="(/assets/index-[\w-]+\.js)"',
    html
)

js_path = "/app/dist" + main.group(1)
filename = Path(js_path).name

# This patch preserves the target index, which must reference the current bundle.
index = target / "index.html"
if not index.is_file() or main.group(1) not in index.read_text(encoding="utf-8"):
    abort("web-custom/index.html must reference the current frontend bundle")

print("Version:", version)
print("JavaScript:", filename)

# Fetch configured JavaScript over HTTP as served within the web container.
original = docker(
    "node", "-e",
    """
    (async () => {
        const r = await fetch(process.argv[1]);
        if (!r.ok) throw new Error("HTTP " + r.status);
        process.stdout.write(await r.text());
    })().catch(e => {
        console.error(e);
        process.exitCode = 1;
    });
    """,
    "http://127.0.0.1:5000" + js_path.removeprefix("/app/dist")
)

worker_original = docker("cat", "/app/dist/serviceWorker.js")
js = original.decode("utf-8")
sw = worker_original.decode("utf-8")

if re.search(r"__VITE_[A-Z0-9_]+__", js):
    abort("Unresolved Vite placeholders")

if version[1:] not in js:
    abort("Expected version not found")

for label in ("1080p 45FPS", "1080p 60FPS", "1440p 30FPS"):
    if label in js:
        abort("Profile already present: " + label)

# Discover the quality function and minified variable names.
quality_pattern = (
    r'getEnabledScreenShareQualities\(\)\{const '
    r'(?P<out>[\w$]+)=\{low:\{name:"low",'
    r'resolution:(?P<preset>[\w$]+)\.h720fps30\.resolution,'
    r'fullName:"720p 30FPS",contentHint:"motion",'
    r'encoding:(?P=preset)\.h720fps30\.encoding\}\},'
    r'(?P<limit>[\w$]+)=this\.limits\(\)\.video_resolution;'
    r'if\(\((?P=limit)\[0\]===0\|\|(?P=limit)\[0\]>=1920\)'
    r'&&\((?P=limit)\[1\]===0\|\|(?P=limit)\[1\]>=1080\)\)\{'
    r'(?P=out)\.high=\{name:"high",'
    r'resolution:(?P=preset)\.h1080fps30\.resolution,'
    r'fullName:"1080p 30FPS",contentHint:"motion",'
    r'encoding:(?P=preset)\.h1080fps30\.encoding\};'
)

quality = unique(quality_pattern, js)

preset = quality.group("preset")
out = quality.group("out")
limit = quality.group("limit")

preset_pattern = (
    re.escape(preset) +
    r'=\{[^{}]*?'
    r'(?P<base>h1080fps30:new '
    r'(?P<ctor>[\w$]+)\(1920,1080,5e6,30,"medium"\),)'
    r'(?=original:new (?P=ctor)\()'
)

match = unique(preset_pattern, js)
ctor = match.group("ctor")

print("Preset:", preset)
print("Constructor:", ctor)

new_presets = ""
new_qualities = ""

for width, height, fps, bitrate in profiles:
    key = f"h{height}fps{fps}"
    name = names[(width, height, fps)]
    label = f"{height}p {fps}FPS"

    new_presets += (
        f'{key}:new {ctor}('
        f'{width},{height},{bitrate},{fps},"medium"),'
    )

    entry = (
        f'{out}.{name}={{name:"{name}",'
        f'resolution:{preset}.{key}.resolution,'
        f'fullName:"{label}",contentHint:"motion",'
        f'encoding:{preset}.{key}.encoding}};'
    )

    if height > 1080:
        entry = (
            f'if(({limit}[0]===0||{limit}[0]>={width})'
            f'&&({limit}[1]===0||{limit}[1]>={height}))'
            f'{{{entry}}}'
        )

    new_qualities += entry
    print("New profile:", label, bitrate, "bit/s")

insertions = [
    (match.end("base"), new_presets),
    (quality.end(), new_qualities)
]

for position, content in sorted(insertions, reverse=True):
    js = js[:position] + content + js[position:]

revision = hashlib.sha256(js.encode("utf-8")).hexdigest()

old = '{"revision":null,"url":"assets/' + filename + '"}'
new = '{"revision":"' + revision + '","url":"assets/' + filename + '"}'

if sw.count(old) != 1:
    abort("Service worker entry not unique")

sw = sw.replace(old, new, 1)

print("Checking JavaScript syntax ...")

docker(
    "node", "--input-type=module", "--check",
    data=js.encode("utf-8")
)

docker(
    "node", "--check",
    data=sw.encode("utf-8")
)

with tempfile.TemporaryDirectory() as tmp:
    stage = Path(tmp)

    subprocess.run(
        ["docker", "compose", "cp",
         "web:/app/dist/.", str(stage)],
        cwd=PROJECT,
        check=True
    )

    if not (stage / "assets" / filename).is_file():
        abort("Missing original asset")

    if args.check:
        print("All checks passed. Production files unchanged.")
        raise SystemExit(0)

    def publish(path, data):
        with tempfile.NamedTemporaryFile(
            dir=path.parent, delete=False
        ) as f:
            f.write(data)
            temp = Path(f.name)

        try:
            temp.chmod(0o644)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)

    # Keep the custom assets and index; the configured main bundle is written below.
    shutil.copytree(
        stage / "assets",
        target / "assets",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(filename, "custom")
    )

    for source in stage.iterdir():
        if source.name in ("assets", "index.html", "serviceWorker.js"):
            continue
        if source.is_file():
            publish(target / source.name, source.read_bytes())
        elif source.is_dir():
            shutil.copytree(source, target / source.name, dirs_exist_ok=True)

    publish(target / "assets" / filename, js.encode("utf-8"))
    publish(target / "serviceWorker.js", sw.encode("utf-8"))

print("FPS patch installed.")
print("Service worker revision:", revision)
