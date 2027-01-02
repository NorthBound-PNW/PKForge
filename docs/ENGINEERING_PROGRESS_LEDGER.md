undefined

## 2027-01-01 follow-up: SpriteService late-load race

- Fixed a memory-pressure race in SpriteService: its low-memory callback previously cleared cache dictionaries but did not invalidate in-flight asynchronous workers. Added a cache-generation fence shared by ordinary sprites, balls, version sprites, Showdown fronts, shiny sprites and BDSP icons, plus a separate generation for the global Showdown icon sheet. Results from before a trim are discarded and disposed instead of inserted after memory trim. The icon-sheet waiter queue is released on trim so visible surfaces can ask again.
- Moved final source-guard failure/success reporting to the actual end of the Python script. Previously AutopilotArt and SaveDial checks were placed after an early final block and could report success before those checks ran.


## 2027-01-01 follow-up: first Android compile diagnostics

- Run 53217068302 passed Domain tests (2,695), Engine tests (3,112) and the source guard, then failed the Android compile with seven errors. Fixed the two missing AppAssetImageCache imports, changed Home setup completion to atomically set the int update flag, supplied EditorLab's touch repaint callback to its asynchronous ribbon loader, made Pokepark's waiter-list extraction nullable-safe, and removed the now-unused single/multi picker launch flags.


## 2027-01-01 follow-up: Pokepark rejected native bitmap release

- Corrected a native-memory lifetime gap: Pokepark's generation check rejected pre-trim sheet and portrait results but did not explicitly dispose their never-published bitmaps. Those rejected results are now disposed immediately. Published cache entries are still only dereferenced on trim/eviction so active painters remain safe.
- Corrected a stale LegalizerService comment: the source-built AutoMod configuration keeps its normal pinned-project version check and does not enable AutoMod development mode.


## 2027-01-01 follow-up: Bank UI image lifetime

- Added low-memory trimming and generation fencing to BankBoxArt wallpapers and the ChipItems item-art cache. Old workers cannot repopulate a cache after trim; never-published bitmap/image results are explicitly disposed and pending views are notified.
- Corrected ChipItems bitmap ownership: the source is transferred to GiftArt.Small (which may return it or replace it); the resulting SKImage is created and the final SKBitmap disposed immediately.
- Added BoxOverview subset-cache clearing because its static dictionary keys included the source SKBitmap, keeping the large Showdown icon sheet alive after SpriteService had dropped it.


## 2027-01-01 follow-up: DialPictures/EvolutionPictures concurrency

- Fixed data races in DialPictures: its UI readers and Task-run loader previously accessed Made/Loading concurrently without synchronization. Added a shared lock, callback fan-out, main-thread notification and a low-memory generation fence.
- Fixed EvolutionPictures' lost-waiter issue: it formerly stored only a HashSet of loading item IDs, silently dropping redraw callbacks from any second consumer. Loading is now a callback list per item; trim clears the image cache, wakes pending consumers, and stale pre-trim images are disposed rather than cached.


## 2027-01-02 follow-up: Mystery Gift cache lifecycle

- Added trim registration and generation fencing to GiftArt's bundled image, item-art and game-icon caches. The item cache is capped at 128 and the game-icon cache at 32.
- Fixed lost waiter callbacks for duplicate pending item/game-icon loads; each page/surface now receives its completion redraw.
- Fixed temporary decoded bitmap retention in bundled and item-art loads. SKImages retain the pixels; the source SKBitmaps are disposed after the shared image is created. Stale worker images are disposed if memory trim advanced their generation.


## 2027-01-02 follow-up: cache and image-input hardening

- Added ArtMemory registration, 64-entry cache capacity and generation-safe completion to GameIcons. Stale pre-trim images are disposed; duplicate parallel decodes still share the first accepted image.
- ArtMemory now isolates and logs individual non-OOM cache-release failures, then continues through every keeper.
- AppBitmapDecoder.Decode(path) uses a bounded FileStream and the existing 32 MiB streaming cap rather than File.ReadAllBytes after a separate FileInfo length check.
- Updated the BankChip source-guard assertion to match the actual unnamed tuple field (Item1) used by the compiler-verified disposal fix.


## 2027-01-02 follow-up: PKSM and picker icon paint paths

- Extended AppAssetImageCache with per-key completion callbacks, a worker file-path loader and a worker-generated bitmap loader. Completion callbacks are marshalled to the UI thread; pre-trim workers remain generation-fenced.
- Added PksmIconImageCache and migrated CryButton, SymbolArt and LeanSheet native-colour icon decoding off the Skia paint path. PadMenu and PickerMenu will use the same callback surface in the follow-on row-model change.


## 2027-01-02 follow-up: menu-row icon completion

- Migrated PadMenu's semantic PKSM icon loading to PksmIconImageCache and added a local row rebuild callback so the initially iconless row is actually re-created when the shared cache completes.
- Migrated PickerMenu file-backed icons to AppAssetImageCache.GetFile and remove/rebuild the per-item PickerLine when its file image completes. The callback runs on the UI thread; stale cache generations wake the row to retry.
- PksmIcons.GetPng now reads/tints outside its byte-cache lock, and its cache clears on memory trim/theme change using a generation fence.


## 2027-01-02 follow-up: menu-held image references

