<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright (c) 2026 The RadioFoundry Authors -->

# APRS UTF-8 message fix — 2026-12-27

## Scope and status

Fix developed on top of commit `553f5e9b4c51243b1e057af0b7f15addf7be002b`.
The local verification recorded below preceded publication; it involved no radio access or RF transmission.
Publication was subsequently authorized: commit the fix, pass cloud CI, and update both flashers from the matching
cloud release assets. Local firmware images are build checks, not replacement release assets for either flasher.
Release titles and change notes are derived from the fix commit rather than a static list of older features.

The reported receiver was a VGC N76. The sender's Chinese preset `马上到` arrived as `ec-a,?a?o{98`.
The message number `{98` is part of the acknowledgment protocol, not evidence of text corruption.

## Root cause and paired fix

1. The message UI applied the Latin-1 `font_fold` table to each UTF-8 byte. This reproduced the reported
   `马上到` → `ec-a,?a?o` conversion exactly, before transmission.
2. The send API separately refused all bytes above ASCII. Removing only the UI conversion would therefore
   change corruption into a send failure.

Both layers now share `aprs_text_utf8_valid` in `core/aprs/aprs_text.c`. The UI preserves valid UTF-8, including
Chinese entered while the UI language is English. Non-CJK UI text that is not UTF-8 retains the existing Latin-1
accent-folding fallback. The send API accepts valid UTF-8 and rejects malformed, truncated, overlong, surrogate,
out-of-range, ASCII-control and C1-control sequences.

The existing 67-byte body limit, position-suffix budget, reserved-punctuation replacement, queue replacement,
message numbers, ACKs and retries are unchanged. The limit counts encoded bytes, not displayed characters.
This change does not repair the separate codeplug position-comment 24-byte-write/23-byte-read boundary issue.
It also does not establish that every receiving radio understands UTF-8; owner testing on the N76 is still required.

## Persistent integration

- `integration/current/aprs-message-utf8.patch` contains the source, host tests, target registration and shared/user docs.
- `tools/build_current.py` applies it after `aprs-ui-submenus.patch`, before the author follow-ups and catalog sync.
- `.github/workflows/firmware.yml` builds and runs `uiFlowTestZh` alongside the existing UI and APRS tests.
- `tests/test_build_current.py` guards the patch order, single application and CI registration.

The validator was initially inline in the shared header. That duplicated code in the UI and radio API and made
an already packed CI profile exceed its codec-slot ceiling by 52 bytes. It is now one out-of-line implementation;
no feature was removed or disabled to make the fix fit.

## Verification

| Check | Result |
|---|---|
| Before-fix Chinese UI preset | Failed on all four tested geometries with exactly `ec-a,?a?o` |
| Before-fix radio API | Refused Chinese, UTF-8 boundary and multibyte-position cases |
| `aprsRadioTest` | 868 checks passed |
| `aprsRadioMdcTest` | 941 checks passed |
| `aprsTest` | Passed, including 50,000 frame fuzz inputs and NMEA fuzz/metamorphic checks |
| `uiFlowTestZh` | 3,638 flows plus geometry/crawl checks passed |
| `uiFlowTestDstar 'APRS'` | 283 flows plus common checks passed |
| APRS disabled, validator object omitted | Linked successfully; two isolated DMR canned-message flows passed |
| Builder guards, release-note guards and receive-tool translations | 8 + 3 Python tests passed |
| Documentation links | 200 files, no broken links |
| Translation consistency | 1,528 strings, four catalogs passed with the existing `--allow-pending` policy |
| Fresh source reconstruction | Full patch chain reproduced all ten scoped files byte-for-byte; strict reverse patch check passed |

The radio harness covers exact Chinese body framing, a retry with identical bytes, ACK cancellation, malformed
UTF-8, 67/68-byte limits, incomplete final characters, two-/three-/four-byte sequences, no-ACK messages and a
position suffix. It also checks that a 47-byte mixed body plus a 20-byte position fits and the next byte is refused.
The UI tests exercise a Chinese preset, pinyin entry in English, and a Spanish preset with a Latin-1 accent.
The UI service stub is not the radio engine; both test layers are required.

### Firmware checks

Local diagnostic version: `553f5e9b-u8` (not a published release).

| Configuration | Image bytes | Result |
|---|---:|---|
| Full release feature configuration | 863,288 | Build and all task/IRQ stack checks passed |
| CI D-STAR transmit-EQ-disabled profile | 901,008 | Build and all task/IRQ stack checks passed; 112 bytes before the codec slot |

Final builds emitted no compiler warnings. The long initial diagnostic version string caused a version-field
`strncpy` warning; shortening the diagnostic tag removed it without changing firmware source behavior.
The release configuration's least stack margin is UI: 84 bytes after the checker's overhead and safety margin.

The later owner-requested local test image uses all six digital modes, with satellite TLE disabled. It is
863,292 bytes with the unmodified eight-character base-version label, not the diagnostic `-u8` label above.
Its source, feature flags, output bytes and SHA-256 were checked separately. Neither local size is a claim about
the final cloud-built release: use that release's manifests and checksums for deployment.

## Existing unrelated test issues

- The full `uiFlowTestNoColor` target crashes in `Signal Tools: iMet sonde`, before the APRS message cases.
  Rebuilding with the original pre-fix UI source reproduced the same crash. `CONFIG_GPS=0` removes the Signal Tools
  screen registration because it is incorrectly nested inside `CONFIG_GPS_SKY`, while an APRS-RX entry remains
  reachable. This pre-existing guard defect was diagnosed but not changed in this task. Its APRS-filtered run passed.
- The general UI test executable has unconditional APRS station checks even when APRS is disabled. Its normal
  filtered runner still invokes those common checks. The APRS-off linkage/DMR-message check therefore used an
  isolated host main that calls only the two DMR canned-message flows, without linking the validator object.
- Strict translation checking without `--allow-pending` still reports the existing untranslated catalog entries;
  this change adds no translation keys or strings.

## Local evidence

Workspace-relative evidence outside the fork's tracked source:

- `.scratch/aprs-utf8-red-ui2.log`: exact original corruption in the real menu path.
- `.scratch/aprs-utf8-red-radio.log`: original API refusal.
- `.scratch/aprs-utf8-final2-host-tests.log`: final radio, formatter and UI passes.
- `.scratch/aprs-utf8-aprs-off-final.log`: APRS-off linkage and isolated DMR-message passes.
- `.scratch/aprs-utf8-firmware-final.log`, `.scratch/aprs-utf8-no-eq-build2.log`: firmware size and stack results.
- `.scratch/aprs-utf8-reconstruct-final.log`: fresh patch-chain reconstruction and scoped file hashes.

Before publishing, commit and push the reviewed changes, let cloud CI produce the release assets, then update
pages and the LAN flasher only with separately authorized release assets. Do not deploy the local diagnostic image.
