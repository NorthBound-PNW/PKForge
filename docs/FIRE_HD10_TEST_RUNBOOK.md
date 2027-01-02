undefined

- Trigger Android memory trim while a bundled sprite, ball icon, version-sprite download, shiny sprite, BDSP add-on sprite and Showdown icon sheet are loading. None of the pre-trim workers may repopulate the caches; their waiting surfaces must be notified so current requests can retry.


- The regression checks must compile with nullable analysis and warnings-as-errors on the Fire HD 10 Android target. In particular, confirm the Pokepark pending-list completion handles the nullable result of Dictionary.Remove(out value) and picker state no longer contains unused launch flags.


- Trigger Android memory trim during an in-flight Pokepark sheet and portrait load. Confirm the stale result is rejected and immediately disposed, then that its completion redraws the visible page so the current cache generation can reload.


- Trigger Android memory trim while loading a wallpaper and a ChipItems picture. Confirm stale completions are discarded, pending views re-request the assets, and temporary decoded bitmaps do not accumulate.
- Trigger memory trim after Showdown icon cells have been cut by BoxOverview. Confirm the subset map is cleared so the icon sheet can be released and reloaded on demand.


- Open two UI surfaces that request the same not-yet-loaded DialPictures and EvolutionPictures asset. Both must redraw after the single shared load completes. Trigger memory trim during those loads; stale images must be disposed and callers must retry against the new generation.


- Preload Mystery Gift flags/egg, then load more than 128 unique item images and 32 unique game icons. Confirm the caches remain bounded and the visible card/ribbon redraws on completion.
- Trigger Android memory trim during bundled, item and game-icon loads. Confirm stale completions are discarded, all waiters are notified, and a later request reloads into the current cache generation.


- Load more than 64 distinct game icons, then trigger Android memory trim while another game icon is decoding. Verify the cache remains bounded and no pre-trim image is restored.
- Simulate a non-OOM exception from one trim keeper and verify later keepers still run.
- Replace/grow an image file during decoding in a controlled test and verify the streaming reader never buffers more than the encoded-byte cap.


- Open a large menu and verify cry, semantic, symbol and native emulator icons do not block first paint; they should appear after worker loading.
- Continue to exercise large PickerMenus with uncached row-file icons; confirm the new worker file loader is used and callbacks can rebuild a cached row.


- Open a large menu containing uncached semantic icons; confirm it paints immediately and each line is rebuilt once the matching icon is loaded.
- Open and scroll a large PickerMenu with new file-backed art; confirm row models refresh on image completion and stale pre-trim loads retry.


- Keep a large PadMenu and PickerMenu open with many row icons, trigger Android memory trim, and verify row-held image references clear and visible icons reload without stale-image or row-layout errors.


- Exercise Home's shelf on both touch and controller layouts with repeated rescan/reordering of save cards. Confirm simultaneous cover requests for the same document are deduplicated and the cache remains capped at 48.
- Open Save Dial's ribbon editor with uncached user art. Confirm the first paint does not decode the path synchronously, and that each image appears after the editor's redraw callback.
- Trigger memory trim while ribbon images and Home covers are loading. Confirm stale results are discarded/retried and no cached layer pins pre-trim image references.


## Pre-install qualification gate — strict Fire HD 10 acceptance

A diagnostic APK is **not eligible for installation** merely because it compiles or CI is green. Keep the original PKForge installation, RetroArch and all saves untouched until every source/build gate below is satisfied.

1. **Exact revision:** the PR head, tested commit, APK artifact and verifier report must all refer to the same commit/run. No stale artifact from an earlier run.
2. **Automated validation:** Domain and Engine test suites pass; the complete Android build succeeds with warnings treated as errors; the Fire HD 10 source guard passes; the APK verifier passes on the produced APK.
3. **Startup path review:** the actual app constructor, service-resolution chain, HomePage constructor, OnAppearing, native decor-view first-draw listener, and first visible paint have been reviewed at the tested head. No required startup step may depend on SAF, network access, optional add-ons, secondary-display discovery, or image decoding before Home can draw.
4. **Legacy runtime review:** verify API 22 availability of every Android API used before/while first paint, ARMv7 native payloads, assembly-store/embedded managed assemblies, uncompressed native libraries, D8/desugaring choices, and package identity/signing behavior.
5. **Render and memory review:** all image/cache worker entry points must begin off the UI/render thread; in-flight and retained image data must be bounded; memory-trim generations must reject stale results; native bitmap/image ownership and active-painter references must be safe.
6. **Failure evidence:** inspect the complete relevant prior device traces and every failed current-head CI log. An unresolved startup boundary or unexplained test/build failure blocks installation.
7. **Explicit confidence decision:** record which evidence materially raises the chance of a usable first Home screen, what remains unverified on physical hardware, and why another build is worth risking a test cycle.

