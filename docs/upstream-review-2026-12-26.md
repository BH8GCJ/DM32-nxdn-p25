<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright (c) 2026 The RadioFoundry Authors -->

# DM32 author follow-up review — December 26, 2026

## Snapshot and counts

The owner authorized inspection of the GPL fork and selective integration, retaining all original licenses and attribution. This is not a clean-room import into another project. No radio, RF, firmware upload, release, public workflow dispatch, push, or cryptanalytic work was performed.

- Local repository at assignment: `2b4132903`.
- Author: [donttellmeimcute/DM32-nxdn-p25](https://github.com/donttellmeimcute/DM32-nxdn-p25).
- `git ls-remote` and a fresh filtered fetch on December 26 both returned main **`ddd4f2f6bcc96251f9ed74bbfa0faf8b0ad608f3`**. The fetched ref is `refs/review/author-main-20261226` in the independent metadata repository. No existing remote branch was changed.
- Relative to the previously **reviewed** `4b267dda8526a87a931e326cc546750cdaf754fd`: **5 new commits**. One supplies the selected UI fix, one affects an absent TETRA/TMO implementation, and three change language-build/release workflows.
- Relative to the author tip recorded in the [December 23 integration review](upstream-scan-wiresx-2026-12-23.md), `23534c34a92389990012cbd8df6991c7fa040cd0`: **19 commits**, including the **14** already within the previously reviewed range and the **5** new commits above. Ordinary and first-parent counts are both 19 for this range.

**Neither 4b267dda nor 23534c34 is a claim that the entire author branch was merged.** The actual local image is RadioFoundry pin `e89121e97a314f0ddd0475f848713ba10710d7db` plus the selected chain in [build_current.py](../tools/build_current.py). The [December 25 report](upstream-review-2026-12-25.md) primarily records RadioFoundry integration, not a complete merge of the author's December 24 bundle. There is therefore no honest single author commit that represents the whole local prepared tree. Counts of commits seen must not be reported as counts of missing fixes.

The isolated prepared source copy was initialized and committed as local test baseline `3a9b21a` before editing. The main prepared build and final-image directories were not edited by this review.

## Five newly observed commits

| Author commit | Content | Local disposition |
|---|---|---|
| [030a8ff9](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/030a8ff9b1c5063183c188a2e80cdf93c60d9084) | Large DMR caller wrapping; optional speaker-only startup sequences (#623, #624) | **Selectively ported caller layout only.** Local normal reception already wraps full database records; the missing change is honoring Large text before shrinking to the medium font and giving that text the optional frequency row's space. Startup sequences are a separate new feature involving codeplug settings, CPS, UI startup and radio audio; not imported. |
| [7b872bbf](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/7b872bbf57ae1758d4d7428fba32ac4bd0856bc3) | Reacquire timing and carrier offset on TMO memory changes (#625) | **Not applicable to this prepared configuration.** There is no local TETRA implementation to patch. No TETRA stack or disabled protocol implementation was introduced. |
| [74fc9745](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/74fc97456ddbdb77ad55d3a43afae52195bd3e5b) | Language-pack build labels and public-flasher notification after upload | **Skipped.** Author publishing automation is not a local runtime fix and must not dispatch the public flasher. |
| [93ac081b](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/93ac081ba4318c9f508cea5a0edb734d54c77c02) | Branch verification without upload or flasher dispatch | **Skipped.** Same author-specific workflow; no need to add a foreign release pipeline. |
| [ddd4f2f6](https://github.com/donttellmeimcute/DM32-nxdn-p25/commit/ddd4f2f6bcc96251f9ed74bbfa0faf8b0ad608f3) | Select the language builder with matching UI stack/heap reservations for extended fonts | **Skipped as a workflow change.** It modifies only the author's language workflow builder selection. Local stack/heap limits must be measured with the local patch chain; no upstream reservation was copied blindly. |

Thus **1 of the 5 commits is partially incorporated**, **1 is inapplicable**, and **3 are deliberately not imported publishing/build automation**. This does not claim every hunk of 030a8ff9 is present.

## Earlier reviewed range: actual selective coverage

The following 14 commits are older than the five-commit increment. This bounded inventory prevents treating the previous reviewed tip as a full integration. “Present” below identifies selected local runtime work, not a whole-commit merge. No attempt was made to fill every historical feature gap.

| Commit | Evidence and treatment |
|---|---|
| `3772f937` | FM quick-squelch save/discard and Factory Classic YSF zone position are already carried by [ui-misc.patch](../integration/current/ui-misc.patch) and [ui-home.patch](../integration/current/ui-home.patch). Do not duplicate them. |
| `859d9bb8` | TETRA source restoration/memory separation/search-range bundle. TETRA is absent locally; not imported. The existing extended-RX implementation is not evidence that this TETRA commit was merged. |
| `8aa81b5d` | Capacity Plus registration display. No local Capacity Plus implementation; skipped. |
| `62e6c185` | Selected POCSAG rate/accepted-page alert and APRS settings-lifetime work are present in [pocsag-aprs.patch](../integration/current/pocsag-aprs.patch). Experimental data-RX changes in the same author commit are not claimed integrated. |
| `6f3bd77c` | Combined FM AFC and dual-watch meter work has not been imported as that batch. Board/RF timing and dual-watch changes require their own tests and budget review; not a prerequisite for caller wrapping. |
| `5cf6231f` | Mixed group-destination, RX-frequency and broadcast RDS bundle is not claimed merged. Existing local per-mode screens do not prove all these author hunks are present. Kept out of the narrow caller change. |
| `891ebe0f` | Applicable AUTO alert reception and protocol-specific mapping safeguards were selected in [auto-dtmf.patch](../integration/current/auto-dtmf.patch). TETRA-specific work in that author commit is not included. |
| `f4027ff2` | Multi-receiver/arithmetic feature bundle is not claimed merged. The local iMet path predates a complete integration of this bundle. AIS, data-RX, TETRA and arithmetic changes were not added as caller dependencies. |
| `dfd82db1` | Applicable NXDN played-call LED policy and existing iMet shortcut adaptation are present in [ui-nxdn.patch](../integration/current/ui-nxdn.patch) and [ui-imet.patch](../integration/current/ui-imet.patch). No extra Signal Tools stack was added. |
| `2c74a685` | AIS-header staging applies to the author's AIS/profile preparation path, absent here. Skipped. |
| `e074a13c` | Optional receive logging, satellite/DW explanatory behavior and a meter-test guard are not claimed merged. Do not enable diagnostic logging or a satellite feature to obtain a caller fix. |
| `0ec001cf` | Applicable bulk zone editing and overlapping DTMF queuing are already selected through [zone-bulk.patch](../integration/current/zone-bulk.patch) and [auto-dtmf.patch](../integration/current/auto-dtmf.patch). Catalogs remain owned by the local translation integration. |
| `849bdde0` | CPS-session persistence and glyph/catalog follow-ups are not claimed as a complete merged commit. This review did not modify the CPS key/session implementation or replace the persistent language catalogs. |
| `4b267dda` | Large mixed frequency-copy/RTC/digital-mode/profile bundle is **not fully integrated**. There is no local `freq_copy` source. The local independent RTC and YSF work must not be represented as coverage of every hunk of this author bundle. A future frequency-copy feature would need explicit scope, resources and regression tests. |

## Delivered selective patch

[author-followups-20261226.patch](../integration/current/author-followups-20261226.patch) contains five source/documentation files, **54 additions and 6 deletions**. SHA256:

`c311f65a56680142284f60179cdb0c99b71c68f608bd567536412a61e42abe00`

The four layout changes preserve normal-text behavior while enabling the large font as the first wrapping candidate under Large text. A medium-font single line no longer wins automatically when the large font could wrap. The receive-frequency row gives way only under Large text. Existing metadata, signal, available-height fallback and first-line padlock reservation remain in place. There are **no new translation keys, font assets, stack/heap reservations, codeplug keys, startup tones, protocol engines or publishing actions** in this patch. Existing MIT/SPDX/copyright notices were retained.

The patch also adds the simulator gallery entry `home_dmr_big_caller` and focused `--dmr-caller` regression mode. The native 240×320 [gallery image](../integration/followups-gallery/docs/ux/screens/240x320/home_dmr_big_caller.png) was rendered directly with `--scale 1`, not downscaled from the 2× preview. It is 4,087 bytes, SHA256 `6056655e3dd99799d531864fb41e59335418782221b6224f717867e36d6e76bf`. Visual inspection confirms that the callsign, name, city and country are complete and that the metadata/signal do not overlap them.

The integrating lead owns builder registration, fresh reconstruction and firmware/resource validation. No firmware-size or hardware-validation result is asserted by this source-only review.

## Verification and limitations

- Focused `--dmr-caller`: **8 scenarios × 3 builds = 24 passing scenarios**, using normal, Classic Rooms and NoColor host executables. Covers 240×320, inset portrait, 160×120 inset and 128×64; Large text on/off; complete database text; metadata; font height; optional frequency row; and layout overlap/clipping checks.
- Rollback check: compiling the same tests against the unchanged baseline renderer fails exactly the two portrait Large-text cases, which render the caller at **24 px instead of the required 32 px**. Restoring the patch passes. This distinguishes an actual regression test from a test that merely replays a screenshot.
- Full normal UI suite: **3,646 flows passed**. Full Classic Rooms suite: **3,698 flows passed**.
- Full NoColor suite is **not green**: it segfaults in the existing Signal Tools shortcut flow. The unchanged baseline reproduces the same `SIGSEGV` (`-11`). GDB locates `ui_push`, `ui_app.c:205`, dereferencing `ui_scr[scr]` for screen 74 after `vfokey quick ctx ... expect:screen=signal-tools ...`. This is outside the caller fix. The NoColor build also emits the baseline `signal_tools_screen defined but not used` warning. No warning-free or full-NoColor-success claim is made.
- Documentation link checking in the isolated source copy reports 199 files and three references to its omitted `codecs/README.md`. No codec was fetched or added to silence that copy-layout issue. The changed documentation introduces no new link. The integrating lead should run the link check on a complete reconstructed tree.
- `git diff --check` and reverse-application checks pass. The committed baseline renderer was restored after rollback verification; the frozen patch is the tested final change.
- No full host/CI, firmware resource budget, radio, serial port, flash, RF, remote push or release validation is claimed here.
