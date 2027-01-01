# Fire HD 10 (2017) Physical Test Runbook

This runbook is for the Amazon Fire HD 10 (2017, 7th Gen / KFSUWI), Fire OS 5 / Android 5.1 / API 22. Use a disposable copy of a game save for every write test.

## 1. Identify the actual tablet

On Windows, install Android Platform Tools and connect the tablet over USB. Enable Developer Options and USB debugging on the tablet, then approve the computer's RSA prompt.

In PowerShell:

```powershell
adb devices -l
adb shell getprop ro.product.model
adb shell getprop ro.build.version.sdk
adb shell getprop ro.build.version.release
adb shell getprop ro.product.cpu.abi
adb shell getprop ro.product.cpu.abilist
adb shell getprop ro.product.cpu.abilist32
adb shell getprop ro.product.cpu.abilist64
```

Expected model is KFSUWI (or the Fire HD 10 2017 model string), API level 22, with a 32-bit ABI. Preserve the exact output in the test log; do not infer the ABI from the MT8173 CPU's 64-bit capability.

## 2. Inspect the APK before installing

After a successful GitHub Actions build, download the self-contained Diagnostic Debug APK artifact from the PR run. GitHub downloads Actions artifacts as a ZIP: **extract that ZIP first**, then point the commands below at the extracted `.apk` file. CI assigns a unique package ID to each diagnostic run (for example, `org.pkforge.app.diag53129128514a1`) because GitHub's hosted runners use different debug-signing certificates. Each build therefore installs beside the original `org.pkforge.app` and earlier diagnostic builds, without uninstalling anything or touching app data. The launcher label includes the Actions run ID (`PKForge Diagnostics <run-id>`) so the newest icon is distinguishable. Inspect it with Android SDK Build Tools:

For this API 22 tablet, the Android project explicitly pins D8 and Java desugaring. .NET 10 still supports API 21, but its current guidance recommends API 24 to avoid certain Java default-interface-method runtime failures on older Android releases. API 22 is therefore a below-recommendation compatibility target, not one that the manifest or build alone can certify; the physical startup check below is mandatory.

The project explicitly pins `AndroidEnableMarshalMethods=false` for this one-device build profile. Treat it as a reproducible configuration setting, not a proven startup fix.

```powershell
aapt dump badging .\PKForge.apk | Select-String "sdkVersion|targetSdkVersion|native-code|package"
apkanalyzer manifest min-sdk .\PKForge.apk
apkanalyzer manifest target-sdk .\PKForge.apk
```

Acceptance:
- minSdkVersion is exactly 22.
- native-code includes `armeabi-v7a` only; `arm64-v8a` must be absent.
- the APK includes the required native libraries for `armeabi-v7a` (especially SkiaSharp/HarfBuzz).
- managed assemblies are embedded either as a per-ABI assembly-store DSO or as individual DLLs under `assemblies/`; they are not left only in a Fast Deployment override directory.
- all APK entries under `lib/armeabi-v7a/` are ZIP-stored (uncompressed), and individual `assemblies/*.dll` files are also uncompressed when that layout is used.
- merged manifest has no unexpected required hardware features or permissions.
- record APK SHA-256: `Get-FileHash .\PKForge.apk -Algorithm SHA256`.

## 3. Install and capture startup behavior

Read the package ID from the APK first; it changes with each Actions run.

PowerShell:

```powershell
$package = ((aapt dump badging .\PKForge.apk | Select-String "^package: name='([^']+)'").Matches.Groups[1].Value)
$package
```

Install and launch that exact package:

```powershell
adb install -r .\PKForge.apk
adb logcat -c
adb shell am force-stop $package
adb shell monkey -p $package 1
Start-Sleep -Seconds 15
adb logcat -d -v time | Select-String -Pattern "PKForgeBoot|PKForge|AndroidRuntime|FATAL EXCEPTION|Caused by:|NoClassDefFoundError|JobIntentService"
adb shell dumpsys meminfo $package
```

