undefined

### SpriteService low-memory generation fencing

- The general SpriteService cache had a race not covered by the original memory-trim work: an in-flight sprite/ball/version/Showdown/BDSP decode could finish after Android reported memory pressure and insert its bitmap into the just-cleared cache. The cache now advances a generation on trim, and every asynchronous insertion checks that generation. Pre-trim results are disposed instead of retained. The separate Showdown icon-sheet cache is generation-fenced too, including waiter handling, so a pre-trim sheet cannot reappear after the trim callback.


### Compiler follow-up (run 53217068302)

- The first complete Android compile reached the app and reported seven errors: two missing imports for AppAssetImageCache, a stale boolean assignment to the now-atomic Home update flag, a missing Editor Lab touch redraw callback, one nullable Pokepark waiter-list result, and two obsolete picker launch fields. Each corresponding source site is corrected in the follow-up commit; the next current-head build must verify the fixes rather than relying on this diagnosis.


### Pokepark stale-load native memory release

- Generation-fenced Pokepark portrait/sheet loads previously prevented stale results from entering the cache but left rejected native bitmaps for finalization. The loaders now dispose only results that were never published to the cache, while continuing to drop cached references without disposing frames a painter may still hold.


### Additional Bank art cache ownership

- Bank wallpaper images and ChipItems item images were retained in static dictionaries without joining the global low-memory trim path. Both caches are now generation-fenced: trim clears cached references and wakes pending views; results from pre-trim workers are rejected and disposed rather than repopulating the caches.
- ChipItems also now disposes its temporary decoded/reduced SKBitmap immediately after creating the cached SKImage. Results rejected because of trim dispose the never-published SKImage.
- BoxOverview's per-cell Showdown icon subsets are keyed by the backing sheet SKBitmap, keeping the entire sheet reachable even after SpriteService clears its own reference. The subset map now clears on memory trim, releasing those sheet references.


### Additional image-cache concurrency findings

- DialPictures (Home/Save Dial game banners, logos and icons) used to read and write its shared dictionaries from both the UI thread and its background loader without a lock. The loader now uses a single gate, fans out all waiting redraws on the UI thread, and rejects/disposes results from before an Android memory trim.
- EvolutionPictures previously used a HashSet for in-flight items, so a second screen asking for the same not-yet-loaded evolution item did not register its redraw callback. It now keeps a callback list per item, invokes every waiter on completion, and fences stale pre-trim images so they are not restored after clearing the cache.


### Mystery Gift image cache lifecycle

- Mystery Gift bundled flags/bow/egg, item images and game icons now participate in Android low-memory trimming. Item and game-icon caches have explicit capacities; all cache families use generations so pre-trim workers cannot reinsert stale images.
- Item/game-image loaders retain every waiting redraw callback, not just the first consumer. The bundled-image getter can queue an asynchronous reload after memory trim.
- Decoded/reduced item bitmaps and bundled image bitmaps are disposed immediately after their SKImage has retained the pixel reference; never-published stale SKImages are disposed on generation mismatch.


### Additional cache and file-input hardening

- GameIcons' shared 128px native-image dictionary was unbounded and did not participate in ArtMemory. It now has a 64-image FIFO cap, trim registration, and generation checks so images decoded before a trim are disposed rather than restored to the cache afterward.
- ArtMemory now catches/logs an individual non-OOM cache-release failure and continues through the remaining keepers. A single bad cache can no longer prevent other native image caches from responding to Android memory pressure.
- AppBitmapDecoder path input now opens a bounded FileStream and routes it through the same chunk-limited stream decoder. The byte limit is enforced during the actual read as well as on the initial file length, avoiding a file-size check/read race.


### PKSM and picker first-use icon paths

- PKSM icons were still synchronously opening packaged PNGs from PadMenu construction, CryButton/SymbolArt paint callbacks and LeanSheet.Emblem. Added a shared PKSM icon SKImage cache that runs the existing tint/PNG decode on a worker, keys by color-theme version, and invalidates active surfaces when complete.
- AppAssetImageCache now supports worker-loaded files and generated/encoded images, retains every row's completion callback, and notifies those callers on the UI thread. Picker row file images can now use the same cache without blocking their paint callback.
- PksmIcons' encoded PNG byte cache is the next trim boundary; this commit moves the primary rendered SKImage consumers off the synchronous byte loader while preserving fallback visuals during first load.


