#!/usr/bin/env python3
"""Reject direct Skia image decoding in Android application code.

Fire OS 5 / Android 5.1 stalls in SkiaSharp's image decoder on this target.
All Android decoding must go through AppBitmapDecoder, which uses BitmapFactory.
"""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "src" / "PKForge.App"
CHROME = ROOT / "src" / "PKForge.Chrome"
HELPER = APP / "AppBitmapDecoder.cs"
PATTERNS = (
    re.compile(r"\bSKBitmap\s*\.\s*Decode\s*\("),
    re.compile(r"\bSKImage\s*\.\s*FromEncodedData\s*\("),
    re.compile(r"\bSKCodec\s*\.\s*Create\s*\("),
)
problems = []
for root in (APP, CHROME):
    for path in sorted(root.rglob("*.cs")):
        if path == HELPER:
            continue
        source = path.read_text(encoding="utf-8")
        for pattern in PATTERNS:
            for match in pattern.finditer(source):
                line = source.count("\n", 0, match.start()) + 1
                excerpt = source.splitlines()[line - 1].strip()
                problems.append(f"{path.relative_to(ROOT)}:{line}: {excerpt}")
if problems:
    print("Direct Skia image decoding is forbidden in Android app/chrome code; use AppBitmapDecoder:")
    print("\n".join(problems))
    sys.exit(1)
print("Android image-decoder source guard passed.")