- Added ArtMemory callbacks to live PadMenu and PickerMenu instances so row models cannot pin SKImages after the shared image cache clears. PadMenu uses one instance row builder for both asynchronous completion and post-trim reload; PickerMenu clears cached rows and recreates visible rows lazily.
- Corrected the PKSM byte-cache source guard to validate the two short dictionary lock scopes (lookup and commit) without falsely flagging the valid post-decode commit lock.


## 2027-01-02 follow-up: Home cover and Save Dial ribbon caches

- Replaced HomePage.Stage's static cover dictionary with HomeStageCoverCache: 48-entry cap, synchronization, request deduplication, waiter fan-out and generation fences on trim. The old cache raced UI reads against background writes.
- Replaced SaveDial.Edit.SmallPicture's synchronous file decode in ribbon paint with a worker loader. Its 48-entry native image cache is trim-registered and generation fenced; old action-layer references are dropped when memory pressure occurs, and completion calls the editor's own Redraw/Arrived lifecycle.
- ArtMemory now catches non-OOM logging failures while continuing remaining cache releases and invalidates active surfaces after trim.


## 2027-01-02 follow-up: keep async asset bootstrap off the render thread

- Fixed an async-startup trap in AppAssetImageCache.Get: invoking an async lambda can execute its initial platform asset-open call synchronously before the first await completes. The whole packaged-asset open now begins inside Task.Run.
- Made GameIcons.OfAsync resolve custom/bundled art paths on a worker. GameArt performs file checks and can begin a packaged-file open before its first asynchronous suspension; those operations must not start from a paint callback.
- Made HomeStageCoverCache start the supplied loader on a worker, rather than trusting that an arbitrary async delegate yields before doing work.
- Added source-guard assertions for all three worker-entry contracts. These are source-level regression checks; current-head CI and Fire HD 10 physical acceptance remain outstanding.


## 2027-01-02 follow-up: remove synchronous PKSM image decoding from ChipArt

- ChipArt.IconImage was still opening/tinting a PKSM PNG and decoding an SKBitmap synchronously from Skia paint callbacks. Home's first StageTop paint calls it for the achievements icon, so this was on the critical first-visible-frame path.
- Replaced the unbounded static ChipArt icon dictionary and synchronous decoder with PksmIconImageCache, which uses AppAssetImageCache's bounded, trim-aware worker loader and global weak canvas invalidation. The first frame draws without the optional icon; the icon appears after its worker load completes.
- Added source-guard checks preventing direct PKSM byte loading, bitmap decoding or a new unbounded icon dictionary in ChipKit.


## 2027-01-02 follow-up: bound AppAssetImageCache by native pixel memory

- Added a 32 MiB retained-pixel budget in addition to the existing 128-entry cap. Cache insertion accounts for each SKImage's width × height × 4 bytes and evicts FIFO entries until both limits are met; memory trim resets the byte accounting.
- Limited AppAssetImageCache's concurrent image loads/decodes to two. Packaged-file opens, user-file decodes and generated/tinted PKSM icon work all acquire the same semaphore on workers; the UI/render thread never waits on it.
- Added source-guard assertions for the byte budget, pixel accounting, two-worker semaphore and release-on-failure pattern. The cache budget covers AppAssetImageCache's retained images, not every native image cache in the application; other cache families retain their own limits.


## 2027-01-02 follow-up: serialize full-size GameIcons decodes

- GameIcons.OfAllAsync could schedule many source-image decodes at once while a save shelf was being populated. Although retained thumbnails are 128px, each worker first decodes the original file, which may consume several MiB of native memory.
- Added a one-at-a-time decode semaphore around GameIcons.Read(path), released in finally. Cache lookups, path resolution, generation fences and bounded 64-thumbnail cache remain unchanged.
- Added source-guard assertions for the serialized decode and finally-based release.


## 2027-01-02 follow-up: remove Android battery binder reads from paint

- BatteryGauge.PaintNow previously called Read(), which performs synchronous Context.RegisterReceiver(null, ACTION_BATTERY_CHANGED) from HomePage.StageTop's Skia paint callback. The MAUI BatteryGauge constructor/Loaded path also performed the same synchronous call.
- Replaced these calls with a cached level/charging snapshot. RequestRefresh coalesces requests and samples BatteryManager on a background Task.Run; all drawing paths read only the cached values. Completion invalidates active Skia surfaces through ArtInvalidator.
- The indicator retains its minute refresh cadence and uses a full-battery fallback until the first background sample completes. Added guard assertions that prevent a synchronous Read from returning to PaintNow.


## 2027-01-02 follow-up: avoid duplicate same-key GameIcons decodes

- Tightened GameIcons.ReadAsync so its one-at-a-time semaphore covers cache lookup, source decode, generation validation and insertion. Concurrent calls for the same game now wait for the first result and return the cached image instead of decoding the same source again.
- The source guard checks that cache lookup and decode stay inside the serialized operation.


## 2027-01-02 follow-up: make MAUI PKSM icon stream loading explicitly asynchronous