### PKSM and picker first-use render paths

- PadMenu now starts semantic PKSM icon loads on a worker and rebuilds its cached line when the corresponding image arrives. CryButton, SymbolArt and LeanSheet native emulator icons share the same worker cache.
- PickerMenu row files now use the shared worker file decoder. The row model is evicted and rebuilt when the image is ready, including after a trim-invalidated load.
- PksmIcons now holds its cache lock only for dictionary lookups/insertion, not package I/O or tinting; theme changes and memory trim advance its generation and clear encoded PNG bytes.


### Active menu row image references

- The shared cache could drop its dictionary reference while live PadMenu/PickerMenu row models still held the same SKImages. Both open menu types now register with ArtMemory: PadMenu clears semantic icon references and rebuilds them on the next paint; PickerMenu clears its per-item row map and lazily recreates visible rows.


### Home stage and Save Dial editor image caches

- Home save-cover images previously lived in a static, unsynchronized and unbounded dictionary while background workers wrote to it. They now use a 48-entry cache with a shared lock, load deduplication, callback fan-out and memory-trim generation fencing.
- Save Dial ribbon thumbnails previously opened/decoded their file path synchronously from the render callback and remained in an unbounded static dictionary. They now load on a worker, cap at 48 entries, preserve their opaque source rectangle, notify the editor when ready, and discard/dispose results that finish after memory trim. The editor's cached action layer is dropped on trim so it cannot pin the old SKImage.
- ArtMemory now protects the rest of the keeper loop even if writing its error log throws, and schedules a repaint after all trim callbacks have run.


### Async cache bootstrap must start off the UI thread

A method marked async is not automatically non-blocking at its call site: its body runs synchronously until the first incomplete await. AppAssetImageCache.Get previously passed an async delegate to its worker cache, but LoadAsync invoked that delegate directly from the caller. Because the initial OpenAppPackageFileAsync call may complete synchronously, packaged asset access could begin on the Skia render/UI thread. This has been corrected by placing invocation of the whole packaged-asset loader inside Task.Run.

The same boundary existed in GameIcons.OfAsync: GameArt path resolution does synchronous file checks and can begin opening a packaged asset before its first await. Both overloads now start path resolution on a worker. HomeStageCoverCache also now starts its supplied loader on a worker, making its contract safe even if a future loader performs synchronous setup before yielding.

The source guard now checks these three contracts. This reduces a concrete class of avoidable UI stalls; it does not establish that all app image decode paths or the tablet's full startup are now validated.


### Home first-paint PKSM icon loading

ChipArt.IconImage previously synchronously called PksmIcons.GetPng and AppBitmapDecoder.Decode inside a Skia painter. HomePage.StageTop requests the achievements icon from this method, putting packaged-asset access and PNG decoding on the first visible Home render path. The method now delegates to PksmIconImageCache, so a cache miss returns immediately, performs file I/O/decoding on a worker and invalidates weakly registered canvases after completion. The prior unbounded static dictionary has been removed in favor of AppAssetImageCache's bounded, trim-aware cache.

This removes a concrete synchronous image-loading path from first paint. It does not prove the complete first frame or startup path works on the physical Fire HD 10.


### AppAssetImageCache native-memory budget and decode concurrency

The general image cache was previously capped at 128 entries but had no byte/pixel budget. The shared decoder allows up to 4,194,304 pixels (about 16 MiB at four bytes per pixel) per image, so count-only retention was not a safe bound for a 256 MiB large heap. AppAssetImageCache now has a 32 MiB retained-pixel budget, while keeping its 128-entry cap. It tracks each cached image's width × height × 4 bytes and evicts oldest references until both bounds hold; memory trim resets the accounting.