Command Prompt (CMD), which also keeps the output compact enough to paste into chat:

```bat
for /f "tokens=2 delims='" %P in ('aapt dump badging .\PKForge.apk ^| findstr /b "package:"') do set PKFORGE_PACKAGE=%P
echo %PKFORGE_PACKAGE%
adb install -r .\PKForge.apk
adb logcat -c
adb shell am force-stop %PKFORGE_PACKAGE%
adb shell monkey -p %PKFORGE_PACKAGE% 1
timeout /t 15 >nul
adb logcat -d -v time | findstr /i /c:"PKForgeBoot" /c:"PKForge" /c:"AndroidRuntime" /c:"FATAL EXCEPTION" /c:"Caused by:" /c:"NoClassDefFoundError" /c:"JobIntentService"
adb shell dumpsys meminfo %PKFORGE_PACKAGE%
```

The current diagnostic build emits ordered markers for each startup dependency (`startup resolve ... enter/done`), then for HomePage construction and the diagnostic touch-mode property read. The last marker identifies the stage that did not return. Do not use an old APK's log as evidence for a newer source revision.

Acceptance:
- install succeeds without ABI incompatibility.
- app reaches the home screen and remains usable.
- no Java default-interface/desugaring crash, missing native library, or startup exception.
- memory stays within the device's available app heap; record PSS and any OOM warnings.

## 4. Offline acceptance

Turn Wi-Fi and mobile data off from Fire OS quick settings. For an ADB-controlled test, where supported:

```powershell
adb shell svc wifi disable
adb shell svc data disable
```

Then verify, in order:
1. Cold launch and home screen.
2. Open a local save from the tablet's storage.
3. Browse party, boxes, items, moves, stats, and summaries.
4. Make a harmless edit to a disposable copy, save it, close it, and reopen it.
5. Open the local Bank; deposit, move, and withdraw a test Pokémon.
6. Open the local Item Bank and perform a reversible test transfer.
7. Open restore points and restore a disposable save copy.
8. Export all PKForge data to a local folder or local share target; confirm the ZIP exists and is non-zero.
9. Import that ZIP into a test profile or after preserving a fresh safety archive; verify the merge does not overwrite existing Bank data.
10. Verify the Poképark, bundled sprites, and all ordinary editor screens still work. Optional remote cries, weather, and add-on art may be unavailable, but must fall back cleanly and must not block save editing.

Restore Wi-Fi after testing:

```powershell
adb shell svc wifi enable
adb shell svc data enable
```

## 5. SAF and save-integrity acceptance

Use a copy of a real save, never the only original.

1. In Games and folders, link a local folder on internal storage (then repeat on microSD if available).
2. Open a save through the SAF file picker.
3. Record the original file's SHA-256 on the PC before copying it to the test location.
4. Make one reversible edit to the test copy and save.
5. Close/reopen the save in PKForge; verify the edited value reads back.
6. Export the save and compare it with the expected edited copy. Confirm the app-created restore point exists.
7. Revoke/regrant the folder permission and verify PKForge reports a recoverable access error rather than deleting or corrupting data.
8. Test a provider that cannot safely open with SAF rwt mode; PKForge must fail closed and leave the file unchanged.

## 6. Evidence to keep

- Device properties and ABI output.
- APK SHA-256, minSdk, targetSdk, native-code list, and merged manifest.
- GitHub Actions run URL and exact test/build results.
- Startup logcat excerpt and dumpsys meminfo output.
- Offline checklist results.
- Save-copy hashes before/after, plus confirmation that the original backup remains recoverable.

A successful build is not proof of API22 compatibility. The release gate is a successful install, launch, offline workflow, SAF save round-trip, and no data-loss behavior on this physical tablet.


## 7. RetroArch battery-save acceptance (the six-game playthrough)