- PksmIcons.Source previously used IconStream.Source with the synchronous ImageSource.FromStream overload. MAUI currently dispatches that factory to Task.Run, but the implementation's UI-thread safety depended on framework behavior.
- Replaced it with the explicit cancellation-aware async ImageSource.FromStream overload and wrapped PksmIcons.GetPng in Task.Run. Package-file open, bitmap tint/decode and PNG encoding now have an explicit worker boundary in application code.
- Added source-guard checks to prevent the ImageSource factory from reverting to a synchronous GetPng call.


## 2027-01-02 follow-up: keep Android clock/calendar formatting off the first render

- DeviceTime.ClockText previously formatted the Android clock synchronously on its first cache miss. HomePage.StageTop calls this property from its Skia paint callback; StatusClock also refreshes it during construction. The property now returns its last cached value immediately (initially --:--) and coalesces native formatting on a worker. Completion updates the clock cache and invalidates active canvases.
- DsChrome.BackdropMonth previously forced a synchronous Java Calendar read on API 21–22 even though DsChrome.ThemeArt deliberately disables seasonal PNGs on those versions. It now bypasses the unused month lookup on API 21–22; API 23+ and other platforms retain local-season selection.
- Added source guards for the non-blocking clock getter, worker formatting/repaint and legacy-API month bypass.


## 2027-01-02 follow-up: move save-identity JSON loading off startup

- App.CreateRoot explicitly resolves ISaveIdentityStore before constructing HomePage. JsonSaveIdentityStore previously called File.Exists + File.ReadAllText + JSON deserialization synchronously in its constructor, placing optional per-save personalization data on the splash-screen critical path.
- The constructor now starts LoadInBackground with Task.Run and returns an empty cache immediately. Get remains a non-blocking cache-only lookup. Once the file loads, entries are merged under the gate and Changed is raised per loaded document so a shelf scan that won the race can resolve the saved identity afterward.
- User-initiated Set waits for WhenLoaded before its atomic rewrite. This keeps an immediate rename/format choice from overwriting identities that the background read has not imported yet; persistence itself remains synchronous as before.
- The source guard now verifies worker-only construction, a completion contract, the write-before-rewrite barrier and post-load notifications. Domain tests now await WhenLoaded and cover early writes preserving existing entries.


## 2027-01-02 follow-up: remove the startup log append from MAUI construction

- AppLog.Install must attach process/Android crash handlers immediately, but its final Info("app", "Started …") previously performed Directory.CreateDirectory/File.AppendAllText synchronously before MauiApp.CreateBuilder.
- Kept handler installation synchronous and moved only that optional startup log append to Task.Run. App.Trace startup boundaries still go straight to Android logcat; normal AppLog writes remain unchanged.
- Added a source guard so the startup file append cannot silently return to the splash-screen critical path.


## 2027-01-02 correction: restore the executable AppLog startup queue

- The previous AppLog source edit accidentally wrote literal backslash-n sequences into a single-line // comment. That caused the intended Task.Run startup log statement to be commented out.
- Replaced the malformed single physical line with three real C# source lines. Crash-hook installation remains synchronous; the initial Info append now actually runs on a worker.
- Tightened the source guard to require the Task.Run statement at the start of a real physical source line and reject a literal escaped-newline sequence in the Install block. A commented copy of the marker can no longer pass.
- This was a defect in the latest source edit, not the cause of the historical Fire HD 10 splash freeze; the affected current-head code had not yet been built or installed.


## 2027-01-02 follow-up: remove conditional achievement-book I/O from app construction

- App's constructor calls ColorThemeSetting.ApplyStored before Home is built. A saved reward theme made RewardGate.Earned call AchievementStore.Read synchronously, which checks/reads/deserializes achievements.json on the startup thread.
- RewardGate now exposes Warm and keeps an asynchronous, generation-fenced earned-id snapshot. Cache misses return an empty snapshot while a Task.Run reads the store. Store changes invalidate the generation and schedule a replacement worker; stale results cannot overwrite the newer book.
- ColorThemeSetting applies the default immediately for a saved reward theme, then restores the saved theme on the UI thread after RewardGate reports the real snapshot. Free themes remain immediate.
- Both hardware and touch theme pickers subscribe to RewardGate.Changed, repaint after the snapshot arrives and unsubscribe when closed, so temporarily locked themes do not remain stale.
- Added source-guard assertions that the Earned caller contains no store read, the load is worker-backed/generation-fenced, and views subscribe/unsubscribe.


## 2027-01-02 follow-up: close the already-loaded reward-snapshot race

- Added RewardGate.IsReady and made ColorThemeSetting.ApplyStored check it immediately after Warm. The Changed event handles a load that completes later; IsReady handles a snapshot that was published before ApplyStored subscribed.
- Added a source-guard assertion for this already-loaded path.


## 2027-01-02 follow-up: retry reward snapshot after Home's first draw

- App constructor requests RewardGate.Warm for a persisted reward theme. If the MAUI service provider is not ready at that exact point, the store cannot yet be resolved and no worker can start.
- Home now retries RewardGate.Warm behind the real first-draw gate. The call only resolves the lightweight singleton and schedules the store read on a worker; it never waits for the achievement file.
- The source guard now requires the first-draw retry.


## 2027-01-02 follow-up: rebuild Home after an earned reward theme is restored