The cache now also allows at most two of its image loaders/decoders at a time. All three entry types—packaged assets, file-backed art and generated/tinted images—acquire the same semaphore inside Task.Run and release it in finally. This bounds transient decoded-image concurrency for this cache and never makes a Skia paint callback wait for a worker slot. Other image-cache families are separate and retain their own memory/concurrency controls; this is not a global process-wide native-memory cap.


### Game shelf: bound concurrent source-image decodes

GameIcons.OfAllAsync can fan out across all detected saves. The output cache retains 128px thumbnails, but each worker first decodes the original image, which can be substantially larger. GameIcons now serializes source-image decode to one worker at a time; path lookup remains asynchronous, generation fencing and the 64-entry thumbnail cache remain in place. This controls transient bitmap concurrency for GameIcons specifically, not the whole app's native memory.


### Battery indicator: synchronous Android binder call removed from first paint

HomePage.StageTop drew BatteryGauge by calling PaintNow. PaintNow called Read(), which synchronously used Android Context.RegisterReceiver(null, ACTION_BATTERY_CHANGED). This is a system/binder call inside the Skia render callback, and the separate MAUI battery widget also read synchronously in its constructor and Loaded callback. BatteryGauge now maintains a tiny shared snapshot and coalesces refresh requests. All OS battery sampling runs in Task.Run; both the MAUI view and the Home painter draw only the cached snapshot. Completion asks ArtInvalidator to repaint the active surfaces. Until the first worker refresh completes, the icon shows the prior fallback of a full battery. This eliminates a concrete synchronous system call from the critical first-render path.


### MAUI PKSM icon stream path

Home creates six destination-card Image controls through PksmIcons.Icon. Their stream source previously used the synchronous ImageSource.FromStream overload, whose current MAUI implementation schedules the factory on a worker. To avoid depending on that framework implementation detail, PksmIcons.Source now uses the explicit async stream-factory overload and invokes GetPng inside Task.Run. This keeps the package open, BitmapFactory decode/tint and PNG encoding off the UI thread by application contract. The async factory returns a fresh IconStream per request.


### Device clock and seasonal-month lookup on the first frame

DeviceTime.ClockText previously called Android DateFormat.GetTimeFormat and Java Date formatting synchronously when its 5-second cache was cold. HomePage.StageTop accesses it from the first Skia paint, and StatusClock also calls it during construction. It now returns the last cached value immediately, coalesces formatting on Task.Run, stores the result and invalidates active surfaces on completion. The initial display may briefly show --:-- until this background operation completes; it no longer holds first paint.

HomePage.StageGround also selected seasonal art by reading DeviceTime.LocalMonth through Android Calendar. On API 21–22 seasonal PNG art is intentionally unavailable, so that lookup could not change the visible fallback. DsChrome.BackdropMonth now returns a harmless placeholder month on those API levels and avoids the native calendar call altogether. API 23+ behavior remains unchanged.


### Save identity store is no longer a splash-screen disk read

App.CreateRoot explicitly resolves ISaveIdentityStore before it creates HomePage. Its constructor used to synchronously check and read save-identities.json and deserialize every saved customization. That optional metadata file is now loaded by a Task.Run worker after construction returns. Get is cache-only/non-blocking; if the first scan resolves before the file is ready, the store sends Changed for each imported document and SavePickerViewModel re-resolves the visible entry. Set waits for the worker load before its existing atomic persistence, so a quick first edit cannot rewrite the file without the user's other stored identities. The load-completion task is exposed for deterministic tests and callers. The `ISaveIdentityStore` contract exposes that completion task, and `SafeSaveWriter` awaits it before applying read-only and ROM-hack write rules. This keeps startup non-blocking without allowing a cold-start write to make a safety decision from an incomplete identity cache.


### Startup diagnostic logging no longer opens the private log file inline

MauiProgram.CreateMauiApp calls AppLog.Install as its first action. Installing the unhandled-exception hooks is intentionally synchronous and remains so. The method's final startup Info line previously called the normal AppLog writer immediately, which creates the log directory and appends to pkforge.log before MAUI construction. Only that optional startup append now runs on Task.Run; crash handlers remain installed before it is queued. Normal log writes and crash-report writes retain their existing synchronous behavior.


### Correction to the AppLog first-start change

