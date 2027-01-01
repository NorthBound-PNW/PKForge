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
# Startup ordering is part of this device-specific compatibility contract. A dispatcher
# yield is not a rendered frame: the Android gate must observe a real decor-view draw,
# then post the queued work after the traversal returns.
HOME = APP / "Views" / "HomePage.cs"
home = HOME.read_text(encoding="utf-8")
required_startup = (
    "ViewTreeObserver.IOnDrawListener",
    "observer.AddOnDrawListener(listener)",
    "view.Post(() =>",
    "RunAfterFirstFrameAsync(name, action)",
    'QueueAfterFirstFrame("secondary display"',
    'HomePage secondary display service lookup enter',
)
for marker in required_startup:
    if marker not in home:
        problems.append(f"{HOME.relative_to(ROOT)}: missing first-frame safeguard: {marker}")

# The secondary-display host must be resolved only in the deferred callback, not directly
# in OnAppearing before the tablet has produced its first frame.
queue_at = home.find('QueueAfterFirstFrame("secondary display"')
lookup_at = home.find('HomePage secondary display service lookup enter')
resolve_at = home.find("GetService<ISecondaryDisplayHost>()", lookup_at)
if min(queue_at, lookup_at, resolve_at) < 0 or not (queue_at < lookup_at < resolve_at):
    problems.append(f"{HOME.relative_to(ROOT)}: secondary-display lookup is not behind the first-draw gate")

# The shared Chrome image importer must use the platform decoder injected by the app.
chrome_art = CHROME / "GameArtPaint.cs"
chrome_source = chrome_art.read_text(encoding="utf-8")
maui = APP / "MauiProgram.cs"
maui_source = maui.read_text(encoding="utf-8")
if "ImageDecoder" not in chrome_source or "var decoder = ImageDecoder;" not in chrome_source:
    problems.append(f"{chrome_art.relative_to(ROOT)}: platform image decoder delegate is missing")
if "GameArtPaint.ImageDecoder = bytes => AppBitmapDecoder.Decode(bytes);" not in maui_source:
    problems.append(f"{maui.relative_to(ROOT)}: platform image decoder is not injected")

# Fail if the project silently regresses to a different ABI or API floor.
project = APP / "PKForge.App.csproj"
project_source = project.read_text(encoding="utf-8")
if "<RuntimeIdentifiers>android-arm</RuntimeIdentifiers>" not in project_source:
    problems.append(f"{project.relative_to(ROOT)}: Fire HD 10 ARMv7-only runtime identifier missing")
if "<SupportedOSPlatformVersion>22.0</SupportedOSPlatformVersion>" not in project_source:
    problems.append(f"{project.relative_to(ROOT)}: Fire HD 10 API 22 minimum missing")

if problems:
    print("\\n".join(problems))
    sys.exit(1)
print("Fire HD 10 source guard passed: image decoder, first draw, secondary display, ARMv7 and API 22.")