- MAUI controls capture theme token colors when Home is constructed. Changing ColorTheme.Current alone would update Skia painters on their next paint but could leave already-created MAUI controls in the temporary default palette.
- When the background achievement snapshot completes, ColorThemeSetting now compares the desired theme to the current one, applies it, and reuses App.ReloadForThemeAsync to rebuild Home and its MAUI controls. It avoids a rebuild if the resolved theme is unchanged, and logs non-fatal rebuild failures.


## 2027-01-02 follow-up: do not rebuild Home underneath the setup overlay

- SetupWizard attaches a native view directly to the Activity decor view and retains a HomePage reference. Replacing Window.Page while it is active could leave that overlay operating against a retired Home instance.
- ColorThemeSetting.ApplyRewardThemeAsync now awaits SetupWizard.OverAsync before applying/reloading the saved reward theme, then re-reads the stored preference because setup may have chosen a different theme while the achievement snapshot was loading.
- Added the setup-overlap condition to the Fire HD 10 source guard.


## 2027-01-02 compile-safety correction: import the setup wizard namespace

- The new setup-overlay completion barrier references SetupWizard from ColorThemeSetting, which is in a sibling namespace. The project has no global using for PKForge.App.Views, so an explicit using was added.
- Added a source-guard check to catch removal of that import.


## 2027-01-02 follow-up: preserve loaded save identities during archive restore

- Manual run #127 on the then-current commit passed dependency restore but Domain tests exposed two stale synchronous test reads: GameCardRulesTests and CustomGameArtTests reopened JsonSaveIdentityStore and called its deliberately cache-only Get before WhenLoaded completed. Updated both tests to await the load contract rather than making the startup read block again.
- Audited the same asynchronous contract in production consumers. DataArchive.Restore is an explicit synchronous import operation and compares incoming identities against the current device's identities. It now waits for JsonSaveIdentityStore.WhenLoaded before checking whether an incoming identity already exists. This closes a real race where the not-yet-loaded cache could make an existing local customization appear absent and allow archive data to replace it.
- The existing DataArchiveTests.ImportMergesAndNeverOverwritesWhatIsHere regression verifies that an identity already on the device remains the winner during import.
- Run #127 (53247986241, commit 7d785520e264cc07b14b2a9049480a5baf55624a) failed in Domain tests before Engine tests, source verification or Android compilation: 2,694 passed and two tests failed on the premature cache reads. Its result does not validate the subsequent corrections.
- The branch now includes the test-contract corrections, the archive-restore wait for persisted identities, and a source-guard assertion that prevents that wait from being removed. The latest branch state including this ledger update has not been validated by CI; a new run against the branch tip is required. No APK has been produced or approved for installation.

## 2027-01-02 CI follow-up: source-verifier syntax repair

- Manual run #128 ([53251193210](https://github.com/NorthBound-PNW/PKForge/actions/runs/53251193210)) validated commit 3b22c8399e4ed2e985b9e3ee7a4e5ff292379d78: restore succeeded; Domain tests passed 2,696/2,696 and Engine tests passed 3,112/3,112.
- The next step failed before Android compilation because scripts/verify-fire-hd10-source.py contained a malformed leftover fragment (a detached AppLog assertion and unmatched closing parenthesis) after an early result block. This was a verifier syntax error, not an application or test failure.
- Removed the seven malformed/duplicate lines and the premature result block. The sole final problems check and success message remain at the end, after all guard assertions.
- Fix committed as 29c4b77244d3a55fb511e98497979b17963937a3. The exact new head has not yet run through CI; source-guard syntax and assertions, Android compilation, APK verification and artifact production remain pending. No APK has been approved for installation.

## 2027-01-02 verifier repair follow-through

- A final structure review after commit 29c4b772 found that the first cleanup was incomplete: a detached AppLog fragment remained later in the file, along with a duplicated mid-file problems/exit/success block that would have stopped later checks from running.
- Removed that complete stale fragment in commit 66e1faf102811716bb059c8dae8c36c69a4075ad. The AppLog executable-line assertions remain in their proper section near the beginning. The file now has only the intentional early rejection for forbidden direct Skia image decoders and one final aggregate problems/exit/success block at the end. The archive identity-load assertion remains in place.
- This repair has been reviewed structurally through the full source layout, but it has not yet been executed by CI or locally compiled with Python. The next manual Actions run must validate Python parsing, all source assertions, Android compilation, APK compatibility and artifact creation. No APK is approved for installation.


## 2027-01-02 CI follow-up: source-guard false-positive repair

- Manual run #129 ([53252454558](https://github.com/NorthBound-PNW/PKForge/actions/runs/53252454558)) validated commit 740f50da90eea78b4fdccd79192faea9d8c0f1f2: restore succeeded; Domain tests passed 2,696/2,696; Engine tests passed 3,112/3,112.
- The Fire HD 10 source verifier then reported five findings in three areas. Review of the exact source and failing checks showed they were verifier extraction false positives, not missing production safeguards:
  - The ClockText source slice included the following RequestClockRefresh worker helper, so its legitimate ReadClockText call was mistaken for a synchronous getter call.
  - The BackdropMonth end-boundary search looked for GridBackground, which is declared earlier in DsKit.cs; it returned no valid end boundary and caused the check to inspect an empty slice.
  - Three duplicated Save Dial checks searched from the paint/request method through the trailing async loader, so they treated the expected AppBitmapDecoder.Decode call inside Task.Run as synchronous UI decoding.