The first edit that moved the initial log append contained literal backslash-n characters inside a C# line comment, which commented out the following Task.Run statement as well. The previous source guard searched for a substring and therefore could accept the text inside the comment. The source now uses actual physical newlines and contains an executable Task.Run statement. The guard uses a line-anchored regex so only a real statement can satisfy it, and rejects the malformed literal sequence. This correction is unvalidated by CI until the exact new head is run.


### Achievement reward theme lookup is now non-blocking during App construction

App's constructor applies the saved color theme before creating Home. If that preference named one of the achievement rewards, ColorThemeSetting previously called RewardGate.IsUnlocked synchronously. RewardGate then called AchievementStore.Read, which can read and deserialize achievements.json while the startup thread is still building the application. It was conditional on the user having selected a reward theme, which explains why it would not affect every launch.

RewardGate now maintains an asynchronous earned-id snapshot. Cache misses start a worker and immediately return an empty (conservatively locked) snapshot. A generation fences completion against concurrent AchievementStore changes. ColorThemeSetting applies the free default immediately for a saved reward theme and re-applies the stored theme on the UI thread once the snapshot says it is earned. The theme picker and touch theme sheet repaint when the snapshot arrives and detach their event handlers on close. Free themes are still applied immediately. The initial reward theme can therefore appear after the first screen is already visible; startup no longer waits for the achievement file.


A call-order edge case is also covered: ColorThemeSetting subscribes before Warm, then checks RewardGate.IsReady. A newly-started load is handled by Changed; a snapshot already published before ApplyStored is handled by the readiness check, so the temporary default cannot persist just because the call order differs.


The reward snapshot is also retried from Home's real first-draw queue. This covers the case where the MAUI service provider was not yet available during App construction: the first call returns without a store, and the deferred call resolves the singleton and starts the worker after Home has rendered.


When the reward snapshot resolves, the saved theme is now applied through the same Home rebuild used by a player-initiated theme change. That matters because MAUI controls take their token colors at construction time; just changing ColorTheme.Current would be insufficient for controls already on screen. The rebuild happens only when the resolved theme differs from the current one.


### Async reward theme restoration waits for first-run setup to finish

SetupWizard is an Activity-window overlay and retains a HomePage reference. A theme restore that replaced Window.Page while setup was open could leave the overlay pointing at a retired Home page. ApplyRewardThemeAsync now waits for SetupWizard.OverAsync before applying the saved preference or rebuilding Home, then re-reads the preference in case the player chose a different theme during setup. This keeps the startup optimization from disrupting first-run onboarding.


Compile-safety follow-up: ColorThemeSetting now explicitly imports PKForge.App.Views for SetupWizard; no project-wide global using supplied that sibling namespace.


### Run #131: startup freezes before App construction

The Fire HD 10 (2017) ran diagnostic package `org.pkforge.app.diag53255912517a1`, built from the then-current CI head. The app process loads the Mono/.NET runtime and enters `MauiProgram.CreateMauiApp`, but the last app-specific log marker is `builder.Build()`. There is no completed `start.maui-build` marker, no `App` constructor marker and no `CreateWindow` marker. The APK's embedded-assembly/disabled-Fast-Deployment packaging therefore moves past the earlier native assembly-loading failure, but does not solve this later startup freeze.

A full Fire OS 5.1.1 bug report captured the app still alive at about 65.6 MiB RSS. The main process thread is sleeping in the kernel wait channel `futex_wait_queue_me`, while the managed worker threads shown in the report are idle. This does not look like an out-of-memory kill; it is consistent with a synchronous wait, but the report lacks a usable managed stack trace. The futex wait alone does not identify the lock or code that owns it.

.NET MAUI's application-build path is now a first-class audit boundary. `MauiAppBuilder.Build()` creates its service provider and invokes the registered `IMauiInitializeService.Initialize` hooks synchronously before it returns the `MauiApp`. These hooks execute before PKForge's `App()` constructor. MAUI's font registration contributes one such initializer, and default MAUI services contribute others. This is a candidate boundary for investigation, not yet an identified defective initializer.

