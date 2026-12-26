<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright (c) 2026 The RadioFoundry Authors -->

# RadioFoundry upstream review — 2026-12-25

## Scope and protected baseline

The owner paused color testing and requested a review of recent upstream changes, with the YSF quick menu as the first integration target. This record distinguishes a review from an implemented, tested merge. Do not interpret the table as approval to replace the whole fork with upstream main.

- Local main: `bfd8545d76cb8cbf8ceb0bdcb79f63c93b66cc21`.
- Existing builder pin: `e89121e97a314f0ddd0475f848713ba10710d7db`.
- Last reviewed RadioFoundry main: `99a4c0cace69e3ec2d2b6df007ba3fdb3f9c5778`.
- Refreshed RadioFoundry main: `6296bfea3d043a19e763bc3539e3302bd405ca52`.
- New range: **33 commits**, not 33 automatically applicable patches.
- Color handoff and 805-file freeze are at the workspace root: `HANDOFF-COLOR-2026-12-25.md` and `COLOR-FREEZE-2026-12-25.json`.
- Existing uncommitted builder and splash-preview changes were copied to `.scratch/upstream-20261225-preintegration/` before integration. The existing `build/current`, historical experiments, photos and binaries must not be reset.
- No radio, debug link, serial update, RF, deployment, push or release is part of this task.

## First batch: YSF quick menu

