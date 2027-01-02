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
# MAUI PKSM Image controls use an explicit async stream factory. GetPng performs
# synchronous package I/O/decoding internally, so it must only be invoked inside Task.Run.
pksm_icons_source = (APP / "Views" / "PksmIcon.cs").read_text(encoding="utf-8")
source_start = pksm_icons_source.find("public static ImageSource Source(")
source_end = pksm_icons_source.find("public static Image Icon(", source_start)
icon_source = pksm_icons_source[source_start:source_end] if source_start >= 0 and source_end > source_start else ""
if "ImageSource.FromStream(async cancellationToken =>" not in icon_source:
    problems.append("PksmIcons.Source: image stream factory is not explicitly asynchronous")
if "Task.Run(() => GetPng(name, tint), cancellationToken)" not in icon_source:
    problems.append("PksmIcons.Source: synchronous package read/tint/decode can run on the UI thread")

# Clock formatting must not execute on the first Skia paint/cache miss.
ds_kit = (APP / "Views" / "DsKit.cs").read_text(encoding="utf-8")
device_time = (APP / "Services" / "DeviceTime.cs").read_text(encoding="utf-8")
clock_start = device_time.find("public static string ClockText")
# Stop at the next documentation block, immediately after the property.
# The worker helper below legitimately calls ReadClockText; it is not part of the getter.
clock_end = device_time.find("    /// <summary>\n    /// Native Android formatting", clock_start)
clock_property = device_time[clock_start:clock_end] if clock_start >= 0 and clock_end > clock_start else ""
if "RequestClockRefresh();" not in clock_property or "ReadClockText()" in clock_property:
    problems.append("DeviceTime.ClockText: native date formatting remains synchronous in a render caller")
if "private static void RequestClockRefresh()" not in device_time or "_ = Task.Run(() =>" not in device_time:
    problems.append("DeviceTime.ClockText: cold formatter is not started on a worker")
if "var formatted = ReadClockText();" not in device_time or "ArtInvalidator.InvalidateAll();" not in device_time:
    problems.append("DeviceTime.ClockText: worker completion does not refresh cached text and canvases")

backdrop_month_start = ds_kit.find("internal static int BackdropMonth()")
# GridBackground is declared before BackdropMonth. Bound the method at the
# following cache field, not at the earlier GridBackground declaration.
backdrop_month_end = ds_kit.find("    private static readonly Dictionary<string, SKImage?> ThemeArtCache", backdrop_month_start)
backdrop_month = ds_kit[backdrop_month_start:backdrop_month_end] if backdrop_month_start >= 0 and backdrop_month_end > backdrop_month_start else ""
if "!OperatingSystem.IsAndroidVersionAtLeast(23)" not in backdrop_month or "return DeviceTime.LocalMonth;" not in backdrop_month:
    problems.append("DsChrome.BackdropMonth: API 21–22 still queries an unused native calendar during first paint")

# The Home header's battery icon must not make a synchronous Android binder call while painting.
ds_kit = (APP / "Views" / "DsKit.cs").read_text(encoding="utf-8")
paint_now_start = ds_kit.find("internal static void PaintNow(SKCanvas c)")
paint_now_end = ds_kit.find("private static void Paint(SKCanvas c, float height", paint_now_start)
paint_now = ds_kit[paint_now_start:paint_now_end] if paint_now_start >= 0 and paint_now_end > paint_now_start else ""
if "RequestRefresh();" not in paint_now or "Snapshot()" not in paint_now or "Read()" in paint_now:
    problems.append("BatteryGauge.PaintNow: battery system/binder read remains in the Skia paint path")
if "private static void RequestRefresh()" not in ds_kit or "_ = Task.Run(() =>" not in ds_kit:
    problems.append("BatteryGauge: Android battery sampling is not scheduled on a worker")
if "Interlocked.CompareExchange(ref _readQueued, 1, 0)" not in ds_kit or "Interlocked.Exchange(ref _readQueued, 0)" not in ds_kit:
    problems.append("BatteryGauge: concurrent battery refreshes are not coalesced")
if "ArtInvalidator.InvalidateAll();" not in ds_kit:
    problems.append("BatteryGauge: updated cached battery state does not repaint active surfaces")

# Reward checks can be reached by App's constructor while it applies a saved theme.
# A cache miss may schedule a worker read, but must never read AchievementStore on the caller.
reward_gate = (APP / "Services" / "RewardGate.cs").read_text(encoding="utf-8")
earned_start = reward_gate.find("private static IReadOnlySet<string> Earned()")
earned_end = reward_gate.find("private static void EnsureLoadedLocked()", earned_start)
earned_method = reward_gate[earned_start:earned_end] if earned_start >= 0 and earned_end > earned_start else ""
if "store.Read()" in earned_method or "File.ReadAll" in earned_method:
    problems.append("RewardGate.Earned: achievement disk read remains synchronous on a theme/UI caller")
if "public static bool IsReady" not in reward_gate:
    problems.append("RewardGate: readiness state is not exposed for already-loaded theme restoration")
for marker in ("public static void Warm()", "_loadTask = Task.Run(() =>",
               "store.Read().Unlocks.Keys.ToHashSet(StringComparer.Ordinal)",
               "if (generation != _generation) return;", "Changed?.Invoke();"):
    if marker not in reward_gate:
        problems.append(f"RewardGate: asynchronous snapshot/generation contract missing: {marker}")

color_theme_setting = (APP / "Services" / "ColorThemeSetting.cs").read_text(encoding="utf-8")
if "using PKForge.App.Views;" not in color_theme_setting:
    problems.append("ColorThemeSetting: setup wizard namespace is not imported for the completion barrier")
for marker in ("ColorTheme.Apply(ColorThemes.Default);", "RewardGate.Changed += ApplyAfterRewardLoad",
               "RewardGate.Warm();", "if (RewardGate.IsReady) ApplyAfterRewardLoad();",
               "MainThread.BeginInvokeOnMainThread", "if (SetupWizard.Wanted) await SetupWizard.OverAsync();",
               "await app.ReloadForThemeAsync()"):
    if marker not in color_theme_setting:
        problems.append(f"ColorThemeSetting: saved reward theme is not restored asynchronously: {marker}")

theme_picker = (APP / "Views" / "ThemePicker.cs").read_text(encoding="utf-8")
if "RewardGate.Changed += OnRewardGateChanged;" not in theme_picker or "RewardGate.Changed -= OnRewardGateChanged;" not in theme_picker:
    problems.append("ThemePicker: lock-state cache changes do not repaint/unsubscribe")
theme_sheet = (APP / "Views" / "ThemeSheet.Touch.cs").read_text(encoding="utf-8")
if "RewardGate.Changed += OnRewardGateChanged;" not in theme_sheet or "RewardGate.Changed -= OnRewardGateChanged;" not in theme_sheet:
    problems.append("ThemeSheet: lock-state cache changes do not repaint/unsubscribe")

# Installing crash hooks stays synchronous, but the initial private-log append is not
# allowed to block MauiProgram/CreateMauiApp.
app_log = (APP / "Services" / "AppLog.cs").read_text(encoding="utf-8")
install_start = app_log.find("public static void Install()")
install_end = app_log.find("public static IReadOnlyList<string> UnseenCrashes()", install_start)
install = app_log[install_start:install_end] if install_start >= 0 and install_end > install_start else ""
# Match a real executable statement on its own physical source line. A comment
# containing the same text must never satisfy this startup contract.
install_lines = [line.strip() for line in install.splitlines()]
startup_log_line = '_ = Task.Run(() => Info("app", $"Started · {DeviceSummary()}"));'
if r"\n" in install:
    problems.append("AppLog.Install: suspicious literal backslash-n sequence may have commented out startup code")
if startup_log_line not in install_lines:
    problems.append("AppLog.Install: active background startup log statement is missing")
if 'Info("app", $"Started · {DeviceSummary()}");' in install_lines:
    problems.append("AppLog.Install: synchronous startup file write remains")

# JsonSaveIdentityStore is explicitly resolved before Home is created. Its constructor
# must not read the persistent JSON file on the UI/startup thread.
identity_store = (ROOT / "src" / "PKForge.Infrastructure" / "JsonSaveIdentityStore.cs").read_text(encoding="utf-8")
constructor_start = identity_store.find("public JsonSaveIdentityStore(string? path)")
constructor_end = identity_store.find("public event Action<string>? Changed", constructor_start)
constructor = identity_store[constructor_start:constructor_end] if constructor_start >= 0 and constructor_end > constructor_start else ""
if "_loadTask = path is null ? Task.CompletedTask : Task.Run(LoadInBackground);" not in constructor:
    problems.append("JsonSaveIdentityStore: constructor still performs disk I/O synchronously")
if "_entries = Load(path);" in constructor:
    problems.append("JsonSaveIdentityStore: startup constructor directly reads save-identities.json")
if "public Task WhenLoaded => _loadTask;" not in identity_store:
    problems.append("JsonSaveIdentityStore: background identity loading has no completion contract")
if "private void EnsureLoaded()" not in identity_store or "_loadTask.GetAwaiter().GetResult();" not in identity_store:
    problems.append("JsonSaveIdentityStore: durable writes do not wait for initial load before replacing the file")
if "foreach (var id in changed) Changed?.Invoke(id);" not in identity_store:
    problems.append("JsonSaveIdentityStore: loaded identities do not notify a shelf that already scanned")

# Archive restore is an explicit import operation. Its cache-only identity reads must wait
# for the persisted local identity set so archive data cannot replace local customizations.
data_archive = (ROOT / "src" / "PKForge.Infrastructure" / "DataArchive.cs").read_text(encoding="utf-8")
if "jsonIdentities.WhenLoaded.GetAwaiter().GetResult();" not in data_archive:
    problems.append("DataArchive.Restore: existing local save identities are not loaded before archive merge")

