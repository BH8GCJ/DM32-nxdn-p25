<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright (c) 2026 The RadioFoundry Authors -->

# Scan and WIRES-X upstream review — December 23, 2026

## Scope and snapshot

Reviewed both upstream default branches at approximately 15:43 Asia/Shanghai on December 23, 2026. Commit dates below are UTC. This is a targeted static review, not an exhaustive firmware audit or hardware validation.

| Repository | Latest observed commit |
|---|---|
| donttellmeimcute/DM32-nxdn-p25 | [23534c34a92389990012cbd8df6991c7fa040cd0](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/23534c34a92389990012cbd8df6991c7fa040cd0) |
| RadioFoundry/RadioFoundry | [99a4c0cace69e3ec2d2b6df007ba3fdb3f9c5778](https://github.com/RadioFoundry/RadioFoundry/commit/99a4c0cace69e3ec2d2b6df007ba3fdb3f9c5778) |

The RadioFoundry tip has the previously tracked `d1132df5f` as its sole parent. That one new commit concerns data-flash compatibility, **not scanning or Rooms**. However, tracking the upstream tip does not make its older changes part of the local image. The local builder still uses pin `e89121e97a314f0ddd0475f848713ba10710d7db` and selected patches; this review compares against the actual prepared tree and patch chain at local `ad23504c8`.

After this initial review, the owner authorized integration. The selected scan fixes and the Rooms/search/protocol stack are now ported through persistent patches. The tables below preserve the **pre-integration findings**; the integration section records what changed. No releases, services, or radios were changed.

## Scanning: pre-integration findings

Frequency Scan, channel scanning, and dual watch are different mechanisms. The following distinctions matter.

| Area | Upstream change | Local result |
|---|---|---|
| Frequency Scan filtering | [2c90e2a83](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/2c90e2a83aad538e27b6229bfa8b48b2267e4017), December 16: optional Skip unknown and no digital probes in analog-only sweeps | **Already implemented** by [receive-tools-usability.patch](../integration/current/receive-tools-usability.patch). Do not port again. Skip unknown defaults off. |
| Sparse zone scanning | [16401f54b](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/16401f54bbfc82cb271391268e2ee0fe75e34438), December 14: inspect at most eight positions per poll, resume and allow cancellation | **Missing.** Local scanning still calls `scan_next_pos()` synchronously. Port eligibility, priority cadence, and cancellation tests together. |
| Squelch level 1 | [11fd0ff8e](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/11fd0ff8e11454aca90650dd7ec0d805fc0eba58), December 15: earlier FM opening and 1 dB lower conventional-digital thresholds | **Missing.** Depends on board margin fields and two-close confirmation. Needs weak-signal and noise false-stop validation. It is not a new frequency-estimation algorithm. |
| RF spectrum and waterfall | [21615c0fb](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/21615c0fb00e0dd4b99f310cb7284b4c14c1dd04), December 15, and [ca5e8b7b1](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/ca5e8b7b1401987844aaee9d06d435844b4995d9), December 22 | **Missing.** The final [055fd1720](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/055fd17205a04df768b9554015a2176acf8efa40) isolates these tools to `--signal-tools` / `--modem-free` variants. Do not describe this as a default-full feature or confuse it with the local APRS audio waterfall. |
| Dual-watch saving | [052ba81a2](https://github.com/RadioFoundry/RadioFoundry/commit/052ba81a277c0907bb299a7d80c3313979f07b79), December 22: save settings and talk targets to the UI-selected channel | **Missing.** Local storage can use the channel currently receiving instead of the selected pane. High-priority correctness candidate. |
| Dual-watch digital monitor | [a60cbd35e](https://github.com/RadioFoundry/RadioFoundry/commit/a60cbd35e4a7240c7552bf9fc6d89583dc8929b3), December 19: do not transfer hear-all to the other channel when stopping | **Missing.** Needs regression with the fork's independent digital-monitor latches. |
| Dual-watch Busy and ongoing calls | [fa8168955](https://github.com/RadioFoundry/RadioFoundry/commit/fa8168955a2700e1dc618fffd7a0d1c6358c73e8), December 17, and [2bb59fe1b](https://github.com/RadioFoundry/RadioFoundry/commit/2bb59fe1b663fe5b158917b81ffb2731e35099eb), December 18 | **Missing.** Recognize matching call activity rather than carrier alone. Requires modem, call, glue, and state-machine changes. A DMR peek can take 650 ms, with a corresponding selected-channel listening gap. |
| Dual-watch zone selection | [476d39017](https://github.com/RadioFoundry/RadioFoundry/commit/476d39017b52130189bf7437d87af27ac4e7ec78), December 21 | **Missing.** Zones and Find should skip the other pane's channel through one DW-aware entry point. |
| Dual-watch trunked-channel restoration | [66ffcd21d](https://github.com/RadioFoundry/RadioFoundry/commit/66ffcd21d486e13d450d7263e9e4e891c5ae160e), December 21 | **Partially present.** Local B selection filters ineligible channels, but restoring the old A still lacks the additional eligibility check. |
| Dual-watch periodic DMR APRS | [c872245fb](https://github.com/RadioFoundry/RadioFoundry/commit/c872245fbbb065bedee0881b91cd2f8dbee49965), December 19 | **Missing.** Wait up to 30 seconds for the selected side before a due report, rather than sending on the watched side. This is TX correctness, not sweep speed. |

Suggested order for a separate implementation task: selected-channel correctness, monitor latch and selection correctness, sparse-scan responsiveness, then signal-detection changes with explicit RF validation. Evaluate the RF waterfall separately against image size and RAM constraints.

## RadioFoundry WIRES-X / Rooms: pre-integration findings

The main implementation comes from [96232b728 — YSF: DN and VW voice, DG-IDs, Rooms, positions (#1358)](https://github.com/RadioFoundry/RadioFoundry/commit/96232b7283b8d14f3c0a7182805e0d25b8d87929), December 15. The December 20 [YSF cleanup](https://github.com/RadioFoundry/RadioFoundry/commit/f3665c719fc9b7dad9601ae321812e816b66d7b0) is not a new room-directory implementation. There is no newer Rooms commit in the one-commit increment since the previous RadioFoundry tip.

| Capability | Official main | Local current build |
|---|---|---|
| Node status, connect by five-digit ID, disconnect | Present | Present through the older [ysf-wiresx.patch](../integration/current/ysf-wiresx.patch) |
| Room directory and selection | Up to 20 entries per page, including IDs, names, and user counts | Missing |
| Text search and pagination | 16-character search, next page, select a result to connect | Missing; **Find node is a status query, not room-name search** |
| Reply compatibility | Short `51/41` and long `52/42`; two-character link states `13/15` | Only short replies and an older one-character state interpretation |
| Multi-block directory replies | Streaming parsing and publication after reply validation | Missing; the local 260-byte receiver rejects multi-block replies |
| Request interface | Variable length with the newer request layout | Older fixed-length request layout; not equivalent |

Sources: official [YSF Rooms specification](https://github.com/RadioFoundry/RadioFoundry/blob/99a4c0cace69e3ec2d2b6df007ba3fdb3f9c5778/docs/spec/ysf.md#L452-L511), [room packet layouts](https://github.com/RadioFoundry/RadioFoundry/blob/99a4c0cace69e3ec2d2b6df007ba3fdb3f9c5778/docs/spec/ysf-app.md#L111-L157), [protocol implementation](https://github.com/RadioFoundry/RadioFoundry/blob/99a4c0cace69e3ec2d2b6df007ba3fdb3f9c5778/core/ysf/ysf_wx.c), and [Rooms UI](https://github.com/RadioFoundry/RadioFoundry/blob/99a4c0cace69e3ec2d2b6df007ba3fdb3f9c5778/core/ui/ui_rooms.c).

Rooms controls the node reachable on the current RF channel. It does not make the radio fetch a global directory over the Internet. Not every node supplies directory/search replies.

A selective port is possible but is **not a UI-only copy**. It requires the command/parser API, variable-length Data FR TX, call-layer receive events, radio/service state and directory interfaces, UI navigation/text entry, translations, and tests. Keep the fork's dedicated WIRES-X memory placement and remeasure RAM/stack use. Basic control depends on `CONFIG_YSF`; text-search entry also depends on `CONFIG_CHANNEL_EDIT`. Do not import all 185 files of the YSF merge without review. Do not confuse commits visible only on `dtim/main` with official RadioFoundry main or the local image.

## Translation changes made locally

[Integration catalogs](../integration/lang/) are the persistent source. The four active catalogs in the prepared current tree have also been updated and synced. The Traditional Chinese catalog remains available through the builder's existing Traditional Chinese asset path.

| Catalog | Missing entries filled |
|---|---:|
| [Simplified Chinese](../integration/lang/zh.po) | 25 |
| [Traditional Chinese](../integration/lang/zh_tw.po) | 25, including six previously absent scan keys |
| [Spanish](../integration/lang/es.po) | 8 |
| [French](../integration/lang/fr.po) | 23 |
| [Italian](../integration/lang/it.po) | 23 |
| Total | **104** |

Coverage includes frequency-scan mode/band labels, analog-listening status, nearby scan, zone/channel scan lists and hints, and all 15 existing WIRES-X labels and statuses. English sources and existing nonempty translations were preserved. No untranslated placeholder was replaced with English just to satisfy a test.

The new [catalog regression test](../tests/test_receive_tool_translations.py) checks all 86 scan/WIRES-X keys across five catalogs: 430 language/key pairs. It checks key coverage, nonempty/current translations, duplicate keys, Latin-1 encoding for European languages, and character coverage in the existing separate Simplified/Traditional Chinese font tables. No font regeneration was needed.

## Initial translation-only validation (superseded by integration below)

- `python3 -m unittest discover -s tests -p test_receive_tool_translations.py -v`: three tests passed.
- Official `tools/i18n.py --sync`: passed for the four active catalogs.
- `gfxTest`, `gfxTestZh`, and `uiSignalToolsTest`: passed.
- `uiFlowTestPocsagTx`: 3402 flows passed, including the existing WIRES-X flow.
- Translated 240x320 simulator previews: WIRES-X and Frequency Scan render correctly, with no missing Chinese glyphs or overlapping labels on these pages. Preview generation links the existing pinyin sources explicitly because the host simulator target omits them when enabling Chinese.
- Local full-mode firmware: 849324 bytes FLASH, 195400 bytes RAM; no compiler warnings. All task stack checks pass; minimum UI headroom remains 28 bytes.
- `git diff --check`: passed.

Full CI is **not** claimed. The official global translation check still fails on unrelated existing gaps: Spanish 111, French 161, Italian 161, Simplified Chinese 73. This task intentionally covers scans and WIRES-X only.

No radio was accessed or flashed, and no RF was transmitted. The previously delivered `rxscan8` test image was not overwritten; it predates these translation changes. The numbers above describe the initial translation-only build, not the final integrated image.

## Integrated result: rxscan9

Both upstream tips were checked again before implementation and were unchanged. This is a selective integration, not a wholesale merge of either upstream branch.

### Scan and dual watch

[upstream-scan-sync.patch](../integration/current/upstream-scan-sync.patch) adds:

- Selected-channel settings and talk-target persistence, and a common DW-aware selection path for Zones and Find.
- Independent digital monitor latches and restoration of the FM monitor snapshot; stopping DW does not transfer the other side's monitor state.
- Eligibility checks when restoring A, including trunked-channel restrictions.
- Matching DMR call activity for Busy decisions and a 650 ms DMR peek. The longer peek also creates a longer selected-channel listening gap; RF behavior remains untested.
- Sparse zone traversal limited to eight positions per poll, plus at most one priority lookup, with continuation and cancellation.
- SQL 1 FM opening margin and digital thresholds, with two-close confirmation. These are reception-policy changes, not a frequency-counter algorithm or proof against false stops.
- Periodic DMR APRS waits up to 30 seconds for the selected side. Manual Send now retains its existing readiness refusal.

The existing Frequency Scan Analog/Digital policy and Skip unknown option remain. RF spectrum/waterfall variants are deliberately not included.

### Rooms and protocol compatibility

[ysf-rooms-sync.patch](../integration/current/ysf-rooms-sync.patch) adds a 20-entry directory, room selection, next-page requests, 16-byte ASCII search, retry and no-answer states. It preserves the existing node-status, connect-by-ID and disconnect controls. Text entry requires `CONFIG_CHANNEL_EDIT`; the directory remains available without it. Nodes are queried over the selected YSF RF channel; there is no Internet directory client, and some nodes do not provide directory/search replies.

The stack now accepts short `51/41` and long `52/42` replies, two-character link states `13/15`, and streaming multiblock replies. Invalid fields are checked before publishing directory/status changes. Requests own their search text, rather than retaining UI pointers. The new MIT parser is separate from the retained older GPL parser; existing SPDX/copyright and project license files were not relabeled.

### Memory and configuration guards

[scan-wx-memory-budget.patch](../integration/current/scan-wx-memory-budget.patch) keeps the fixed replay SRAM boundaries intact. The 364-byte UI zone workspace moves back to ordinary BSS. WIRES-X stays in its dedicated region; codec and retained crash boundaries do not move. The full digital-mode image reserves 800 radio-task words and 536 UI-task words, and includes both additional 32-word reserves in the RTOS heap.

The same patch fixes the Morse confirmation declaration's misplaced zone-edit guard, a scan-off unused helper, and request initializers in restored air-retry tests. No unrelated editing-flow failures were hidden.

### Reproducibility correction

A fresh full patch-chain reconstruction revealed that the previously used prepared working tree omitted 52 files' worth of already-integrated batch-two changes. An independent static review traced these to existing patches, not errors in the new scan/Rooms changes. Examples include air-start retry, DMR state preservation across temporary APRS/roam operations, final-channel-only tuning, P25 trunking, fixed-position altitude/expiry, DDM coordinates, the Tone editor, GPS-less controls and signal-meter fixes.

The complete fresh tree was rebuilt and retested, then promoted to [build/current](../build/current/). The former working tree is preserved as [build/rxscan9-pre-reconstruct](../build/rxscan9-pre-reconstruct/); it was not used to package rxscan9. A stale context in the existing receive-tools graphics-test hunk was narrowed so its binary gallery payload applies through `git apply` rather than falling back to a tool that cannot apply binary diffs. Known no-op `fork-features.patch` and `power-dot-flag.patch` handling remains unchanged.

### Translations and gallery

The original 104 missing translations are retained. Eleven new Rooms strings were translated in all five catalogs, adding 55 entries: **159 filled/new translations in total**. Final scoped coverage is **97 keys × 5 languages = 485 pairs**. The original table above records only the first 104. Existing Chinese fonts cover the new strings; no glyph table expansion was required. Nine Rooms/status/search gallery images persist in [integration/rooms-gallery](../integration/rooms-gallery/) and are restored by the builder.

### Final offline validation

- Fresh reconstructed source: **39 host suites passed**. This includes scan/dual-watch, DMR call/modem, YSF parser and engine, radio YSF/P25/NXDN/D-STAR/M17, APRS interop, trunking/codeplug, DMR data in English and Chinese, normal/Classic/NoYSF/NoColor/paging UI, and graphics/signal tools. The three request-using suites were rerun after their missing-field warnings were corrected.
- `ysfEngineTest`: 59,161 checks, zero failures. `radioCoreTestAirInterop`: 9,311 checks. `radioCoreTestYsf`: 7,611 checks. `radioFeaturesTest`: 4,342 checks; NoDual: 3,938. All passed.
- M17 host compilation used a temporary space-free source alias to avoid the existing codec-object recipe's unquoted absolute paths. This does not change the source or firmware configuration.
- `CONFIG_YSF=n`, `CONFIG_CHANNEL_EDIT=n`, and scan/DW/monitor/CW disabled firmware configurations each build, link and pass stack checks without warnings. `CHANNEL_EDIT=n` is **not** a claim that the entire edit-dependent UI flow suite passes; that baseline suite has unguarded editing expectations.
- Catalog regression and builder guard tests: three tests each passed. Documentation links and final adaptation reverse-application check passed.
- Full firmware: **856,808 B FLASH (95.08%)**, **195,736 B RAM (92.57%)**, **11,836 / 12,016 B replay SRAM**. All task stack checks pass. After the checker's existing allowances, UI has 144 B headroom and radio has 372 B. Static estimates are not hardware stack measurements.
- Full CI and RF/HIL acceptance are **not** claimed. Global translation gaps and the previously documented generic-doc baseline remain outside this selective task. Satellite UTC-wrap coverage is guarded by `CONFIG_SATELLITE_TLE`; this image disables it.

Logs: [full firmware](../.scratch/rxscan9-reconstructed-full.log), [host suites](../.scratch/rxscan9-reconstructed-host/), [reconstruction](../.scratch/rxscan9-rebuild-final.log), and [documentation links](../.scratch/rxscan9-reconstructed-doc-links.log).

Local image: [dm32-rxscan9.bin](../../test-images/dm32-rxscan9.bin), 856,808 bytes. SHA-256: `f4b39f681add2cb799436edd421695d5238273b35f0d2e873656aa34be4e48c1`. See its [test instructions](../../test-images/README-rxscan9.md). No AMBE codec is included. No flashing, RF transmission, push, release, site/container update or service change was performed.