The project has a dedicated RetroArch folder scanner and a RetroArch rzip battery-save container reader/writer. Validate with disposable copies of the actual saves from the cores the player uses; a passing synthetic test is not a substitute for this.

Planned games and systems:
- FireRed and Emerald: Game Boy Advance (mGBA or gpSP core).
- HeartGold, Platinum, Black, and Black 2: Nintendo DS (choose and record the RetroArch DS core, such as melonDS or DeSmuME where available on the device).

Procedure:
1. In RetroArch, make an ordinary in-game save (not a save state), then close the content/core cleanly.
2. Find the RetroArch Save Files directory in Settings → Directory. Record the exact path and core-specific subfolder. Do not assume every core uses the same extension or folder.
3. Copy one battery save to a separate test folder. Record its file name, extension, byte size, and SHA-256 on the PC if available.
4. In PKForge, link the RetroArch save folder (or the relevant per-core folder) through Games and folders and scan it. Confirm the intended game is identified from the save bytes / ROM-name hint, not just the extension.
5. Open the disposable copy, make one harmless edit, save, close PKForge, and reopen the save in PKForge. Confirm the edit remains.
6. Open that edited copy in the same RetroArch core and confirm the game loads and reflects the edit. Do not test first on the only working save.
7. Repeat once for each GBA and DS core actually used. Include at least one case where the save is stored as RetroArch rzip if that option is enabled; otherwise test the ordinary raw battery save.
8. Repeat with Wi-Fi disabled. Scanning and editing existing local saves must not require a network connection.

Never select RetroArch state files (.state, .state1, .state.auto, etc.) as a PKForge save. They are snapshots of emulator execution, not cartridge battery saves. Always close the core before PKForge edits; otherwise the still-running emulator may later overwrite PKForge's changes.


## 8. Fire HD 10 (2017) RetroArch core selection

The Fire HD 10 (2017) runs a 32-bit Android userspace (armeabi-v7a), even though its MT8173 CPU is 64-bit. Install/use 32-bit ARM cores; an ARM64-only core cannot load in a 32-bit process.

For the user's intended sequence:
- FireRed and Emerald (GBA): start with the already-installed gpSP core. mGBA is an alternative if its 32-bit core is available and performs well on the device.
- HeartGold, Platinum, Black, and Black 2 (DS): the newer melonDS DS core is documented as Android arm64-only, so do not target it for this tablet. Test RetroArch's DeSmuME or DeSmuME 2015 armeabi-v7a core instead. The RetroArch Android 32-bit buildbot publishes both DS core binaries. Actual speed, frame pacing, audio and touch controls remain physical-device acceptance tests.

RetroArch's universal Android package supports armeabi-v7a; the aarch64-only package does not. Do not replace a working RetroArch install without first checking its package/ABI and making a backup of its configuration and save folders.

Test the DS core with one disposable HeartGold or Platinum save before moving the playthrough to it. Keep the same core/version for a game once saves are established, and use PKForge only after RetroArch has closed that content cleanly.


## 9. Offline item enrichment acceptance

The Bag and Item Bank can request optional item art, lore, and descriptions from PokéAPI. These are display enrichments, not save-edit or transfer requirements.

1. With Wi-Fi disabled, open a save's Bag and navigate over an item with no cached online art/lore. The screen must remain responsive; cached art/lore should still appear, otherwise a local placeholder/no description is acceptable.
2. Open the Item Bank and move through uncached item descriptions. These requests must return without waiting for the HTTP timeout; the Item Bank and local transfers remain usable.
3. Re-enable Wi-Fi and revisit an uncached item after the short retry window. Its art/lore/description should be eligible to download and cache.
4. A genuinely missing item (HTTP 404) may use a longer negative cache. An offline or timed-out request must not become a long-lived 'item not found' result.
5. Repeat after upgrading from an older app version: old empty .miss markers created by transient failures should be ignored/removed and retried while connected.