Menu provenance is RadioFoundry `96232b728` (YSF #1358), **older than** the newly fetched 33 commits. The fork already has YSF protocol handling and the 2026-12-23 Rooms directory/search/multiblock integration. Do not add another Rooms stack or report it missing based on a historical pre-integration table.

Upstream's intended YSF positions are RX DG-ID (2), Rooms (3), channel GPS or VFO TX frequency (5), Voice DN/VW (6), TX DG-ID (8). The old fork shares air-mode selectors and combines RX/TX DG-ID updates; a port must preserve one direction while editing the other. Preserve fork Dest functionality in a reachable YSF submenu rather than dropping it to make the grid match.

Use the existing MIT UI service call sites and simulator interfaces. Do not wholesale replace the fork's radio service or copy GPL radio implementations into MIT upstream code. The fork has a numeric DT API whereas upstream uses a different temporary-channel interface. In particular, the existing documented `ui_svc_ysf_dt()` service is VFO-only. A stored-channel Voice tile must not claim temporary DN/VW support until the actual service/lifetime is established; simulator behavior is not hardware support. Do not silently turn a temporary quick setting into a permanent codeplug write.

Implementation and verification status: completed for the first batch below and the follow-up batch at the end; no branch merge or hardware validation is claimed.

## Completed local integration

The YSF menu is now in the persistent patch chain, not just an edited prepared tree:

- [Source-only patch](../integration/current/ysf-quick-sync.patch): 12 existing MIT files, 38,505 bytes, SHA256 `c7923204a87832a2eb6191633d567111a04187a3b438e94d7660a1645e6f11e5`.
- [Builder](../tools/build_current.py) registers the patch after the owner's unchanged splash-preview patch and before copying the persistent catalogs.
- Ten new keys have complete translations in the five persistent catalogs. Both existing CJK glyph tables already contain every character used by these new strings; no font-data regeneration or extra glyphs were needed.
- [Service contract test](../tools/test_ui_ysf_dgid.py) dynamically extracts the actual MIT service function and compiles it with synthetic radio APIs, not a replacement implementation or copied GPL backend.
- Twenty-one new gallery PNGs and one changed portrait WIRES-X PNG are intentional. Two regenerated small WIRES-X PNGs remained byte-identical.

### Delivered behavior

| Key | Stored channel | VFO |
|---|---|---|
| 1 | Power | Power |
| 2 | RX DG-ID | RX DG-ID |
| 3 | Rooms / WIRES-X | Rooms / WIRES-X |
| 4 | Copy to VFO | Mode |
| 5 | Global Send GPS preference | TX frequency |
| 6 | Voice, unavailable with a VFO-only explanation | Voice format |
| 7 | Existing Dual watch / Scan | Existing Dual watch / Scan |
| 8 | TX DG-ID | TX DG-ID |
| 9 | Brightness | Brightness |

Destination and Digital monitor remain reachable at the end of Rooms. Existing directory, Search, paging and multi-block handling are retained. RX-only operation can use the local Destination/DMon rows; network commands still require TX capability. A pending network reply does not lock out local DMon. Hotspot restrictions remain.

DG-ID input is limited to 00–99, updates only the selected side, and submits through the existing request path. The service test verifies the read/modify/submit contract, not asynchronous radio processing or over-the-air behavior. Stored-channel temporary Voice editing is deliberately **not** claimed: the fork has no established UI-service contract for that lifecycle. The GPS tile changes the existing global position-in-YSF-calls preference; selecting it neither obtains a fix nor starts a transmission.

### Final verification

An empty second tree, `build/ysf-quick-20261225-verify`, reconstructed and built through the persistent builder. All 12 ported source files match the separately patched/tested first tree byte for byte. The complete build and static stack check passed.

| Configuration | Flash | RAM | Checked UI / radio stack remaining | Compiler warnings |
|---|---:|---:|---:|---:|
| Full | 857,620 B | 195,744 B | 136 / 368 B | 0 |
| YSF off | 833,040 B | 194,528 B | 744 / 516 B | 0 |
| Channel editing off | 833,920 B | 192,800 B | 136 / 368 B | 0 |

The full image adds **712 B flash and 0 B RAM** versus the matching pre-port baseline below. The replay window remains 11,836 / 12,016 B. Static stack bounds retain the existing unresolved-call assumptions; these are not measured hardware high-water marks. Fresh preparation still prints the old whitespace notices and the two explicitly allowed no-op patch diagnostics; there are no new compiler diagnostics or ignored new-patch failures.

Passed: complete normal / Classic Rooms / NoYSF / NoColor UI suites; isolated YSF flows on normal / Classic Rooms / channel-editor-off builds; `gfxTestZh`; 10,580 assertions over the real MIT DG-ID service function with ASAN/UBSAN and feature on/off; documentation links (200 files, zero broken links); `git diff --check`; visual inspection of native portrait, compact grid and small-screen list states. The initial V2 RX-only flow failures were test-navigation assumptions: the list initially focuses its first enabled local row. V3 corrected only those two tests, not the TX guards.

The global i18n gate is **not green** because of existing untranslated strings: baseline es/fr/it/zh = 111/161/161/73; after this port = 110/160/160/73. No new key is untranslated. The new catalog entries do not fix this historical backlog. The standard Chinese `uiSimRooms` link also lacks the existing Pinyin sources; the visual check linked those two MIT sources explicitly and selected runtime `UI_LANG=zh`. Do not describe that workaround as an unmodified simulator target passing.

The local test image is [dm32-ysf-quick1.bin](../../test-images/dm32-ysf-quick1.bin), 857,620 B, SHA256 `fdcc9c6ee07b581c6201cde78ff6f0dee952b047fc80f1e4f170477b966aedad`. It contains no AMBE codec. Its embedded `bfd8545d` version is only the base commit: this is an **uncommitted local port**, not the old published image or a new release. Commit the intended source and rebuild before any release.

Evidence is in `.scratch/upstream-20261225-preintegration/`, including `final-verification.json`, the logs and baseline snapshots. The 805 frozen color files and all 3,118 original `build/current` source files were rehashed and remain unchanged. No old test image was overwritten. No radio, RF, flasher service, remote branch or published release was touched.

## Independent reconstruction baseline

Before changing menu code, `prepare(tree, True)` reconstructed a new `build/ysf-quick-20261225` from the existing pin and complete patch chain. **All 3,118 source files matched `build/current` byte for byte.** Their hashes are in `.scratch/upstream-20261225-preintegration/current-source-sha256.json`; the old prepared tree remains untouched.

The baseline full firmware built with zero warnings and passed the static stack check:

| Resource | Baseline |
|---|---:|
| Flash/image | 856,908 B |
| RAM | 195,744 B |
| Fixed replay window | 11,836 / 12,016 B |
| Checked UI stack remaining | 136 B |
| Checked radio stack remaining | 368 B |

These numbers include the owner's pre-existing splash-preview changes. They are not the December 23 published-image numbers and must not be attributed to the new menu. Baseline image SHA256: `409baaf7eaa7949ec779784cd5e470b8e1d15e356f56dc2e1864f0c0e02cab66`.

Baseline `uiFlowTest`, `uiFlowTestClassicRooms`, `uiFlowTestNoYsf`, `uiFlowTestNoColor`, and `gfxTestZh` passed. The complete `uiFlowTestYsfNoEdit` target already reports **103 failures before this port**, mostly unrelated editing flows. Preserve that evidence; use focused YSF assertions for the no-edit configuration and do not claim the entire no-edit suite passed. The full host baseline did not pass: first the existing Codec 2 Make recipe split the workspace's space-containing absolute path; a temporary space-free `ROOT` alias got past that, but the existing CPS-client test then split its executable path. The baseline also emitted pre-existing AMBE/PPP/replay host warnings. These are not introduced by this port. Do not claim full host or CI success.

On this workspace's space-containing path, use `PATH="$PWD/toolchain/bin:$PATH"` and `--cross csky-elf-`. Supplying the unescaped absolute compiler prefix to Make fails with `make: /home/raid10/DeepSeek: No such file or directory`; this was a command-path issue, not a firmware failure. The successful baseline invocation from the fork root was:

```bash
PATH="$PWD/toolchain/bin:$PATH" python3 tools/build_current.py \
  --tree build/ysf-quick-20261225 --no-prepare --cross csky-elf- --jobs 8
```

`--no-prepare` here is intentional: the independent tree was explicitly prepared immediately beforehand. Do not use this command to imply reconstruction from arbitrary existing trees.

## Recent upstream queue

| Group | Commits | Proposed treatment |
|---|---|---|
| Dual-watch correctness | `cd3031795` wrong-channel save; `f5c17e31c` other-side temporary power | Separate small batch after menu and lifecycle tests. |
| Small UI fixes | `c23c3b197` Large text frequency entry; `8180f4036` diagnostic wrapping | Good next candidates; verify local fonts and screen sizes. Upstream reports frequency fix +20 B flash, unchanged RAM, not yet measured locally. |
| Monitor policy | `903f65e16` P25/NXDN/YSF open squelch | Selectively adapt UI policy; preserve fork digital-monitor semantics. Not a blind radio-layer cherry-pick. |
| Low-risk resource candidates | `094184e4b` smaller strstr; `19a6374ac` one copy of small functions | Evaluate separately. Upstream reports strstr saves 1,568 B DM32 flash with unchanged RAM; this is not a local build result. |
| Larger memory changes | `d77be8ccd` settings/GFX RAM; `d138b46b8` static RTOS objects | Independent memory/stack/lifecycle review, not menu prerequisites. |
| RF/protocol/core batches | `1e21146b2` trunking/scan/SCT; `3c1b63d72` DM32 PHY; `2a75505b1` P25 test patterns; `4f755642d` DMR resend; `9e7ffb1e8` DMR all-call data; `2d1ff9ee6` power switch | Split by subsystem; require focused tests and later owner-operated hardware validation. Do not combine with a UI port. |
| Other platform optimization | `a70a9a335` STM32 LTO | Not a DM32 menu dependency. |
| Independent features | `99912142a` APRS ack/rej text; `e98935916` satellite/DW indication; `bf3faf545` optional knob filter | APRS small fix may follow; satellite variant only; knob filter is not enabled on any upstream board by default. |
| Web, files and installer | `6296bfea3`, `50e8310e4`, `538a83b39`, `83ab7feed`, `cd6e56def`, `da0481582`, `36476518e`, `d7e27d9a0` | Separate web/update-safety batch. USB response shortening may include firmware, so these are not all site-only. No deployment in this task. |
| HIL and documentation | `e4784fceb`, `8694079a9`, `a2e697ae0`; `cb7e1d629` | Sync with the relevant subsystem; no hardware execution without the owner. |
| Other radios | `187c941f9` DB25-D screen; `cd42cccde` D578 tuning | Skip for this DM32 menu batch. |

All code moved from RadioFoundry retains its LICENSE, AUTHORS, SPDX and copyright lines. Keep existing fork attribution below the original authors, never in place of it.

## Follow-up batch: beep paths, emergency alerts and FM tone editor

Later on 2026-12-25, the beep/alert-related upstream fixes were audited against the prepared tree and integrated as small MIT source patches. This is still an uncommitted local integration, not a whole-branch merge and not a release.

- Upstream coverage in this follow-up: #974 `d8007e8c33b1` (FM start tone before keying on `CAP_BEEP_NOT_IN_FM_TX` boards, missing from the local pin), the #561/#2057 mic-gate work (`293d819b8`, `06f6f91e5`), #1549 `52fd712d8` and the #2191 `1e21146b2` long-emergency-call sub-fix. The already integrated #2095 `47082d2d5` quick-menu Tone behavior is aligned in documentation only by `fm-tone-docs.patch`.
- Persistent patches in [integration/current](../integration/current): `fm-prekey-start-tone.patch`, `beep-mic-echo-gate.patch`, `dmr-emergency-alerts.patch`, and `fm-tone-docs.patch` (documentation-only correction for the #2095 editor behavior). [Builder registration](../tools/build_current.py) applies them before the persistent catalog copy.
- `dmr-emergency-alerts.patch` tracks the latest source per radio and suppresses duplicate alerts within the existing `DMR_EMERGENCY_REALERT_MS` window, reports failed alarms and refreshes the call state; it adds the `NoEmergency` / `NoTms` host-test targets and updates the DMR emergency spec/user/HIL test. No radio was used.
- Fresh `build/current` reconstruction from pin `e89121e` through `build_current.py` built with the full patch chain: image `build/current/build/dm32/rfoundry_dm32.bin`, 858,336 B, embedded base version `bfd8545d`, SHA256 `3f4569a42ad16f1eea6837e67064ae97b91c3cfce87b8480457b1a55c4dcbb9c`. Flash 858,336 / 880 KB (95.25%), RAM 195,832 / 211,456 B (92.61%), DMR_REPLAY 11,836 / 12,016 B (98.50%); static stack check passed (minimum ui 136 B, radio 368 B free). No compiler warnings; the two historical no-op patch diagnostics remain.
- Host tests on the rebuilt tree: `dmrDataServiceTest` (including emergency and NoEmergency/NoTms configurations), `radioCoreTest` 7,417 checks, `ambeVoiceTest` 154 checks, `p25VoiceTest` 79 checks, `radioFeaturesTest` 4,403 checks, `dmrDataChainTest`, and `hrc7000PcmTest` 63 checks all passed. `tests/hil/test_dmr_emergency.py` compiles; HIL was not run and no hardware/RF/radio port was touched.
- Documentation: `python3 tools/check_doc_links.py` reports 200 files and zero broken links. The existing translation backlog remains (global i18n gate is not green); this batch adds no new untranslated key. `tools/boards.py docs --check` was already failing on the pre-existing fork drift; no generated matrix bulk rewrite was included.
- Evidence for this batch is in [build_current_verify2.log](../.scratch/build_current_verify2.log) and the host-test logs under `/tmp/current_host_build*.log`. Temporary worktree/snapshot directories were removed.