If any gate is incomplete, keep auditing source and tests. Do not ask the user to install simply to discover whether an unexamined code path works. Physical acceptance still begins with a cold launch and a responsive Home screen, then proceeds to setup, offline operation, SAF access, memory pressure, backup/restore and disposable-save edit/write/reopen checks.


### First visible Home paint: ChipArt icon is optional and asynchronous

The Home status/header painter requests the achievements icon through ChipArt.IconImage. This call now returns a cache hit or an immediate null while a bounded worker-backed cache opens/tints/decodes the PNG. The first Home frame therefore does not wait for that optional image. The weak canvas registry repaints after completion; ArtMemory can trim the bounded cache.


### Additional image-cache memory gate

AppAssetImageCache must retain no more than 32 MiB of estimated pixel memory and no more than 128 image entries, and must run no more than two loaders/decoders concurrently. The source guard checks the budget, pixel accounting, semaphore acquisition and finally-based release. This is a bound for that cache only; do not describe it as a process-wide cap.


### GameIcons source-image concurrency

The GameIcons thumbnail cache must limit full-size source-image decode to one concurrent operation. Its 64-entry thumbnail cache and generation fence remain required; source-guard assertions verify semaphore acquisition and release in a finally block.


### Battery indicator first-paint contract

BatteryGauge.PaintNow must only request a coalesced worker refresh and draw Snapshot(); it must never call Read(). The Android sticky-broadcast battery query is a system/binder call and must remain inside the worker refresh. The source guard checks the paint method, worker scheduling, pending-request coalescing and active-surface invalidation.


### PKSM ImageSource loading contract

PksmIcons.Source must use the cancellation-aware asynchronous ImageSource.FromStream overload and run GetPng within Task.Run. This protects Home's six destination-card image sources from synchronous package I/O and image processing on the UI thread; the source guard verifies both markers.


### Clock/calendar first-paint contract

DeviceTime.ClockText must return its cached value without calling ReadClockText on a render caller; RequestClockRefresh invokes the native formatter inside Task.Run and invalidates surfaces after updating. DsChrome.BackdropMonth must bypass DeviceTime.LocalMonth on Android API 21–22 because seasonal art is unavailable there.


### Save identity store startup contract

JsonSaveIdentityStore is resolved by App.CreateRoot before Home. Its constructor must start the JSON read on Task.Run and return without File.ReadAllText/JSON parsing. Get must remain cache-only; the completed load notifies each imported document so an already-visible shelf can re-resolve. Set must wait for WhenLoaded before an atomic replacement to preserve identities not yet loaded. The source guard enforces these conditions, and tests must await WhenLoaded before asserting disk contents.


### Crash-hook installation vs startup file logging

AppLog.Install must synchronously attach the .NET, task and Android uncaught-exception handlers. Its initial "Started" line must run via Task.Run so the first private-log directory/file append does not block CreateMauiApp. The source guard checks both the background startup append and absence of the synchronous call.


### AppLog guard must distinguish executable code from comments

The Install check must match a real line-anchored Task.Run statement, not a substring anywhere in the method: a marker embedded in a // comment is not proof the startup file write was moved. It also rejects literal backslash-n text in the method, which previously swallowed the intended statement into a line comment.


### RewardGate startup and async theme restoration

RewardGate.Earned must be a cache-only query. A miss may start a worker but may not call AchievementStore.Read on the caller thread. The load must be generation-fenced against store changes and raise Changed after publishing. ColorThemeSetting applies the default immediately for a saved reward theme, then restores it on the UI thread after the snapshot is ready. ThemePicker and ThemeSheet must repaint on Changed and unsubscribe on close.


ColorThemeSetting must check RewardGate.IsReady after Warm as well as subscribe to Changed: a completed snapshot must restore a saved reward theme even if the load preceded ApplyStored.


Home must retry RewardGate.Warm behind the real first-draw queue. This covers startup ordering in which the MAUI service provider is not available during App construction; the retry must schedule the achievement read on a worker and must not synchronously read the file.


When a saved reward theme becomes available, ColorThemeSetting must rebuild Home through App.ReloadForThemeAsync after applying the resolved theme; MAUI controls capture theme token colors at construction. Skip the rebuild if the theme id is unchanged.


Before restoring a saved reward theme through App.ReloadForThemeAsync, ColorThemeSetting must await SetupWizard.OverAsync when setup is wanted, then re-read the preference. SetupWizard is an Activity overlay and must not be left holding a retired HomePage.


The ColorThemeSetting source guard also verifies that PKForge.App.Views is explicitly imported for SetupWizard; do not rely on a nonexistent global using.


### Source-guard extraction boundaries

