# Fire HD 10 (2017) Compatibility and Bug Audit

**Status:** Active engineering audit; source-traced fixes are on the working branch, but no tests/build/physical-device compatibility are yet verified.  
**Baseline:** `9e6237a7e48cf56a9ec8b9040ac83a829d98b5a7` (PKForge 3.3.2)  
**Target:** Amazon Fire HD 10 (2017), Fire OS 5.7.1.0 / Android 5.1 (API 22), 2 GB RAM.  
**Product requirement:** Fully usable offline on one device. No account, cloud dependency, remote database, second-device pairing, or mandatory network access.

## Current device-only build profile — January 1, 2027

This section supersedes older configuration/status notes below where they differ.

- **Hardware:** Amazon Fire HD 10 (2017), KFSUWI, Fire OS 5.7.1.0 / Android 5.1.1 / API 22, 32-bit ARMv7 Android userspace, 2 GB RAM.
- **Runtime/build:** .NET 10 MAUI on Mono; `SupportedOSPlatformVersion=22.0`; `RuntimeIdentifiers=android-arm` only. ARM64 is intentionally excluded because this tablet runs a 32-bit Android userspace.
- **Java/runtime compatibility:** D8 and desugaring are pinned. `AndroidEnableMarshalMethods=false` remains explicit, but is not treated as a proven startup fix.
- **Image decoding:** Android app and Chrome UI paths route image decoding through the app's `AppBitmapDecoder`. On Android this uses platform `BitmapFactory`, then copies Android's un-premultiplied ARGB pixels into a Skia BGRA/un-premultiplied bitmap. The default decoded-image limit is 8,388,608 pixels; larger images are sampled before allocation. CI scans app and Chrome source for direct Skia decode calls outside this helper.
- **First frame:** initial save scanning, optional folder/achievement services, optional sprite-add-on discovery, secondary-display service resolution and availability probing, and Poképark prebuild wait for an Android `ViewTreeObserver.OnDrawListener` callback and are posted after the draw traversal returns. `Task.Yield` alone is not treated as proof of first paint.
- **Picker safety:** Android save-file, multi-file, and folder pickers keep native activity-result ownership until Android returns, even when the caller cancels after launch. Pre-canceled tokens never launch a picker, multi-picker cancellation is honored, and canceled results do not persist new URI grants.
- **Current acceptance status:** a prior source revision passed Domain/Engine tests, Android packaging, and the then-current APK verifier, but that APK remained stuck on the physical tablet's splash screen. The consolidated changes in this revision still need a fresh CI run and physical launch. No successful device acceptance is claimed.

The objective is a reliable personal appliance on this one tablet, not a broadly compatible Android release. Narrowing the APK to ARMv7 is intentional. Save integrity, user data, local storage, and offline operation remain non-negotiable.

## Acceptance criteria

- [ ] APK installs and launches on the actual Fire HD 10 (2017), API 22 (current source profile: min API 22, ARMv7 only; consolidated build/install still unverified).
- [ ] APK contains an ABI supported by the device's Android userspace; do not infer this from CPU instruction-set capability alone.
- [ ] Save import, parsing, editing, backup/restore, and export work with Wi-Fi and mobile data disabled.
- [ ] PKForge Bank and app-owned data remain local to the tablet.
- [ ] Local backup/restore is available; a manually exportable backup is documented for device failure.
- [ ] Optional network features fail closed/gracefully and never block core workflows or app startup.
- [ ] No data-loss regressions: writes are validated, backed up, atomic where provider support permits, and verified by read-back.
- [ ] Domain and Engine test suites pass; Android build succeeds; APK is installed and smoke-tested on physical target hardware.

## Initial confirmed source facts

1. Amazon's official Fire HD 10 (2017, 7th Gen / KFSUWI) specification states: MediaTek MT8173 (64-bit CPU), **32-bit Android ABI**, Android 5.1/API 22, 2 GB RAM, default app heap 128 MB. The fork originally declared only `android-arm64`, which cannot match that userspace. The current source profile now includes only `android-arm` and explicitly sets `SupportedOSPlatformVersion=22.0`. The APK verifier rejects an ARM64 payload. The consolidated APK still needs CI and physical verification.
2. The app already includes a substantial set of bundled assets and offline fallbacks. The app's normal save/edit path is local; online services must remain optional.
3. The Android manifest includes optional network-state, coarse-location, step-counter, foreground-service, notification, and boot permissions. The base manifest excerpt does not declare `INTERNET`; inspect the merged manifest and dependency manifests before drawing conclusions about actual network permission.
4. The Android save picker and folder picker use the Storage Access Framework and request persistable URI grants. The save writer explicitly fails closed when it cannot safely truncate/write and read back a save. This is safer than silently writing through an unsafe provider, but must be tested against Fire OS 5's document provider.
5. The GitHub Actions workflow installs .NET 10.0.403 and MAUI Android, restores the solution, tests Domain and Engine, and builds an Android APK. Earlier Actions runs established the Domain/Engine/build/APK-verifier pipeline; those results predate the current consolidated changes, so the new head must pass CI again.
6. MAUI 10 still supports Android API 21+, but Microsoft recommends API 24 because Java default-interface desugaring can cause runtime crashes on older versions. API 22 is therefore technically within the supported floor but is a real compatibility risk requiring device testing. The device-only APK is now intended to contain only armeabi-v7a native libraries; the updated verifier checks the complete set. The device's 128 MB default heap also makes memory/performance testing important.