# Startup ordering is part of this device-specific compatibility contract. A dispatcher
# yield is not a rendered frame: the Android gate must observe a real decor-view draw,
# then post the queued work after the traversal returns.
HOME = APP / "Views" / "HomePage.cs"
home = HOME.read_text(encoding="utf-8")
required_startup = (
    "ViewTreeObserver.IOnDrawListener",
    "observer.AddOnDrawListener(listener)",
    "view.Post(() =>",
    "RunAfterFirstFrameAsync(name, action, generation)",
    'QueueAfterFirstFrame("reward theme snapshot", RewardGate.Warm)',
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

# Startup work is claimed only after the current appearance reaches its first draw.
if "private int _appearanceGeneration;" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: appearance generation guard is missing")
if "generation != Volatile.Read(ref _appearanceGeneration)" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: stale first-frame callbacks are not rejected")
if "foreach (var listener in _firstDrawListeners.ToArray()) listener.Detach();" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: first-draw listeners are not detached on disappearance")
if "_firstDrawListeners.Clear();" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: first-draw listener list is not cleared")
if "private static int _scannedOnce;" not in home or "Interlocked.CompareExchange(ref _scannedOnce, 1, 0)" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: initial save scan is not claimed inside its deferred callback")
if "private static int _updateCheckQueued;" not in home or "Interlocked.CompareExchange(ref _updateCheckQueued, 1, 0)" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: automatic update check is not one-shot after first draw")
if 'QueueAfterFirstFrame("automatic update check"' not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: automatic update check is not behind the first-draw gate")

# Diagnostic package channels must never query production release metadata.
domain_update = (ROOT / "src" / "PKForge.Domain" / "AppUpdate.cs").read_text(encoding="utf-8")
update_service = (APP / "Services" / "AppUpdateService.cs").read_text(encoding="utf-8")
if "IsDiagnosticPackageName" not in domain_update or "AppUpdateRules.IsDiagnosticPackageName(AppInfo.Current.PackageName)" not in update_service:
    problems.append("diagnostic APK updater exclusion is missing")

# All SpriteService decode entry points must honor the device's bounded decode semaphore.
sprite_source = (APP / "Services" / "SpriteService.cs").read_text(encoding="utf-8")
for label, start, end in (
    ("ball icon", "public void WarmBall(", "private static readonly HttpClient Http"),
    ("version sprite", "public bool TryGetVersionSprite(", "public bool TryGetShowdownFront("),
    ("Showdown icon sheet", "public bool TryGetShowdownIcon(", "public bool TryGetBdspIcon("),
):
    first = sprite_source.find(start)
    last = sprite_source.find(end, first + len(start))
    section = sprite_source[first:last] if first >= 0 and last > first else ""
    if "DecodeGate.WaitAsync()" not in section or "DecodeGate.Release()" not in section:
        problems.append(f"{APP / 'Services' / 'SpriteService.cs'}: {label} bypasses DecodeGate")

# Poképark retains native animation bitmaps: it must join the same low-memory trim path,
# cap retained pixels, and avoid keeping invalid portrait buffers.
park_source = (APP / "Services" / "PokeparkSpriteService.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(this, TrimMemory)", "private static readonly long PixelCapacity",
               "private void TrimSheets()", "generation == _cacheGeneration",
               "decoded.Dispose()", "private static readonly int Capacity = LowMemoryDevice ? 8 : 64"):
    if marker not in park_source:
        problems.append(f"{APP / 'Services' / 'PokeparkSpriteService.cs'}: missing memory safeguard: {marker}")

# Decoded dimensions are checked after the native decoder returns, before Skia allocates a second bitmap.
decoder_source = HELPER.read_text(encoding="utf-8")
if "private const long DefaultPixelLimit = 4_194_304;" not in decoder_source:
    problems.append(f"{HELPER.relative_to(ROOT)}: Fire HD 10 default pixel budget changed")
if "(long)width * height > limit" not in decoder_source:
    problems.append(f"{HELPER.relative_to(ROOT)}: actual decoded dimensions are not checked against the pixel budget")

# SAF cancellation registrations must be disposed by the request owner, not lost in callback races.
for picker_name in ("AndroidDocumentPicker.cs", "AndroidFolderPicker.cs"):
    picker = (APP / "Platforms" / "Android" / picker_name).read_text(encoding="utf-8")
    cancel_start = picker.find("private void Cancel")
    fail_start = picker.find("private void Fail")
    cancel_block = picker[cancel_start:fail_start]
    if "_cancellationRegistration = default;" in cancel_block or "_manyCancellationRegistration = default;" in cancel_block:
        problems.append(f"{picker_name}: cancellation callback discards its registration handle")
    if "abandonedRegistration.Dispose();" not in picker:
        problems.append(f"{picker_name}: pre-launch cancellation registration is not disposed")

# No synchronous async waits in app construction/paint setup; egg sprites load off-thread.
maui_program = (APP / "MauiProgram.cs").read_text(encoding="utf-8")
egg_sprite = (ROOT / "src" / "PKForge.Chrome" / "EggSprite.cs").read_text(encoding="utf-8")
paint_guard = (ROOT / "src" / "PKForge.App" / "Views" / "PaintGuard.cs").read_text(encoding="utf-8")
art_invalidator = (APP / "Services" / "ArtInvalidator.cs").read_text(encoding="utf-8")
if ".GetAwaiter().GetResult()" in maui_program or ".Result" in maui_program or ".Wait()" in maui_program:
    problems.append("MauiProgram.cs: synchronous wait can block app startup or first paint")
if "public static Func<string, Task<SKImage?>>? LoadAsync" not in egg_sprite or "_ = Task.Run(() => LoadFrameAsync(frame, load))" not in egg_sprite:
    problems.append("EggSprite: cache misses must decode on a worker without blocking paint")
if "EggSprite.FrameLoaded += ArtInvalidator.InvalidateAll" not in maui_program:
    problems.append("MauiProgram.cs: async egg completion is not connected to surface invalidation")
if "ArtInvalidator.Register(sender)" not in paint_guard or "MainThread.BeginInvokeOnMainThread" not in art_invalidator:
    problems.append("PaintGuard/ArtInvalidator: background art completion cannot safely repaint active surfaces")
if "System.IO.Compression.ZLibStream" not in (APP / "Services" / "ItemArt.cs").read_text(encoding="utf-8"):
    problems.append("ItemArt.cs: PNG IDAT must use zlib-wrapped data, not raw DEFLATE")

sprite_pack = (ROOT / "src" / "PKForge.App" / "Views" / "SpritePackScreen.cs").read_text(encoding="utf-8")
if "foreach (var image in _items.Values) image?.Dispose();" not in sprite_pack or "_items.Clear();" not in sprite_pack:
    problems.append("SpritePackScreen.cs: cached item SKImages are not released on close")
if "if (_isClosed) { picture.Dispose(); return; }" not in sprite_pack:
    problems.append("SpritePackScreen.cs: an async item image can repopulate a closed screen")


# EditorLab ribbon art is also requested during paint. Its disk read/decode must be off-thread,
# and its static bitmap cache must let go when Android reports memory pressure.
editor_lab = (ROOT / "src" / "PKForge.App" / "Views" / "EditorLab.cs").read_text(encoding="utf-8")
if "ArtMemory.OnTrim(Arts, TrimArts)" not in editor_lab:
    problems.append("EditorLab.cs: ribbon bitmap cache is not connected to memory trimming")
if "_ = Task.Run(() =>" not in editor_lab or "AppBitmapDecoder.Decode(path)" not in editor_lab:
    problems.append("EditorLab.cs: ribbon art is not loaded asynchronously")
if "catch (Exception error) when (error is not OutOfMemoryException)" not in editor_lab:
    problems.append("EditorLab.cs: ribbon art loader must not suppress out-of-memory failures")
if "private static SKBitmap? Art(string? path)" in editor_lab:
    problems.append("EditorLab.cs: synchronous ribbon-art paint loader remains")

# Common first-use painting assets must never block on OpenAppPackageFileAsync/GetResult.
for relative in (
    "Views/HomeTitleView.cs", "Views/HowToGetPaint.cs", "Views/LowerMonView.cs",
    "Views/MonSummaryView.cs", "Views/PlayStylePage.cs", "Views/GiftCloth.cs",
    "Views/AchievementsScreen.cs",
):
    source = (APP / relative).read_text(encoding="utf-8")
    if "OpenAppPackageFileAsync" in source and ".GetAwaiter().GetResult()" in source:
        problems.append(f"{APP / relative}: synchronous packaged-asset wait remains in UI code")
for marker in ("ArtMemory.OnTrim(Images, Trim)", "private const int Capacity = 128",
               "FileSystem.OpenAppPackageFileAsync(assetPath)", "ArtInvalidator.InvalidateAll()"):
    if marker not in (APP / "Services" / "AppAssetImageCache.cs").read_text(encoding="utf-8"):
        problems.append(f"AppAssetImageCache.cs: missing safeguard: {marker}")
if "PictureGate" not in (APP / "Views" / "HomeTitleView.cs").read_text(encoding="utf-8"):
    problems.append("HomeTitleView.cs: title image must be asynchronously loaded off the paint thread")


# Autopilot's bitmap caches are painted by the UI and must not synchronously open package assets.
autopilot_art = (ROOT / "src" / "PKForge.App" / "Views" / "AutopilotArt.cs").read_text(encoding="utf-8")
icon_start = autopilot_art.find("public static SKBitmap? Icon(")
icon_end = autopilot_art.find("public static void DrawIcon", icon_start)
icon_block = autopilot_art[icon_start:icon_end]
if "OpenAppPackageFileAsync" in icon_block and ".GetAwaiter().GetResult()" in icon_block:
    problems.append("AutopilotArt.Icon: synchronous package-file wait remains in paint path")
for marker in ("LoadingIcons", "generation == _iconGeneration", "ArtInvalidator.InvalidateAll()",
               "Icons.Clear();", "_iconGeneration++"):
    if marker not in autopilot_art:
        problems.append(f"AutopilotArt.cs: missing async/cache lifecycle safeguard: {marker}")
if "Icons.Clear(); } });" in autopilot_art:
    problems.append("AutopilotArt.cs: low-memory trim does not release the icon cache")


# SaveDial's shared art is fetched from paint paths and must not block opening the page.
save_dial = (ROOT / "src" / "PKForge.App" / "Views" / "SaveDial.cs").read_text(encoding="utf-8")
asset_start = save_dial.find("private static SKImage? Asset(")
asset_end = save_dial.find("\n    }", asset_start)
asset_block = save_dial[asset_start:asset_end]
if "OpenAppPackageFileAsync" in asset_block or ".GetAwaiter().GetResult()" in asset_block:
    problems.append("SaveDial.Asset: synchronous package-file wait remains in drawing path")
if "AppAssetImageCache.Get($" not in asset_block:
    problems.append("SaveDial.Asset: shared bounded asynchronous image cache is not used")

# SpriteService caches are shared native bitmaps. Trimming must fence work already in flight.
sprite_service = (APP / "Services" / "SpriteService.cs").read_text(encoding="utf-8")
for marker in ("private int _cacheGeneration;", "private int _iconSheetGeneration;",
               "generation == _cacheGeneration", "generation == _iconSheetGeneration",
               "if (!accepted) bitmap?.Dispose();", "public SpriteService() => ArtMemory.OnTrim(this, TrimMemory)"):
    if marker not in sprite_service:
        problems.append(f"SpriteService.cs: missing low-memory generation safeguard: {marker}")
for method_start, expected in (
    ("public void WarmBall(", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public void Warm(SpriteLook", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public bool TryGetVersionSprite(", "CompleteVersionLoad(key, generation, bitmap, known)"),
    ("public bool TryGetShowdownFront(", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public bool TryGetShinySprite(", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public bool TryGetBdspIcon(", "CompleteCacheLoad(\"bdsp-\" + file, generation, bitmap)"),
):
    start = sprite_service.find(method_start)
    candidates = [i for i in (sprite_service.find("\n    public ", start + 1), sprite_service.find("\n    private ", start + 1)) if i >= 0]
    end = min(candidates) if candidates else len(sprite_service)
    if start < 0 or expected not in sprite_service[start:end]:
        problems.append(f"SpriteService.cs: {method_start} is not completed through the generation-safe cache path")
if "_iconSheetLoading = false;" not in sprite_service or "waiting = [.. _iconSheetWaiters.Distinct()]" not in sprite_service:
    problems.append("SpriteService.cs: Showdown icon-sheet completion does not release its waiters")



# Pokepark memory-trim generation fences must release un-published native images immediately.
pokepark = (APP / "Services" / "PokeparkSpriteService.cs").read_text(encoding="utf-8")
if "if (!accepted) portrait?.Dispose();" not in pokepark:
    problems.append("PokeparkSpriteService.cs: stale portrait result is not disposed after trim")
if "if (!accepted && sheet is not null)" not in pokepark or "animation?.Bitmap.Dispose();" not in pokepark:
    problems.append("PokeparkSpriteService.cs: stale, unpublished animation sheet frames are not disposed after trim")

# Large Bank wallpapers and item images must release native allocations on trim.
bank_box_art = (ROOT / "src" / "PKForge.App" / "Views" / "BankBoxArt.cs").read_text(encoding="utf-8")
chip_items = (ROOT / "src" / "PKForge.App" / "Views" / "BankChip.cs").read_text(encoding="utf-8")
box_overview = (ROOT / "src" / "PKForge.App" / "Views" / "BoxOverview.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Pictures, TrimMemory)", "generation == _generation", "if (!accepted) bitmap?.Dispose();"):
    if marker not in bank_box_art:
        problems.append(f"BankBoxArt.cs: missing trim-generation safeguard: {marker}")
for marker in ("ArtMemory.OnTrim(Made, TrimMemory)", "generation == _generation", "if (!accepted) made?.Item1.Dispose();",
               "bitmap?.Dispose();"):
    if marker not in chip_items:
        problems.append(f"BankChip.ChipItems: missing trim/ownership safeguard: {marker}")
if "ArtMemory.OnTrim(Icons" not in box_overview or "lock (Icons) Icons.Clear();" not in box_overview:
    problems.append("BoxOverview.cs: per-cell icon subsets retain the Showdown sheet across memory trim")


# DialPictures and EvolutionPictures are shared, async-loaded image caches. Completions must
# mutate under a gate, fan out all waiters and discard results started before memory trim.
dial_pictures = (ROOT / "src" / "PKForge.App" / "Views" / "DialKit.cs").read_text(encoding="utf-8")
for marker in ("static DialPictures() => ArtMemory.OnTrim(Made, TrimMemory)", "lock (Gate)",
               "generation == _generation", "if (!accepted) made?.Dispose();",
               "MainThread.BeginInvokeOnMainThread"):
    if marker not in dial_pictures:
        problems.append(f"DialPictures: missing thread/cache safeguard: {marker}")

evolution_pictures = (ROOT / "src" / "PKForge.App" / "Views" / "EvolutionPictures.cs").read_text(encoding="utf-8")
for marker in ("static EvolutionPictures() => ArtMemory.OnTrim(Made, TrimMemory)",
               "Dictionary<int, List<Action>> Loading", "waiters.Contains(ready)",
               "generation == _generation", "if (!accepted) made?.Image.Dispose();"):
    if marker not in evolution_pictures:
        problems.append(f"EvolutionPictures: missing waiter or trim safeguard: {marker}")


gift_art = (ROOT / "src" / "PKForge.App" / "Views" / "GiftArt.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Bundled, TrimBundled)", "ArtMemory.OnTrim(Items, TrimItems)",
               "ArtMemory.OnTrim(GameIcons, TrimGameIcons)", "generation == _bundledGeneration",
               "generation == _itemsGeneration", "generation == _gameIconsGeneration",
               "if (!accepted) art?.Image.Dispose();", "if (!accepted) image?.Dispose();",
               "Dictionary<string, List<Action>> ItemsLoading",
               "Dictionary<string, List<Action>> GameIconsLoading",
               "private const int ItemCacheCapacity = 128", "private const int GameIconCacheCapacity = 32"):
    if marker not in gift_art:
        problems.append(f"GiftArt.cs: missing memory/waiter/ownership safeguard: {marker}")


# GameIcons is a shared native-image cache and must be bounded/trim-aware.
game_icons = (APP / "Services" / "GameIcons.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Made, TrimMemory)", "private const int Capacity = 64",
               "generation != _generation", "Eviction.Enqueue(path)", "while (Made.Count > Capacity"):
    if marker not in game_icons:
        problems.append(f"GameIcons.cs: missing trim/budget/generation guard: {marker}")

# A failing keeper must not prevent the other native image caches from releasing.
art_memory = (APP / "Services" / "ArtMemory.cs").read_text(encoding="utf-8")
if "catch (Exception error) when (error is not OutOfMemoryException)" not in art_memory:
    problems.append("ArtMemory.cs: one failing cache callback can prevent later caches from trimming")
if "A picture cache failed to release on Android memory pressure" not in art_memory:
    problems.append("ArtMemory.cs: trim callback failures are not logged")

# File path reads also stay within the encoded-byte limit during the actual read.
decoder = (APP / "AppBitmapDecoder.cs").read_text(encoding="utf-8")
if "using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);" not in decoder or "return Decode(stream, maxPixels);" not in decoder:
    problems.append("AppBitmapDecoder.Decode(path): path input bypasses the bounded streaming reader")


asset_cache = (APP / "Services" / "AppAssetImageCache.cs").read_text(encoding="utf-8")
for marker in ("private const long RetainedPixelBudget = 32L * 1024 * 1024;",
               "private static readonly SemaphoreSlim DecodeGate = new(2, 2);",
               "checked((long)image.Width * image.Height * 4)",
               "_retainedBytes > RetainedPixelBudget",
               "await DecodeGate.WaitAsync().ConfigureAwait(false)",
               "finally { DecodeGate.Release(); }"):
    if marker not in asset_cache:
        problems.append(f"AppAssetImageCache.cs: missing Fire HD 10 memory/concurrency guard: {marker}")
if "return GetCore(key, () => Task.Run(async () =>" not in asset_cache:
    problems.append("AppAssetImageCache.Get: packaged-asset open can start synchronously on the UI/render thread")
if "await FileSystem.OpenAppPackageFileAsync(assetPath).ConfigureAwait(false)" not in asset_cache:
    problems.append("AppAssetImageCache.Get: packaged asset loader is missing its async platform open")

game_icons_source = (APP / "Services" / "GameIcons.cs").read_text(encoding="utf-8")
for marker in ("private static readonly SemaphoreSlim DecodeGate = new(1, 1);",
               "await DecodeGate.WaitAsync().ConfigureAwait(false)",
               "finally { DecodeGate.Release(); }"):
    if marker not in game_icons_source:
        problems.append(f"GameIcons: full-size art decodes are not serialized: {marker}")
read_async_start = game_icons_source.find("private static async Task<SKImage?> ReadAsync(")
read_async_end = game_icons_source.find("private static SKImage? Read(", read_async_start)
read_async = game_icons_source[read_async_start:read_async_end] if read_async_start >= 0 and read_async_end > read_async_start else ""
if "Made.TryGetValue(path, out var cached)" not in read_async or "var image = Read(path);" not in read_async:
    problems.append("GameIcons.ReadAsync: cache lookup/decode must be serialized under the decode gate")
for marker in ("Task.Run(async () =>", "GameArt.GetIconAsync(save).ConfigureAwait(false)",
               "GameArt.GetIconAsync(game).ConfigureAwait(false)"):
    if marker not in game_icons_source:
        problems.append(f"GameIcons.OfAsync: path resolution may start on the UI thread: {marker}")

home_cover_cache = (APP / "Services" / "HomeStageCoverCache.cs").read_text(encoding="utf-8")
if "_ = Task.Run(() => LoadAsync(key, generation, load));" not in home_cover_cache:
    problems.append("HomeStageCoverCache.Get: async loader invocation is not moved off the render thread")

for marker in ("Dictionary<string, List<Action>> Waiters", "public static SKImage? GetFile(",
               "public static SKImage? GetGenerated(", "MainThread.BeginInvokeOnMainThread"):
    if marker not in asset_cache:
        problems.append(f"AppAssetImageCache.cs: missing worker/waiter cache contract: {marker}")
pksm_cache = (APP / "Services" / "PksmIconImageCache.cs").read_text(encoding="utf-8")
if "AppAssetImageCache.GetGenerated(" not in pksm_cache or "PksmIcons.GetPng(name, tint)" not in pksm_cache:
    problems.append("PksmIconImageCache.cs: PKSM bytes are not decoded through the worker cache")
for relative in ("Views/PadMenu.cs", "Views/CryButton.cs", "Views/SymbolArt.cs", "Views/LeanSheet.cs"):
    source = (APP / relative).read_text(encoding="utf-8")
    if "PksmIcons.GetPng(" in source:
        problems.append(f"{APP / relative}: synchronous PksmIcons.GetPng call remains in UI path")
if "AppAssetImageCache.GetFile(" not in (APP / "Views" / "PickerMenu.cs").read_text(encoding="utf-8"):
    problems.append("PickerMenu.cs: row image files are decoded synchronously")


# PKSM byte PNGs are loaded off the paint thread; cache entries are cleared on trim/theme change.
pksm_icons = (APP / "Views" / "PksmIcon.cs").read_text(encoding="utf-8")
if "ArtMemory.OnTrim(Png, TrimPng)" not in pksm_icons or "generation == _generation" not in pksm_icons:
    problems.append("PksmIcon.cs: PNG byte cache is not memory-trim/generation safe")
pksm_method = pksm_icons[pksm_icons.find("public static byte[] GetPng"):pksm_icons.find("public static ImageSource Source")]
raw_at = pksm_method.find("byte[] raw;")
result_at = pksm_method.find("byte[] result;")
locks = [i for i in range(len(pksm_method)) if pksm_method.startswith("lock (Gate)", i)]
if raw_at < 0 or result_at < 0 or len(locks) != 2 or locks[0] > raw_at or locks[1] < result_at:
    problems.append("PksmIcon.GetPng: cache locks do not bracket dictionary lookup/commit only")

pad_menu = (APP / "Views" / "PadMenu.cs").read_text(encoding="utf-8")
if "PksmIconImageCache.Get(" not in pad_menu or "PadMenuLine MakeLine(int index)" not in pad_menu:
    problems.append("PadMenu.cs: semantic icons do not asynchronously rebuild their cached row")
if "PksmIcons.GetPng(" in pad_menu:
    problems.append("PadMenu.cs: synchronous PKSM PNG decode remains")

picker_menu = (APP / "Views" / "PickerMenu.cs").read_text(encoding="utf-8")
if "AppAssetImageCache.GetFile(" not in picker_menu or "_lines.Remove(item)" not in picker_menu:
    problems.append("PickerMenu.cs: file icon loader does not rebuild its cached row on completion")
if "AppBitmapDecoder.Decode(path)" in picker_menu:
    problems.append("PickerMenu.cs: synchronous path decoding remains in the picker paint path")


if "ArtMemory.OnTrim(this, () =>" not in (APP / "Views" / "PadMenu.cs").read_text(encoding="utf-8"):
    problems.append("PadMenu.cs: open line models do not release their icons on trim")
if "_lines[i] = _lines[i] with { Icon = null };" not in (APP / "Views" / "PadMenu.cs").read_text(encoding="utf-8"):
    problems.append("PadMenu.cs: its trim handler retains row SKImages")
if "ArtMemory.OnTrim(this, () =>" not in picker_menu or "_lines.Clear();" not in picker_menu:
    problems.append("PickerMenu.cs: cached row SKImages are not released on trim")


# ChipArt is used by the Home status/header first paint and many Skia pages.
# It must delegate PKSM icon loads to the same worker-backed, trim-safe image cache.
chip_kit = (APP / "Views" / "ChipKit.cs").read_text(encoding="utf-8")
if 'PksmIconImageCache.Get(name, PksmIcons.White, "chip-art")' not in chip_kit:
    problems.append("ChipArt.IconImage: first-paint PKSM art is not worker-loaded")
if "using PKForge.App.Services;" not in chip_kit:
    problems.append("ChipKit.cs: worker-backed PKSM icon cache namespace is not imported")
if "PksmIcons.GetPng(" in chip_kit or "AppBitmapDecoder.Decode(" in chip_kit:
    problems.append("ChipArt.cs: synchronous PKSM package image loading/decoding remains in paint code")
if "ConcurrentDictionary<string, SKImage?> Icons" in chip_kit:
    problems.append("ChipArt: unbounded static SKImage icon cache bypasses trim-aware cache")

# Home-stage game covers are a shared UI cache: bounded, synchronized and generation fenced.
home_stage = (ROOT / "src" / "PKForge.App" / "Services" / "HomeStageCoverCache.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Covers, Trim)", "private const int Capacity = 48",
               "lock (Gate)", "generation == _generation", "Dictionary<string, List<Action>> Waiters",
               "ArtInvalidator.InvalidateAll()"):
    if marker not in home_stage:
        problems.append(f"HomeStageCoverCache.cs: missing cache/trim/waiter safeguard: {marker}")
if "HomeStageCoverCache.Get(" not in (APP / "Views" / "HomePage.Stage.cs").read_text(encoding="utf-8"):
    problems.append("HomePage.Stage.cs: save covers bypass the synchronized bounded cache")

# Save Dial ribbon thumbnails must never decode user files during paint and must release cache entries on trim.
save_dial_edit = (APP / "Views" / "SaveDial.Edit.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(SmallPictures, TrimSmallPictures)", "private const int SmallPictureCapacity = 48",
               "SmallPicture(string? path, Action loaded)", "Task.Run(() =>", "generation == _smallPictureGeneration",
               "if (!accepted) picture?.Image.Dispose();", "SmallPicture(picture, Redraw)"):
    if marker not in save_dial_edit:
        problems.append(f"SaveDial.Edit.cs: missing async ribbon-picture/cache safeguard: {marker}")
small_picture_start = save_dial_edit.find("internal static (SKImage Image, SKRectI Drawn)? SmallPicture")
small_loader_start = save_dial_edit.find("private static async Task LoadSmallPictureAsync", small_picture_start)
small_picture_request = save_dial_edit[small_picture_start:small_loader_start] if small_picture_start >= 0 and small_loader_start > small_picture_start else ""
small_picture_loader = save_dial_edit[small_loader_start:] if small_loader_start >= 0 else ""
if small_picture_start < 0 or small_loader_start <= small_picture_start or "AppBitmapDecoder.Decode(path)" in small_picture_request:
    problems.append("SaveDial.Edit.cs: synchronous ribbon-picture decode remains in the paint/request path")
# The actual file decode belongs in the async worker. Require it to remain inside
# Task.Run rather than treating the worker's decode as a synchronous paint decode.
worker_start = small_picture_loader.find("picture = await Task.Run(() =>")
worker_decode = small_picture_loader.find("AppBitmapDecoder.Decode(path)", worker_start)
worker_end = small_picture_loader.find("}).ConfigureAwait(false);", worker_start)
if worker_start < 0 or worker_decode < worker_start or worker_end < worker_decode:
    problems.append("SaveDial.Edit.cs: ribbon-picture file decode is not contained in the worker task")

# Memory trim callback/logging errors cannot prevent other keepers or the global repaint.
art_memory_source = (APP / "Services" / "ArtMemory.cs").read_text(encoding="utf-8")
if "catch (Exception loggingError) when (loggingError is not OutOfMemoryException)" not in art_memory_source:
    problems.append("ArtMemory.cs: trim error logging is not isolated")
if "ArtInvalidator.InvalidateAll();" not in art_memory_source:
    problems.append("ArtMemory.cs: UI surfaces are not invalidated after cache trimming")


# JsonSaveIdentityStore is explicitly resolved before Home is created. Its constructor
# must not read the persistent JSON file on the UI/startup thread.
identity_store = (ROOT / "src" / "PKForge.Infrastructure" / "JsonSaveIdentityStore.cs").read_text(encoding="utf-8")
constructor_start = identity_store.find("public JsonSaveIdentityStore(string? path)")
constructor_end = identity_store.find("public event Action<string>? Changed", constructor_start)
constructor = identity_store[constructor_start:constructor_end] if constructor_start >= 0 and constructor_end > constructor_start else ""
if "_loadTask = path is null ? Task.CompletedTask : Task.Run(LoadInBackground);" not in constructor:
    problems.append("JsonSaveIdentityStore: constructor still performs disk I/O synchronously")
if "_entries = Load(path);" in constructor:
    problems.append("JsonSaveIdentityStore: startup constructor directly reads save-identities.json")
if "public Task WhenLoaded => _loadTask;" not in identity_store:
    problems.append("JsonSaveIdentityStore: background identity loading has no completion contract")
if "private void EnsureLoaded()" not in identity_store or "_loadTask.GetAwaiter().GetResult();" not in identity_store:
    problems.append("JsonSaveIdentityStore: durable writes do not wait for initial load before replacing the file")
if "foreach (var id in changed) Changed?.Invoke(id);" not in identity_store:
    problems.append("JsonSaveIdentityStore: loaded identities do not notify a shelf that already scanned")

# Startup ordering is part of this device-specific compatibility contract. A dispatcher
# yield is not a rendered frame: the Android gate must observe a real decor-view draw,
# then post the queued work after the traversal returns.
HOME = APP / "Views" / "HomePage.cs"
home = HOME.read_text(encoding="utf-8")
required_startup = (
    "ViewTreeObserver.IOnDrawListener",
    "observer.AddOnDrawListener(listener)",
    "view.Post(() =>",
    "RunAfterFirstFrameAsync(name, action, generation)",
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

# Startup work is claimed only after the current appearance reaches its first draw.
if "private int _appearanceGeneration;" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: appearance generation guard is missing")
if "generation != Volatile.Read(ref _appearanceGeneration)" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: stale first-frame callbacks are not rejected")
if "foreach (var listener in _firstDrawListeners.ToArray()) listener.Detach();" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: first-draw listeners are not detached on disappearance")
if "_firstDrawListeners.Clear();" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: first-draw listener list is not cleared")
if "private static int _scannedOnce;" not in home or "Interlocked.CompareExchange(ref _scannedOnce, 1, 0)" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: initial save scan is not claimed inside its deferred callback")
if "private static int _updateCheckQueued;" not in home or "Interlocked.CompareExchange(ref _updateCheckQueued, 1, 0)" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: automatic update check is not one-shot after first draw")
if 'QueueAfterFirstFrame("automatic update check"' not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: automatic update check is not behind the first-draw gate")

# Diagnostic package channels must never query production release metadata.
domain_update = (ROOT / "src" / "PKForge.Domain" / "AppUpdate.cs").read_text(encoding="utf-8")
update_service = (APP / "Services" / "AppUpdateService.cs").read_text(encoding="utf-8")
if "IsDiagnosticPackageName" not in domain_update or "AppUpdateRules.IsDiagnosticPackageName(AppInfo.Current.PackageName)" not in update_service:
    problems.append("diagnostic APK updater exclusion is missing")

# All SpriteService decode entry points must honor the device's bounded decode semaphore.
sprite_source = (APP / "Services" / "SpriteService.cs").read_text(encoding="utf-8")
for label, start, end in (
    ("ball icon", "public void WarmBall(", "private static readonly HttpClient Http"),
    ("version sprite", "public bool TryGetVersionSprite(", "public bool TryGetShowdownFront("),
    ("Showdown icon sheet", "public bool TryGetShowdownIcon(", "public bool TryGetBdspIcon("),
):
    first = sprite_source.find(start)
    last = sprite_source.find(end, first + len(start))
    section = sprite_source[first:last] if first >= 0 and last > first else ""
    if "DecodeGate.WaitAsync()" not in section or "DecodeGate.Release()" not in section:
        problems.append(f"{APP / 'Services' / 'SpriteService.cs'}: {label} bypasses DecodeGate")

# Poképark retains native animation bitmaps: it must join the same low-memory trim path,
# cap retained pixels, and avoid keeping invalid portrait buffers.
park_source = (APP / "Services" / "PokeparkSpriteService.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(this, TrimMemory)", "private static readonly long PixelCapacity",
               "private void TrimSheets()", "generation == _cacheGeneration",
               "decoded.Dispose()", "private static readonly int Capacity = LowMemoryDevice ? 8 : 64"):
    if marker not in park_source:
        problems.append(f"{APP / 'Services' / 'PokeparkSpriteService.cs'}: missing memory safeguard: {marker}")

# Decoded dimensions are checked after the native decoder returns, before Skia allocates a second bitmap.
decoder_source = HELPER.read_text(encoding="utf-8")
if "private const long DefaultPixelLimit = 4_194_304;" not in decoder_source:
    problems.append(f"{HELPER.relative_to(ROOT)}: Fire HD 10 default pixel budget changed")
if "(long)width * height > limit" not in decoder_source:
    problems.append(f"{HELPER.relative_to(ROOT)}: actual decoded dimensions are not checked against the pixel budget")

# SAF cancellation registrations must be disposed by the request owner, not lost in callback races.
for picker_name in ("AndroidDocumentPicker.cs", "AndroidFolderPicker.cs"):
    picker = (APP / "Platforms" / "Android" / picker_name).read_text(encoding="utf-8")
    cancel_start = picker.find("private void Cancel")
    fail_start = picker.find("private void Fail")
    cancel_block = picker[cancel_start:fail_start]
    if "_cancellationRegistration = default;" in cancel_block or "_manyCancellationRegistration = default;" in cancel_block:
        problems.append(f"{picker_name}: cancellation callback discards its registration handle")
    if "abandonedRegistration.Dispose();" not in picker:
        problems.append(f"{picker_name}: pre-launch cancellation registration is not disposed")

# No synchronous async waits in app construction/paint setup; egg sprites load off-thread.
maui_program = (APP / "MauiProgram.cs").read_text(encoding="utf-8")
egg_sprite = (ROOT / "src" / "PKForge.Chrome" / "EggSprite.cs").read_text(encoding="utf-8")
paint_guard = (ROOT / "src" / "PKForge.App" / "Views" / "PaintGuard.cs").read_text(encoding="utf-8")
art_invalidator = (APP / "Services" / "ArtInvalidator.cs").read_text(encoding="utf-8")
if ".GetAwaiter().GetResult()" in maui_program or ".Result" in maui_program or ".Wait()" in maui_program:
    problems.append("MauiProgram.cs: synchronous wait can block app startup or first paint")
if "public static Func<string, Task<SKImage?>>? LoadAsync" not in egg_sprite or "_ = Task.Run(() => LoadFrameAsync(frame, load))" not in egg_sprite:
    problems.append("EggSprite: cache misses must decode on a worker without blocking paint")
if "EggSprite.FrameLoaded += ArtInvalidator.InvalidateAll" not in maui_program:
    problems.append("MauiProgram.cs: async egg completion is not connected to surface invalidation")
if "ArtInvalidator.Register(sender)" not in paint_guard or "MainThread.BeginInvokeOnMainThread" not in art_invalidator:
    problems.append("PaintGuard/ArtInvalidator: background art completion cannot safely repaint active surfaces")
if "System.IO.Compression.ZLibStream" not in (APP / "Services" / "ItemArt.cs").read_text(encoding="utf-8"):
    problems.append("ItemArt.cs: PNG IDAT must use zlib-wrapped data, not raw DEFLATE")

sprite_pack = (ROOT / "src" / "PKForge.App" / "Views" / "SpritePackScreen.cs").read_text(encoding="utf-8")
if "foreach (var image in _items.Values) image?.Dispose();" not in sprite_pack or "_items.Clear();" not in sprite_pack:
    problems.append("SpritePackScreen.cs: cached item SKImages are not released on close")
if "if (_isClosed) { picture.Dispose(); return; }" not in sprite_pack:
    problems.append("SpritePackScreen.cs: an async item image can repopulate a closed screen")


# EditorLab ribbon art is also requested during paint. Its disk read/decode must be off-thread,
# and its static bitmap cache must let go when Android reports memory pressure.
editor_lab = (ROOT / "src" / "PKForge.App" / "Views" / "EditorLab.cs").read_text(encoding="utf-8")
if "ArtMemory.OnTrim(Arts, TrimArts)" not in editor_lab:
    problems.append("EditorLab.cs: ribbon bitmap cache is not connected to memory trimming")
if "_ = Task.Run(() =>" not in editor_lab or "AppBitmapDecoder.Decode(path)" not in editor_lab:
    problems.append("EditorLab.cs: ribbon art is not loaded asynchronously")
if "catch (Exception error) when (error is not OutOfMemoryException)" not in editor_lab:
    problems.append("EditorLab.cs: ribbon art loader must not suppress out-of-memory failures")
if "private static SKBitmap? Art(string? path)" in editor_lab:
    problems.append("EditorLab.cs: synchronous ribbon-art paint loader remains")

# Common first-use painting assets must never block on OpenAppPackageFileAsync/GetResult.
for relative in (
    "Views/HomeTitleView.cs", "Views/HowToGetPaint.cs", "Views/LowerMonView.cs",
    "Views/MonSummaryView.cs", "Views/PlayStylePage.cs", "Views/GiftCloth.cs",
    "Views/AchievementsScreen.cs",
):
    source = (APP / relative).read_text(encoding="utf-8")
    if "OpenAppPackageFileAsync" in source and ".GetAwaiter().GetResult()" in source:
        problems.append(f"{APP / relative}: synchronous packaged-asset wait remains in UI code")
for marker in ("ArtMemory.OnTrim(Images, Trim)", "private const int Capacity = 128",
               "FileSystem.OpenAppPackageFileAsync(assetPath)", "ArtInvalidator.InvalidateAll()"):
    if marker not in (APP / "Services" / "AppAssetImageCache.cs").read_text(encoding="utf-8"):
        problems.append(f"AppAssetImageCache.cs: missing safeguard: {marker}")
if "PictureGate" not in (APP / "Views" / "HomeTitleView.cs").read_text(encoding="utf-8"):
    problems.append("HomeTitleView.cs: title image must be asynchronously loaded off the paint thread")


# Autopilot's bitmap caches are painted by the UI and must not synchronously open package assets.
autopilot_art = (ROOT / "src" / "PKForge.App" / "Views" / "AutopilotArt.cs").read_text(encoding="utf-8")
icon_start = autopilot_art.find("public static SKBitmap? Icon(")
icon_end = autopilot_art.find("public static void DrawIcon", icon_start)
icon_block = autopilot_art[icon_start:icon_end]
if "OpenAppPackageFileAsync" in icon_block and ".GetAwaiter().GetResult()" in icon_block:
    problems.append("AutopilotArt.Icon: synchronous package-file wait remains in paint path")
for marker in ("LoadingIcons", "generation == _iconGeneration", "ArtInvalidator.InvalidateAll()",
               "Icons.Clear();", "_iconGeneration++"):
    if marker not in autopilot_art:
        problems.append(f"AutopilotArt.cs: missing async/cache lifecycle safeguard: {marker}")
if "Icons.Clear(); } });" in autopilot_art:
    problems.append("AutopilotArt.cs: low-memory trim does not release the icon cache")


# SaveDial's shared art is fetched from paint paths and must not block opening the page.
save_dial = (ROOT / "src" / "PKForge.App" / "Views" / "SaveDial.cs").read_text(encoding="utf-8")
asset_start = save_dial.find("private static SKImage? Asset(")
asset_end = save_dial.find("\n    }", asset_start)
asset_block = save_dial[asset_start:asset_end]
if "OpenAppPackageFileAsync" in asset_block or ".GetAwaiter().GetResult()" in asset_block:
    problems.append("SaveDial.Asset: synchronous package-file wait remains in drawing path")
if "AppAssetImageCache.Get($" not in asset_block:
    problems.append("SaveDial.Asset: shared bounded asynchronous image cache is not used")

# SpriteService caches are shared native bitmaps. Trimming must fence work already in flight.
sprite_service = (APP / "Services" / "SpriteService.cs").read_text(encoding="utf-8")
for marker in ("private int _cacheGeneration;", "private int _iconSheetGeneration;",
               "generation == _cacheGeneration", "generation == _iconSheetGeneration",
               "if (!accepted) bitmap?.Dispose();", "public SpriteService() => ArtMemory.OnTrim(this, TrimMemory)"):
    if marker not in sprite_service:
        problems.append(f"SpriteService.cs: missing low-memory generation safeguard: {marker}")
for method_start, expected in (
    ("public void WarmBall(", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public void Warm(SpriteLook", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public bool TryGetVersionSprite(", "CompleteVersionLoad(key, generation, bitmap, known)"),
    ("public bool TryGetShowdownFront(", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public bool TryGetShinySprite(", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public bool TryGetBdspIcon(", "CompleteCacheLoad(\"bdsp-\" + file, generation, bitmap)"),
):
    start = sprite_service.find(method_start)
    candidates = [i for i in (sprite_service.find("\n    public ", start + 1), sprite_service.find("\n    private ", start + 1)) if i >= 0]
    end = min(candidates) if candidates else len(sprite_service)
    if start < 0 or expected not in sprite_service[start:end]:
        problems.append(f"SpriteService.cs: {method_start} is not completed through the generation-safe cache path")
if "_iconSheetLoading = false;" not in sprite_service or "waiting = [.. _iconSheetWaiters.Distinct()]" not in sprite_service:
    problems.append("SpriteService.cs: Showdown icon-sheet completion does not release its waiters")



# Pokepark memory-trim generation fences must release un-published native images immediately.
pokepark = (APP / "Services" / "PokeparkSpriteService.cs").read_text(encoding="utf-8")
if "if (!accepted) portrait?.Dispose();" not in pokepark:
    problems.append("PokeparkSpriteService.cs: stale portrait result is not disposed after trim")
if "if (!accepted && sheet is not null)" not in pokepark or "animation?.Bitmap.Dispose();" not in pokepark:
    problems.append("PokeparkSpriteService.cs: stale, unpublished animation sheet frames are not disposed after trim")

# Large Bank wallpapers and item images must release native allocations on trim.
bank_box_art = (ROOT / "src" / "PKForge.App" / "Views" / "BankBoxArt.cs").read_text(encoding="utf-8")
chip_items = (ROOT / "src" / "PKForge.App" / "Views" / "BankChip.cs").read_text(encoding="utf-8")
box_overview = (ROOT / "src" / "PKForge.App" / "Views" / "BoxOverview.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Pictures, TrimMemory)", "generation == _generation", "if (!accepted) bitmap?.Dispose();"):
    if marker not in bank_box_art:
        problems.append(f"BankBoxArt.cs: missing trim-generation safeguard: {marker}")
for marker in ("ArtMemory.OnTrim(Made, TrimMemory)", "generation == _generation", "if (!accepted) made?.Item1.Dispose();",
               "bitmap?.Dispose();"):
    if marker not in chip_items:
        problems.append(f"BankChip.ChipItems: missing trim/ownership safeguard: {marker}")
if "ArtMemory.OnTrim(Icons" not in box_overview or "lock (Icons) Icons.Clear();" not in box_overview:
    problems.append("BoxOverview.cs: per-cell icon subsets retain the Showdown sheet across memory trim")


# DialPictures and EvolutionPictures are shared, async-loaded image caches. Completions must
# mutate under a gate, fan out all waiters and discard results started before memory trim.
dial_pictures = (ROOT / "src" / "PKForge.App" / "Views" / "DialKit.cs").read_text(encoding="utf-8")
for marker in ("static DialPictures() => ArtMemory.OnTrim(Made, TrimMemory)", "lock (Gate)",
               "generation == _generation", "if (!accepted) made?.Dispose();",
               "MainThread.BeginInvokeOnMainThread"):
    if marker not in dial_pictures:
        problems.append(f"DialPictures: missing thread/cache safeguard: {marker}")

evolution_pictures = (ROOT / "src" / "PKForge.App" / "Views" / "EvolutionPictures.cs").read_text(encoding="utf-8")
for marker in ("static EvolutionPictures() => ArtMemory.OnTrim(Made, TrimMemory)",
               "Dictionary<int, List<Action>> Loading", "waiters.Contains(ready)",
               "generation == _generation", "if (!accepted) made?.Image.Dispose();"):
    if marker not in evolution_pictures:
        problems.append(f"EvolutionPictures: missing waiter or trim safeguard: {marker}")


gift_art = (ROOT / "src" / "PKForge.App" / "Views" / "GiftArt.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Bundled, TrimBundled)", "ArtMemory.OnTrim(Items, TrimItems)",
               "ArtMemory.OnTrim(GameIcons, TrimGameIcons)", "generation == _bundledGeneration",
               "generation == _itemsGeneration", "generation == _gameIconsGeneration",
               "if (!accepted) art?.Image.Dispose();", "if (!accepted) image?.Dispose();",
               "Dictionary<string, List<Action>> ItemsLoading",
               "Dictionary<string, List<Action>> GameIconsLoading",
               "private const int ItemCacheCapacity = 128", "private const int GameIconCacheCapacity = 32"):
    if marker not in gift_art:
        problems.append(f"GiftArt.cs: missing memory/waiter/ownership safeguard: {marker}")


# GameIcons is a shared native-image cache and must be bounded/trim-aware.
game_icons = (APP / "Services" / "GameIcons.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Made, TrimMemory)", "private const int Capacity = 64",
               "generation != _generation", "Eviction.Enqueue(path)", "while (Made.Count > Capacity"):
    if marker not in game_icons:
        problems.append(f"GameIcons.cs: missing trim/budget/generation guard: {marker}")

# A failing keeper must not prevent the other native image caches from releasing.
art_memory = (APP / "Services" / "ArtMemory.cs").read_text(encoding="utf-8")
if "catch (Exception error) when (error is not OutOfMemoryException)" not in art_memory:
    problems.append("ArtMemory.cs: one failing cache callback can prevent later caches from trimming")
if "A picture cache failed to release on Android memory pressure" not in art_memory:
    problems.append("ArtMemory.cs: trim callback failures are not logged")

# File path reads also stay within the encoded-byte limit during the actual read.
decoder = (APP / "AppBitmapDecoder.cs").read_text(encoding="utf-8")
if "using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);" not in decoder or "return Decode(stream, maxPixels);" not in decoder:
    problems.append("AppBitmapDecoder.Decode(path): path input bypasses the bounded streaming reader")


asset_cache = (APP / "Services" / "AppAssetImageCache.cs").read_text(encoding="utf-8")
for marker in ("private const long RetainedPixelBudget = 32L * 1024 * 1024;",
               "private static readonly SemaphoreSlim DecodeGate = new(2, 2);",
               "checked((long)image.Width * image.Height * 4)",
               "_retainedBytes > RetainedPixelBudget",
               "await DecodeGate.WaitAsync().ConfigureAwait(false)",
               "finally { DecodeGate.Release(); }"):
    if marker not in asset_cache:
        problems.append(f"AppAssetImageCache.cs: missing Fire HD 10 memory/concurrency guard: {marker}")
if "return GetCore(key, () => Task.Run(async () =>" not in asset_cache:
    problems.append("AppAssetImageCache.Get: packaged-asset open can start synchronously on the UI/render thread")
if "await FileSystem.OpenAppPackageFileAsync(assetPath).ConfigureAwait(false)" not in asset_cache:
    problems.append("AppAssetImageCache.Get: packaged asset loader is missing its async platform open")

game_icons_source = (APP / "Services" / "GameIcons.cs").read_text(encoding="utf-8")
for marker in ("private static readonly SemaphoreSlim DecodeGate = new(1, 1);",
               "await DecodeGate.WaitAsync().ConfigureAwait(false)",
               "finally { DecodeGate.Release(); }"):
    if marker not in game_icons_source:
        problems.append(f"GameIcons: full-size art decodes are not serialized: {marker}")
read_async_start = game_icons_source.find("private static async Task<SKImage?> ReadAsync(")
read_async_end = game_icons_source.find("private static SKImage? Read(", read_async_start)
read_async = game_icons_source[read_async_start:read_async_end] if read_async_start >= 0 and read_async_end > read_async_start else ""
if "Made.TryGetValue(path, out var cached)" not in read_async or "var image = Read(path);" not in read_async:
    problems.append("GameIcons.ReadAsync: cache lookup/decode must be serialized under the decode gate")
for marker in ("Task.Run(async () =>", "GameArt.GetIconAsync(save).ConfigureAwait(false)",
               "GameArt.GetIconAsync(game).ConfigureAwait(false)"):
    if marker not in game_icons_source:
        problems.append(f"GameIcons.OfAsync: path resolution may start on the UI thread: {marker}")

home_cover_cache = (APP / "Services" / "HomeStageCoverCache.cs").read_text(encoding="utf-8")
if "_ = Task.Run(() => LoadAsync(key, generation, load));" not in home_cover_cache:
    problems.append("HomeStageCoverCache.Get: async loader invocation is not moved off the render thread")

for marker in ("Dictionary<string, List<Action>> Waiters", "public static SKImage? GetFile(",
               "public static SKImage? GetGenerated(", "MainThread.BeginInvokeOnMainThread"):
    if marker not in asset_cache:
        problems.append(f"AppAssetImageCache.cs: missing worker/waiter cache contract: {marker}")
pksm_cache = (APP / "Services" / "PksmIconImageCache.cs").read_text(encoding="utf-8")
if "AppAssetImageCache.GetGenerated(" not in pksm_cache or "PksmIcons.GetPng(name, tint)" not in pksm_cache:
    problems.append("PksmIconImageCache.cs: PKSM bytes are not decoded through the worker cache")
for relative in ("Views/PadMenu.cs", "Views/CryButton.cs", "Views/SymbolArt.cs", "Views/LeanSheet.cs"):
    source = (APP / relative).read_text(encoding="utf-8")
    if "PksmIcons.GetPng(" in source:
        problems.append(f"{APP / relative}: synchronous PksmIcons.GetPng call remains in UI path")
if "AppAssetImageCache.GetFile(" not in (APP / "Views" / "PickerMenu.cs").read_text(encoding="utf-8"):
    problems.append("PickerMenu.cs: row image files are decoded synchronously")


# PKSM byte PNGs are loaded off the paint thread; cache entries are cleared on trim/theme change.
pksm_icons = (APP / "Views" / "PksmIcon.cs").read_text(encoding="utf-8")
if "ArtMemory.OnTrim(Png, TrimPng)" not in pksm_icons or "generation == _generation" not in pksm_icons:
    problems.append("PksmIcon.cs: PNG byte cache is not memory-trim/generation safe")
pksm_method = pksm_icons[pksm_icons.find("public static byte[] GetPng"):pksm_icons.find("public static ImageSource Source")]
raw_at = pksm_method.find("byte[] raw;")
result_at = pksm_method.find("byte[] result;")
locks = [i for i in range(len(pksm_method)) if pksm_method.startswith("lock (Gate)", i)]
if raw_at < 0 or result_at < 0 or len(locks) != 2 or locks[0] > raw_at or locks[1] < result_at:
    problems.append("PksmIcon.GetPng: cache locks do not bracket dictionary lookup/commit only")

pad_menu = (APP / "Views" / "PadMenu.cs").read_text(encoding="utf-8")
if "PksmIconImageCache.Get(" not in pad_menu or "PadMenuLine MakeLine(int index)" not in pad_menu:
    problems.append("PadMenu.cs: semantic icons do not asynchronously rebuild their cached row")
if "PksmIcons.GetPng(" in pad_menu:
    problems.append("PadMenu.cs: synchronous PKSM PNG decode remains")

picker_menu = (APP / "Views" / "PickerMenu.cs").read_text(encoding="utf-8")
if "AppAssetImageCache.GetFile(" not in picker_menu or "_lines.Remove(item)" not in picker_menu:
    problems.append("PickerMenu.cs: file icon loader does not rebuild its cached row on completion")
if "AppBitmapDecoder.Decode(path)" in picker_menu:
    problems.append("PickerMenu.cs: synchronous path decoding remains in the picker paint path")


if "ArtMemory.OnTrim(this, () =>" not in (APP / "Views" / "PadMenu.cs").read_text(encoding="utf-8"):
    problems.append("PadMenu.cs: open line models do not release their icons on trim")
if "_lines[i] = _lines[i] with { Icon = null };" not in (APP / "Views" / "PadMenu.cs").read_text(encoding="utf-8"):
    problems.append("PadMenu.cs: its trim handler retains row SKImages")
if "ArtMemory.OnTrim(this, () =>" not in picker_menu or "_lines.Clear();" not in picker_menu:
    problems.append("PickerMenu.cs: cached row SKImages are not released on trim")


# ChipArt is used by the Home status/header first paint and many Skia pages.
# It must delegate PKSM icon loads to the same worker-backed, trim-safe image cache.
chip_kit = (APP / "Views" / "ChipKit.cs").read_text(encoding="utf-8")
if 'PksmIconImageCache.Get(name, PksmIcons.White, "chip-art")' not in chip_kit:
    problems.append("ChipArt.IconImage: first-paint PKSM art is not worker-loaded")
if "using PKForge.App.Services;" not in chip_kit:
    problems.append("ChipKit.cs: worker-backed PKSM icon cache namespace is not imported")
if "PksmIcons.GetPng(" in chip_kit or "AppBitmapDecoder.Decode(" in chip_kit:
    problems.append("ChipArt.cs: synchronous PKSM package image loading/decoding remains in paint code")
if "ConcurrentDictionary<string, SKImage?> Icons" in chip_kit:
    problems.append("ChipArt: unbounded static SKImage icon cache bypasses trim-aware cache")

# Home-stage game covers are a shared UI cache: bounded, synchronized and generation fenced.
home_stage = (ROOT / "src" / "PKForge.App" / "Services" / "HomeStageCoverCache.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Covers, Trim)", "private const int Capacity = 48",
               "lock (Gate)", "generation == _generation", "Dictionary<string, List<Action>> Waiters",
               "ArtInvalidator.InvalidateAll()"):
    if marker not in home_stage:
        problems.append(f"HomeStageCoverCache.cs: missing cache/trim/waiter safeguard: {marker}")
if "HomeStageCoverCache.Get(" not in (APP / "Views" / "HomePage.Stage.cs").read_text(encoding="utf-8"):
    problems.append("HomePage.Stage.cs: save covers bypass the synchronized bounded cache")

# Save Dial ribbon thumbnails must never decode user files during paint and must release cache entries on trim.
save_dial_edit = (APP / "Views" / "SaveDial.Edit.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(SmallPictures, TrimSmallPictures)", "private const int SmallPictureCapacity = 48",
               "SmallPicture(string? path, Action loaded)", "Task.Run(() =>", "generation == _smallPictureGeneration",
               "if (!accepted) picture?.Image.Dispose();", "SmallPicture(picture, Redraw)"):
    if marker not in save_dial_edit:
        problems.append(f"SaveDial.Edit.cs: missing async ribbon-picture/cache safeguard: {marker}")
small_picture_start = save_dial_edit.find("internal static (SKImage Image, SKRectI Drawn)? SmallPicture")
small_loader_start = save_dial_edit.find("private static async Task LoadSmallPictureAsync", small_picture_start)
small_picture_request = save_dial_edit[small_picture_start:small_loader_start] if small_picture_start >= 0 and small_loader_start > small_picture_start else ""
small_picture_loader = save_dial_edit[small_loader_start:] if small_loader_start >= 0 else ""
if small_picture_start < 0 or small_loader_start <= small_picture_start or "AppBitmapDecoder.Decode(path)" in small_picture_request:
    problems.append("SaveDial.Edit.cs: synchronous ribbon-picture decode remains in the paint/request path")
# The actual file decode belongs in the async worker. Require it to remain inside
# Task.Run rather than treating the worker's decode as a synchronous paint decode.
worker_start = small_picture_loader.find("picture = await Task.Run(() =>")
worker_decode = small_picture_loader.find("AppBitmapDecoder.Decode(path)", worker_start)
worker_end = small_picture_loader.find("}).ConfigureAwait(false);", worker_start)
if worker_start < 0 or worker_decode < worker_start or worker_end < worker_decode:
    problems.append("SaveDial.Edit.cs: ribbon-picture file decode is not contained in the worker task")

# Memory trim callback/logging errors cannot prevent other keepers or the global repaint.
art_memory_source = (APP / "Services" / "ArtMemory.cs").read_text(encoding="utf-8")
if "catch (Exception loggingError) when (loggingError is not OutOfMemoryException)" not in art_memory_source:
    problems.append("ArtMemory.cs: trim error logging is not isolated")
if "ArtInvalidator.InvalidateAll();" not in art_memory_source:
    problems.append("ArtMemory.cs: UI surfaces are not invalidated after cache trimming")



# JsonSaveIdentityStore is explicitly resolved before Home is created. Its constructor
# must not read the persistent JSON file on the UI/startup thread.
identity_store = (ROOT / "src" / "PKForge.Infrastructure" / "JsonSaveIdentityStore.cs").read_text(encoding="utf-8")
constructor_start = identity_store.find("public JsonSaveIdentityStore(string? path)")
constructor_end = identity_store.find("public event Action<string>? Changed", constructor_start)
constructor = identity_store[constructor_start:constructor_end] if constructor_start >= 0 and constructor_end > constructor_start else ""
if "_loadTask = path is null ? Task.CompletedTask : Task.Run(LoadInBackground);" not in constructor:
    problems.append("JsonSaveIdentityStore: constructor still performs disk I/O synchronously")
if "_entries = Load(path);" in constructor:
    problems.append("JsonSaveIdentityStore: startup constructor directly reads save-identities.json")
if "public Task WhenLoaded => _loadTask;" not in identity_store:
    problems.append("JsonSaveIdentityStore: background identity loading has no completion contract")
if "private void EnsureLoaded()" not in identity_store or "_loadTask.GetAwaiter().GetResult();" not in identity_store:
    problems.append("JsonSaveIdentityStore: durable writes do not wait for initial load before replacing the file")
if "foreach (var id in changed) Changed?.Invoke(id);" not in identity_store:
    problems.append("JsonSaveIdentityStore: loaded identities do not notify a shelf that already scanned")

# Startup ordering is part of this device-specific compatibility contract. A dispatcher
# yield is not a rendered frame: the Android gate must observe a real decor-view draw,
# then post the queued work after the traversal returns.
HOME = APP / "Views" / "HomePage.cs"
home = HOME.read_text(encoding="utf-8")
required_startup = (
    "ViewTreeObserver.IOnDrawListener",
    "observer.AddOnDrawListener(listener)",
    "view.Post(() =>",
    "RunAfterFirstFrameAsync(name, action, generation)",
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

# Startup work is claimed only after the current appearance reaches its first draw.
if "private int _appearanceGeneration;" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: appearance generation guard is missing")
if "generation != Volatile.Read(ref _appearanceGeneration)" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: stale first-frame callbacks are not rejected")
if "foreach (var listener in _firstDrawListeners.ToArray()) listener.Detach();" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: first-draw listeners are not detached on disappearance")
if "_firstDrawListeners.Clear();" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: first-draw listener list is not cleared")
if "private static int _scannedOnce;" not in home or "Interlocked.CompareExchange(ref _scannedOnce, 1, 0)" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: initial save scan is not claimed inside its deferred callback")
if "private static int _updateCheckQueued;" not in home or "Interlocked.CompareExchange(ref _updateCheckQueued, 1, 0)" not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: automatic update check is not one-shot after first draw")
if 'QueueAfterFirstFrame("automatic update check"' not in home:
    problems.append(f"{HOME.relative_to(ROOT)}: automatic update check is not behind the first-draw gate")

# Diagnostic package channels must never query production release metadata.
domain_update = (ROOT / "src" / "PKForge.Domain" / "AppUpdate.cs").read_text(encoding="utf-8")
update_service = (APP / "Services" / "AppUpdateService.cs").read_text(encoding="utf-8")
if "IsDiagnosticPackageName" not in domain_update or "AppUpdateRules.IsDiagnosticPackageName(AppInfo.Current.PackageName)" not in update_service:
    problems.append("diagnostic APK updater exclusion is missing")

# All SpriteService decode entry points must honor the device's bounded decode semaphore.
sprite_source = (APP / "Services" / "SpriteService.cs").read_text(encoding="utf-8")
for label, start, end in (
    ("ball icon", "public void WarmBall(", "private static readonly HttpClient Http"),
    ("version sprite", "public bool TryGetVersionSprite(", "public bool TryGetShowdownFront("),
    ("Showdown icon sheet", "public bool TryGetShowdownIcon(", "public bool TryGetBdspIcon("),
):
    first = sprite_source.find(start)
    last = sprite_source.find(end, first + len(start))
    section = sprite_source[first:last] if first >= 0 and last > first else ""
    if "DecodeGate.WaitAsync()" not in section or "DecodeGate.Release()" not in section:
        problems.append(f"{APP / 'Services' / 'SpriteService.cs'}: {label} bypasses DecodeGate")

# Poképark retains native animation bitmaps: it must join the same low-memory trim path,
# cap retained pixels, and avoid keeping invalid portrait buffers.
park_source = (APP / "Services" / "PokeparkSpriteService.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(this, TrimMemory)", "private static readonly long PixelCapacity",
               "private void TrimSheets()", "generation == _cacheGeneration",
               "decoded.Dispose()", "private static readonly int Capacity = LowMemoryDevice ? 8 : 64"):
    if marker not in park_source:
        problems.append(f"{APP / 'Services' / 'PokeparkSpriteService.cs'}: missing memory safeguard: {marker}")

# Decoded dimensions are checked after the native decoder returns, before Skia allocates a second bitmap.
decoder_source = HELPER.read_text(encoding="utf-8")
if "private const long DefaultPixelLimit = 4_194_304;" not in decoder_source:
    problems.append(f"{HELPER.relative_to(ROOT)}: Fire HD 10 default pixel budget changed")
if "(long)width * height > limit" not in decoder_source:
    problems.append(f"{HELPER.relative_to(ROOT)}: actual decoded dimensions are not checked against the pixel budget")

# SAF cancellation registrations must be disposed by the request owner, not lost in callback races.
for picker_name in ("AndroidDocumentPicker.cs", "AndroidFolderPicker.cs"):
    picker = (APP / "Platforms" / "Android" / picker_name).read_text(encoding="utf-8")
    cancel_start = picker.find("private void Cancel")
    fail_start = picker.find("private void Fail")
    cancel_block = picker[cancel_start:fail_start]
    if "_cancellationRegistration = default;" in cancel_block or "_manyCancellationRegistration = default;" in cancel_block:
        problems.append(f"{picker_name}: cancellation callback discards its registration handle")
    if "abandonedRegistration.Dispose();" not in picker:
        problems.append(f"{picker_name}: pre-launch cancellation registration is not disposed")

# No synchronous async waits in app construction/paint setup; egg sprites load off-thread.
maui_program = (APP / "MauiProgram.cs").read_text(encoding="utf-8")
egg_sprite = (ROOT / "src" / "PKForge.Chrome" / "EggSprite.cs").read_text(encoding="utf-8")
paint_guard = (ROOT / "src" / "PKForge.App" / "Views" / "PaintGuard.cs").read_text(encoding="utf-8")
art_invalidator = (APP / "Services" / "ArtInvalidator.cs").read_text(encoding="utf-8")
if ".GetAwaiter().GetResult()" in maui_program or ".Result" in maui_program or ".Wait()" in maui_program:
    problems.append("MauiProgram.cs: synchronous wait can block app startup or first paint")
if "public static Func<string, Task<SKImage?>>? LoadAsync" not in egg_sprite or "_ = Task.Run(() => LoadFrameAsync(frame, load))" not in egg_sprite:
    problems.append("EggSprite: cache misses must decode on a worker without blocking paint")
if "EggSprite.FrameLoaded += ArtInvalidator.InvalidateAll" not in maui_program:
    problems.append("MauiProgram.cs: async egg completion is not connected to surface invalidation")
if "ArtInvalidator.Register(sender)" not in paint_guard or "MainThread.BeginInvokeOnMainThread" not in art_invalidator:
    problems.append("PaintGuard/ArtInvalidator: background art completion cannot safely repaint active surfaces")
if "System.IO.Compression.ZLibStream" not in (APP / "Services" / "ItemArt.cs").read_text(encoding="utf-8"):
    problems.append("ItemArt.cs: PNG IDAT must use zlib-wrapped data, not raw DEFLATE")

sprite_pack = (ROOT / "src" / "PKForge.App" / "Views" / "SpritePackScreen.cs").read_text(encoding="utf-8")
if "foreach (var image in _items.Values) image?.Dispose();" not in sprite_pack or "_items.Clear();" not in sprite_pack:
    problems.append("SpritePackScreen.cs: cached item SKImages are not released on close")
if "if (_isClosed) { picture.Dispose(); return; }" not in sprite_pack:
    problems.append("SpritePackScreen.cs: an async item image can repopulate a closed screen")


# EditorLab ribbon art is also requested during paint. Its disk read/decode must be off-thread,
# and its static bitmap cache must let go when Android reports memory pressure.
editor_lab = (ROOT / "src" / "PKForge.App" / "Views" / "EditorLab.cs").read_text(encoding="utf-8")
if "ArtMemory.OnTrim(Arts, TrimArts)" not in editor_lab:
    problems.append("EditorLab.cs: ribbon bitmap cache is not connected to memory trimming")
if "_ = Task.Run(() =>" not in editor_lab or "AppBitmapDecoder.Decode(path)" not in editor_lab:
    problems.append("EditorLab.cs: ribbon art is not loaded asynchronously")
if "catch (Exception error) when (error is not OutOfMemoryException)" not in editor_lab:
    problems.append("EditorLab.cs: ribbon art loader must not suppress out-of-memory failures")
if "private static SKBitmap? Art(string? path)" in editor_lab:
    problems.append("EditorLab.cs: synchronous ribbon-art paint loader remains")

# Common first-use painting assets must never block on OpenAppPackageFileAsync/GetResult.
for relative in (
    "Views/HomeTitleView.cs", "Views/HowToGetPaint.cs", "Views/LowerMonView.cs",
    "Views/MonSummaryView.cs", "Views/PlayStylePage.cs", "Views/GiftCloth.cs",
    "Views/AchievementsScreen.cs",
):
    source = (APP / relative).read_text(encoding="utf-8")
    if "OpenAppPackageFileAsync" in source and ".GetAwaiter().GetResult()" in source:
        problems.append(f"{APP / relative}: synchronous packaged-asset wait remains in UI code")
for marker in ("ArtMemory.OnTrim(Images, Trim)", "private const int Capacity = 128",
               "FileSystem.OpenAppPackageFileAsync(assetPath)", "ArtInvalidator.InvalidateAll()"):
    if marker not in (APP / "Services" / "AppAssetImageCache.cs").read_text(encoding="utf-8"):
        problems.append(f"AppAssetImageCache.cs: missing safeguard: {marker}")
if "PictureGate" not in (APP / "Views" / "HomeTitleView.cs").read_text(encoding="utf-8"):
    problems.append("HomeTitleView.cs: title image must be asynchronously loaded off the paint thread")


# Autopilot's bitmap caches are painted by the UI and must not synchronously open package assets.
autopilot_art = (ROOT / "src" / "PKForge.App" / "Views" / "AutopilotArt.cs").read_text(encoding="utf-8")
icon_start = autopilot_art.find("public static SKBitmap? Icon(")
icon_end = autopilot_art.find("public static void DrawIcon", icon_start)
icon_block = autopilot_art[icon_start:icon_end]
if "OpenAppPackageFileAsync" in icon_block and ".GetAwaiter().GetResult()" in icon_block:
    problems.append("AutopilotArt.Icon: synchronous package-file wait remains in paint path")
for marker in ("LoadingIcons", "generation == _iconGeneration", "ArtInvalidator.InvalidateAll()",
               "Icons.Clear();", "_iconGeneration++"):
    if marker not in autopilot_art:
        problems.append(f"AutopilotArt.cs: missing async/cache lifecycle safeguard: {marker}")
if "Icons.Clear(); } });" in autopilot_art:
    problems.append("AutopilotArt.cs: low-memory trim does not release the icon cache")


# SaveDial's shared art is fetched from paint paths and must not block opening the page.
save_dial = (ROOT / "src" / "PKForge.App" / "Views" / "SaveDial.cs").read_text(encoding="utf-8")
asset_start = save_dial.find("private static SKImage? Asset(")
asset_end = save_dial.find("\n    }", asset_start)
asset_block = save_dial[asset_start:asset_end]
if "OpenAppPackageFileAsync" in asset_block or ".GetAwaiter().GetResult()" in asset_block:
    problems.append("SaveDial.Asset: synchronous package-file wait remains in drawing path")
if "AppAssetImageCache.Get($" not in asset_block:
    problems.append("SaveDial.Asset: shared bounded asynchronous image cache is not used")

# SpriteService caches are shared native bitmaps. Trimming must fence work already in flight.
sprite_service = (APP / "Services" / "SpriteService.cs").read_text(encoding="utf-8")
for marker in ("private int _cacheGeneration;", "private int _iconSheetGeneration;",
               "generation == _cacheGeneration", "generation == _iconSheetGeneration",
               "if (!accepted) bitmap?.Dispose();", "public SpriteService() => ArtMemory.OnTrim(this, TrimMemory)"):
    if marker not in sprite_service:
        problems.append(f"SpriteService.cs: missing low-memory generation safeguard: {marker}")
for method_start, expected in (
    ("public void WarmBall(", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public void Warm(SpriteLook", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public bool TryGetVersionSprite(", "CompleteVersionLoad(key, generation, bitmap, known)"),
    ("public bool TryGetShowdownFront(", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public bool TryGetShinySprite(", "CompleteCacheLoad(key, generation, bitmap)"),
    ("public bool TryGetBdspIcon(", "CompleteCacheLoad(\"bdsp-\" + file, generation, bitmap)"),
):
    start = sprite_service.find(method_start)
    candidates = [i for i in (sprite_service.find("\n    public ", start + 1), sprite_service.find("\n    private ", start + 1)) if i >= 0]
    end = min(candidates) if candidates else len(sprite_service)
    if start < 0 or expected not in sprite_service[start:end]:
        problems.append(f"SpriteService.cs: {method_start} is not completed through the generation-safe cache path")
if "_iconSheetLoading = false;" not in sprite_service or "waiting = [.. _iconSheetWaiters.Distinct()]" not in sprite_service:
    problems.append("SpriteService.cs: Showdown icon-sheet completion does not release its waiters")



# Pokepark memory-trim generation fences must release un-published native images immediately.
pokepark = (APP / "Services" / "PokeparkSpriteService.cs").read_text(encoding="utf-8")
if "if (!accepted) portrait?.Dispose();" not in pokepark:
    problems.append("PokeparkSpriteService.cs: stale portrait result is not disposed after trim")
if "if (!accepted && sheet is not null)" not in pokepark or "animation?.Bitmap.Dispose();" not in pokepark:
    problems.append("PokeparkSpriteService.cs: stale, unpublished animation sheet frames are not disposed after trim")

# Large Bank wallpapers and item images must release native allocations on trim.
bank_box_art = (ROOT / "src" / "PKForge.App" / "Views" / "BankBoxArt.cs").read_text(encoding="utf-8")
chip_items = (ROOT / "src" / "PKForge.App" / "Views" / "BankChip.cs").read_text(encoding="utf-8")
box_overview = (ROOT / "src" / "PKForge.App" / "Views" / "BoxOverview.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Pictures, TrimMemory)", "generation == _generation", "if (!accepted) bitmap?.Dispose();"):
    if marker not in bank_box_art:
        problems.append(f"BankBoxArt.cs: missing trim-generation safeguard: {marker}")
for marker in ("ArtMemory.OnTrim(Made, TrimMemory)", "generation == _generation", "if (!accepted) made?.Item1.Dispose();",
               "bitmap?.Dispose();"):
    if marker not in chip_items:
        problems.append(f"BankChip.ChipItems: missing trim/ownership safeguard: {marker}")
if "ArtMemory.OnTrim(Icons" not in box_overview or "lock (Icons) Icons.Clear();" not in box_overview:
    problems.append("BoxOverview.cs: per-cell icon subsets retain the Showdown sheet across memory trim")


# DialPictures and EvolutionPictures are shared, async-loaded image caches. Completions must
# mutate under a gate, fan out all waiters and discard results started before memory trim.
dial_pictures = (ROOT / "src" / "PKForge.App" / "Views" / "DialKit.cs").read_text(encoding="utf-8")
for marker in ("static DialPictures() => ArtMemory.OnTrim(Made, TrimMemory)", "lock (Gate)",
               "generation == _generation", "if (!accepted) made?.Dispose();",
               "MainThread.BeginInvokeOnMainThread"):
    if marker not in dial_pictures:
        problems.append(f"DialPictures: missing thread/cache safeguard: {marker}")

evolution_pictures = (ROOT / "src" / "PKForge.App" / "Views" / "EvolutionPictures.cs").read_text(encoding="utf-8")
for marker in ("static EvolutionPictures() => ArtMemory.OnTrim(Made, TrimMemory)",
               "Dictionary<int, List<Action>> Loading", "waiters.Contains(ready)",
               "generation == _generation", "if (!accepted) made?.Image.Dispose();"):
    if marker not in evolution_pictures:
        problems.append(f"EvolutionPictures: missing waiter or trim safeguard: {marker}")


gift_art = (ROOT / "src" / "PKForge.App" / "Views" / "GiftArt.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Bundled, TrimBundled)", "ArtMemory.OnTrim(Items, TrimItems)",
               "ArtMemory.OnTrim(GameIcons, TrimGameIcons)", "generation == _bundledGeneration",
               "generation == _itemsGeneration", "generation == _gameIconsGeneration",
               "if (!accepted) art?.Image.Dispose();", "if (!accepted) image?.Dispose();",
               "Dictionary<string, List<Action>> ItemsLoading",
               "Dictionary<string, List<Action>> GameIconsLoading",
               "private const int ItemCacheCapacity = 128", "private const int GameIconCacheCapacity = 32"):
    if marker not in gift_art:
        problems.append(f"GiftArt.cs: missing memory/waiter/ownership safeguard: {marker}")


# GameIcons is a shared native-image cache and must be bounded/trim-aware.
game_icons = (APP / "Services" / "GameIcons.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Made, TrimMemory)", "private const int Capacity = 64",
               "generation != _generation", "Eviction.Enqueue(path)", "while (Made.Count > Capacity"):
    if marker not in game_icons:
        problems.append(f"GameIcons.cs: missing trim/budget/generation guard: {marker}")

# A failing keeper must not prevent the other native image caches from releasing.
art_memory = (APP / "Services" / "ArtMemory.cs").read_text(encoding="utf-8")
if "catch (Exception error) when (error is not OutOfMemoryException)" not in art_memory:
    problems.append("ArtMemory.cs: one failing cache callback can prevent later caches from trimming")
if "A picture cache failed to release on Android memory pressure" not in art_memory:
    problems.append("ArtMemory.cs: trim callback failures are not logged")

# File path reads also stay within the encoded-byte limit during the actual read.
decoder = (APP / "AppBitmapDecoder.cs").read_text(encoding="utf-8")
if "using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);" not in decoder or "return Decode(stream, maxPixels);" not in decoder:
    problems.append("AppBitmapDecoder.Decode(path): path input bypasses the bounded streaming reader")


asset_cache = (APP / "Services" / "AppAssetImageCache.cs").read_text(encoding="utf-8")
for marker in ("private const long RetainedPixelBudget = 32L * 1024 * 1024;",
               "private static readonly SemaphoreSlim DecodeGate = new(2, 2);",
               "checked((long)image.Width * image.Height * 4)",
               "_retainedBytes > RetainedPixelBudget",
               "await DecodeGate.WaitAsync().ConfigureAwait(false)",
               "finally { DecodeGate.Release(); }"):
    if marker not in asset_cache:
        problems.append(f"AppAssetImageCache.cs: missing Fire HD 10 memory/concurrency guard: {marker}")
if "return GetCore(key, () => Task.Run(async () =>" not in asset_cache:
    problems.append("AppAssetImageCache.Get: packaged-asset open can start synchronously on the UI/render thread")
if "await FileSystem.OpenAppPackageFileAsync(assetPath).ConfigureAwait(false)" not in asset_cache:
    problems.append("AppAssetImageCache.Get: packaged asset loader is missing its async platform open")

game_icons_source = (APP / "Services" / "GameIcons.cs").read_text(encoding="utf-8")
for marker in ("private static readonly SemaphoreSlim DecodeGate = new(1, 1);",
               "await DecodeGate.WaitAsync().ConfigureAwait(false)",
               "finally { DecodeGate.Release(); }"):
    if marker not in game_icons_source:
        problems.append(f"GameIcons: full-size art decodes are not serialized: {marker}")
read_async_start = game_icons_source.find("private static async Task<SKImage?> ReadAsync(")
read_async_end = game_icons_source.find("private static SKImage? Read(", read_async_start)
read_async = game_icons_source[read_async_start:read_async_end] if read_async_start >= 0 and read_async_end > read_async_start else ""
if "Made.TryGetValue(path, out var cached)" not in read_async or "var image = Read(path);" not in read_async:
    problems.append("GameIcons.ReadAsync: cache lookup/decode must be serialized under the decode gate")
for marker in ("Task.Run(async () =>", "GameArt.GetIconAsync(save).ConfigureAwait(false)",
               "GameArt.GetIconAsync(game).ConfigureAwait(false)"):
    if marker not in game_icons_source:
        problems.append(f"GameIcons.OfAsync: path resolution may start on the UI thread: {marker}")

home_cover_cache = (APP / "Services" / "HomeStageCoverCache.cs").read_text(encoding="utf-8")
if "_ = Task.Run(() => LoadAsync(key, generation, load));" not in home_cover_cache:
    problems.append("HomeStageCoverCache.Get: async loader invocation is not moved off the render thread")

for marker in ("Dictionary<string, List<Action>> Waiters", "public static SKImage? GetFile(",
               "public static SKImage? GetGenerated(", "MainThread.BeginInvokeOnMainThread"):
    if marker not in asset_cache:
        problems.append(f"AppAssetImageCache.cs: missing worker/waiter cache contract: {marker}")
pksm_cache = (APP / "Services" / "PksmIconImageCache.cs").read_text(encoding="utf-8")
if "AppAssetImageCache.GetGenerated(" not in pksm_cache or "PksmIcons.GetPng(name, tint)" not in pksm_cache:
    problems.append("PksmIconImageCache.cs: PKSM bytes are not decoded through the worker cache")
for relative in ("Views/PadMenu.cs", "Views/CryButton.cs", "Views/SymbolArt.cs", "Views/LeanSheet.cs"):
    source = (APP / relative).read_text(encoding="utf-8")
    if "PksmIcons.GetPng(" in source:
        problems.append(f"{APP / relative}: synchronous PksmIcons.GetPng call remains in UI path")
if "AppAssetImageCache.GetFile(" not in (APP / "Views" / "PickerMenu.cs").read_text(encoding="utf-8"):
    problems.append("PickerMenu.cs: row image files are decoded synchronously")


# PKSM byte PNGs are loaded off the paint thread; cache entries are cleared on trim/theme change.
pksm_icons = (APP / "Views" / "PksmIcon.cs").read_text(encoding="utf-8")
if "ArtMemory.OnTrim(Png, TrimPng)" not in pksm_icons or "generation == _generation" not in pksm_icons:
    problems.append("PksmIcon.cs: PNG byte cache is not memory-trim/generation safe")
pksm_method = pksm_icons[pksm_icons.find("public static byte[] GetPng"):pksm_icons.find("public static ImageSource Source")]
raw_at = pksm_method.find("byte[] raw;")
result_at = pksm_method.find("byte[] result;")
locks = [i for i in range(len(pksm_method)) if pksm_method.startswith("lock (Gate)", i)]
if raw_at < 0 or result_at < 0 or len(locks) != 2 or locks[0] > raw_at or locks[1] < result_at:
    problems.append("PksmIcon.GetPng: cache locks do not bracket dictionary lookup/commit only")

pad_menu = (APP / "Views" / "PadMenu.cs").read_text(encoding="utf-8")
if "PksmIconImageCache.Get(" not in pad_menu or "PadMenuLine MakeLine(int index)" not in pad_menu:
    problems.append("PadMenu.cs: semantic icons do not asynchronously rebuild their cached row")
if "PksmIcons.GetPng(" in pad_menu:
    problems.append("PadMenu.cs: synchronous PKSM PNG decode remains")

picker_menu = (APP / "Views" / "PickerMenu.cs").read_text(encoding="utf-8")
if "AppAssetImageCache.GetFile(" not in picker_menu or "_lines.Remove(item)" not in picker_menu:
    problems.append("PickerMenu.cs: file icon loader does not rebuild its cached row on completion")
if "AppBitmapDecoder.Decode(path)" in picker_menu:
    problems.append("PickerMenu.cs: synchronous path decoding remains in the picker paint path")


if "ArtMemory.OnTrim(this, () =>" not in (APP / "Views" / "PadMenu.cs").read_text(encoding="utf-8"):
    problems.append("PadMenu.cs: open line models do not release their icons on trim")
if "_lines[i] = _lines[i] with { Icon = null };" not in (APP / "Views" / "PadMenu.cs").read_text(encoding="utf-8"):
    problems.append("PadMenu.cs: its trim handler retains row SKImages")
if "ArtMemory.OnTrim(this, () =>" not in picker_menu or "_lines.Clear();" not in picker_menu:
    problems.append("PickerMenu.cs: cached row SKImages are not released on trim")


# ChipArt is used by the Home status/header first paint and many Skia pages.
# It must delegate PKSM icon loads to the same worker-backed, trim-safe image cache.
chip_kit = (APP / "Views" / "ChipKit.cs").read_text(encoding="utf-8")
if 'PksmIconImageCache.Get(name, PksmIcons.White, "chip-art")' not in chip_kit:
    problems.append("ChipArt.IconImage: first-paint PKSM art is not worker-loaded")
if "using PKForge.App.Services;" not in chip_kit:
    problems.append("ChipKit.cs: worker-backed PKSM icon cache namespace is not imported")
if "PksmIcons.GetPng(" in chip_kit or "AppBitmapDecoder.Decode(" in chip_kit:
    problems.append("ChipArt.cs: synchronous PKSM package image loading/decoding remains in paint code")
if "ConcurrentDictionary<string, SKImage?> Icons" in chip_kit:
    problems.append("ChipArt: unbounded static SKImage icon cache bypasses trim-aware cache")

# Home-stage game covers are a shared UI cache: bounded, synchronized and generation fenced.
home_stage = (ROOT / "src" / "PKForge.App" / "Services" / "HomeStageCoverCache.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(Covers, Trim)", "private const int Capacity = 48",
               "lock (Gate)", "generation == _generation", "Dictionary<string, List<Action>> Waiters",
               "ArtInvalidator.InvalidateAll()"):
    if marker not in home_stage:
        problems.append(f"HomeStageCoverCache.cs: missing cache/trim/waiter safeguard: {marker}")
if "HomeStageCoverCache.Get(" not in (APP / "Views" / "HomePage.Stage.cs").read_text(encoding="utf-8"):
    problems.append("HomePage.Stage.cs: save covers bypass the synchronized bounded cache")

# Save Dial ribbon thumbnails must never decode user files during paint and must release cache entries on trim.
save_dial_edit = (APP / "Views" / "SaveDial.Edit.cs").read_text(encoding="utf-8")
for marker in ("ArtMemory.OnTrim(SmallPictures, TrimSmallPictures)", "private const int SmallPictureCapacity = 48",
               "SmallPicture(string? path, Action loaded)", "Task.Run(() =>", "generation == _smallPictureGeneration",
               "if (!accepted) picture?.Image.Dispose();", "SmallPicture(picture, Redraw)"):
    if marker not in save_dial_edit:
        problems.append(f"SaveDial.Edit.cs: missing async ribbon-picture/cache safeguard: {marker}")
small_picture_start = save_dial_edit.find("internal static (SKImage Image, SKRectI Drawn)? SmallPicture")
small_loader_start = save_dial_edit.find("private static async Task LoadSmallPictureAsync", small_picture_start)
small_picture_request = save_dial_edit[small_picture_start:small_loader_start] if small_picture_start >= 0 and small_loader_start > small_picture_start else ""
small_picture_loader = save_dial_edit[small_loader_start:] if small_loader_start >= 0 else ""
if small_picture_start < 0 or small_loader_start <= small_picture_start or "AppBitmapDecoder.Decode(path)" in small_picture_request:
    problems.append("SaveDial.Edit.cs: synchronous ribbon-picture decode remains in the paint/request path")
# The actual file decode belongs in the async worker. Require it to remain inside
# Task.Run rather than treating the worker's decode as a synchronous paint decode.
worker_start = small_picture_loader.find("picture = await Task.Run(() =>")
worker_decode = small_picture_loader.find("AppBitmapDecoder.Decode(path)", worker_start)
worker_end = small_picture_loader.find("}).ConfigureAwait(false);", worker_start)
if worker_start < 0 or worker_decode < worker_start or worker_end < worker_decode:
    problems.append("SaveDial.Edit.cs: ribbon-picture file decode is not contained in the worker task")

# Memory trim callback/logging errors cannot prevent other keepers or the global repaint.
art_memory_source = (APP / "Services" / "ArtMemory.cs").read_text(encoding="utf-8")
if "catch (Exception loggingError) when (loggingError is not OutOfMemoryException)" not in art_memory_source:
    problems.append("ArtMemory.cs: trim error logging is not isolated")
if "ArtInvalidator.InvalidateAll();" not in art_memory_source:
    problems.append("ArtMemory.cs: UI surfaces are not invalidated after cache trimming")

if problems:
    print("\n".join(problems))
    sys.exit(1)
print("Fire HD 10 source guard passed: decoder, startup/lifecycle, async UI art, trim-safe caches, native ownership, ARMv7 and API 22.")