- The production code at the tested commit already queues clock formatting to Task.Run and returns cached text; skips the unused calendar lookup on Android API 21–22; and decodes Save Dial ribbon pictures inside an awaited Task.Run worker.
- Corrected the source verifier to use forward, method-specific boundaries. The Save Dial assertion now rejects decoding in the paint/request path and separately requires the decoder call to remain inside the Task.Run lambda. All three duplicated guard instances were corrected.
- A boundary sanity check against the exact current production files passed for all four conditions (clock getter, API 22 calendar skip, no decode in request path, decode inside worker). This is not a substitute for executing the complete verifier or compiling Android.
- The failed run did not reach Android compilation, APK packaging or APK compatibility verification. No APK was produced or approved for installation. The corrected verifier must pass in a new CI run before any install decision.


## 2027-01-02 — Android compile follow-up (run #130, attempt 2)

- Run #130 attempt 2 reran the failed job at `df48dc51c736fe800e264f3adca610c007120c4c`. All 2,696 Domain tests and all 3,112 Engine tests passed; the Fire HD 10 source verifier passed.
- Android compilation then exposed two compile-time integration errors in the async-art retrofit: `PksmIconImageCache` used `ColorTheme` without importing its `PKForge.Chrome` namespace, and `DialEditor.Touch.Met.Badge` called `SaveDial.SmallPicture` without the now-required repaint callback.
- Fix: explicitly import `PKForge.Chrome`; pass `ArtInvalidator.InvalidateAll` as the callback from the static DialEditor ribbon badge so a worker-loaded picture invalidates registered canvases on the UI thread, matching the existing async cache contract.
- These are compile integration fixes, not a change to decoding behavior. No APK was produced by attempt 2; run CI again to validate both compilation and APK packaging/compatibility before considering any diagnostic installation.


## 2027-01-02 device follow-up: Run #131 freeze is inside MAUI Build

- The physical Fire HD 10 run of diagnostic package `org.pkforge.app.diag53255912517a1` still freezes before the Home screen. The focused log ends at `CreateMauiApp enter` followed by `builder.Build()`; there is no `start.maui-build`, `App ctor` or `CreateWindow enter`. The earlier Fast Deployment native abort is therefore not the current failure.
- The full Fire OS 5.1.1 bug report confirms process PID 21184 remained alive with RSS 67,128 KB at capture. The main thread's kernel wait channel is `futex_wait_queue_me`; the .NET worker threads are idle in futex waits. This makes an OOM kill unlikely and is consistent with a synchronous wait, but the report does not contain the managed .NET call stack or identify the lock/call site. Do not claim a root cause from the futex name alone.
- Framework review of .NET MAUI 10 shows `MauiAppBuilder.Build()` synchronously creates the service provider and then calls `InitializeAppServices()`; that method resolves all `IMauiInitializeService` instances and executes each `Initialize(IServiceProvider)` before returning the app. Those hooks run before PKForge's `App()` constructor. The app's `ConfigureFonts` also contributes a MAUI initializer, so a block there is one candidate among several, not a proven culprit.
- Added diagnostic-only tracing in `MauiProgram.cs` (commit `e60c4de838c454132ae40bf28e32d7fb5e1d3876`). It lists initializer descriptors, wraps their original factories/types/instances without removing their initialization behavior, logs each initializer's resolve and Initialize entry/exit, and instruments the default DI provider factory's CreateBuilder/CreateServiceProvider phases. It also logs immediately after `MauiAppBuilder.Build()` returns. All of this is inside `#if DIAGNOSTIC`; it is not in production release builds.
- The exact diagnostic-instrumentation commit has not yet been built or run through CI. The latest observed workflow run is still Run #131 on the prior commit `a3b41a9507624834e43a6a87a690223a1b852e93`. The GitHub Actions connector available in this session can inspect and re-run jobs, but does not expose a workflow-dispatch action. No APK is approved, and the existing Run #131 diagnostic remains the only device install. Do not install another APK until the exact new head passes current-head tests, source verifier, Android build, APK verifier and artifact inspection.


## 2027-01-02 — bounded startup attempt 1: repair identity-load race and unblock current-head diagnostics