## Upstream bug reports and source triage

The following are upstream issue reports. Status is based on the current fork's source at the baseline, not a claim of physical reproduction.

| Upstream issue | Report | Current source assessment | Status / next step |
|---|---|---|---|
| [#122](https://github.com/sofianeelhor/PKForge/issues/122) | HaX Mode fails to lift the 510 EV cap (Unbound, Elite Redux, Radical Red; 3.3.2) | TuneLimits.For set 510 unconditionally; both editor paths used those limits. | **Fixed-unverified in this branch.** Shared policy is applied to TuneWheel and every DialEditor path (stat rows, ready-made spreads, and writes); regression tests added; CI execution pending. |
| [#120](https://github.com/sofianeelhor/PKForge/issues/120) and [#125](https://github.com/sofianeelhor/PKForge/issues/125) | Yellow Legacy item editing freezes/glitches the game; support request (3.3.0) | **Strong source-traced root cause.** Yellow Legacy's disassembly defines BAG_ITEM_CAPACITY = 59; vanilla Yellow defines 20. Its wMainData stores wNumBagItems followed by wBagItems sized from that capacity, so the enlarged list shifts subsequent save-data fields. PKHeX's Gen 1 SAV1Offsets are vanilla fixed offsets; PKForge currently routes this through the stock parser and SaveEngineSession.SetItemCount uses PKHeX's stock inventory. This matches the public report that PKHeX bag editing can corrupt Yellow Legacy. | **High-risk, not fixed.** Needs a known-good Yellow Legacy .sav copy and exact hack version to implement/test a custom offset/layout adapter. Do not write to these saves with the stock editor. See source links below. |
| [#121](https://github.com/sofianeelhor/PKForge/issues/121) | Gaia 3.2 opens as Crystal Advance Redux; later species/moves are wrong | SaveParser.FireRedHackRoute delegates to FireRedHackFormat.Identify; its current Crystal Advance Redux detector is structural and has no explicit Gaia profile. This is a likely false-positive/missing-profile problem, but the sample save is needed to prove which predicate matches. | **Reported/source path identified; not reproduced.** Use the attached Gaia fixture when it can be obtained; tighten detection and add a Gaia refusal/profile test. |
| [#124](https://github.com/sofianeelhor/PKForge/issues/124) | Blaze Black 2 Redux 1.4.1 shows vanilla move/item mappings (e.g. Moonblast as Mist Ball) | SaveParser.HackRoute has a dedicated Boundless Black 2 route but no Blaze Black 2 Redux profile. A standard B2W2 parse therefore uses vanilla move/item tables. | **Unsupported hack, not a confirmed regression in a supported profile.** Needs its save fixture and versioned move/item/personal tables before enabling writes. |
| [#113](https://github.com/sofianeelhor/PKForge/issues/113) | Quetzal 0.9.1 shows species 1373, 1375, 1376 as unknown | Current Quetzal/Data/species.txt maps 1373→1020, 1375→1022, 1376→1023; mappings are present in the current baseline. | **Appears addressed in current source.** Added targeted mapping regression tests in this branch; test execution pending. |
| [#112](https://github.com/sofianeelhor/PKForge/issues/112) | Gen III/IV TMs/HMs added out of numeric order | SaveEngineSession.SetItemCount currently sorts Gen III/IV TMHMs and Gen III berries after adding a new entry. | **Fix appears present in current baseline.** Added Gen III/IV pouch-order regression tests; test execution pending. Verify Item Bank withdrawals use this same writer (they currently do). |
| [#102](https://github.com/sofianeelhor/PKForge/issues/102) | Gen II Hall of Fame not counted in Champion of Every Era achievement | HallOfFameService still does not expose/edit Gen II team records, but MuseumService.Read reads the SAV2 Beat Elite Four event flag (flag 68) and counts the playthrough as champion. MuseumServiceTests already cover Gold, Silver, Crystal, English, Japanese, Korean, and French cases. | **Achievement bug already addressed in current baseline.** Do not duplicate the fix. Full Gen II Hall of Fame team display/edit remains a separate unsupported feature. |
| [#99](https://github.com/sofianeelhor/PKForge/issues/99) | 32-bit ARM Android devices cannot install arm64-only APK | Amazon confirms the target Fire HD 10 has a 32-bit Android ABI. Current source profile declares android-arm only and min API 22. | **Configuration patched, build-unverified.** Confirm exact device ABI with ADB and inspect APK/native libraries. |
| [#111](https://github.com/sofianeelhor/PKForge/issues/111) and [#37](https://github.com/sofianeelhor/PKForge/issues/37) | Pizza Boy / Eden linked folders fail to discover saves | Pizza Boy scan did enumerate 16 files and attempted two candidates, but both were parser-rejected and cached; this is not a SAF folder enumeration failure. Eden's scanner currently tries only nand/user/save, user/save, and save subpaths; a custom root with main files directly under it is not handled. | **Not reproduced.** Need a copy of the rejected Blue save to distinguish unsupported/invalid format from stale cache; consider safe root-level Eden custom-folder support with a regression test. |
| [#38](https://github.com/sofianeelhor/PKForge/issues/38) | Sprite pack downloads but animations do not display | Optional sprite pack and resolver path still need version/cache validation. | **Not reproduced.** Needs device/build details and installed-pack state. |
| [#92](https://github.com/sofianeelhor/PKForge/issues/92) | Recharged Yellow not recognized | Current SaveParser.HackRoute includes Recharged Yellow and RomHackRoutingTests includes a Recharged Yellow fixture. | **Appears addressed in current baseline.** Keep existing routing test; no duplicate work planned unless CI fails or a new fixture contradicts it. |

### Yellow Legacy source evidence

- [Yellow Legacy disassembly](https://github.com/cRz-Shadows/Pokemon_Yellow_Legacy): constants/menu_constants.asm defines the expanded bag capacity; ram/wram.asm lays out the bag inside wMainData; ram/sram.asm copies the full wMainDataStart..wMainDataEnd range into save data.
- [Vanilla Pokémon Yellow disassembly](https://github.com/pret/pokeyellow/blob/master/constants/menu_constants.asm): bag capacity is 20, versus 59 in Yellow Legacy.
- [PKForge's pinned PKHeX Gen 1 offsets](https://github.com/sofianeelhor/PKForge-PKHeX/blob/f220aee572036e1414a6c48efa916a77122339db/PKHeX.Core/Saves/Substructures/Gen12/SAV1Offsets.cs): static vanilla offsets such as the item list and following money/trainer fields.
- [Independent Yellow Legacy rare-candy investigation](https://www.nikouusitalo.com/blog/hacking-in-rare-candies-in-pokemon-yellow-legacy/): explicitly warns that PKHeX bag manipulation may corrupt Yellow Legacy because its bag layout is expanded.

This is a data-layout mismatch, not a simple rare-candy ID bug. A correct implementation needs a dedicated Yellow Legacy layout route or a lossless normalization adapter with matching write-back, checksums, and round-trip tests. A save copy is essential before enabling writes.

## Network/offline audit — source-traced findings

| Feature | Observed network behavior | Offline assessment |
|---|---|---|
| App updater | HomePage.OnAppearing queues an automatic update check asynchronously; AppUpdateService.CheckAsync has a 15-second cancellation timeout. Failures are caught/logged and only shown for manual checks. Installation occurs only after user authorization. | Optional; does not gate app startup or core editing. Verify with radios disabled. |
| Sprite add-ons | HomePage.OnAppearing starts FetchAddOnsQuietlyAsync; it returns unless an old full sprite-pack marker exists, all add-ons are not already installed, and Wi-Fi/Ethernet has Internet. Failures are logged and retried later. Explicit downloads live on the sprite-pack screen. | Optional art only; quiet downloader is network-gated and background. |
| Version-specific sprites | SpriteService.TryGetVersionSprite lazily downloads game-version sprites from PokeAPI and caches them. Failed requests are retried after one minute; bundled PKHeX art is the fallback. | Optional presentation asset, not save data. **Working branch now fast-fails when uncached and offline**, so fallback is immediate; manual/offline test pending. |
| Community collection | CommunityBoxService browses GitHub-hosted collections, caches listings for seven days, and downloads individual files. It is not registered in MauiProgram and no app UI callsite was found in the initial tree scan. | Optional/dormant; not part of core local Bank or save workflows. |
| Real park weather | PokeparkWeatherService is opt-in/off by default; city search and refresh call Open-Meteo. PokeparkPage.RefreshWeatherAsync returns immediately when no city is configured and retains local weather when offline. | Optional; no weather network dependency unless user enables it. |
| Pokémon cries | CryService downloads optional cry audio from PokeAPI, uses a connectivity gate, has a 15-second timeout, and supports explicit bulk download from Settings. | Optional sound; offline playback is available only for already cached cries. No core save workflow depends on it. |
| Poképark animations/portraits | PokeparkSpriteService fetches PMDCollab animation sheets/portraits on first use, caches them, and keeps bundled still sprites as fallback. Working branch now checks connectivity after checking disk cache and fast-fails uncached network reads. | Optional park presentation; offline fallback is immediate after this patch. Physical offline test pending. |
| News | PokeparkNewsStore is a local JSON store; no outbound HTTP call was found in the inspected store. | Local. |

These are source findings, not yet offline-device test results. The full audit still needs to enumerate every app/engine/submodule network path, inspect the merged APK manifest, and exercise core workflows with radios disabled.

## Local storage, backup, and single-device behavior — source-traced findings

- Core app-owned data is stored under MAUI FileSystem.AppDataDirectory. The Bank, Item Bank, restore points, presets, preferences, history, and other app-owned data do not require a server.
- Android save import uses ACTION_OPEN_DOCUMENT; folder linking uses ACTION_OPEN_DOCUMENT_TREE and persistable URI grants. These APIs exist on Android 5.1/API22. Save writes use the Storage Access Framework's rwt mode, flush/read-back verification, and fail closed when the selected provider cannot safely truncate/write. This is intentionally safer than silently risking a save.
- Full PKForge data export/import exists. DataArchive includes the Bank, Item Bank, restore points, Poképark photos, item/mon presets, save identities, gift markers, Pokémon History, National Dex, achievements, Pokéwalker data, and selected preferences. Export uses a ZIP/share sheet; import uses the file picker and previews the merge before writing. A safety archive is written before import, and the newest three are retained.
- DataArchiveTests already exercise archive round-tripping, merge-without-overwrite behavior, restore points, photos, presets, save identities, and gift markers. This is source/test coverage, not yet an executed result in this branch.
- The optional PKForge folder mirror is a user-selected SAF folder on the device or removable storage. It mirrors app data and exports pinned restore points as ordinary .sav files. It does not import save files back from the mirror; the user opens saves through Games and folders. This can be used as a local backup destination, without a second device or network.
- Important boundary: DataArchive backs up PKForge-owned data and restore points; it does not automatically copy arbitrary original emulator save files from every linked emulator directory. Those originals remain in the emulator's own storage location and need their own file/folder backup if the user wants a complete independent copy.
- Android manifest currently has android:allowBackup=true and includes selected data in OS cloud-backup/device-transfer rules on Android versions that implement those mechanisms. This is optional platform-managed backup, not required for offline operation. The target API22 does not depend on it; if the product requirement is interpreted as forbidding even optional OS-level cloud/device backup on newer Android, change allowBackup to false and remove those rules after owner confirmation.

## Remaining network/offline checklist

- [x] Identify the primary outbound HTTP services and their invocation points.
- [ ] Check remaining app/engine services and submodules for outbound calls, sockets, remote assets, or network-gated logic.
- [ ] Verify offline app launch, save opening, editing, local Bank, backup, restore, import, and export.
- [ ] Verify network failure does not leave permanent loading/error states; consider fast-failing optional version-sprite fetches when offline.
- [ ] Audit permissions in the merged APK, not just the source manifest.
- [ ] Ensure local QR/export/import workflows can be completed on the same device without a second device.

## Build and physical-device validation

See the command-by-command [Fire HD 10 physical test runbook](FIRE_HD10_TEST_RUNBOOK.md) for device identification, APK inspection, installation, offline acceptance, SAF/save integrity, and evidence capture.

1. Build the device-only Debug APK for android-arm only; record its artifact hash. Confirm the APK contains armeabi-v7a libraries only and minSdkVersion=22.
2. Inspect APK package metadata, minSdk, targetSdk, ABIs, merged manifest, and native libraries.
3. Check Fire HD 10 (2017) device ABI via ADB; install the correct APK and capture install/runtime logs.
4. Test core offline workflows with radios disabled.
5. Test SAF import/export against the Fire tablet's local storage provider.
6. Run a save integrity round-trip: copy original save, import, make a reversible edit, save, export, reopen in PKForge, compare bytes/known fields, and verify the original backup remains recoverable.

## Working rules

- Keep fixes on this branch until tested; do not change upstream.
- Add a regression test for every reproducible code bug.
- Preserve per-format storage constraints even when HaX Mode relaxes aggregate legality rules.
- Never test destructive save edits against the only copy of a user's save.
- Record evidence and unresolved limitations. A successful build is not proof of physical-device compatibility.


## CI and APK verification update — 2027-01-01

The first full GitHub Actions validation completed successfully on commit `4f68b8c9e6eeabe64eea7e4bda0547b53b918324`:

- Domain tests: **2,679 passed; 0 failed; 0 skipped**.
- Engine tests: **3,107 passed; 0 failed; 0 skipped**.
- Android Debug APK: **build succeeded** and artifact uploaded.

The artifact was inspected, not merely assumed:

- Package: `org.pkforge.app`, version `3.3.2`.
- Merged manifest: `minSdkVersion=21`, `targetSdkVersion=36`.
- Native libraries: both `armeabi-v7a` and `arm64-v8a`; the SkiaSharp libraries are ELF32/ARM and ELF64/AArch64 respectively.
- APK SHA-256: `e46378ae808b18642a616aefea37052b266f985857b960c6822d64794fc16730`.

**Scope of this verification:** that commit includes the compatibility/offline fixes and the earlier regression tests. It does not include the later explicit Nintendo DS test additions for HeartGold, Platinum, Black and Black 2. A run for that later commit is still pending. No Fire HD 10 install, launch, offline, SAF, memory, or save round-trip is yet verified. The declared API floor and ARMv7 libraries are necessary, not sufficient, for Fire OS 5 compatibility. The high target SDK (36) is another reason to require a physical install test.


## Optional item data offline hardening — 2027-01-01

The Bag and Item Bank have optional PokéAPI requests for item icons, lore and descriptive text (ItemArt, ItemLoreSource, ItemText). The branch now checks connectivity before those requests, preserves local caches, and returns quickly offline. Transient network failures use a short in-memory retry delay; only confirmed missing items are long-lived negative-cache entries. Legacy empty negative-cache files from older versions are discarded so a temporary offline miss does not stay hidden for hours. These services do not participate in save parsing, writes, Bank storage, or local transfers. Physical offline responsiveness still needs device testing.


## CI and APK artifact verification update — 2027-01-01

Run 53114354942 passed for revision f6bd3f32f962ca3c60c574df6233841d27831bc7: **2,688 Domain tests passed, 3,111 Engine tests passed, zero failures/skips**, and the Android Debug APK built successfully. The downloaded APK's binary manifest reports package org.pkforge.app, minSdk21 and targetSdk36. It contains 13 armeabi-v7a and 13 arm64-v8a shared libraries with matching names and correct ELF32/ARM versus ELF64/AArch64 headers. APK SHA-256: 851abc8cb5fd646dfb28b6a7da445baa44e0c7a93352604e331d79b737a983eb.

The repository now includes scripts/verify-fire-hd10-apk.py and CI executes it before artifact upload. This protects the API22 minimum and 32-bit native payload from future accidental regressions. Physical Fire OS 5 install, launch and runtime compatibility remain a separate required acceptance step.



## 2027-01-01 startup and .NET 10 API-floor follow-up

The first physical launch of the self-contained diagnostic APK no longer aborts during Mono Fast Deployment, but it still freezes before the Home page is reported as resolved. The last available startup trace reached `resolving HomePage`; it showed the .NET runtime, MAUI builder and `App` constructor completing, with no `FATAL EXCEPTION` or ANR in the provided excerpt. That evidence points to HomePage dependency construction or page construction. It does not prove which service or UI operation is responsible.

The next diagnostic build adds checkpoints around the full HomePage service graph and major constructor stages. It also brackets the diagnostic-only `getprop debug.pkforge.touch` read, which runs the first time the Home page queries the selected play style.

Each Actions diagnostic APK now receives a per-run package ID (`org.pkforge.app.diag{run-id}a{attempt}`). Hosted runners produce different default debug-signing certificates, so a fixed diagnostic package could not reliably be updated with `adb install -r`. Unique run IDs allow installations to coexist without uninstalling the previous diagnostic app or modifying the original app.

Startup initialization was reduced without changing core editor behavior:
- PKHeX English `GameStrings` are lazy in both `LegalizerService` and the startup-registered `LegalityAssistService.Shared`.
- A follow-up review found that `AtLevelAsked` temporarily sets `APILegality.ForceLevel100for50` before calling the central generator. AutoMod defaults are now initialized at the outer generation wrapper before that temporary setting, so first use cannot overwrite the request. A regression test covers a level-50 Solgaleo request in Sun using the documented level-100 fallback.
- AutoMod process-wide switches are configured once immediately before the first AutoMod generation operation.
- Optional Connectivity checks in version and Poképark sprite paths fail closed to offline behavior if the Connectivity provider itself throws.
- Item-lore negative-cache writes ignore `UnauthorizedAccessException`, as they already ignored I/O failures.

The Android project now explicitly pins D8 and Java desugaring. This is important context, not proof of API 22 runtime compatibility: Microsoft's .NET 10 guidance says API 21 remains supported but recommends API 24 to avoid runtime issues involving Java default interface methods. KFSUWI is API 22, so it remains below the recommended minimum. The build's minSdk and desugaring settings make the package installable; only a physical launch and workflow test can establish whether the dependency stack actually runs on Fire OS 5.

The earlier ART message about a previously-failed `JobIntentService$JobServiceEngineImpl` class remains unexplained. The captured excerpt lacks its original `Caused by` failure and does not establish that it caused the HomePage stall. Do not treat it as the root cause without the next trace.

**Status:** source diagnostics and startup-load reductions committed; latest CI validation pending. No replacement APK is approved for physical testing until the current-head Domain tests, Engine tests, Android package build and APK verifier all pass. Physical launch, offline behavior, SAF, memory, backup/restore and real-save round-trip remain unverified.


## Exact diagnostic revision passed CI — 2027-01-01

Run [53133057798](https://github.com/NorthBound-PNW/PKForge/actions/runs/53133057798), revision `370459fd18b856534a923ce14d8e0ab56821b04d`, completed successfully:

- Domain: **2,688 passed; 0 failed; 0 skipped**.
- Engine: **3,112 passed; 0 failed; 0 skipped**.
- Android Debug APK build succeeded with **zero warnings and zero errors**.
- Fire HD 10 APK verifier passed: package `org.pkforge.app.diag53133057798a1`, minSdk 21, targetSdk 36, assembly-store DSO in each ABI, 13 non-assembly shared libraries per ABI and every library entry uncompressed.
- Artifact ID `18398952667`; uploaded ZIP SHA-256 `1d0c8e551bd183dda09c479a487e28eee4b1deae4c3c37e75f5ba9d615ff6da9`. Extracted APK SHA-256 `90d74599b6a84849c30415a0f9ddea4794b5eed0ea73c00b2bfd97cbe7700f5a`.
- The diagnostic-only build disables .NET 10 marshal methods (`AndroidEnableMarshalMethods=false`) while production settings remain unchanged. This tests the documented startup-hang hypothesis; it is not yet a proven root cause or permanent fix.

**Physical validation remains pending:** the new APK has not been launched on the tablet. On-device startup, API 22 runtime behavior, memory, offline use, SAF and disposable save round-trips remain required before this PR can be merged or released.


## Fire HD 10 API 22 key-art decode investigation — 2027-01-01

The latest physical startup trace reaches the successful open of `ui/design/key_minus.png`, then stops before the completion marker surrounding `SKBitmap.Decode(Stream)`. The process remains alive; the supplied memory report showed approximately 66 MB PSS and no swap use. Both 60×60 RGBA key PNGs pass PNG chunk CRC checks and load with an independent host decoder. The evidence therefore points to the Skia managed-stream/native-decoder path on this Android asset stream, not a missing/corrupt file or an out-of-memory condition.

The code now copies the small packaged stream into a managed byte array and calls `SKBitmap.Decode(byte[])`. Diagnostics distinguish managed stream-copy completion from decoder completion. This is a targeted compatibility mitigation, not yet a confirmed device fix; Fire OS 5/API 22 must pass the next physical launch before acceptance. If the byte-array decode also stalls, retain the trace and investigate the SkiaSharp native decoder/API 22 combination separately.

## Buffered key-art decode revision passed CI — 2027-01-01

Revision `2340ee2b2e7e0a9a9cec59433b441cdcfb2a1ead`, Actions run [53141966072](https://github.com/NorthBound-PNW/PKForge/actions/runs/53141966072), passed **2,688 Domain tests and 3,112 Engine tests**, with no failures or skips. The Android Debug build succeeded with zero warnings/errors, and the APK compatibility verifier passed (minSdk 21; targetSdk 36; per-ABI managed assembly stores; required ARM native payload verified).

The diagnostic APK package is `org.pkforge.app.diag53141966072a1`. It uses a managed byte-array handoff between MAUI's Android packaged-asset stream and Skia's PNG decoder. The APK has **not yet been physically retested** on KFSUWI/API 22; startup success and all remaining device acceptance checks are still pending.

## 2027-01-01 API 22 follow-up: byte-array decode also stalls

The new trace from `org.pkforge.app.diag53141966072a1` shows the packaged asset opens and the managed buffer completes at 237 bytes, but execution stops immediately after `bitmap decode enter`. Therefore both `SKBitmap.Decode(Stream)` and `SKBitmap.Decode(byte[])` have now been observed to stall on this API 22 device. The host-side PNG checks remain clean; this is not evidence of a corrupt asset. The earlier memory snapshot (about 66 MB PSS, no swap use) also does not suggest memory exhaustion.

The current branch disables optional key-art PNG decoding on Android API 21–22. The existing `GlyphKey` control falls back to text; the painted-canvas `PaintKey` path now draws a vector key with its glyph. Android API 23+ retains pixel art. The fallback mode is selected once per process and logs once, avoiding repeated decode attempts and log spam.

Implementation commit: `633404384b85b7fe87a5033f8db8076a8078fa8f`. CI for the final code revision is queued. Do not treat this as a fix until the next APK physically launches beyond the previous `Kit.KeyImage` stage and HomePage initialization completes. The remaining Fire OS 5 offline, SAF, backup/restore, memory and disposable-save acceptance tests are still outstanding.


## Final API 21–22 key-art fallback revision passed CI — 2027-01-01

Run [53144049077](https://github.com/NorthBound-PNW/PKForge/actions/runs/53144049077), branch head `2f4c5450351b2a7c1051556fa51d971b71396dea`, completed successfully. The code change is `633404384b85b7fe87a5033f8db8076a8078fa8f`.

- Domain: **2,688 passed; 0 failed; 0 skipped**.
- Engine: **3,112 passed; 0 failed; 0 skipped**.
- Android Debug APK: build success, **zero warnings/errors**.
- Fire HD 10 APK verifier: passed for package `org.pkforge.app.diag53144049077a1`, minSdk 21 and targetSdk 36, with the required ABI/native payload and managed assembly-store validations.
- Artifact ID **18402933919**, ZIP SHA-256 `a1bcf3d4cc9a02f00f24083d1aead11c6f61bd39b2911c4375471cd66e1df2c3`.

The physical device's two distinct Skia decode stalls are addressed by bypassing decorative PNG decoding on API 21–22. The text and vector fallbacks are included in the APK, but **startup is not yet physically confirmed**. The next test should expect the one-time API 21–22 fallback marker, `Kit.GlyphKey -: KeysOf done (0 images)`, and then HomePage startup progress. The runbook was updated accordingly.

No changes have been made to original app data, RetroArch, or saves. Offline operation, SAF, backup/restore, memory/performance, and disposable-save round-trips remain unverified.


## 2027-01-01 Status-strip stall narrowed and diagnostic trace added

The latest physical trace from `org.pkforge.app.diag53144049077a1` passes the API 22 key-art fallback and nearly all of HomePage construction. Its final marker is `HomePage status strip enter`, before `HomePage status strip done`. This confirms the prior Skia PNG decoder stall has been bypassed; the current hang is later in startup.

The next diagnostic revision adds entry/exit markers around status-strip layout construction, the battery gauge's Android `ACTION_BATTERY_CHANGED` receiver call and result reads, and the status clock's Android 12/24-hour preference lookup. The next device log must retain these markers so the last completed operation identifies the remaining stall; no particular native call is yet confirmed as the cause.

### AutoMod test infrastructure correction

The same CI investigation found a source-built plugin-version issue:
- Repair/legalize calls now initialize the common AutoMod process configuration before invoking plugin methods.
- The wrapper AutoMod project imports the pinned `PKHeX-Plugins/Directory.Build.props` so its assembly version is aligned with the plugin's source version 26.10.19, while the pinned Core is 26.10.18.
- AutoMod development mode remains off, avoiding its additional comparison against the latest upstream release; the normal pinned Core/plugin version guard remains active.

Revision `1ce0299689dec9344c498154644ece3ac5b9c698`, Actions run [53148390026](https://github.com/NorthBound-PNW/PKForge/actions/runs/53148390026), passed:
- Domain: **2,688 passed, 0 failed, 0 skipped**.
- Engine: **3,112 passed, 0 failed, 0 skipped**.
- Android Debug build: **0 warnings, 0 errors**.
- Fire HD 10 APK verifier: **passed**, package `org.pkforge.app.diag53148390026a1`, minSdk 21, targetSdk 36; ARM ABI/native payload and per-ABI managed assembly-store checks passed.
- Artifact ID **18405761663**; ZIP SHA-256 `5ec0b8c5b43ae0e9c000fd0e0daa7e98939f5ccd4b221002688c4c964bf6320f`.

**This establishes automated package compatibility checks, not physical runtime acceptance.** The tablet has not yet confirmed that the new diagnostic passes the status strip or reaches usable Home. Offline operation, SAF, backup/restore, memory/performance and disposable save round-trips remain unverified. Keep PR #1 draft/unmerged.


## 2027-01-01 Status clock: avoid .NET local-time initialization on API 22

The tablet passed the battery indicator, with the status strip receiving a valid Android battery broadcast (83%, charging). The next trace stopped after `StatusClock Format enter` and before `StatusClock Format done` or the Android `Is24HourFormat` call. In the source, the first operation at that point was `DateTime.Now`.

Android now formats the optional status clock through its own API:
- `Android.Text.Format.DateFormat.GetTimeFormat(Application.Context)` supplies the device-locale formatter and respects the selected 12/24-hour clock setting. This API has existed since Android API 3, so it is available on API 22.
- `Java.Util.Date()` supplies the current device wall-clock time to that formatter.
- If the native formatter fails, the clock shows `--:--`; the exception is traced and must not prevent HomePage construction.
- Non-Android platforms keep the existing .NET time-formatting path.

This bypasses the .NET local-time/time-zone initialization operation at the point where the physical trace stops. Android reference: https://developer.android.com/reference/android/text/format/DateFormat#getTimeFormat(android.content.Context).

Revision `e44078bea15e92a7ff81848e3f55aceb026dc0a4`, Actions run [53150204731](https://github.com/NorthBound-PNW/PKForge/actions/runs/53150204731), passed:
- Domain: **2,688 passed; 0 failed; 0 skipped**.
- Engine: **3,112 passed; 0 failed; 0 skipped**.
- Android Debug build: **0 warnings, 0 errors**.
- Fire HD 10 APK verifier: **passed**, package `org.pkforge.app.diag53150204731a1`, minSdk 21 / targetSdk 36, ARM native payload and managed assembly-store validation passed.
- Artifact ID **18406442272**, ZIP SHA-256 `f40ccc6efc84645c0b378ed6b16ac248b2606c9700d93dd30e2681a3a922997e`.

**The device has not yet confirmed this formatter works on KFSUWI/API 22.** The next physical log must show the Android formatter and date markers and progress beyond `HomePage status strip enter`. The AmazonCMS XML/telemetry errors seen in the supplied excerpt are from system/vendor processes, not the PKForge process, and were not at the final PKForge startup boundary. Offline operation, SAF, backup/restore, performance and disposable-save round-trips remain unverified. PR #1 remains draft and unmerged.


## Fire HD 10 API 22: combined startup time and renderer compatibility audit

The 2027-01-01 physical log from diagnostic org.pkforge.app.diag53150204731a1 confirms the native status-clock replacement worked and HomePage constructor/DI resolution completed. The final HomePage Dress CenterShelf returned is not an error marker: the second Dress is expected from OnAppearing -> WakeTouch -> Dress. The source previously lacked markers for the rest of OnAppearing and for the first native render, so the last line alone could not prove a third freeze.

### Time-zone / local-clock paths

The old .NET local-time path remains risky on this Android 5.1/API 22 runtime. The new shared DeviceTime helper uses Android Calendar for the local calendar, Android DateFormat.GetTimeFormat for the system clock, and Android SimpleDateFormat for save-card dates. It caches clock text for five seconds and the season month for the process lifetime. Android failures are caught and fall back to safe display values/UTC rather than blocking a decorative element.

The helper is now used by the Home status clock, seasonal background selection, the handheld stage clock, save-card date labels and achievement local-day tracking. SavePickerViewModel uses monotonic elapsed ticks for its two-minute stuck-operation detection; this must not depend on wall-clock changes. File/log diagnostic timestamps and folder-sync completion timestamps are UTC.

### Skia PNG decoder paths

The Fire HD 10/API 22 has already stalled in Skia's PNG decoder on both a stream and an in-memory byte array. The optional seasonal background renderer (DsKit.ThemeArt) and Poképark egg loader had not been covered by the original key-art fallback. They now skip Skia PNG decoding on API 21–22 and use the existing procedural/text fallback paths. API 23+ keeps the normal art path. Do not re-enable Skia PNG decoding for optional theme/egg art on API 21–22 without physical evidence.

### First-frame work

HomePage now yields its first frame before starting optional music/autostart, crash-report prompts, Setup Wizard attachment, gamepad sound/routing and secondary-display startup. Optional sprite add-on checking starts on a worker thread. The initial save scan is queued after the first rendered frame, so SAF/provider work cannot hold the splash screen over Home. The one-time scan claim is made only when the deferred callback actually starts, and each deferred callback is tied to the current Home appearance so a stale draw cannot suppress or duplicate work after navigation.

One-time paint markers identify whether the first background, Home stage or Setup Wizard paint returned. OnAppearing markers bracket folder watcher setup, achievements, touch layout, scan launch, setup attachment, gamepad routing and secondary display. These are diagnostics, not proof of device runtime success.

### Acceptance

The next current-head CI run must pass Domain/Engine tests, Android Debug build and the Fire HD 10 APK verifier before installing a diagnostic. Physical acceptance still requires a visible responsive Home screen, then separate offline, SAF, backup/restore, memory/performance and disposable GBA/DS save round-trip checks. Never use the only save for a destructive test.

## 2027-01-01: low-memory and production startup hardening

The Fire HD 10 (2017) has 2 GB physical RAM and a small default application heap (Amazon's device specification lists 128 MB, with a larger-heap option). This app includes substantial managed and native image data, so the Android memory budget is a practical compatibility concern even after the ARMv7 package is correct.

- The manifest now requests `android:largeHeap="true"` for the application. This asks Android for a larger Dalvik/ART heap limit; it is not a reservation, a guarantee that memory is available, or a substitute for releasing unused native bitmaps. The APK verifier checks the compiled binary manifest, so this setting cannot silently disappear from the delivered build.
- `MainActivity.OnTrimMemory` now releases artwork caches starting at `TrimMemory.RunningLow`, rather than waiting until the app is already backgrounded. The signal is available on this tablet's API 22 (added in API 16). The art caches can be rebuilt from bundled assets and are registered with `ArtMemory`; save data and user-created files are not part of this release path.
- The main Android project explicitly pins `AndroidEnableMarshalMethods=false`. This is retained for deterministic legacy-device builds; the setting is not treated as the confirmed cause of the splash freeze. Current .NET for Android build-property documentation lists this property as false by default.
- The project now requires min API 22, matching Fire OS 5's baseline, with D8 and Java desugaring enabled. This is a deliberate compatibility exception: current .NET 10 MAUI templates recommend API 24 because desugaring/default-interface-method runtime crashes can occur below it. The project cannot raise min API to 24 while supporting this tablet. A successful CI build does not eliminate that residual physical-runtime risk.

These settings improve the expected memory and startup compatibility envelope; they do not establish physical acceptance. Continue to verify startup, screen responsiveness, memory pressure while browsing large boxes, app/background return, SAF read/write and disposable-save round-trips on KFSUWI.

### Android widget and step-service local-time cleanup

The same API 22 local-time concern also applied to Android launcher callbacks, which can run while the app is cold or being backgrounded. Home-screen widget date counts now use `DeviceTime.LocalDateTime` for the tablet's actual local calendar; partner mood, egg rendering, park snapshots and the live-park widget use the same Android calendar source. Step-service and widget freshness timestamps are now UTC instants. This avoids reintroducing `.NET DateTime.Now` / `DateTimeOffset.Now` into these Android lifecycle paths.

### Wider API 22 local-time audit

The Android platform folder (all 19 C# files) and the app's startup, Home/DsKit, service and ViewModel paths were checked for remaining .NET local-clock calls. The follow-up changes cover the remaining paths found in that audit:

- `DeviceTime.LocalDateTimeOffset` reads local date/time and the current total UTC offset (standard plus daylight-saving offset) from one Android `java.util.Calendar`, then builds a correctly-offset `DateTimeOffset`. Its non-Android branch retains `DateTimeOffset.Now`.
- Human-local event/history times stay aligned with the tablet clock: restore-history labels, save-library summaries, Poképark social/news/release times and Pokéwalker start times.
- Instant-based operations now use UTC: save-write completion markers, daycare elapsed duration, weather freshness, step-service instants and Poképark widget freshness.
- Export/backup filenames use the Android-native local date/time helper, so using backup/export does not reintroduce a .NET local-time lookup.

This is a targeted scan of Android platform and launch/primary service paths, not a claim that every one of the app's hundreds of view files has been mechanically rewritten. Other screens should be checked if a physical trace later identifies a local-time boundary.

### Heap-aware sprite cache bound

The general sprite cache now consults Android's `ActivityManager.LargeMemoryClass`. On a device with a large-heap class of 256 MB or less (the Fire HD 10 is documented at 256 MB), it keeps at most 512 decoded sprite entries; devices with a larger advertised large heap retain the 1,024-entry cap. The Poképark animation cache additionally limits resident sheets and their combined decoded pixel count, limits portraits, serializes downloads more conservatively on the tablet, and releases both caches on Android's memory-trim signal. This is a count/pixel budget rather than an exact byte budget; native allocation overhead and active painters may temporarily retain evicted images. The APK verifier now requires minSdk 22 exactly and the compiled application manifest's `largeHeap=true` flag.

### Transient bitmap-decode pressure

The Fire HD 10's 256 MB large-heap class now uses a single SpriteService decode slot rather than allowing two or more simultaneous image decodes. Higher-memory devices retain the previous processor-based parallel decode limit. Combined with the 512-entry cache cap and the earlier `RunningLow` cache release, this reduces both transient and retained image-memory pressure. The trade-off on this tablet is that a burst of image loads may finish more gradually; it should not block the UI thread because sprite decoding remains on worker tasks.


### Editor Lab ribbon-art loading

- Editor Lab ribbon art is requested while painting its Awards page. The image cache previously read and decoded paths synchronously from the paint callback and did not participate in Android low-memory trimming. It now starts each unique load on a worker, returns immediately from paint, requests a UI-thread redraw when art arrives, and drops cached references on the memory-trim signal. In-flight pre-trim loads cannot repopulate the cleared cache.


### Living Dex Autopilot icon cache

- Autopilot PKSM icons were still opened and decoded synchronously from the draw path. Icon cache misses now return immediately, load on a worker, and invalidate active surfaces when ready. A generation check prevents a load started before theme changes or memory trim from repopulating a stale cache.
- The previous low-memory callback cleared game and hero bitmaps but omitted the separately retained PKSM icon dictionary. Memory trimming now clears all three caches and advances both generations.
- Game and hero art loads also carry a memory-cache generation so late completions are discarded after a trim instead of restoring released native bitmaps.


### Save Dial first-use art

- Save Dial's art cache was another synchronous package-file loader reachable from the painted save UI. It now uses the shared bounded asynchronous image cache, so the page draws its normal fallback state while art loads and automatically repaints when each image is ready. The old unbounded static image dictionary is removed; Android memory trim now covers these images through the shared cache.
