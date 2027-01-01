# PKForge Engineering Progress Ledger

This file is the durable source of truth for work performed by the assistant on this fork. Update it in the same branch as code changes. Read it before every new work session and continue from the first unchecked item; do not repeat completed research unless new evidence contradicts it.

## Project contract

- Repository: `NorthBound-PNW/PKForge`
- Upstream: `sofianeelhor/PKForge`
- Working branch: `work/fire-hd10-offline-retrofit`
- Tracking PR: [#1](https://github.com/NorthBound-PNW/PKForge/pull/1)
- Baseline: `9e6237a7e48cf56a9ec8b9040ac83a829d98b5a7` (PKForge 3.3.2)
- Target: Amazon Fire HD 10 (2017), Fire OS 5.7.1.0 / Android 5.1 (API 22), 2 GB RAM.
- Non-negotiable: full core functionality offline, self-contained on one tablet. No mandatory account, cloud service, network, second device, or cross-device pairing.
- Never claim a fix or test passes without an observed test result. Keep reported, source-traced, reproduced, fixed, and verified as separate statuses.
- Preserve original user saves. Use copies/fixtures for destructive tests.
- Keep all changes on the working branch until reviewed and validated.

## Status vocabulary

- **Reported** — upstream/user report exists.
- **Source-traced** — relevant implementation and likely cause identified.
- **Reproduced** — a failing test or controlled reproduction demonstrates it.
- **Fixed-unverified** — code and regression test added, but tests not yet run.
- **Verified** — regression test/build/physical test observed passing.
- **Blocked** — external dependency/access/device action required.

## Completed work

### Repository and project baseline
- [x] Confirmed fork default branch `main` is pinned to baseline SHA above.
- [x] Confirmed source solution layout: App, Domain, Engine, Infrastructure, Chrome, tests, plus PKHeX and plugin submodules.
- [x] Confirmed `.NET 10.0.403`, MAUI 10.0.20, Android target `net10.0-android`.
- [x] Confirmed the official Amazon spec for Fire HD 10 (2017/KFSUWI): 32-bit Android ABI, MT8173 64-bit CPU, Android 5.1/API22, 2 GB RAM, 128 MB default app heap. The original arm64-only project could not install on this device.
- [x] Patched working-branch App csproj to `RuntimeIdentifiers=android-arm;android-arm64` and `SupportedOSPlatformVersion=21.0` (commit `aef5b67565a2b4237aa7e669c916318efa0d20a1`). SkiaSharp native assets include armeabi-v7a; full APK native-library inspection and physical install still pending.
- [x] Inspected Android manifest source and SAF file/folder access implementation. Actual merged APK manifest/provider behavior remains unverified.
- [x] Inspected build workflow: restore solution, test Domain and Engine, build Android APK, upload artifact on non-tag events.
- [x] Confirmed fork currently reports zero Actions workflow runs, including after PR branch updates. CI execution is therefore **blocked/unverified**, not passing.
- [x] Created compatibility/bug audit: `docs/FIRE_HD10_COMPATIBILITY_AND_BUG_AUDIT.md`.

### Bug triage — HaX Mode EV aggregate cap
- Upstream report: PKForge 3.3.2; Unbound, Elite Redux, Radical Red; with HaX on and Hardcore off, two 252 EV stats leave only 6 for the third.
- Source traced:
  - `src/PKForge.Domain/Tuning.cs`: `TuneLimits.For` sets `TrainingTotal = 510`; `TuneMath.Reach` uses this aggregate total.
  - `src/PKForge.App/Services/HaXMode.cs`: prior implementation only widened picker choices; it did not adjust tuning limits.
  - `src/PKForge.App/Views/TuneWheel.cs`: stat wheel uses limits supplied by the bench/session.
  - `src/PKForge.App/Views/DialEditor.Tune.cs`: alternate write path independently fetched unmodified limits.
  - `src/PKForge.Engine/SaveEngineSession.cs`: per-format storage limits are enforced separately (Gen 3–5 255 raw EV storage, Gen 6+ 252; EV display/edit logic caps useful per-stat EVs at 252). Do not remove these storage/format constraints.
  - `src/PKForge.Engine/EliteRedux/EliteReduxEngineSession.cs`: Elite Redux returns standard total-510 limits with hack-specific IV restrictions.
  - Unbound and CFRU/ Radical Red have their own sessions; the UI-level policy is shared and avoids per-hack duplication.
- Change made (commit `2108eed796b7fbb7be8c63ca0017ef7145bbc10b` plus subsequent commits):
  - Added `TuneLimits.WithHaXMode(enabled, hardcore)`: removes only aggregate `TrainingTotal` when HaX is enabled, Hardcore is disabled, and training kind is EVs.
  - Added `HaXMode.LimitsFor` to apply current preferences.
  - Routed both `TuneWheel` and `DialEditor.Tune.Write` through the shared policy.
  - Added `tests/PKForge.Domain.Tests/HaXTrainingLimitTests.cs` for Hax on, Hardcore precedence, Hax off, per-stat cap retention, and Gen 1/2 Stat Exp unchanged.
- Current status: **Fixed-unverified**. Tests have not run because fork Actions has no runs and no local build environment is currently established. Do not call it verified yet.

## Upstream bug reports already triaged (do not rediscover)
- [x] HaX Mode 510 EV aggregate cap regression — source-traced and code patched; test pending.
- [ ] Yellow Legacy rare-candy/item manipulation can freeze/glitch game (reported on PKForge 3.3.0; Retroid Pocket 5) — report exists; not reproduced; needs exact Yellow Legacy build and a copied save.
- [ ] Gaia 3.2 misidentified as Crystal Advance Redux (upstream #121) — FireRedHackFormat structural detector path identified; likely false-positive or missing hack profile; needs sample save to confirm predicate and add a regression test.
- [ ] Blaze Black 2 Redux 1.4.1 vanilla move/item mappings (upstream #124) — no dedicated SaveParser route/profile; it falls through standard B2W2 tables. Needs a versioned metadata profile and fixture before enabling edits.
- [x] Quetzal species 1373/1375/1376 unknown (upstream #113) — mappings already exist in current baseline's Quetzal/Data/species.txt; added explicit regression tests in QuetzalTests.cs; execution pending.
- [ ] Gen 3/4 TM/HM pouch ordering — reported; not yet source-traced.
- [ ] Gen 2 Hall of Fame achievement not recognized — reported; not yet source-traced.
- [ ] SAF/emulator folder discovery failure — reported; SAF source partially inspected; not reproduced.
- [ ] Sprite pack download succeeds but animations fail to display — reported; not yet source-traced.

## Current blockers / evidence gaps
1. GitHub Actions: fork has zero workflow runs. PR updates should trigger `pull_request`, but no runs are appearing. Need owner to enable Actions for the fork if disabled (Repository Settings → Actions → General), then rerun/refresh CI. Do not add release tags to test because release workflow requires signing secrets.
2. Physical Fire tablet: need ADB output for ABI and Android build details, then APK install and smoke test. Never infer 32-bit userspace solely from CPU architecture.
3. No full local clone/build is currently available in the assistant environment. GitHub source files can be inspected and edited; build/test evidence must come from Actions or an established local build environment.
4. ROM-hack bug reproduction requires exact hack versions and copied saves; do not test on a user's only save.

## Next actions — continue in this order
1. **Unblock CI.** Ask owner to enable Actions on the fork if disabled. Confirm a PR workflow run starts; inspect jobs/logs/artifacts. If workflow does not trigger despite Actions enabled, inspect event/branch filters and adjust the workflow.
2. **Validate current patches.** Run Domain and Engine tests and Android build. Confirm the APK contains armeabi-v7a and arm64-v8a, minSdk <=22, and inspect all transitive native libraries. Fix any compile/test failures. Verify EV limits on standard Gen 3, Unbound, Elite Redux, and Radical Red; confirm Hardcore still blocks editing and preserves 510.
3. **Finish app offline dependency audit.** Primary network touchpoints traced: updater, sprite add-ons, version-specific sprites, optional community content, and opt-in park weather. Their core-data paths are optional; version-sprite first-use may wait for HTTP timeout before fallback. Enumerate remaining app/engine/submodule paths and verify offline launch, local save edit, local Bank, backup, restore, import, and export.
4. **Finish Android compatibility audit.** Confirm target device ABI; inspect MAUI 10/API22 minimum, manifest merge, native dependencies, SDK/minSdk, and SAF behavior. Build APK and inspect package metadata.
5. **Continue P1 bug triage** with Yellow Legacy bag/item handling and ROM-hack metadata; obtain exact test fixtures before destructive tests.
6. **Physical-device acceptance** on the Fire HD 10: install, offline smoke tests, SAF import/export, backup/restore, and save round-trip.

## Progress update template

For each work session append/update:
- Date (UTC):
- Branch and head SHA:
- Files/areas inspected:
- Changes/commits:
- Tests actually run and exact results:
- Bugs whose status changed:
- Blockers:
- Next exact task:

## 2027-01-01 session update

- Branch: `work/fire-hd10-offline-retrofit`; PR #1 head SHA is the authoritative current revision—read it from the PR rather than copying a stale SHA into this ledger.
- Created PR #1 and initial compatibility audit.
- Source-traced HaX Mode aggregate EV cap regression and routed TuneWheel plus all DialEditor stat-number, ready-made-spread, and write paths through one shared policy.
- Added five Domain regression tests in `tests/PKForge.Domain.Tests/HaXTrainingLimitTests.cs`: HaX removes aggregate 510 cap, Hardcore precedence, HaX off retains cap, per-stat cap remains 252, Gen 1/2 Stat Exp unchanged.
- Added required `PKForge.Domain` and `PKForge.App.Services` imports after reviewing changed file headers.
- Source-traced primary network touchpoints: updater is asynchronous/15s timeout/failure-caught; sprite add-on quiet fetch is Wi-Fi/Ethernet-only and optional; version sprites and Poképark animation/portrait downloads now fast-fail when uncached/offline and use bundled fallbacks; cry downloads are connectivity-gated; community box is dormant/unregistered; real weather is opt-in/off by default; news store is local.
- CI status: zero Actions runs still observed after PR commits; no tests/build claimed as passing. Container has Git and Java but no .NET SDK, so local dotnet tests/build cannot run here.
- Next exact task: get GitHub Actions enabled for this fork (owner action may be required), then run Domain/Engine tests and Android build. After CI is available, inspect the remaining network callsites and proceed to Yellow Legacy layout support using an exact-version save fixture.

### 2027-01-01 follow-up: broader upstream issue sweep

- Enumerated current open upstream issues #125 through older open reports; captured the bug reports and relevant feature gaps in the compatibility audit.
- Yellow Legacy (#120/#125): inspected the Yellow Legacy disassembly and the vanilla pret/pokeyellow disassembly. Yellow Legacy defines a 59-slot bag; vanilla Yellow defines 20. The bag is part of the serialized MainData block, so the extension shifts later fields. PKForge's pinned PKHeX SAV1 offsets remain vanilla. This is the likely root of the reported bag corruption; no write-path fix made without a real save fixture.
- Gaia 3.2 (#121): identified the current route through the structural FireRedHackFormat detector; sample needed to determine false-positive signature.
- Blaze Black 2 Redux 1.4.1 (#124): no dedicated profile/route in SaveParser; vanilla B2W2 move/item tables explain the report.
- Quetzal #113: current data already contains 1373→1020, 1375→1022, 1376→1023. Added explicit regression test cases.
- Gen III/IV TM/HM ordering #112: baseline writer already sorts TMHMs. Added tests for Emerald and Platinum.
- Gen II Hall of Fame #102: confirmed explicitly unsupported by HallOfFameService.
- Recharged Yellow #92: baseline includes route and test fixture; no duplicate implementation planned.
- Test status remains unverified: GitHub Actions zero runs; no local .NET SDK. Added test files have not been executed.
- Next exact task: unblock GitHub Actions; then run all tests/build. For Yellow Legacy, obtain an exact-version save copy before implementing custom layout support.

### 2027-01-01 follow-up: confirmed target ABI and applied compatibility configuration

- Amazon's official Fire Tablet Specifications identify Fire HD 10 (2017, 7th Gen / KFSUWI) as 32-bit ABI despite the MT8173 64-bit SoC; Android 5.1/API22; 2 GB RAM; default app heap 128 MB.
- Microsoft .NET docs confirm android-arm maps to armeabi-v7a and MAUI 10 supports Android API 21+, while warning API 22 may encounter Java default-interface desugaring runtime issues (API24 recommended).
- Added android-arm alongside android-arm64 and explicitly set SupportedOSPlatformVersion=21.0 in App csproj. SkiaSharp 3.116.1 native assets declare armeabi-v7a and arm64-v8a.
- Status: configuration patched, but no APK build, APK inspection, or physical install has run yet because Actions has zero workflow runs and the local container has no .NET SDK.
- Next exact task: enable Actions on the fork, then build and inspect the ABI/minSdk/native library contents; install on KFSUWI and test startup/memory.

### 2027-01-01 follow-up: local backup and storage audit

- Confirmed Android save file access uses ACTION_OPEN_DOCUMENT; linked folders use ACTION_OPEN_DOCUMENT_TREE and persistable URI grants. Save writes use SAF rwt, flush/read-back verification, and fail closed if provider cannot safely truncate/write.
- Confirmed DataArchive exports PKForge-owned data: Bank, Item Bank, restore points, photos, presets, save identities, gifts, history, National Dex, achievements, Pokéwalker and selected preferences. Import previews merge/no-overwrite behavior, writes a safety archive first, and retains the newest three. Existing DataArchiveTests cover round-trip and merge behavior.
- Confirmed PKForge folder mirror is optional and local to a user-selected SAF folder; pinned restore points are exported as .sav files but never imported from the mirror. Arbitrary original emulator save files are not included in DataArchive and remain in their emulator's storage.
- Confirmed manifest allowBackup=true and OS cloud/device transfer rules include selected app data on Android versions that support those mechanisms. This is not required for offline operation; no change made pending product interpretation. Fire OS 5/API22 is below Android Auto Backup's API23 introduction.
- Updated UI copy so full data export is described as a backup that can be restored on the same device, not only as a transfer to another device.
- Added these findings to docs/FIRE_HD10_COMPATIBILITY_AND_BUG_AUDIT.md.
- Test status remains pending; no Actions runs observed.

### 2027-01-01 follow-up: optional network art fast-fail

- Confirmed CryService already gates optional PokeAPI cry downloads on Internet/ConstrainedInternet and supports explicit bulk download; uncached cries are not part of core save editing.
- Confirmed PokeparkSpriteService fetches optional PMDCollab animation sheets/portraits and retains bundled still-sprite fallback; its 12-second HTTP timeout could delay offline park presentation.
- Patched SpriteService.TryGetVersionSprite to return the bundled-art fallback immediately when an optional version sprite is neither cached nor known absent and the device has no Internet. A one-minute retry window avoids repeated checks.
- Patched PokeparkSpriteService.ReadAsync to check disk cache first, then fast-fail without HTTP when offline. Existing failure handling retains bundled still sprites and schedules a later retry.
- Updated the compatibility audit. These are source-reviewed, not yet build/test/device verified.

### 2027-01-01 follow-up: physical device runbook

- Added docs/FIRE_HD10_TEST_RUNBOOK.md with PowerShell/ADB commands to verify model, API level, ABI, APK min/target SDK, native libraries, SHA-256, install/startup logs, memory, offline workflows, SAF permissions, and save integrity.
- Linked the runbook from the compatibility audit.
- Physical testing remains blocked until an APK is produced by CI and the tablet is connected for ADB testing.

### 2027-01-01 follow-up: corrected Gen II Hall of Fame status

- Rechecked issue #102 against the achievement path, not just HallOfFameService.
- MuseumService.Read already checks SAV2 event flag 68 (Beat Elite Four); MuseumServiceTests.Gen2IsChampionOnceTheTeamEnteredTheHallOfFame covers Gold, Silver, Crystal, and English/Japanese/Korean/French language combinations.
- Correct status: the achievement bug is already addressed in the current baseline. Gen II HOF team records remain unsupported in the separate HallOfFameService/UI, but that is not the reported achievement defect. No duplicate code change.

### 2027-01-01 follow-up: emulator folder issue diagnosis

- Upstream #111 Pizza Boy log shows 16 files enumerated, two candidate saves attempted, both parser-rejected and cached. This is not evidence of a SAF folder-listing failure. Needs the rejected Pokémon Blue .sav copy to distinguish invalid/unsupported save from stale rejection cache.
- Upstream #37 Eden scanner currently searches only nand/user/save, user/save, and save under the granted root. A custom root containing main files directly is not found; a safe root-level fallback may be feasible, but needs a regression test with a realistic folder tree.
- Updated audit issue table. No scanner code changed.

### 2027-01-01 follow-up: HaX policy applied to all stat editor surfaces

- A second pass found that the main DialEditor also has stat-number rows, ready-made EV spreads, and touch-mode quick actions outside TuneWheel.
- Patched every Session.GetTuneLimits call in DialEditor.Pages.cs and DialEditor.Touch.Stats.cs through HaXMode.LimitsFor; DialEditor.Tune.Write was already routed through it.
- Re-scanned every DialEditor partial: all remaining GetTuneLimits calls are now wrapped in HaXMode.LimitsFor. TuneWheel constructor also applies it.
- This closes the main editor path gap; regression tests still require execution in CI.

### 2027-01-01 follow-up: additional upstream issue sweep

- Added #109 Android 15 home-screen widget complaint to the issue register. It is platform-specific to a Galaxy A14 / Android 15 and is not a Fire OS 5 save-editing blocker; leave low priority until target compatibility is stable.
- Reviewed all currently open upstream issues. Remaining open items are predominantly feature requests or hack-support requests; the audit keeps them separate from reproduced defects.


## 2027-01-01 follow-up — RetroArch and emulator compatibility

- User confirmed GitHub Actions/workflows have now been enabled on the fork. Workflow metadata is active (build, workflow id 476497136), but the repository still reports zero runs and the current PR head has zero check-runs. This is not a passing CI result. A new branch commit is being used to trigger the PR workflow after enabling Actions.
- User's intended game sequence: FireRed (GBA), Emerald (GBA), HeartGold (DS), Platinum (DS), Black (DS), Black 2 (DS). Existing emulator setup is RetroArch; prior setup installed Gambatte and gpSP. The previous recommendation was mGBA for GBA; DS core/app is not yet selected.
- Source review confirms this fork already has a RetroArch integration:
  - EmulatorKind.RetroArch is a persisted emulator type.
  - AndroidEmulatorScanner handles RetroArch as a flat recursive save tree, searches the linked folder and per-core saves/core folders, and excludes states and ROM folders to keep scanning fast.
  - Candidate extensions include .sav, .srm, .dsv, .dat, .bin, etc.; each candidate is accepted only after parsing its actual bytes, not by extension alone.
  - SaveEngine unwraps RetroArch rzip battery-save containers before parsing and re-wraps them after edits. The wrapper validates chunk sizes, checksums, truncation, and a 32 MB cap.
  - Existing Engine tests cover rzip encode/decode/repack, malformed container rejection, Gen 3 RTC trailers inside/outside RetroArch rzip, DS .dsv raw/DeSmuME footer handling, and edit/reopen preservation. These are source-reviewed only; still unexecuted.
- Compatibility conclusion: RetroArch is an explicitly supported save source in the current codebase, and the planned GBA/DS generations are within PKForge's save-engine coverage. That does not yet prove each Android RetroArch core's exact on-disk save location, naming, or Fire OS SAF behavior. The actual linked RetroArch folder and real copied save files must be tested. Save states (.state, .state1, etc.) are not battery saves and must never be imported as PKForge save files.
- Safety workflow: close the game/content in RetroArch after making an in-game save before opening/editing the battery save in PKForge; do not leave the core running while PKForge writes, because the emulator can overwrite the editor's changes on exit. Always make a separate copy before first test and verify the edited save by reopening it in RetroArch.
- CI state: Actions is now reported enabled by user, but no run has yet appeared. Inspect the newly triggered PR run and fix any failures; do not mark tests verified until logs show green results.


## 2027-01-01 follow-up — Core ABI audit for user's game sequence

- Reviewed current Libretro documentation and Android core buildbot indexes against the already-confirmed Fire HD 10 (2017) 32-bit Android userspace (armeabi-v7a).
- Critical compatibility note: newer melonDS DS explicitly lists Android arm64 only; it is not a candidate for this tablet's 32-bit process ABI. The 32-bit Android nightly core directory currently publishes both desmume_libretro_android.so.zip and desmume2015_libretro_android.so.zip. These are candidates for HeartGold, Platinum, Black and Black 2; actual emulator performance/gameplay on the MT8173 device remains untested.
- RetroArch Android's universal package supports armeabi-v7a; the aarch64-only package does not. Do not replace the user's existing RetroArch installation before checking its package and preserving config/save folders.
- GBA: keep the user's existing gpSP core as initial target; mGBA is optional only if a 32-bit core is available and performs well. The save editor supports the actual GBA save data independently of the chosen core.
- Updated docs/FIRE_HD10_TEST_RUNBOOK.md with this ABI/core selection guidance and physical acceptance checklist.
- New engine test added to EmulatorContainerTests.cs for raw and DeSmuME-footer save round-trips across all four DS titles in the intended order (HeartGold, Platinum, Black, Black 2). This awaits CI execution. This adds explicit Gen 4 coverage, since existing synthetic DeSmuME wrapper regression primarily exercised Gen 5 Black.
- Current CI observation at time of update: four PR runs exist; the first three are still in the Test step, and the newest run for the explicit DS test commit is queued/in progress. Restore passed on all three older runs. No test/build conclusion can yet be reported. The log download endpoint returned BlobNotFound while jobs are still running; retry after completion.


## 2027-01-01 follow-up — First CI green and APK ABI inspection

- GitHub Actions is now active. Three earlier PR runs have completed successfully (runs 53112515806, 53112545780, 53112584995). The most useful detailed validation is run 53112545780 for commit 4f68b8c9e6eeabe64eea7e4bda0547b53b918324:
  - Domain tests: 2,679 passed, 0 failed, 0 skipped.
  - Engine tests: 3,107 passed, 0 failed, 0 skipped.
  - Android Debug build: succeeded.
  - Debug APK artifact uploaded (artifact id 18391047036; expires 2027-01-04).
- Downloaded and inspected that APK. Observed package `org.pkforge.app`, version 3.3.2, minSdk 21, targetSdk 36, and native-code directories for both `armeabi-v7a` and `arm64-v8a`. Verified ELF headers: `libSkiaSharp.so` for armeabi-v7a is ELF32/ARM and arm64-v8a is ELF64/AArch64. SHA-256 of that APK: `e46378ae808b18642a616aefea37052b266f985857b960c6822d64794fc16730`.
- This is verified for the code state at commit 4f68b8c9e6eeabe64eea7e4bda0547b53b918324. It predates the newly added DS-game raw/DeSmuME-footer tests in commit 4da742a4be0639ca222942c93753fe468362028d, so those targeted additions still require a passing run on the newer code.
- Physical Fire HD 10 install/launch remains **blocked/unverified**. API22 is above the APK's minSdk21 and the required 32-bit native libraries are present, but MAUI 10's Java/runtime behavior on Fire OS 5 has not been proven. A targetSdk 36 manifest on the old Fire OS also must be checked by actual installation/runtime, not inferred from the manifest alone.
- Current PR head at time of this entry: 958840af278bab68aaeb7ef3528ec87b95c526a5. Runs for commits 4da742a4... (DS test) and 958840af... (latest docs) remain in progress at the Test step. Recheck both before marking current head verified.
- APK artifact size is 74,628,897 bytes (about 71.2 MiB); the artifact ZIP is 70,851,579 bytes. Keep this in mind for tablet storage/download.


## 2027-01-01 follow-up — Gen 4 DS regression fixture correction

- New targeted DS save tests in commit 4da742a4be0639ca222942c93753fe468362028d exposed a test-fixture problem, not an app-source assertion failure: HeartGold and Platinum failed at `BlankSaveFile.Get(...).Write()` before engine parsing. PKHeX's parameterless SAV4 constructor is an intentionally non-exportable scratch object whose general/storage buffers are separate; `SAV4.SetChecksums()` also writes checksums for the full 0x80000-byte two-partition image and its Gen4 extra blocks. The test attempted to serialize that scratch object as if it were a cartridge image, so `BlockInfo4.GetRevision` indexed beyond the scratch `Data` buffer.
- Replaced the synthetic Gen4 setup in `tests/PKForge.Engine.Tests/EmulatorContainerTests.cs` with `CreateGen4Save`: allocates a full 0x80000 image, writes a valid second-general-partition size and SDK magic footer, sets generation 4's partition counters, constructs `SAV4HGSS`/`SAV4Pt` through their full-memory constructor, then serializes. This produces a real two-partition parser fixture rather than serializing the non-exportable blank scratch object. It is a test-only change; no production Gen4 code was changed.
- The same test now exercises raw battery data and a DeSmuME footer for all four planned DS titles: HeartGold, Platinum, Black and Black 2, checking parse, edit, serialization length, footer preservation, reopen, and trainer money readback.
- Status: **fixture correction pending CI verification**. New run 53113692530 is associated with commit 6e9a39ae065aaa37efbd9a64bc5129f92d599edb; it was queued/pending when checked. Older failures for 4da742a4... and 958840af... remain historical failed attempts; do not overwrite those results. Earlier CI run 4f68b8c... passed all baseline suites and APK build.


## 2027-01-01 follow-up — offline item lookups and corrected Gen4 fixture

- Found three optional, user-visible PokéAPI enrichments on the actual item screens: ItemArt (icons in the bag), ItemLoreSource (bag item lore), and ItemText (Item Bank item descriptions). Their network calls were not all gated before the request; the first offline miss could wait up to 10 seconds. ItemLoreSource and ItemText also wrote the same long-lived .miss marker for transient connection failures as for a true missing item.
- Updated all three to check MAUI Connectivity before HTTP, recheck after entering their request gates, and use a one-minute in-memory retry backoff while offline / during transient API failures. Existing local caches are returned before checking the network. Only HTTP 404 or a valid response with no item text/lore writes the long-lived not-found marker.
- Added migration behavior: old empty .miss marker files written by previous versions for any failure are deleted and retried, rather than incorrectly treated as confirmed not-found. This restores enrichment on a later connected session.
- These are display-only enhancements. Their absence never prevents bag editing, Item Bank transfers, local save parsing, or Bank operations. New offline first-use/return-online behavior still needs physical Fire tablet acceptance.
- Gen4 DS fixture: the first new test implementation failed only while attempting to serialize the parameterless, non-exportable PKHeX SAV4 scratch instance. Replaced it with a full 0x80000 two-partition retail-shaped memory fixture and second-partition size/magic footer, then instantiate SAV4HGSS/SAV4Pt with the full-memory constructor. The four-game matrix tests raw and DeSmuME-footer battery file shapes, parse/edit/serialize/reopen, trainer read-back, and preservation of the 0x7A-byte DeSmuME footer.
- CI history: the older DS-test attempts for commits 4da742a4... / 958840af... / 1dbc94c... failed at the flawed Gen4 fixture; those failures are not suppressed. New full validation on the current branch is pending after the fixture correction and item network gating. The earlier complete green baseline remains run 53112545780 (2,679 Domain + 3,107 Engine passed; Debug APK built).


## 2027-01-01 follow-up — green end-to-end CI and APK artifact verification

- Code/test revision: f6bd3f32f962ca3c60c574df6233841d27831bc7. GitHub Actions run 53114354942 completed successfully.
- Domain tests: **2,688 passed, 0 failed, 0 skipped**. Engine tests: **3,111 passed, 0 failed, 0 skipped**. MAUI Android Debug APK build succeeded.
- This is the first green run including the corrected Gen 4 DS save fixtures and expanded RetroArch filename coverage for the intended FireRed, Emerald, HeartGold, Platinum, Black and Black 2 games, while rejecting ROM files and save-state files.
- Exact APK inspected from artifact 18391920969:
  - SHA-256: 851abc8cb5fd646dfb28b6a7da445baa44e0c7a93352604e331d79b737a983eb.
  - Package org.pkforge.app, version 3.3.2, minSdk 21, targetSdk 36 (manifest parsed from the APK).
  - 13 native libraries under armeabi-v7a and 13 under arm64-v8a, matching library name sets; each ELF class and machine matches its ABI. libSkiaSharp, libmonodroid and libxamarin-app are present for both.
- Added scripts/verify-fire-hd10-apk.py, a dependency-free binary-manifest and ELF verifier. It has been executed against the exact APK and passed. CI now runs this verifier after APK build and before artifact upload, enforcing package id, minSdk <=22, both ABI payloads, critical libraries and ELF class/machine on every run.
- Physical install/launch on KFSUWI / Fire OS 5 remains unverified. The artifact has the expected ABI and manifest settings but targetSdk36/MAUI runtime compatibility on Android 5.1 must still be physically tested. Do not mark the tablet acceptance gate complete until install, launch, memory, offline, SAF and save round-trip steps pass.


## 2027-01-01 follow-up — CI and Fire HD 10 APK gate confirmed green

- Latest full CI run: [53115390984](https://github.com/NorthBound-PNW/PKForge/actions/runs/53115390984), commit b6c04941c1edfa0f2c775c85a553c6b315c6ffab — completed success.
- Domain tests: 2,688 passed, 0 failed, 0 skipped. Engine tests: 3,111 passed, 0 failed, 0 skipped.
- MAUI Android Debug APK build succeeded.
- New CI verifier step `Verify Fire HD 10 APK compatibility` also passed: package `org.pkforge.app`, minSdk 21, targetSdk 36, 13 ARMv7/ELF32 and 13 ARM64/ELF64 libraries, matching native library sets. This verifies the APK payload automatically on subsequent builds.
- Artifact: `pkforge-apk`, id 18391988505, approximately 67.6 MiB (70,851,574 bytes), expires 2027-01-04 08:55:42 UTC. Download from the run's Artifacts section. It is an unsigned-for-release Debug build (Android debug signature), not a public release package.
- PR #1 is still open and draft; no changes have been merged to main.
- Next acceptance gate is physical Fire HD 10 testing: clean install/launch on Fire OS 5.7.1.0, confirm app survives startup, link the actual RetroArch Save Files folder through Android's folder picker, scan a disposable GBA save and a DS save, edit/reopen, round-trip each through its actual RetroArch core, then repeat with Wi-Fi disabled. Validate storage/memory, backup/restore and export via SAF as described in the runbook.
- Device-runtime warning remains: API22 and ARMv7 payload have passed static/build validation, but MAUI 10 runtime compatibility on Android 5.1/Fire OS 5 and targetSdk 36 behavior are not proven until install/launch succeeds on the tablet.


## 2027-01-01 follow-up — physical startup crash captured and packaging root cause identified

- User installed the CI APK on the Fire HD 10 (KFSUWI / Fire OS 5.7.1.0) and reported that it immediately closed.
- Captured ADB logcat from the device. The native runtime abort is explicit: `No assemblies found in '/data/data/org.pkforge.app/files/.__override__/armeabi-v7a' ... Assuming this is part of Fast Deployment. Exiting...`; the following line states that APK entries under `lib/armeabi-v7a/` must be stored uncompressed. The process aborts with SIGABRT. This is a reproducible packaging/deployment-mode failure, not yet evidence of a general MAUI 10/API22 incompatibility.
- Root cause traced to `.github/workflows/build.yml`: PR builds selected `Debug` but did not set `DiagnosticBuild=true`. The project already defines that diagnostic mode to embed managed assemblies in the APK, store assembly DSOs uncompressed, and use the separate package ID `org.pkforge.app.debug`; the CI artifact accidentally used ordinary Debug Fast Deployment and was not self-contained for sideloading.
- Fix committed for the next PR build: pass `-p:DiagnosticBuild=true` for non-release Debug APKs. Release-tag builds retain the production package ID and existing signing path.
- Strengthened `scripts/verify-fire-hd10-apk.py`: accept the production or diagnostic package ID; require an embedded managed assembly store for both ABIs; require every entry in each `lib/<abi>/` folder to be ZIP_STORED; continue validating ELF class/machine and native dependencies. This makes the exact class of packaging failure a CI failure rather than relying on manual tablet testing.
- Updated `docs/FIRE_HD10_TEST_RUNBOOK.md` to install the new diagnostic package alongside the original failing app and use `org.pkforge.app.debug` for launch/log/memory commands.
- Verification status: the user-provided crash log confirms the old artifact failure. The packaging fix is committed but remains **unverified until the next Actions run passes the stricter APK verifier and the rebuilt diagnostic APK launches physically on the tablet**. Do not uninstall the original app or alter RetroArch/save data.
- References: Microsoft documents that Fast Deployment omits assemblies from the APK and recommends `EmbedAssembliesIntoApk=true` for a self-contained package (https://learn.microsoft.com/en-us/dotnet/android/building-apps/build-process; https://learn.microsoft.com/en-us/dotnet/android/messages/xa0129). The .NET Android assembly-store documentation specifies that embedded stores live in ABI-specific `lib/` directories and are mapped at runtime (https://github.com/dotnet/android/blob/main/Documentation/project-docs/AssemblyStores.md).


## 2027-01-01 CI follow-up — foreign-origin trainer preservation

- Run 53118570111 completed with a test-stage failure: all 2,688 Domain tests passed; 3,110 of 3,111 Engine tests passed. The failing case was `LegalizeEdgeTests.A_shadow_pokemon_brought_to_Platinum_keeps_its_trainer` for Togetic. The APK build and artifact steps were not reached.
- The failure returned the open save's trainer (Red) instead of the original GameCube trainer (Wes). Inspection found that `RegenerateAtOrigin` eagerly scanned current-game encounters at the transferred met location before attempting the already-known older-generation encounter from `EncounterMatch`. That scan shared a six-second deadline and could consume the full budget before the known original encounter was tried.
- Corrected the search order with a lazy candidate iterator: attempt the known older-generation encounter first; only perform the current-game location scan if that attempt does not produce a valid repair and time remains. This targets the timeout/order defect without weakening the trainer-preservation assertion or increasing global timeouts.
- Validation status: **pending** on the next CI run. The replacement APK is not available until the tests pass, the self-contained diagnostic APK builds, and the APK verifier passes. Physical Fire HD 10 launch remains required after that.


## 2027-01-01 APK packaging verifier refinement

- Run 53119253148 completed with both test suites passing and Android APK build succeeding, but the APK verifier failed because it required per-ABI assembly-store DSOs and did not account for the individual `assemblies/*.dll` layout supported by the .NET 10 Mono runtime. The verifier failure itself was a detection-gate failure; it did not establish that the APK lacked all embedded assemblies.
- Current .NET for Android documentation confirms that Debug Fast Deployment excludes managed assemblies from the APK, while embedded assemblies can be represented either as assembly-store payloads or (for Mono) individual assemblies. Assembly-store files are per ABI and stored under `lib/{ABI}/`; Mono also supports disabling the store in favor of individual DLLs. See Microsoft Learn build-property/build-process documentation and the .NET Android AssemblyStores documentation (URLs tracked in PR discussion).
- Refined the diagnostic build to explicitly set `AndroidEnableFastDeployment=false`, `EmbedAssembliesIntoApk=true`, and `AndroidUseAssemblyStore=true` in both the project diagnostic configuration and CI build invocation. Added `.dll` to the uncompressed-extension list for the fallback individual-DLL layout.
- Refined `scripts/verify-fire-hd10-apk.py` to accept either complete per-ABI assembly-store DSOs or a required set of embedded PKForge/PKHeX DLLs under `assemblies/`; the individual DLL alternative must be ZIP-stored. It now reports the found assembly payload when neither valid layout is present.
- Updated the Fire HD 10 runbook's packaging acceptance criteria.
- Validation status: fixed-unverified; new CI run required. Do not install until the verifier passes and the diagnostic APK is uploaded.


## 2027-01-01 verified diagnostic APK packaging — run 53120072410

- Validated revision: `c26d4474100660a9b9dce5480eaf62854fc32538`.
- GitHub Actions run [53120072410](https://github.com/NorthBound-PNW/PKForge/actions/runs/53120072410) completed successfully. Domain tests: **2,688 passed, 0 failed, 0 skipped**. Engine tests: **3,111 passed, 0 failed, 0 skipped**. Android Debug APK build: **succeeded**.
- APK verifier output from the exact built APK:
  - Package: `org.pkforge.app.debug`.
  - `minSdk=21`, `targetSdk=36`.
  - Managed payload: **per-ABI assembly-store DSOs** (not a Fast Deployment override-only APK).
  - Native payload: **13 shared libraries per ABI** for armeabi-v7a / arm64-v8a; all ABI entries stored uncompressed.
- Artifact: `pkforge-apk`, ID **18393544293**, Actions download ZIP SHA-256 `2d23a7e4be0955532c1306374c31139b7e7149d59cd14ed5690303e352dbb933`; expires 2027-01-04 09:40:43 UTC. It is a diagnostic build with a separate app ID, intended to install alongside `org.pkforge.app`.
- This supersedes the earlier fixed-unverified packaging notes above. **Automated packaging gate is now verified. Physical startup/runtime is still unverified** until the user installs and launches `PKForge Diagnostics` on KFSUWI / Fire OS 5.7.1.0. Do not uninstall the original app, change RetroArch settings, or modify the user's only game save for this test.
- Next exact test: install the artifact, launch `org.pkforge.app.debug`, and verify it stays open. If startup fails, capture a fresh logcat under the diagnostic package ID. Only after launch succeeds proceed to offline, SAF, local backup/restore and disposable RetroArch save round-trip acceptance.



## 2027-01-01 Fire HD 10 startup investigation — current diagnostic revision

- Physical-device evidence from the previously installed diagnostic APK: Android/.NET and the MAUI builder complete; `App` construction completes; the last logged startup milestone was `resolving HomePage`. The supplied log contained no `FATAL EXCEPTION`, no ANR report and no stack trace. This localizes the stall to HomePage dependency resolution or construction, but does **not** identify a root cause.
- Added diagnostic checkpoints around each service resolved by the Home-page dependency graph, the HomePage constructor's major build stages, the first touch-mode read, and the diagnostic `getprop` subprocess. These checkpoints are intended to replace broad, repeated logcat captures with one short startup trace.
- CI diagnostic APKs now use a package ID unique to each workflow run/attempt (`org.pkforge.app.diag{run-id}a{attempt}`). Hosted runners create different debug-signing certificates, so a fixed package ID could fail to update with `adb install -r`. Unique IDs allow new builds to install side-by-side without uninstalling earlier diagnostics or touching the original app's data. The APK verifier and physical-test runbook now validate/read the package ID from the APK.
- Removed avoidable PKHeX initialization from the startup path:
  - `LegalizerService` now loads English `GameStrings` only when a generation/legality action needs those names.
  - AutoMod global switches are initialized once, immediately before the first AutoMod generation call rather than when the legalizer service is constructed.
  - A follow-up source audit caught an initialization-order edge case: `AtLevelAsked` temporarily sets `APILegality.ForceLevel100for50` before entering the central AutoMod call. Deferred defaults are now applied at the outer `GenerateLegal` wrapper first, preserving that per-request override. Added a regression test for a level-50 Solgaleo request in Sun producing the documented level-100 fallback.
  - `LegalityAssistService.Shared`, which is registered during MAUI startup, now defers its English `GameStrings` load until a legality-assist action is actually used.
  - `LegalityService` is only a lightweight adapter and was left unchanged.
- Hardened optional network checks so a Connectivity-provider exception is treated as offline in version-sprite and Poképark-sprite paths. Item lore's negative-cache write now also tolerates an inaccessible cache directory.
- Pinned `AndroidDexTool=d8` and `AndroidEnableDesugar=true` explicitly for the API 22 compatibility target. These settings are the .NET 10 D8 defaults, but are now explicit in the project file.
- Microsoft documents that .NET 10 still supports Android API 21, but recommends API 24 as the template minimum because Java default-interface-method use can cause runtime issues on earlier versions. The Fire HD 10's API 22 is therefore below the recommended baseline: explicit desugaring is necessary, but it cannot replace physical-device acceptance testing.
- The old ART `JobIntentService$JobServiceEngineImpl` “previously-failed class” message has not been tied to the HomePage stall. The previous log did not include the initial cause, so it remains an unresolved warning, not a confirmed root cause.
- Validation: **pending** on the latest branch head after these changes. The earlier 2027-01-01 artifact that passed the packaging verifier still froze on the tablet and must not be reused. No new APK is ready until the latest CI test suites, Android build, and APK verifier all pass.
- Physical acceptance remains outstanding: launch on KFSUWI/Fire OS 5.7.1.0, capture the new compact startup checkpoints, then verify offline use, SAF access, backup/restore and a disposable RetroArch save round-trip. Do not clear app data, uninstall the original PKForge package, or modify the only FireRed save for this diagnostic pass.


## 2027-01-01 final diagnostic APK validation — run 53133057798

- Validated code revision: `370459fd18b856534a923ce14d8e0ab56821b04d`.
- GitHub Actions run [53133057798](https://github.com/NorthBound-PNW/PKForge/actions/runs/53133057798) completed successfully.
- Domain tests: **2,688 passed, 0 failed, 0 skipped**.
- Engine tests: **3,112 passed, 0 failed, 0 skipped**. The additional test covers a level-50 Solgaleo request in the actual Sun save version (`GameVersion.SN`) and verifies the documented level-100 fallback. It uses the existing 40-second timeout guard.
- Android Debug APK build: **succeeded, 0 warnings, 0 errors**.
- APK verifier: **passed**. Package `org.pkforge.app.diag53133057798a1`; launcher label `PKForge Diagnostics 53133057798`; minSdk 21; targetSdk 36; per-ABI assembly-store DSOs; 13 non-assembly native libraries per ABI; all `lib/<abi>/` entries ZIP-stored uncompressed.
- Artifact `pkforge-apk`: ID **18398952667**, uploaded ZIP size **168,239,395 bytes**, SHA-256 `1d0c8e551bd183dda09c479a487e28eee4b1deae4c3c37e75f5ba9d615ff6da9`; expires 2027-01-04 11:44:36 UTC.
- Extracted APK: **403,656,643 bytes**; SHA-256 `90d74599b6a84849c30415a0f9ddea4794b5eed0ea73c00b2bfd97cbe7700f5a`.
- The diagnostic configuration sets `AndroidEnableMarshalMethods=false` only in `DiagnosticBuild`, to test the .NET 10 startup-hang report. Production/release build settings have not been changed by this diagnostic experiment.
- **Physical-device acceptance remains outstanding.** This APK has not yet been launched on KFSUWI. The original `org.pkforge.app`, prior `org.pkforge.app.debug` diagnostic install, RetroArch, and all saves must remain installed/untouched. Install this new run-specific package alongside them; use the ordered startup trace to identify the next failure stage.
- Still unverified on the tablet: startup, memory use, offline operation, SAF folder/save access, backup/restore, and disposable GBA/DS RetroArch save round-trips. Keep PR #1 draft and do not merge/release until those physical gates pass.


## 2027-01-01 Fire HD 10 key-art decoder stall — targeted mitigation

- New physical trace from package `org.pkforge.app.diag53139336763a2` reaches `Kit.KeyImage key_minus: package open done` and then stops. It never reports `bitmap decode done`. This narrows the blocking call to `SKBitmap.Decode(Stream)`; the packaged asset open itself completes.
- The accompanying memory report showed about **66 MB total PSS**, no swap use, and no evidence of memory exhaustion. The process remained alive and emitted GC activity rather than a fatal exception.
- Independently checked both `key_minus.png` and `key_r.png`: valid 60×60 RGBA PNGs, valid PNG chunk CRCs, and both decode successfully with an independent host decoder. A malformed/missing asset is therefore unlikely.
- Changed `Kit.KeyImage` to copy the tiny Android packaged-asset stream into a managed `MemoryStream`/byte array before calling `SKBitmap.Decode(byte[])`. This avoids passing MAUI's Android asset stream through Skia's native stream adapter, while preserving the existing pixel-key artwork. Added separate log markers for managed stream copy and byte-array decode. Null decodes and I/O failures use the existing text-glyph fallback rather than inserting null into the image cache.
- Validation status: **pending** on the exact new commit. The next physical trace must show `package buffer done`, `bitmap decode done`, `SKImage creation done`, and later HomePage milestones before the startup issue can be considered resolved. Do not claim a fix until the Fire HD 10 confirms it.

## 2027-01-01 buffered key-art decode — automated validation

- Validated code revision: `2340ee2b2e7e0a9a9cec59433b441cdcfb2a1ead`.
- GitHub Actions run [53141966072](https://github.com/NorthBound-PNW/PKForge/actions/runs/53141966072) completed successfully: **2,688 Domain tests passed; 3,112 Engine tests passed; 0 failures; 0 skipped**.
- Android Debug APK build succeeded with **0 warnings and 0 errors**. The Fire HD 10 APK verifier passed: `minSdk=21`, `targetSdk=36`, per-ABI managed assembly-store DSOs, 13 non-assembly native libraries per ABI, and uncompressed ABI library entries.
- Diagnostic package: `org.pkforge.app.diag53141966072a1`; launcher label: `PKForge Diagnostics 53141966072`.
- Artifact `pkforge-apk`: ID **18402656994**, ZIP size **168,239,581 bytes**, ZIP SHA-256 `e9f15de2e162facabdd48c665a3cf8995dd474c6ccd390c9a527e10e4b084aa7`; expires 2027-01-04 13:06:07 UTC.
- This build changes the key-art load path from `SKBitmap.Decode(Stream)` to a managed stream copy followed by `SKBitmap.Decode(byte[])`. **Physical validation remains pending**: the new trace must show package-buffer completion, bitmap decode completion, and subsequent HomePage startup milestones. Do not merge/release or call the Fire HD 10 fix complete until the device confirms startup and the remaining SAF/offline/backup/save-round-trip tests pass.

## 2027-01-01 Fire HD 10: Skia byte-array decoder also stalls

The next physical trace from diagnostic package `org.pkforge.app.diag53141966072a1` advances past asset open and managed stream buffering:

- `package open done`
- `package buffer done (237 bytes)`
- `bitmap decode enter`

It never reports `bitmap decode done`. This disproves the first mitigation's working hypothesis: the hang is not limited to Skia's adapter for MAUI's Android asset stream. The byte-array overload `SKBitmap.Decode(byte[])` also stalls on KFSUWI / Fire OS 5.7.1.0 / Android API 22. The process remains alive; earlier memory evidence was approximately 66 MB PSS with no swap use. The two small source PNGs independently pass host-side structure/CRC checks and decode successfully outside the tablet.

### API 21–22 compatibility fallback

The key PNGs are decorative, not required for editing or save integrity. The current branch therefore avoids invoking Skia's PNG decoder at all on Android API 21–22:

- `KeyImage` returns no cached image on API 21–22, with a one-time compatibility trace.
- `GlyphKey` uses its existing MAUI text-label fallback.
- `PaintKey` draws a small vector key plate and the actual glyph through the existing Skia text renderer, so canvas prompts remain legible without the PNG.
- Android API 23 and newer keep the original pixel-art PNG rendering path.

Code commit: `633404384b85b7fe87a5033f8db8076a8078fa8f`. The final code revision's CI run is queued as of this ledger update. Automated test/build validation and physical acceptance must be recorded separately. The next tablet build must prove that HomePage gets past key creation; a later stall must be diagnosed from its own last completed startup marker.

**Still not accepted:** Fire OS 5 startup, offline workflows, SAF access, backup/restore, memory/performance, and disposable GBA/DS save round-trips. Keep the original PKForge app, RetroArch and all original saves untouched. PR #1 remains draft and unmerged.


## Final key-art fallback revision passed CI — 2027-01-01

The final branch head for this validation is `2f4c5450351b2a7c1051556fa51d971b71396dea`, which includes code commit `633404384b85b7fe87a5033f8db8076a8078fa8f` and the API 22 diagnostic/runbook findings.

GitHub Actions run [53144049077](https://github.com/NorthBound-PNW/PKForge/actions/runs/53144049077) completed successfully:

- Domain tests: **2,688 passed, 0 failed, 0 skipped**.
- Engine tests: **3,112 passed, 0 failed, 0 skipped**.
- Android Debug APK build: **succeeded, 0 warnings, 0 errors**.
- Fire HD 10 APK verifier: **passed**, package `org.pkforge.app.diag53144049077a1`, minSdk 21, targetSdk 36; required ARM ABI/native payload and per-ABI embedded managed assembly-store checks passed.
- Artifact `pkforge-apk`: ID **18402933919**, ZIP size **168,235,606 bytes**, SHA-256 `a1bcf3d4cc9a02f00f24083d1aead11c6f61bd39b2911c4375471cd66e1df2c3`; expires **2027-01-04 13:24:23 UTC**.
- Launcher label: `PKForge Diagnostics 53144049077`.

The runbook's API 22 trace instructions now reflect that the device intentionally skips key PNG open/buffer/decode and instead expects the one-time fallback marker and `KeysOf done (0 images)`.

**Physical acceptance remains pending.** The new APK has not yet been confirmed to reach HomePage on KFSUWI. Offline workflows, SAF, backup/restore, memory/performance, and disposable GBA/DS save round-trips also remain outstanding. Keep PR #1 draft/unmerged. Never test destructive operations against the user's only save.


## 2027-01-01 Fire HD 10 status-strip trace and AutoMod source-version validation

The latest physical log from package `org.pkforge.app.diag53144049077a1` confirms the API 21–22 glyph fallback works. HomePage builds the filter/restore controls, header row, shelf area, destination cards, body, grid background, footer and title bar. The last recorded marker is `HomePage status strip enter`, before `HomePage status strip done`. The Skia key-art decoder is no longer the blocking operation.

Added diagnostic markers to `DsChrome.StatusStripWithClock`, `BatteryGauge` and `StatusClock` to isolate:
- status-strip row and label construction;
- battery gauge construction, initial refresh, Android battery-broadcast receiver entry/exit and returned battery values;
- clock construction, formatting and Android 12/24-hour preference lookup;
- right-side and final Grid assembly.

Automated validation also exposed and fixed an independent AutoMod configuration problem:
- `LegalizeKeepingOrigin` now initializes the same process-wide AutoMod configuration used by the generation paths before direct repair/legalize calls.
- The wrapper project `src/PKForge.AutoMod/PKForge.AutoMod.csproj` imports the pinned plugin submodule's `Directory.Build.props`, so the source-built `PKHeX.Core.AutoMod` assembly carries the pinned plugin version (26.10.19) rather than the wrapper's default assembly version. The pinned PKHeX Core is 26.10.18.
- `APILegality.EnableDevMode` remains false. In this plugin revision, development mode also compares the pinned Core against the latest upstream release and would incorrectly reject the intentionally pinned/offline source pair. The normal local Core-versus-plugin check is the correct check once the wrapper assembly version is aligned.

Final validated revision: `1ce0299689dec9344c498154644ece3ac5b9c698`. GitHub Actions run [53148390026](https://github.com/NorthBound-PNW/PKForge/actions/runs/53148390026) completed successfully:
- Domain tests: **2,688 passed, 0 failed, 0 skipped**.
- Engine tests: **3,112 passed, 0 failed, 0 skipped**.
- Android Debug APK build: **succeeded, 0 warnings, 0 errors**.
- Fire HD 10 APK verifier: **passed**; package `org.pkforge.app.diag53148390026a1`, minSdk 21, targetSdk 36; per-ABI managed assembly-store DSOs and required native payload validated; 13 shared native libraries per ABI and all ABI entries uncompressed.
- Artifact `pkforge-apk`: ID **18405761663**, ZIP size **168,231,976 bytes**, SHA-256 `5ec0b8c5b43ae0e9c000fd0e0daa7e98939f5ccd4b221002688c4c964bf6320f`; expires **2027-01-04 14:04:09 UTC**.
- Diagnostic launcher label: `PKForge Diagnostics 53148390026`.

**Physical acceptance remains pending.** The next one-at-a-time tablet replacement should install this package only after uninstalling the prior diagnostic package `org.pkforge.app.diag53144049077a1`. The next log should include `DsChrome.StatusStrip`, `BatteryGauge`, and `StatusClock` markers to identify the exact status-strip operation. Keep original `org.pkforge.app`, RetroArch and all saves untouched. After startup reaches Home, offline operation, SAF, backup/restore, memory/performance and disposable GBA/DS save round-trips remain separate acceptance gates. PR #1 remains draft and unmerged.


## 2027-01-01 Fire HD 10 status-clock startup stall — native Android formatter

The tablet's newest trace from `org.pkforge.app.diag53148390026a1` confirms:
- Battery access succeeds: `RegisterReceiver done: state=available`, 83%, charging.
- Status-strip row and left label construction succeed.
- The stall occurs after `StatusClock Format enter`, without `StatusClock Format done`.
- The trace never reaches `StatusClock Android Is24HourFormat enter`, placing the block before the Android 12/24-hour preference lookup. The source line at that boundary was `DateTime.Now`.

The Android code now avoids .NET local-time initialization in the HomePage constructor. On Android, `StatusClock.Refresh` uses:
- `Android.Text.Format.DateFormat.GetTimeFormat(Application.Context)`, which formats according to device locale and the user's 12/24-hour preference (Android API 3+);
- `Java.Util.Date()` for the current device wall-clock time.

The native formatter is disposed after each refresh. If Android formatting throws, the optional decorative clock shows `--:--` and HomePage construction continues. Non-Android platforms retain the existing .NET `DateTime.Now` formatter. This avoids the local-time/time-zone initialization path associated with the old startup marker and follows Android's native localized time-format API. See Android API docs: https://developer.android.com/reference/android/text/format/DateFormat#getTimeFormat(android.content.Context).

Implementation commit: `e44078bea15e92a7ff81848e3f55aceb026dc0a4`. GitHub Actions run [53150204731](https://github.com/NorthBound-PNW/PKForge/actions/runs/53150204731) completed successfully:
- Domain tests: **2,688 passed, 0 failed, 0 skipped**.
- Engine tests: **3,112 passed, 0 failed, 0 skipped**.
- Android Debug APK: **succeeded, 0 warnings, 0 errors**.
- Fire HD 10 APK verifier: **passed**, package `org.pkforge.app.diag53150204731a1`, minSdk 21, targetSdk 36; per-ABI assembly-store DSOs and native payload checks passed, including 13 shared native libraries per ABI and uncompressed ABI entries.
- Artifact `pkforge-apk`: ID **18406442272**, ZIP size **168,230,319 bytes**, SHA-256 `f40ccc6efc84645c0b378ed6b16ac248b2606c9700d93dd30e2681a3a922997e`; expires **2027-01-04 14:20:10 UTC**.
- Diagnostic launcher label: `PKForge Diagnostics 53150204731`.

**Physical acceptance is pending.** The next tablet replacement is one-at-a-time: uninstall only the previous diagnostic package `org.pkforge.app.diag53148390026a1`, then install `org.pkforge.app.diag53150204731a1`. Keep original `org.pkforge.app`, RetroArch and every save untouched. The next trace should show `StatusClock Android GetTimeFormat enter/done`, `StatusClock Android Date enter/done`, `StatusClock Android formatter Format done`, and later `HomePage status strip done`. Continue to separate physical acceptance of offline use, SAF, backup/restore, memory/performance and disposable GBA/DS save round-trips. PR #1 remains draft and unmerged.


## 2027-01-01 Fire HD 10: consolidated API 22 clock, renderer and first-frame audit

The latest physical trace from diagnostic org.pkforge.app.diag53150204731a1 confirms the status-strip issue is corrected:
- Android DateFormat.GetTimeFormat completed.
- Java.Util.Date construction and Android formatting completed.
- HomePage status strip done, HomePage root built, content assignment, Dress, constructor return and HomePage DI resolution all completed.

The trace then reached the second HomePage Dress pass and stopped reporting App.Trace markers. That second pass is expected: OnAppearing calls WakeTouch, which calls Dress again. It did not prove a third exception. Source review of the next startup/rendering operations identified a broader set of legacy Android risks, now addressed together rather than through a sequence of one-line diagnostic APKs.

Combined source changes:
- Introduced DeviceTime for Android-local time, month and date formatting through native java.util.Calendar, Android.Text.Format.DateFormat and java.text.SimpleDateFormat. The clock text is cached briefly for canvas rendering.
- Replaced the remaining local .NET time calls in DsKit.GridBackground, HomePage.StageGround and HomePage.StageTop.
- SavePickerViewModel now formats save-card dates with Android's local formatter and uses a monotonic Environment.TickCount64 value for its stuck-operation timer. Diagnostic timestamps use UTC.
- AchievementService obtains local calendar date/time from DeviceTime and uses UTC for elapsed instants; folder-sync and AppLog timestamps use UTC rather than repeatedly resolving .NET local time.
- On Android API 21–22, optional theme PNG and Poképark egg PNG decoding now falls back instead of entering the Skia decoder known to stall on this tablet. Existing vector/text key-art fallback remains in place. API 23+ keeps the existing art decode path.
- Added one-time first-paint markers around the background, Home stage and Setup Wizard renderer, plus ordered OnAppearing, setup attachment, scan, gamepad and first-frame markers.
- Optional music autostart, crash prompt, setup overlay, gamepad registration and secondary-display startup are queued after the Home page yields its first frame. The optional add-on fetch starts off the UI thread. The local save scan remains scheduled at launch.

This is a combined compatibility pass, not a claim that every API 22 issue is now resolved. The next current-head CI run must pass all tests, Android build and APK verifier before the new artifact is approved. The tablet must then confirm a visible Home/setup screen. Keep original org.pkforge.app, RetroArch and every save untouched; retain one diagnostic package at a time. PR #1 remains draft and unmerged.

## 2027-01-01 Fire HD 10: production startup and memory-pressure pass

The follow-up audit found two production/diagnostic mismatches and one avoidable memory-pressure gap:

- .NET 10 enables JNI marshal methods by default and documents startup hangs as a possible symptom. The earlier diagnostic configuration disabled this path, but production builds did not. The setting is now in the main Android property group, so release and diagnostic builds share the conservative JNI startup path.
- The Fire HD 10 has 2 GB RAM and a small default 128 MB app heap. The Android manifest now requests `largeHeap=true`; this raises the process heap ceiling when Android can provide it, but does not reserve RAM or guarantee that the system can satisfy the request.
- The previous memory callback discarded artwork caches only from `TrimMemory.Background`. It now also responds to `TrimMemory.RunningLow`, which API 22 provides, allowing the app to release rebuildable image caches before it has moved to the background. Save files and persistent user data are not cleared.

The APK verifier now parses the compiled `application` manifest element and requires the `largeHeap` boolean in addition to the existing min-SDK, ABI/ELF, embedded assembly and uncompressed-library checks. The current-head CI run must pass all test suites, Android Debug build, and this stricter verifier before the next tablet install is recommended.

Residual risk: .NET 10 MAUI recommends API 24 for new projects because Java default-interface-method desugaring can produce runtime failures below API 24. This project now sets min API 22, matching the Fire OS 5 baseline; D8/desugaring are enabled, but only a physical API 22 test can establish runtime compatibility. Keep original `org.pkforge.app`, RetroArch and all saves untouched; keep the PR draft and unmerged.

### Android lifecycle time-path follow-up

A targeted scan found remaining local-time calls in Android widget and Pokéwalker service code, outside Home's first-frame path. Replaced widget calendar dates and rendering clocks with `DeviceTime.LocalDateTime`; changed persisted freshness/notification timestamps to `DateTimeOffset.UtcNow`. The affected code includes HomeWidgetStore day counts, partner/egg/park rendering, LiveParkWidget freshness/rendering and WalkerStepService instants. This closes those known Android callback paths; the subsequent build/test run must confirm the native helper references compile.

### Expanded local-time audit and offset-preserving clock helper

Added `DeviceTime.LocalDateTimeOffset`, using `CalendarField.ZoneOffset + CalendarField.DstOffset` with the calendar's local fields. This avoids .NET local-time-zone initialization on Android while preserving the actual current local UTC offset for user-visible timestamps and time-of-day simulation.

The targeted audit covered all 19 Android platform C# files, the app entry point, Home/DsKit, and the service/ViewModel set. Remaining paths found were corrected by purpose:
- local wall-clock semantics: Poképark social/news/wilds, Pokéwalker start, backup-history labels and save-library summaries;
- UTC instants: weather freshness, daycare durations, box writes, step-service timestamps and widget freshness;
- device-local filenames: data transfer archives and PKForge folder exports.

The standard Poképark widget, live-park widget and Android widget date/mood/egg rendering now all use the native Android local calendar. Android folder-picker handling also now uses a local task source so a pre-canceled request returns safely without launching or dereferencing cleared picker state.

### Fire OS 5 minimum and heap-aware artwork cache

The Android minimum SDK is now API 22, matching the Fire OS 5 baseline and this KFSUWI tablet. The APK verifier requires minSdk 22 exactly. The decoded sprite cache now reads `ActivityManager.LargeMemoryClass`: a 256 MB-or-smaller large heap gets a 512-entry cache cap; larger heap classes retain 1,024. This bounds artwork accumulation more conservatively on the Fire HD 10 while allowing larger devices to retain more. The main project now disables .NET 10 JNI marshal methods in production as well as diagnostic builds, and the manifest requests `largeHeap=true`; the verifier enforces the compiled manifest flag.

### Serialized image decoding on low-memory devices

On devices with `ActivityManager.LargeMemoryClass <= 256`, SpriteService now allows one decode at a time instead of the prior minimum of two (normally processor-count minus one). Larger devices retain the parallel path. This reduces concurrent native bitmap allocations during box/dex browsing; it is a throughput trade-off, not a UI-thread wait, because decodes continue on worker tasks.


## 2027-01-01 follow-up validation notes

- The first current-head run before this follow-up, `53212333455`, passed all CI stages at `29b5c30ecf52feafe79ef1f4589d5c7b45a42aa2`. Physical KFSUWI startup remained unaccepted because an earlier diagnostic package froze on splash.
- Follow-up source commit `1bf15abd6c4d78df89f9f24eea92636ed9cb5a08` adds appearance-generation guards, deferred one-time actions, diagnostic updater exclusion, explicit SAF cancellation-registration ownership, bounded decode dimensions, a single decode gate for all SpriteService entry points, and a trim-aware Poképark cache.
- A source review caught and corrected a generation-capture race in Poképark warm-up: the cache generation is now captured while holding the same lock that inserts the pending load, so a concurrent memory trim cannot accidentally bless a pre-trim load as current.
- Historical entries above record prior ABI/API validation states. Current configuration is ARMv7-only (`android-arm`) and API 22 exactly; do not interpret older historical notes about API 21 or dual-ABI builds as current configuration.


## 2027-01-01 follow-up: Editor Lab paint and memory

- Converted Editor Lab ribbon art loading from synchronous file reads/decoding inside AwardsPage paint to worker loads with current-generation checks and UI-thread redraw.
- Registered the static ribbon bitmap cache with ArtMemory so Android memory pressure releases its references; late pre-trim loads are discarded.


## 2027-01-01 follow-up: Autopilot image loading and trim

- Converted Autopilot PKSM icon loading from synchronous package-file open/bitmap decode in paint to deduplicated worker loading. Icon completion triggers the shared UI-thread surface invalidator.
- Corrected the previous trim callback to release the PKSM icon dictionary as well as game and hero art dictionaries.
- Added separate cache generations for theme-specific icons and overall art. Workers started before theme changes or Android memory trim cannot repopulate stale cache entries; stale game/hero bitmaps are disposed and waiting surfaces are notified.


## 2027-01-01 follow-up: Save Dial cache

- Migrated SaveDial's paint-time package-asset lookup from its unbounded private dictionary and synchronous wait path to the shared capacity-limited, trim-aware asynchronous package-image cache.
- Confirmed the similar-looking synchronous paths in the Pokéwalker loader and PortalOverlay are initiated inside worker tasks rather than from their paint callbacks. The Kit key-art path is explicitly bypassed on Android API 21–22 in favor of a vector fallback.
