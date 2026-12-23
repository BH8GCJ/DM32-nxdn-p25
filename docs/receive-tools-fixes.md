<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright (c) 2026 The RadioFoundry Authors -->
<!-- Copyright (c) 2026 lyra XE1POC (changes) -->

# Receive-tool usability fixes

The [receive-tools patch](../integration/current/receive-tools-usability.patch) is applied by the
[build preparation tool](../tools/build_current.py) after the two Tier 0 upstream batches.
It preserves the existing license and copyright notices. No stock image, codec or hardware dump is included.

## Paging receive form

- Five numbered rows: Frequency, Custom freq, ID, Body and Pages. Receiver diagnostics remain in the receiver API, not the normal form.
- Channel uses an FM channel's RX frequency. Custom uses its entered frequency independently of the selected channel mode and does not change the saved channel.
- Custom freq uses the shared MHz digits editor. Back removes a digit or closes an empty editor; OK validates and stores. Custom frequency lasts until restart.
- Dedicated AM, broadcast and narrow-FM-only receive paths are refused because they do not supply the required baseband tap.
- Changing frequency or source releases the old tap, restores the channel and acquires the new receive setup. Failed tune/start restores the channel too.
- Back outside the editor or going Home stops listening. OK edits fields; it no longer exits the receive form.
- Read-only results remain focusable so small displays can scroll to them. Long body values are shortened without overwriting their row labels.

## Frequency Scan

- The Analog filter no longer starts digital decoders.
- All modes can explicitly skip strong unidentified RF with Skip unknown = On. It defaults to Off to retain the old stop-on-unidentified behavior.
- Digital-only rejects analog matches and does not hold unidentified RF.
- This is a stepped, RSSI-gated receiver, not a frequency counter. The changes do not establish that nearby false hits, image responses or front-end overload are gone. RF validation on the owner's radio is still required.

## Verification

| Check | Result |
|---|---|
| radioCoreTestMonitor | 7,096 checks passed |
| radioCoreTest | 6,975 checks passed |
| radioCoreTestP25 | 7,387 checks passed |
| pocsagRxTest | Passed, zero failures |
| uiFlowTestPocsagTx | 3,402 flows passed, including crawl/lifecycle checks |
| uiFlowTestPocsagRxOnly | 3,342 flows passed, including crawl/lifecycle checks |
| gfxTest / gfxTestZh | Passed, including value-preview label preservation |
| uiSignalToolsTest | Frequency Scan and Morse flows passed |
| UI gallery | Regenerated 147 scenes at five display classes; only the five new paging-receive PNGs are packaged |
| Documentation links | 199 files checked, zero broken links |
| Patch application | Forward check against the previous prepared tree and reverse check against the edited tree passed |
| Build-tree guard unit test | Passed |
| DM32 full build and stack check | Passed; 848,964-byte image, FLASH 94.21%, RAM 92.41% |
| Receive-tool switches off | DMR/FM build and stack check passed with POCSAG, POCSAG_TX, MONITOR_SCAN and CW off; temporary build removed |

The full build used C-SKY GCC 14.3.0. No compiler warnings were emitted in either firmware build.
The build before the source commit carries the previous repository version, `4d43a3b4`; it is a verification artifact, not a release tag.

The following checks remain red on the previous prepared baseline too:

- Translation completeness: existing untranslated strings in Spanish, French, Italian and Simplified Chinese. The new receive-tool strings are translated in all five fork catalogs, including Traditional Chinese.
- Generic-name lint: existing DM32-specific names in shared source and documentation.

Full CI was not claimed. No radio, debug link, SDR or RF service was accessed, and nothing was transmitted.

## Reproduce the full verification build

From the fork root, with an already prepared tree:

```sh
python3 tools/build_current.py --no-prepare --cross ../../toolchain/bin/csky-elf- --jobs 4
```

The relative compiler prefix avoids the existing Makefile's handling of spaces in an absolute compiler path.
Do not prepare over an edited tree: normal preparation resets its target before applying patches.