- Run #132 ([53264920659](https://github.com/NorthBound-PNW/PKForge/actions/runs/53264920659)) was tied to commit `5431cbb39086d3e273ab2d88b34866d6ee430a49`. Domain tests passed 2,696/2,696; Engine tests passed 3,111/3,112. The sole failure was `SuspectedHackIsReadOnlyUntilAcceptedAndTheAcceptancePersists`, at the post-restart `WhyWritesAreRefused` assertion.
- Root cause: `JsonSaveIdentityStore` intentionally loads persisted identities on a worker and its `Get` method is cache-only until `WhenLoaded` completes. The test created a fresh store and immediately queried it; `AcceptedHackRisk=true` had not yet been merged into the cache. This was an asynchronous-load race, not a failure to persist `ConfirmLayoutRisk`.
- The same timing could affect a real cold-start write. Added `WhenLoaded` to `ISaveIdentityStore` (defaulting to a completed task for in-memory/custom stores), and made `SafeSaveWriter.WriteCoreAsync` await it before evaluating write policy. A user-initiated write can no longer decide from an incomplete identity cache; Home remains non-blocking.
- Updated the restart test to await the store load before directly querying the cache. Added a deterministic deferred-store regression proving a write stays pending while identity loading is incomplete and then refuses a persisted read-only lock without writing any bytes.
- The fix is committed on this working branch; code commits: `9f82c8688685eb0d6df2be93513b2c06e1e31462`, `7d7006604b1d62291c3c8da7c0b02dece245cf39`, `1d2c3b698b5ecc967acdfa60404fd5110b936904`, `8f6d95f92479d92ae800ef66bb9a7759ffc0518f`, `4f7231a867934b4deef6f4cebb9a6240344dcae6`.
- These code changes have been reviewed through source inspection but have not yet run through CI. No APK was produced by Run #132. The exact working-branch head must pass Domain and Engine tests, the Fire HD 10 source verifier, Android compilation, APK compatibility verification and artifact inspection before a device install can be considered.
- The connected GitHub Actions interface available in this session can inspect and re-run jobs but does not expose workflow dispatch. A new manual `workflow_dispatch` of `.github/workflows/build.yml` is required on `work/fire-hd10-offline-retrofit`; do not rerun Run #132 because it targets the old SHA.
- No APK from this attempt is approved for installation. The Run #131 diagnostic remains the only installed diagnostic package; original PKForge, RetroArch and save data remain protected.


## 2027-01-02 — Run #137: current-head diagnostic build passed; held from device install

- Run #137 ([53266328615](https://github.com/NorthBound-PNW/PKForge/actions/runs/53266328615)) completed successfully against exact working-branch head `43ead3b34fa34754942b49628acd25310d245841`.
- Domain tests: 2,696/2,696 passed. Engine tests: 3,113/3,113 passed, including the new deferred identity-load/write-lock regression.
- Fire HD 10 source verifier passed. Android APK build passed with 0 warnings and 0 errors. Fire HD 10 APK compatibility verifier passed. Artifact upload succeeded.
- Diagnostic package: `org.pkforge.app.diag53266328615a1`; version 3.3.2 (332); minSdk 22; targetSdk 36; largeHeap true; ARMv7/armeabi-v7a only; 14 native libraries, all stored uncompressed; embedded `libassembly-store.so`. APK size: 229,192,066 bytes.
- Artifact ID `18452764550`; artifact ZIP SHA-256 `831e836054dcaceec73e5f6636f22550f51c8f6a091d517bba952ebfa4f1baa8`. Downloaded artifact digest independently matched that value. APK SHA-256: `c91cf588b74f34035f5d92a192eb852a38e3aa306cb4d5dbcd86a0747a651265`. Debug certificate SHA-256: `A8:9C:8B:9D:F8:E1:1D:B3:33:B7:BC:93:26:32:43:99:2F:00:75:9D:44:88:89:AA:3E:4B:39:70:D4:46:A2:91`.
- The build does include the `DIAGNOSTIC` MAUI Build instrumentation. The commit comparison from the previously installed Run #131 head (`a3b41a9507624834e43a6a87a690223a1b852e93`) shows that the only application-source change in this diagnostic line is tracing/wrapping `IMauiInitializeService` resolution/initialization and the default DI provider-factory phases. The remaining code changes repair save-identity persistence timing and do not change app startup.
- This is a diagnostic probe, not a startup fix. Since the previous device evidence already placed the freeze inside `MauiAppBuilder.Build()`, this APK has no evidence-based reason to be more likely to reach usable Home than Run #131. It is therefore deliberately NOT installed and does not consume one of the three physical startup attempts. The existing Run #131 diagnostic remains installed; original PKForge, RetroArch and save data remain untouched.
- Next technical gate: identify a root cause or make a targeted startup change supported by evidence before producing another device candidate. Do not install this APK merely because its CI and packaging gates passed.


## 2027-01-02 — MAUI Build source audit after Run #137