## 10. Automated APK compatibility gate

The repository includes `scripts/verify-fire-hd10-apk.py`. CI runs it after building and locating the Diagnostic Debug APK, before artifact upload. It parses the APK's binary Android manifest and checks minSdk, requires `armeabi-v7a` only (rejecting ARM64), validates required MAUI/SkiaSharp libraries and ELF class/machine, checks the embedded managed assembly store or individual Mono DLLs, and requires every native library entry and individual managed DLL to be stored uncompressed. CI also runs `scripts/verify-fire-hd10-source.py` to reject direct Skia decoder calls outside `AppBitmapDecoder` in the app/Chrome source.

To rerun on Windows (Python 3 required):

```powershell
py .\scripts\verify-fire-hd10-apk.py .\PKForge.apk
```

## 11. RetroArch core packages for this tablet

Amazon lists the Fire HD 10 (2017, KFSUWI) as Android 5.1/API22 and 32-bit ABI. RetroArch distinguishes universal `com.retroarch`, 32-bit-only `com.retroarch.ra32`, and 64-bit-only `com.retroarch.aarch64`. Keep the current working RetroArch installation unless you verify the package/ABI first.

Official ARMv7 Android core downloads:
- GBA mGBA: https://buildbot.libretro.com/nightly/android/latest/armeabi-v7a/mgba_libretro_android.so.zip
- DS DeSmuME 2015: https://buildbot.libretro.com/nightly/android/latest/armeabi-v7a/desmume2015_libretro_android.so.zip
- DS DeSmuME: https://buildbot.libretro.com/nightly/android/latest/armeabi-v7a/desmume_libretro_android.so.zip

Manual core-install instructions: https://docs.libretro.com/guides/download-cores/. The newer melonDS DS core lists Android arm64 only, so it is not a match for this tablet's 32-bit app ABI: https://github.com/EmulationOnline/libnds#compatibility.

For the intended games, keep the existing gpSP first for FireRed/Emerald; mGBA is an alternative 32-bit GBA core if desired. For HeartGold, Platinum, Black and Black 2, start with DeSmuME 2015 and test the physical device before committing the playthrough to it. DeSmuME can also be tried if performance or compatibility requires it. These are compatible ABI candidates, not performance-verified on the Fire tablet.


## 12. Fire HD 10 image-decoder and first-frame policy

On KFSUWI / Fire OS 5.7.1.0 / Android API 22, the tablet previously stalled in both `SKBitmap.Decode(Stream)` and `SKBitmap.Decode(byte[])`. The encoded file opened and the managed byte buffer completed before Skia's decoder stalled; host-side PNG integrity checks passed and the observed process memory did not indicate exhaustion. This was not limited to the decorative Home key icons.

The current source routes Android app and Chrome image decoding through the audited `PKForge.App.AppBitmapDecoder` boundary. On Android it uses platform `BitmapFactory`, samples images above the configured pixel ceiling before allocation, reads Android pixels with `Bitmap.getPixels`, and copies the un-premultiplied ARGB values into a Skia BGRA/un-premultiplied bitmap. CI rejects direct calls to `SKBitmap.Decode`, `SKImage.FromEncodedData`, and `SKCodec.Create` outside the helper. The earlier key-art-only fallback notes below are historical; sprites, wallpapers, item/gift art, eggs, Poképark images, previews and widget images are now routed through the central path.

Home startup also follows a strict first-frame rule. On Android it registers `ViewTreeObserver.OnDrawListener` on the activity decor view; after `OnDraw`, it posts the callback to the UI queue (it does not attempt to mutate the observer from inside `OnDraw`). The Android API supports this listener from API 16, so it exists on API 22. `Task.Yield` is retained only as a second scheduling yield, not as the first-frame detector.
- Initial save scanning and optional Poképark warm-up begin after the first Home frame.
- Optional folder/achievement services and sprite-add-on discovery are started after the first frame.
- Secondary-display service resolution and the native `DisplayManager` availability probe run after the first frame.
- Poképark page prebuild starts after the first frame.