The diagnostic branch now instruments:
- DI `CreateBuilder` and `CreateServiceProvider` entry/exit;
- the number and identity/lifetime of every registered `IMauiInitializeService`;
- each initializer's service-resolution and `Initialize` entry/exit, including elapsed time and any thrown exception;
- the return from `MauiAppBuilder.Build()`.

The instrumentation is guarded by `#if DIAGNOSTIC` and was committed as `e60c4de838c454132ae40bf28e32d7fb5e1d3876`. It preserves and invokes the original initializer registrations; it is intended to identify the exact blocked phase rather than alter startup behavior. This commit has not yet completed CI/build validation and no APK from it has been produced. The previous Run #131 APK is still the only permitted diagnostic install. No original app, RetroArch installation or save data is to be touched.


### Run #137 artifact verification and install decision

Run #137 on the working-branch head `43ead3b34fa34754942b49628acd25310d245841` passed all 2,696 Domain tests, all 3,113 Engine tests, the Fire HD 10 source verifier, Android compilation (0 warnings/errors), and the APK compatibility verifier. The packaged diagnostic app is `org.pkforge.app.diag53266328615a1`, minSdk 22, targetSdk 36, `largeHeap=true`, and contains only ARMv7 native libraries; all 14 native libraries are stored uncompressed and the managed assembly store is embedded. The artifact ZIP digest matched GitHub's SHA-256 metadata after download; APK SHA-256 is `c91cf588b74f34035f5d92a192eb852a38e3aa306cb4d5dbcd86a0747a651265`.

This APK contains tracing around MAUI's service-provider construction and each registered `IMauiInitializeService`, but does not change the underlying startup behavior. Since Run #131 already froze inside `MauiAppBuilder.Build()`, this artifact is not a high-confidence Home-screen candidate. It has not been installed; Run #131 remains the only installed diagnostic package. Do not replace it until a targeted startup correction gives a materially better chance of reaching responsive Home.


### MAUI Build initializer candidates

The .NET MAUI 10 source confirms that `MauiAppBuilder.Build()` invokes each registered `IMauiInitializeService.Initialize` against the root provider in sequence. The relevant framework hooks include application-dispatcher initialization (which resolves the dispatcher for the current thread), Essentials initialization, and font registration. PKForge calls `ConfigureFonts` for its Rounded and PixelUI fonts, so the font initializer is expected. These are candidate boundaries only; the previous Fire OS bug report does not include a managed stack or identify a blocked initializer. The diagnostic build wraps each original initializer and records resolve/Initialize entry and exit without intentionally removing the initializer. No one has been skipped or bypassed speculatively.