- Current .NET MAUI 10 source confirms `MauiApp.InitializeAppServices()` enumerates all root-provider `IMauiInitializeService` registrations and calls `Initialize(IServiceProvider)` sequentially during `MauiAppBuilder.Build()` ([source](https://source.dot.net/Microsoft.Maui/MauiContextExtensions.cs.html); interface contract [here](https://learn.microsoft.com/en-us/dotnet/api/microsoft.maui.hosting.imauiinitializeservice?view=net-maui-10.0)).
- Framework source identifies built-in initialization hooks relevant to this app:
  - `ApplicationDispatcherInitializer` resolves the optional application dispatcher, which resolves `IDispatcherProvider` and calls `Dispatcher.GetForCurrentThread()` ([source](https://source.dot.net/Microsoft.Maui/Hosting/Dispatching/AppHostBuilderExtensions.cs.html)).
  - `EssentialsInitializer` registers the AppActions event handler and only calls asynchronous AppActions setup when configured ([source](https://source.dot.net/Microsoft.Maui/Hosting/EssentialsMauiAppBuilderExtensions.cs.html)).
  - `FontInitializer` builds the configured font collection and calls `IFontRegistrar.Register` for each font ([source](https://source.dot.net/Microsoft.Maui/Hosting/Fonts/FontsMauiAppBuilderExtensions.cs.html)).
- PKForge explicitly calls `ConfigureFonts` for MPLUSRounded1c and NDS12. MAUI's framework implementation therefore contributes a FontInitializer. The application also uses default MAUI dispatching and Essentials registration. A compatibility initializer may be present if the compatibility assembly registers it; the exact runtime list remains what the diagnostic probe was designed to print.
- These are candidate stages, not a proven fault. The Fire HD 10 capture identifies the outer Build boundary but provides no managed call site. No initializer has been disabled or bypassed without evidence. Do not change framework initialization speculatively; use the per-initializer trace if a new device diagnostic becomes justified.
- The Run #137 tracing APK is held from installation because its application-source delta is observability only and there is no increased likelihood of reaching Home. The exact code SHA validated by Run #137 remains `43ead3b34fa34754942b49628acd25310d245841`; commits after that run modify documentation only.


## 2027-01-02 — .NET 10 / API 22 compatibility risk identified

- Current project settings are `net10.0-android`, minimum API 22, `AndroidEnableDesugar=true`, and `AndroidEnableMarshalMethods=false`. The API 22 minimum is intentional for Fire OS 5 and must not be raised to 24 because that would exclude the target tablet.
- Microsoft’s .NET 10 guidance still supports API 21, but recommends API 24 as the default minimum to avoid runtime crashes with Java default interface methods and desugaring. This is a genuine legacy-runtime risk for this API 22 device, not a build-time incompatibility proof.
- Microsoft separately documents .NET 10 startup hangs associated with Java-to-C# marshal methods and recommends `AndroidEnableMarshalMethods=false`. PKForge already has that exact workaround in the app project, so changing that property again is not a new fix.
- The desugaring risk is not yet tied to the observed `MauiAppBuilder.Build()` freeze. The known startup log boundary and futex-only bug-report evidence remain unchanged; no initializer or provider phase has been identified as the blocked call.
- No code or build properties were changed, no APK was produced, and no device installation was performed in this audit step. Next evidence must discriminate provider construction, each MAUI initializer, and API-22 runtime/desugaring behavior before changing runtime or framework versions.
- Source: [Microsoft .NET MAUI 10 Android guidance](https://learn.microsoft.com/en-us/dotnet/maui/whats-new/dotnet-10#recommended-minimum-supported-android-api) and [marshal-method startup-hang guidance](https://learn.microsoft.com/en-us/dotnet/maui/whats-new/dotnet-10#marshal-methods-enabled-by-default).


## 2027-01-02 — MAUI 9.0.120-on-.NET 10 framework isolation candidate

- Found a close upstream report: dotnet/maui issue #34375 reports an Android startup hang with MAUI 10.0.20, a low-level synchronization wait, and the main page never reached. The reporter listed MAUI 9.0.120 as the last working version; MAUI maintainers closed the report in October 2026 for lack of a runnable reproduction, so this is a lead and not a confirmed root cause.
- Compared MAUI 9.0.120 and 10.0.20 source: Android Dispatcher implementation, Java PlatformDispatcher, MauiApp initialization, and FontInitializer are byte-for-byte identical. MAUI 10's MauiAppBuilder adds IHostApplicationBuilder integration, host-environment/metrics registrations, environment-variable and MAUI-diagnostics defaults, and newer Microsoft.Extensions dependencies. That gives a specific framework/DI boundary to isolate.
- Changed only the direct `Microsoft.Maui.Controls` PackageReference in the app project from 10.0.20 to 9.0.120. The target remains `net10.0-android`, SDK/workload remains 10.0.403, Android minimum remains API 22, `AndroidEnableMarshalMethods=false` remains set, and SkiaSharp.Views.Maui.Controls 3.116.1 and app code remain unchanged.
- MAUI 9.0.120 packages declare compatibility with .NET 10 target frameworks and a minimum Microsoft.Extensions dependency of 9.0.9. This is intended to roll back MAUI and its Extensions dependency line without rolling back the .NET 10 Android runtime/toolchain. Verify the actual resolved package graph after restore; do not assume the package downgrade took effect solely from the direct PackageReference.
- This is a controlled compatibility experiment, not a claimed fix. No workflow has yet validated this exact source head, no APK has been produced or installed, and no physical startup attempt has been consumed. The current Run #131 diagnostic remains installed.
- Next gate: dispatch current-head CI on `work/fire-hd10-offline-retrofit`; verify resolved MAUI and Microsoft.Extensions package versions, all tests, source guard, Android compilation with warnings-as-errors, and APK verifier/artifact metadata. Only after the full graph and output artifact are inspected should a device-install confidence decision be made.


## 2027-01-02 — make the MAUI framework isolation reproducible

- Corrected the isolation setup to pin `<MauiVersion>9.0.120</MauiVersion>`, with the direct `Microsoft.Maui.Controls` reference using `$(MauiVersion)`. Microsoft's MAUI documentation explicitly describes overriding `MauiVersion` independently of the installed SDK/workload; the build still uses .NET SDK / Android workload 10.0.403 and target `net10.0-android`.
- Added `scripts/verify_maui_package_line.py`, which reads NuGet's `obj/project.assets.json`, requires the MAUI Controls / Core / Essentials / Graphics / Resizetizer package family at exactly 9.0.120, and rejects any resolved `Microsoft.Extensions.*` package outside major version 9.
- Added five unit tests for a valid graph, mixed MAUI version, mixed Extensions major version, missing required MAUI package and malformed assets input. The workflow now runs the unit tests and restore-graph verifier immediately after restore, before tests or Android compilation.
- These are guards around the experiment, not results. The branch's latest restore has not yet run in Actions; exact resolution, compilation, APK packaging, and physical tablet startup remain unverified.


## 2027-01-02 — MAUI isolation guard locally tested; Actions validation needed

- The MAUI version pin now sets `MauiVersion=9.0.120` and routes the Controls PackageReference through that property. The build workload remains .NET SDK / MAUI Android workload 10.0.403.
- The workflow now runs the five-case Python unit test suite for the restore-graph guard and then inspects the actual app `project.assets.json` after `dotnet restore`. It requires the eight MAUI NuGet packages at exactly 9.0.120 and all resolved `Microsoft.Extensions.*` packages at major 9 before tests/build can proceed.
- Executed all five unit cases in the available Python environment: 5 passed. Cases cover a clean MAUI 9 / Extensions 9 graph, a mixed MAUI 10 package, a mixed Extensions 10 package, a missing required MAUI package, and a malformed assets object.
- The current working branch and draft PR head are `137097eb7c4533ecf7350579e43d3ba4d9c46720`. No Actions run exists for this head or the MAUI 9 candidate; the newest run remains Run #137 at `43ead3b34fa34754942b49628acd25310d245841`.
- The available execution environment has no .NET SDK installed, so the actual NuGet restore graph and Android compile have not been run locally. The Actions workflow must be manually dispatched on this exact branch to exercise restore, the new package guard, existing tests, Android build and APK verifier. No APK from the MAUI 9 candidate has been produced or installed; no physical startup attempt has been consumed.


## 2027-01-02 — MAUI 9 candidate is diagnostic-only

- MAUI 9 ended support on May 12, 2026; 9.0.120 is its final servicing release. The 9.0.120 branch pin is solely an isolation experiment based on a close MAUI 10 Android startup report, not a supportable production package baseline.
- Do not merge this version pin into main or ship a production release from it. If it starts successfully, use that result to isolate the regression and then move to a supported MAUI 10 remediation. If it fails or cannot build cleanly, revert the package experiment rather than retaining unsupported framework dependencies.


## 2027-01-02 — Run #138: MAUI 9 graph passed; compile surfaced MAUI 10 source APIs

- Run #138 ([53271054701](https://github.com/NorthBound-PNW/PKForge/actions/runs/53271054701)) used exact head `e368e0f1c8cc4c273cb4ed5dd9e29860a1434ca5`. Restore succeeded. The actual graph was MAUI Controls, Build Tasks, Controls.Core, Controls.Xaml, Core, Essentials, Graphics and Resizetizer all at 9.0.120; Microsoft.Extensions Configuration, DI, Logging, Options and Primitives all resolved to 9.0.9.
- All five package-graph verifier tests passed. Domain tests passed 2,696/2,696; Engine tests passed 3,113/3,113; Fire HD 10 source verifier passed.
- Android compilation failed with 21 C# errors from source APIs introduced by MAUI 10: the new animation extension names ending in `Async`, and public visibility of `NavigatedFromEventArgs.NavigationType`. The old MAUI 9 methods exist and return the same `Task<bool>` completion result; the navigation event has the same internal reason property and includes Push, Pop, PopToRoot, and Remove values needed by PKForge.
- Added MAUI 9-only animation wrappers, using the original 9.0.120 methods and preserving `Task<bool>`. Added a navigation adapter whose MAUI 9 branch reflects the existing internal property; its MAUI 10 branch uses the public property directly. The project defines `PKFORGE_MAUI9_COMPAT` only when `MauiVersion=9.0.120`. Three call sites now use the shared navigation classifier.
- Added five source-compatibility regression tests and a CI step to run them after the restore graph guard. The adapter is for the diagnostic experiment only; it is not a startup fix or a supported production downgrade.
- Run #138 failed at Android compilation, so no APK was produced, no APK verifier ran, and no device installation occurred. Run #131 remains the only installed diagnostic. No original PKForge, RetroArch or save data was touched.


## 2027-01-02 — MAUI 9 source bridge completed and locally tested

- Added a MAUI9-only animation adapter for FadeToAsync, TranslateToAsync, and ScaleToAsync, delegating to the original MAUI 9 ViewExtensions methods that return Task<bool>. The adapter file is compiled only when `MauiVersion=9.0.120`.
- Added a shared NavigatedFromCompat classifier for Push and Pop/PopToRoot/Remove. MAUI 9 reads the existing internal property via reflection; MAUI 10 reads its public property. Updated BankPage, BoxBrowserPage and ItemBankPage to use the helper with their previous navigation behavior.
- Added five automated source regression tests; local source-fixture execution passed 5/5. The CI workflow now runs this test module after the MAUI 9 restore graph verifier.
- Verified the project file contains exactly one MAUI9 conditional compatibility group, the animation adapter is fully preprocessor-guarded, and the MAUI9/MAUI10 navigation branches are both present.
- The adapter has not yet been compiled against the NuGet assemblies. Run #138 remains failed at Android compilation and produced no APK; the next exact-head workflow run must pass package resolution, tests, source guard, Android build and APK verifier. No device installation or physical startup attempt has occurred.