These are source-level safeguards, not proof of physical acceptance. The APK must still cold-launch on the actual tablet and pass the offline, SAF, memory, and disposable-save checks below.


## 13. Fire HD 10 status-strip startup trace — 2027-01-01

The API 22 key-art decoder fallback is now confirmed by the tablet log. HomePage proceeds through the filter and restore controls, header, shelf, destination cards, body, background, footer and title bar. The most recent stall is after:

```text
HomePage status strip enter
```

The next diagnostic package adds detailed markers for status-strip construction, battery access and clock-format lookup. After installing the newest approved diagnostic package, capture:

```bat
adb logcat -c
adb shell am force-stop org.pkforge.app.diag53148390026a1
adb shell monkey -p org.pkforge.app.diag53148390026a1 1
timeout /t 20 >nul
adb logcat -d -v time | findstr /i "PKForgeBoot DsChrome.StatusStrip BatteryGauge StatusClock AndroidRuntime FATAL EXCEPTION"
```

Interpret the last marker:
- `BatteryGauge.RegisterReceiver enter` without `BatteryGauge.RegisterReceiver done`: investigate the Android battery-broadcast query.
- `StatusClock Android Is24HourFormat enter` without its matching done marker: investigate the clock-format preference call.
- `DsChrome.StatusStrip ...` markers that reach `grid done` but no `HomePage status strip done`: investigate the final return/layout boundary.
- `HomePage status strip done` means the constructor advanced past the current stall; continue using the last subsequent `PKForgeBoot` marker rather than assuming startup succeeded.