Source checks must isolate the method or property being evaluated rather than searching from a declaration to an earlier/later method elsewhere in the file. In particular:
- ClockText's getter must be sliced before the following RequestClockRefresh helper; ReadClockText is expected inside that worker helper.
- BackdropMonth must be sliced forward to the declaration immediately after its method. GridBackground is earlier in DsKit.cs and is not a valid end boundary.
- SaveDial.SmallPicture's paint/request path must be checked separately from LoadSmallPictureAsync. The decoder is expected inside the latter's Task.Run lambda; only a decoder call in the request/paint path is a regression.

These boundaries prevent the verifier from reporting correct background work as synchronous UI work.


### Async ribbon art repaint callbacks

`SaveDial.SmallPicture(path, loaded)` requires a repaint callback because decoding completes on a worker. Every paint caller must supply the callback; the static `DialEditor` ribbon badge uses `ArtInvalidator.InvalidateAll` so registered canvases repaint when the cached image arrives. Keep the `ColorTheme` reference in `PksmIconImageCache` resolved through an explicit `using PKForge.Chrome;`.


### .NET 10 legacy API 22 desugaring qualification

For this Fire OS 5 / API 22 target, record the .NET Android workload version and inspect the Java default-interface-method/desugaring compatibility of every startup dependency. .NET 10 still supports API 21, but Microsoft recommends API 24+ to avoid desugaring runtime crashes; a green build does not validate this runtime path. Keep `AndroidEnableMarshalMethods=false` (the documented .NET 10 startup-hang workaround) unless a separate evidence-based change is justified. Do not change the minimum API to 24 because the Fire HD 10 would become ineligible. Any decision to disable desugaring or move to a different .NET/MAUI runtime must be tested against the exact API 22 device before it is considered a fix.


### MAUI 9.0.120 framework-isolation build

The diagnostic branch may test MAUI 9.0.120 packages against the .NET 10 Android workload while retaining `net10.0-android` and API 22. This is intended to isolate the MAUI 10 host/DI additions after a similar upstream MAUI 10.0.20 startup-hang report. After restore, inspect the full resolved graph and confirm `Microsoft.Maui.Controls`, `Microsoft.Maui.Core`, `Microsoft.Maui.Essentials`, `Microsoft.Maui.Graphics`, and `Microsoft.Extensions.DependencyInjection` resolve to the MAUI 9.0.120 / Microsoft.Extensions 9.0.x family. If any MAUI 10.0.x or Extensions 10.0.x package remains, this experiment does not isolate the framework/DI line and must not be described as such. Require all normal tests, source verification, Android build and APK checks. Do not install until the exact artifact is verified and the changed dependency graph gives a strong startup rationale.


### MAUI version pin and restore-graph verification

The isolation candidate must set `MauiVersion` as well as the explicit Controls PackageReference so all workload-provided MAUI NuGet packages use the same version. CI must run `tests/test_verify_maui_package_line.py` and `scripts/verify_maui_package_line.py` against the app's restored `obj/project.assets.json` immediately after restore. The package guard requires MAUI Controls, Controls Build Tasks, Controls Core, Controls Xaml, Core, Essentials, Graphics and Resizetizer at exactly 9.0.120, and all resolved Microsoft.Extensions packages at major 9. A restore graph that contains any other MAUI package version or Microsoft.Extensions major 10 does not qualify as this experiment. Only after that guard passes should test/build/APK gates be considered.


### MAUI 9 source-compatibility bridge validation

When testing MAUI 9.0.120 packages under the .NET 10 Android workload, application source may still depend on MAUI 10 API names. The current isolation branch uses a conditional symbol only when `MauiVersion=9.0.120`. Its animation wrappers delegate to MAUI 9's existing `FadeTo`, `TranslateTo`, and `ScaleTo` methods and preserve the `Task<bool>` result. Its navigation helper reads the internal MAUI 9 NavigationType value by reflection only in that diagnostic configuration; MAUI 10 uses the public property. The helper must preserve Push vs Pop/PopToRoot/Remove semantics. CI must run `tests/test_maui9_source_compat.py` before the app build. Verify that no MAUI 9 compatibility adapter is compiled when `MauiVersion` is not 9.0.120, and do not promote the unsupported MAUI 9 package line to production.


### MAUI 9 compatibility adapter source tests

The test suite `tests/test_maui9_source_compat.py` contains five checks. They require the compatibility define only under the exact MAUI 9.0.120 property group; the Async-suffixed animation wrappers to preserve the Task<bool> result and delegate to MAUI 9 legacy methods; the navigation adapter to support MAUI9's non-public property and MAUI10's public property; the expected Push and Pop/PopToRoot/Remove classifications; and the three navigation call sites to use the helper. These tests are run by CI after the restore graph guard. They are source checks only; an Android build against the actual resolved MAUI9 assemblies remains mandatory.