Framework references: [initializer contract](https://learn.microsoft.com/en-us/dotnet/api/microsoft.maui.hosting.imauiinitializeservice?view=net-maui-10.0), [dispatcher initializer](https://source.dot.net/Microsoft.Maui/Hosting/Dispatching/AppHostBuilderExtensions.cs.html), [Essentials initializer](https://source.dot.net/Microsoft.Maui/Hosting/EssentialsMauiAppBuilderExtensions.cs.html), [font initializer](https://source.dot.net/Microsoft.Maui/Hosting/Fonts/FontsMauiAppBuilderExtensions.cs.html).


### .NET 10 on Fire OS 5 / Android API 22: desugaring qualification

The current project targets `net10.0-android` with `SupportedOSPlatformVersion=22.0` and `AndroidEnableDesugar=true`, because the Fire HD 10 (2017) is API 22 and must remain installable. Microsoft’s .NET 10 guidance says API 21 is still supported, but changes the template default minimum from API 21 to API 24 to avoid runtime crashes involving Java default interface methods and desugaring ([.NET MAUI 10 Android guidance](https://learn.microsoft.com/en-us/dotnet/maui/whats-new/dotnet-10#recommended-minimum-supported-android-api)). This makes the device’s API level a real compatibility risk, even though the build and APK verifier pass.

The same guidance documents a distinct .NET 10 startup-hang class involving the new Java-to-C# marshal methods, recommending `AndroidEnableMarshalMethods=false` as the workaround ([marshal-method guidance](https://learn.microsoft.com/en-us/dotnet/maui/whats-new/dotnet-10#marshal-methods-enabled-by-default)). PKForge already sets this property explicitly to `false`; the known workaround is therefore already present and should not be repeated as a proposed fix.

This API-22/desugaring warning is not proof of the Run #131 freeze. The observed outer boundary is still `MauiAppBuilder.Build()`, but the Fire OS report has no managed call site and the current source audit has not shown which initializer is blocked. In particular, do not raise `SupportedOSPlatformVersion` to 24: that would exclude the exact Fire HD 10 target rather than repair it. Do not disable desugaring without a dependency/runtime compatibility analysis. The next useful evidence remains a per-phase startup trace or a controlled runtime-version comparison that can distinguish provider construction, individual MAUI initializers, and API-22 desugaring behavior.


### MAUI 9.0.120-on-.NET 10 framework isolation candidate

A related upstream report, [dotnet/maui #34375](https://github.com/dotnet/maui/issues/34375), describes a .NET MAUI 10.0.20 Android startup that never reaches its main page and blocks in a low-level synchronization wait. The reporter identified MAUI 9.0.120 as the last version that worked, but supplied no reproduction project and the MAUI maintainers closed the report in October 2026 because they could not diagnose it. This is a close symptom/version match, not proof of a shared defect.

A source comparison between MAUI 9.0.120 and 10.0.20 narrows what changes across the framework boundary:
- The Android `Dispatcher.Android.cs` and Java `PlatformDispatcher` implementations are byte-for-byte identical.
- `MauiApp.InitializeAppServices()` is identical; both versions execute registered `IMauiInitializeService` implementations during `Build()`.
- The font initializer is identical.
- `MauiAppBuilder` in MAUI 10 newly implements `IHostApplicationBuilder`, registers host-environment/metrics services, and enables environment-variable and MAUI-diagnostics defaults. This increases the default service-registration/hosting surface compared with MAUI 9.
- The Essentials initializer has only a small Android preprocessor cleanup between these two specific tags; the larger DI-bridging change appears later in MAUI 10.0.130, so 10.0.130 is not assumed to be a startup fix.

The current branch therefore changes only the direct MAUI package reference from 10.0.20 to 9.0.120 while keeping `TargetFramework=net10.0-android`, SDK/workload 10.0.403, API-22 minimum, the existing SkiaSharp.Views package 3.116.1, and the app source unchanged. NuGet lists MAUI 9.0.120 packages as compatible with .NET 10 targets and their Core dependency floor is Microsoft.Extensions 9.0.9; this experiment can therefore test the older MAUI + Microsoft.Extensions 9 line while preserving the .NET 10 Android runtime/toolchain. The existing Android 5.1 compatibility and marshal-method settings remain unchanged.

This is an isolation candidate, not yet a device candidate. Current-head CI must resolve the expected MAUI 9.0.120 dependency graph, pass both test suites and the source verifier, compile the Android app with warnings-as-errors, and pass APK verification. The resolved package graph must be inspected to confirm that Microsoft.Extensions.DependencyInjection and related Extensions packages actually resolve to the 9.0.x line rather than 10.0.x. A successful CI build is not proof of physical startup. Do not install it until the changed framework/DI path is confirmed and the APK is independently verified.


### MAUI isolation candidate: pin the complete NuGet line, not only Controls

The MAUI 9 candidate now sets `<MauiVersion>9.0.120</MauiVersion>` and references `Microsoft.Maui.Controls` through `$(MauiVersion)`. This follows Microsoft's documented mechanism for overriding the MAUI NuGet version independently from the installed SDK/workload ([MAUI migration guidance](https://learn.microsoft.com/en-us/dotnet/maui/migration/multi-project-to-multi-project)). The .NET SDK and Android workload remain pinned at 10.0.403, and the TFM remains `net10.0-android`; this is a framework-package isolation experiment, not a .NET runtime rollback.

Added `scripts/verify_maui_package_line.py` and five Python unit tests. Immediately after solution restore, CI runs those tests and then inspects `src/PKForge.App/obj/project.assets.json`. The guard requires the expected MAUI package set at exactly 9.0.120 and every resolved `Microsoft.Extensions.*` package on major 9. Any missing MAUI package, MAUI 10 package mixed into the graph, or Microsoft.Extensions 10 package fails before Android compilation. This prevents a mixed restore from being mistaken for a valid MAUI 9 experiment.

The actual resolved graph is not yet known; it can only be confirmed by running restore in the GitHub Actions environment. Even a clean MAUI 9 graph and green build would not demonstrate tablet startup. No APK from this candidate has been installed.


### MAUI 9 support status: diagnostic experiment only

MAUI 9 reached end of support on May 12, 2026; the official support policy lists 9.0.120 as its final servicing release. The current MAUI 9.0.120 pin is strictly a diagnostic compatibility experiment based on upstream issue #34375, not a supported release configuration. Do not merge this package line into the default branch, publish a production release, or leave the app on MAUI 9 for long-term use. If it does improve the Fire HD 10 startup, treat that as evidence of a MAUI 10 regression and use it to select a supported remediation path; it is not itself the final fix.


### Run #138: MAUI 9 restore was clean; source API compatibility blocked Android compilation

Run #138 ([53271054701](https://github.com/NorthBound-PNW/PKForge/actions/runs/53271054701)) validated the intended package downgrade against the exact MAUI 9 dependency family. The restore guard printed all eight required MAUI packages at 9.0.120 and all resolved Microsoft.Extensions packages at 9.0.9. Domain tests passed 2,696/2,696; Engine tests passed 3,113/3,113; the Fire HD 10 source verifier passed. The Android build then failed with 21 compile errors, all explained by MAUI 10 API usage in the application source:
- `FadeToAsync`, `TranslateToAsync`, and `ScaleToAsync` are MAUI 10 names. MAUI 9 exposes the same animation operations as `FadeTo`, `TranslateTo`, and `ScaleTo`, returning `Task<bool>`.
- MAUI 9's `NavigatedFromEventArgs.NavigationType` exists but is internal; MAUI 10 makes the property and enum public. The app only relies on four values that exist in both versions: Push, Pop, PopToRoot, and Remove.

The MAUI 9 diagnostic now has a compile-time-only adapter selected by `MauiVersion == 9.0.120`. Animation wrappers call the legacy methods and preserve their task/cancel result. Navigation classification reads the existing internal enum by reflection only in the MAUI 9 build; the MAUI 10 build uses its public property directly. The three existing navigation cleanup call sites now go through the shared helper. When the MAUI 10 version is selected, the compatibility animation file is excluded by the preprocessor and no reflection path is compiled.

Added five source-compatibility regression checks and a separate CI step to run them after restore/package verification. Run #138 did not produce an APK and did not consume a physical startup attempt. The installed Run #131 diagnostic remains unchanged. This adapter only makes the older framework source-compatible; it does not claim to fix the startup hang.


### MAUI 9 compatibility-adapter validation before retry

The conditional compatibility bridge is in place:
- `Maui9AnimationCompat.cs` is compiled only under `PKFORGE_MAUI9_COMPAT`, which the app project defines only when `MauiVersion=9.0.120`. It forwards the three MAUI 10 Async-suffixed animation APIs to MAUI 9's original methods and returns their original `Task<bool>`.
- `NavigatedFromCompat` centralizes the three page cleanup decisions. Its MAUI 9 branch resolves the existing internal `NavigationType` property using public/non-public reflection; the MAUI 10 branch reads the public property directly. The app only asks for values shared by both versions.
- Bank, BoxBrowser and ItemBank navigation cleanup now use the shared classifier. Their Push vs Pop/PopToRoot/Remove behavior is retained.
- Added five test cases for the version condition, animation wrappers, MAUI 9/10 navigation access paths, classification semantics and all call sites. Executed the test module in a local source fixture: 5/5 passed. The workflow also runs these tests after restore/package graph validation.
- This remains a compile compatibility adapter for the MAUI 9 experiment, not a framework startup fix. The adapter itself has not yet been compiled by the .NET SDK; CI on the next branch head must validate actual MAUI 9 assemblies before an APK can exist.