The package is `org.pkforge.app.diag53148390026a1` (launcher label `PKForge Diagnostics 53148390026`). It is approved for the next physical test because Actions run [53148390026](https://github.com/NorthBound-PNW/PKForge/actions/runs/53148390026) passed all tests and APK verification: 2,688 Domain and 3,112 Engine tests, zero failures/skips, Android build with zero warnings/errors, minSdk 21 / targetSdk 36, and Fire HD 10 ABI/native-payload verification.

**One-diagnostic-at-a-time installation procedure:** before installing this APK, uninstall only the previous diagnostic package `org.pkforge.app.diag53144049077a1`. Do not uninstall `org.pkforge.app`, RetroArch, or remove/clear any app data or saves. Do not install another diagnostic alongside this one.

Physical acceptance is not complete until the new APK reaches a usable Home screen and separate offline, SAF, backup/restore, performance and disposable GBA/DS save round-trip tests pass. Never test destructive operations on the only save.


## 14. Fire HD 10 status-clock startup trace — 2027-01-01

The latest physical log confirms the battery query completes successfully (83%, charging). The first incomplete clock operation was .NET `DateTime.Now`: the trace stopped after `StatusClock Format enter` and never reached `StatusClock Android Is24HourFormat enter`.

The next build replaces .NET local-time access on Android with Android's localized time formatter and Java's current device date. Android `DateFormat.getTimeFormat(Context)` is documented from API 3 and respects the device locale and 12/24-hour preference, including on this API 22 tablet.

Approved diagnostic package for the next physical check:

- Package ID: `org.pkforge.app.diag53150204731a1`
- Launcher: `PKForge Diagnostics 53150204731`
- APK ZIP: https://github.com/NorthBound-PNW/PKForge/actions/runs/53150204731/artifacts/18406442272
- Artifact ZIP SHA-256: `f40ccc6efc84645c0b378ed6b16ac248b2606c9700d93dd30e2681a3a922997e`
- Validation: 2,688 Domain tests and 3,112 Engine tests passed; Android build had zero warnings/errors; Fire HD 10 APK verifier passed.

### Replace the currently installed diagnostic — do not install alongside it

The currently installed previous diagnostic is `org.pkforge.app.diag53148390026a1`. Run only:

```bat
adb uninstall org.pkforge.app.diag53148390026a1
```

Then install the APK extracted from the artifact ZIP. Do not uninstall `org.pkforge.app`, RetroArch, or clear any app data. Keep this to one diagnostic package at a time.

### Capture the next trace

```bat
adb logcat -c
adb shell am force-stop org.pkforge.app.diag53150204731a1
adb shell monkey -p org.pkforge.app.diag53150204731a1 1
timeout /t 20 >nul
adb logcat -d -v time | findstr /i "PKForgeBoot DsChrome.StatusStrip BatteryGauge StatusClock AndroidRuntime FATAL EXCEPTION"
```

Expected clock progression:
1. `StatusClock Android GetTimeFormat enter`
2. `StatusClock Android GetTimeFormat done`
3. `StatusClock Android Date enter`
4. `StatusClock Android Date done`
5. `StatusClock Android formatter Format done`
6. `StatusClock Format done`
7. `HomePage status strip done`

If the Android formatter throws, the optional time label should show `--:--` and continue constructing HomePage. If the log stops at a new marker, preserve the exact last marker and don't install another diagnostic until it is reviewed.

AmazonCMS XML and Amazon telemetry messages can appear from other system processes; filter the PKForgeBoot/StatusClock lines to identify the app's own startup boundary.

Automated CI does not establish physical runtime success. After the tablet reaches usable Home, offline use, SAF, backup/restore, memory/performance and disposable GBA/DS save round-trips remain separate acceptance tests. Never run destructive edits against the only save.


## 15. Consolidated API 22 startup and first-frame audit — 2027-01-01

The previous log from org.pkforge.app.diag53150204731a1 showed:
- StatusClock Android GetTimeFormat done
- StatusClock Android Date done
- StatusClock Android formatter Format done
- HomePage status strip done
- HomePage root built
- HomePage constructor returned
- HomePage resolved

The final second HomePage Dress pass is the expected OnAppearing -> WakeTouch -> Dress path, not evidence of another exception.

The new combined source revision covers:
1. Native Android local date/time for rendering and save-card labels; no .NET local-time lookup in the covered initial render/shelf paths.
2. Monotonic busy-time tracking in SavePickerViewModel.
3. UTC timestamps for AppLog and PKForge folder-sync reports.
4. API 21–22 fallback for optional DsKit.ThemeArt and Poképark egg PNGs, matching the already-established vector key-art fallback. API 21–22 must not enter Skia's PNG decoder for these decorative assets.
5. First-frame deferral for optional music autostart, crash prompt, Setup Wizard overlay, gamepad routing and secondary-display work; optional sprite add-on checking starts on a worker.
6. New one-time traces for first background paint, Home stage paint, Setup Wizard first paint and ordered HomePage.OnAppearing operations.

### Capture the next current-head diagnostic

Only replace the diagnostic package that is actually installed. Do not uninstall the original org.pkforge.app, RetroArch, or clear app data. The latest current-head package ID and the exact prior diagnostic to uninstall will be recorded after CI finishes and the APK verifier passes.

The next log should include these filters:

~~~bat
adb logcat -d -v time | findstr /i "PKForgeBoot HomePage DsKit.GridBackground DsKit.ThemeArt DeviceTime StatusClock SetupWizard TouchMode BatteryGauge AndroidRuntime FATAL EXCEPTION"
~~~

Important expected markers include HomePage OnAppearing done, HomePage deferred ... done, DsKit.GridBackground first paint done, and, when the Setup Wizard is due, SetupWizard first PaintSurface done. If a marker has an enter without its matching done, preserve that boundary. A successful CI build is not physical API 22 acceptance.

After a usable Home screen is confirmed, continue with offline operation, SAF folder/file access, backup/restore, memory/performance, and disposable RetroArch GBA/DS save round-trips. Never test writes on the only original save.


The HomePage secondary-display route claim and activation are also deferred until after the first Home frame; the lower-display `ShowSoon` action follows the same queue. No optional external-display service is resolved/activated synchronously in the first-frame path.

## Additional Fire HD 10 memory/startup hardening

The current branch now sets `AndroidEnableMarshalMethods=false` for production as well as diagnostic APKs, requests `android:largeHeap="true"`, and drops rebuildable art caches at Android's `RunningLow` memory callback (API 16+, including this API 22 tablet). The APK verifier checks the compiled manifest flag.

After the next launch reaches a usable Home screen, include these additional acceptance checks:
- Open several large boxes and move between box pages; confirm sprite decoding remains responsive and no low-memory restart occurs.
- Background PKForge, open a game/emulator, then return to PKForge; confirm the screen restores and artwork repopulates.
- Repeat normal navigation after a memory warning if Android logs one. Cache release must not remove saves, Bank contents, settings, or linked-folder grants.
- Do not treat `largeHeap` as proof that memory is sufficient: the operating system may still constrain a 32-bit process, and the app must continue to release unneeded native bitmaps.

The next diagnostic package must not be installed until its own current-head CI test/build/verifier run passes. Keep the original app, RetroArch and user saves untouched.

Also verify launcher-widget lifecycle after the next tablet build: add/refresh the Pokéwalker, Partner, Egg and Poképark widgets where supported; compare day totals and local-day transitions with the tablet clock; confirm they update while PKForge is closed and do not restart or hang the app. The widget path now uses the same native local calendar helper as Home.

## Extended API 22 regression checks

The native local-time helper now also supplies an offset-aware local timestamp for event/history semantics; duration and freshness bookkeeping uses UTC. Test the following after launch:
- Backup/export and import-safety archive creation (filenames should use the tablet's local date/time).
- Open backup history and save library; confirm relative dates and local-day boundaries are sensible.
- Use the Poképark daycare, social/news, Wilds and Pokéwalker flows; check time-of-day and elapsed-time calculations.
- Open and cancel the Android folder picker, including a canceled request; confirm it does not crash, stay busy or leave a second picker blocked.
- Add/refresh the standard and live Poképark widgets and compare their day/night/local-time behavior.

Do not use the only copy of a save for write/restore testing.
 
## Packaged Fire HD 10 checks

The startup gate is appearance-scoped: navigate away during the first draw and return to Home; confirm the save scan still runs once and stale callbacks do not start duplicate background services. Diagnostic builds must not issue production release-update requests.

The final APK verifier must report `minSdk=22`, `largeHeap=true`, the embedded managed payload and the ARMv7 (`armeabi-v7a`) native payload only, with all native libraries stored uncompressed. During large-box and dex navigation, confirm the tablet remains responsive with its 512-entry artwork-cache cap. Previously displayed art may be decoded again after eviction, but cache pressure must not cause a restart or affect saves.

On the Fire HD 10, opening a large box or dex grid may populate art more gradually because only one SpriteService image decode runs at a time. Confirm scrolling/input stays responsive while the artwork fills in, and verify no out-of-memory restart or blank/incorrect sprite persists after the queue settles.


- Open the Editor Lab Awards page with an uncached ribbon image. Confirm the first paint returns immediately and the ribbon appears when the background load completes.
- Trigger the Android memory-trim test path while the Editor Lab has ribbon images cached, then revisit Awards and verify images reload.


- Open the Living Dex Autopilot list with unseen PKSM icon types and confirm the row paint is immediate; icons should appear after background load. Change theme during loading and trigger memory trim with icons cached; confirm stale workers do not repopulate old theme/cache entries and the rows repaint.


- Open the Save Dial and traverse pages with uncached tabs, menu icons and small artwork. Confirm there is no first-paint package-file wait and each image appears after background loading.
