# Multilingual site source

Run `python3 scripts/build_site.py` from the repository root. No third-party dependencies.

Edit the shared HTML template and locale JSON files, never the generated HTML.
The German root URL remains canonical for German; other languages use their own paths.
Only languages listed in `active` are linked and included in the sitemap.
All locale files must contain exactly the required template keys.
Arabic uses RTL. Images and release URLs are shared. Screenshot replacements should use English UI.
This initial stage enables German and English only; the remaining nine translations must be added and reviewed before activation.
