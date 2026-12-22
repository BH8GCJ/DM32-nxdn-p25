# DM32-nxdn-p25 — NXDN-P25-DM32 multimode firmware for the Baofeng DM-32UV

**English** · [中文](README.zh.md)

This repository is a fork of [donttellmeimcute/DM32-nxdn-p25](https://github.com/donttellmeimcute/DM32-nxdn-p25), originally by **lyra XE1POC**. It keeps the upstream firmware and adds the changes described below.

Open firmware for the **Baofeng DM-32UV** with **DMR, P25, NXDN48, NXDN96, M17, YSF and D-STAR**.
The VFO receives **commercial FM** above 88 MHz and below 108 MHz. To listen to **105.7 MHz**,
type **1 0 5 7** and press **OK**. It works with **RX past bands** disabled. AM reception starts at 108 MHz.
From **66 to 88 MHz** inclusive, analog FM with 12.5 or 25 kHz bandwidth can be received in the VFO and in stored channels. Its sensitivity still needs testing on the DM-32UV. Since November 17, 2026 it builds on
current [RadioFoundry](https://github.com/RadioFoundry/RadioFoundry) (commit `e89121e9`), which already includes P25 and NXDN, plus
this branch's changes in [`integration/current/base.patch`](integration/current/base.patch). It derives from
[Open25-DM32](https://github.com/tylerwatt12/Open25-DM32) (tylerwatt12). Upstream maintained by **lyra XE1POC**.

> Experimental firmware. Use it at your own risk, only on frequencies you are licensed to use, and keep a backup of your radio.
>
> **About AES-256:** only for commercial / Part 90 systems authorized to encrypt. Do not use it on amateur bands: the amateur service is clear, even with a license.

## Current release changes

The standard and satellite packages now include Frequency Scan, Morse and POCSAG TX.
Separate experimental packages are no longer published. The existing binary names,
`rfoundry-release/1` manifests and `SHA256SUMS` format are unchanged.
The satellite package still omits M17 and D-STAR to leave room for tracking.
See the [integration and validation summary](docs/release-2026-12-22.md).

## Digital mode support

| Mode | Available in the official build |
|---|---|
| DMR | Tier II conventional and Tier III trunked, RX and TX |
| P25 | Phase 1 conventional and trunked, RX and TX |
| NXDN48 | 4,800 bit/s, 6.25 kHz channel, conventional and Type-C trunked |
| NXDN96 | 9,600 bit/s, 12.5 kHz channel, conventional and Type-C trunked |
| M17 | Codec 2 voice, CAN and destination selection. Experimental |
| YSF | System Fusion V/D-1, DN and VW |
| D-STAR | DV simplex in the VFO and in memories. Saving verified in software; RF tests pending |

## CHIRP programming

The community shares a beta driver for [PocketCHIRP](https://pocketchirp.com)
and [desktop CHIRP](https://chirpmyradio.com).

- **Latest driver (29 November 2026):** [`pc_dm32uv_multimode.py`](https://github.com/user-attachments/files/35578823/pc_dm32uv_multimode.py), posted by @mjwgeek in [issue #152](https://github.com/donttellmeimcute/DM32-nxdn-p25/issues/152). The PocketCHIRP update is pending from its author.
- **Previous version:** [driver with the name fix](https://github.com/donttellmeimcute/DM32-nxdn-p25/issues/116#issuecomment-7207860534), prepared with firmware `8ec4a85d`.

In desktop CHIRP, enable Developer Mode (Help → Developer Mode) and load the Python file with File → Load Module. Look for the **PC-DM-32UV Multimode** model. The updated driver is an external contribution and has not yet been validated in this repository with the current firmware. Keep a codeplug backup and test reading first, before writing to the radio.

## Satellite tracking

Choose the **Satellite tracking** firmware (`rfoundry-dm32-satellite-…` in Releases, or tick **Satellite** in a custom build). It adds pass prediction and
Doppler tuning on FM. This variant frees RAM by omitting M17 and D-STAR. Install TLEs with the
[RadioFoundry client](https://github.com/RadioFoundry/RadioFoundry/blob/e51c5e81cdfc8af8c03f47c6c974d6fe14153e40/docs/user/18-satellite.md)
and open **Tools → Satellite**. The calculation uses the GPS position and UTC time, or a fixed position and a valid
time reference.

## RSSI graph

Open **Menu → Tools → RSSI Graph** to see the dBm strength of the tuned frequency,
even with the squelch closed. **Up/Down** changes the window between 2, 5, 10, 20 and 30 seconds.
**OK** toggles between a fixed scale (−150 to −30 dBm) and automatic. The fixed scale keeps the reference
when rotating a directional antenna. Gaps mean a receiver reading was missed.

## Monitor Scan and experimental Morse

Monitor Scan sweeps a VHF/UHF grid, uses RSSI to decide
when to try the decoders, and keeps the radio receive-only.
You can stop on a result, listen to it and save the frequency
as an RX Only channel. From the VFO, open the quick menu and press **#** to
open **Signals → Nearby Scan**. Select **Digital** to search DMR, NXDN, YSF
and the other digital modes enabled in the build.

The Morse tool decodes FM audio tones or pulses from the RF envelope and lets you
practice on the speaker with text, CQ, your callsign and 73. Frequency Scan and
Morse are enabled by default in the standard profiles; **Custom Modes** can omit
either tool. POCSAG TX is also enabled when a P25, NXDN or YSF air-interface
provider is included. Hardware validation remains pending for the new paging path.
See [configuration, validation and RF limits](docs/monitor-scan-cw.md).

## Status (November 24, 2026)

The latest installable release is in [Releases](../../releases); download the image from there. Host tests do not replace an acoustic or RF measurement.

| Feature | Status |
|---|---|
| Base | RadioFoundry `e89121e9`, installed and booting on the author's radio, plus `integration/current/base.patch`. Includes the P25/NXDN TX deviation measured on the HR_C7000 (RadioFoundry #644) |
| Quick digital selectors | In the **Quick Menu**, **Code** edits NAC/RAN/DG-ID; **TG** enters the P25/NXDN group and **Dest** edits the YSF destination. These are temporary changes until the channel is saved |
| Zone scan | **Tools › Zone Scan Speed** adjusts the dwell on idle channels down to 25 ms; digital signal acquisition time and call hang are not shortened |
| P25/VW voice level | IMBE encoder PCM input calibrated to ×4 (12 dB) with saturation, no overflow; host gain and limit test. Acoustic on-air comparison pending |
| Dual watch | The third DMR row selects a representation that keeps the full color code beside the PTT indicator; port of RadioFoundry #856 and its follow-up, with `uiSim --layout` at 0 issues |
| DMon in NXDN dual watch | Each channel keeps its own digital monitor when toggling; Monitor press and release act on the selected slot even if the dwell changes to the other, and changing channel/VFO clears the latch. Host regression with two NXDN96 channels, 500 toggles and a B→A jump between press/release. The noise from [#65](../../issues/65) still needs acoustic testing on the radio |
| YSF | V/D-1, DN and VW, DG-ID, Group/CQ destination and callsign metadata. RX selects AMBE or IMBE according to the received `DT`, even if TX is configured in another mode, and restores the TX path at the end; host cross-regression with PCM frames and PTT. Confirmation with Pi-Star/radio still pending in [#64](../../issues/64) |
| ARC4 DMR | Motorola Enhanced Privacy (ALG `0x21`, 5-byte key) on TX/RX and late entry. Host tests and [a user's interoperability report](../../issues/28#issuecomment-7068964195) |
| NXDN96 on the air | DSD+ syncs and decodes NXDN96 calls from this firmware (18 Nov, 13:45: TG 91, RID 321, RAN 22, voice frames flowing) |
| NXDN48/NXDN96 trunked (Type-C) | **New** (`nxdn-trunking.patch`). An NXDN channel with *Trunked* (or the NXDN VFO) camps on the control channel (its RX frequency), decodes the CAC and follows the `VCALL_ASSGN` grants for its group, all-calls and its unit ID (or all groups). **With TX**: it registers (`REG_REQ`) and on PTT requests a voice channel (`VCALL_REQ`, Long CAC on the channel's TX frequency); when assigned it transmits on RTCH at the voice channel's entry frequency. Frequencies from DFA (`SITE_INFO`, OFN/IFN) or from a linear plan base + number × spacing. **Radio**: *Trunked* row (Off/Group/All groups) in the channel editor and 9 *Trunk* tile in the NXDN VFO quick menu (`?` without registration, `*` on a voice channel). **Web CPS**: Trunked, All groups, plan base and spacing. Host tests (CAC and Long CAC, registration, request, queue, reject, grant, UI flows). CAC encoding identical to DSD-FME; Long CAC and messages per SDRTrunk. **Not tested against a real NEXEDGE/Type-C site**: use it only on an authorized system. Details in `docs/spec/nxdn-trunking.md` of the patch |
| NXDN TX | The KN4SWB service monitor measured FSK error 19.3% and symbol deviation 993 Hz (nominal 1050 Hz) at 441.1125 MHz. **All-call ported:** a channel without a talkgroup now transmits an all-call destination (`e6c105f`, `fix_dst()` in the NXDN engine, with host test). **40 Hz not portable:** the candidate fix (`d30230a`, `.flat_tx_hpf_hz = 40` in the old series' flat audio tap) has no equivalent in this build — NXDN TX goes through the HR_C7000's native 4FSK engine and the TX RAM carries symbols, not audio, so there is no high-pass to pre-compensate (`3e83541`, documented in `docs/spec/nxdn.md`). Gain and deviation are untouched. KN4SWB re-measurement pending |
| Mode per channel | **Mode** row on each channel with FM, AM, DMR, P25, NXDN 4800, NXDN 9600, YSF, M17 and D-STAR. |
| AM | Its own AM channel type, RX only, on any frequency the receiver tunes (e.g. airband) |
| Extended receive | Enabled by default. RX only outside the TX bands |
| Digital monitor (DMon) | In P25 and NXDN: hear calls from any group, NAC or RAN on the channel. The popup follows the state published by the radio; `uiFlowTest` exercises the real radio→UI order |
| AES-256 DMR | Motorola format (FID `0x10`, ALG `0x25`, key ID 1–255). Compatible in both directions with the stock DM-32UV in group calls, simplex and through a repeater, according to the [on-air tests of `01da5d26`](https://github.com/donttellmeimcute/DM32-nxdn-p25/issues/40#issuecomment-7021512953) |
| AES-256 P25 | TIA-102.AAAD-A format (ALGID `0x84`, 16-bit KID). The keystream matches OP25's for a reference key and MI. **Not tested against a Motorola or another brand** |
| AES-256 NXDN | NXDN TS 1-D standard format (cipher 3, KID 0-63, VCALL_IV). Bit-for-bit match with the standard's 32 test vectors. Late entry: decrypts from the next session (up to 1.3 s). **Not tested against Icom or Kenwood** |
| DMR Tier III | Mobile station, enabled by default (`CONFIG_DMR_TRUNK`, `CONFIG_DMR_TRUNK_TX`): control channel, registration, group and private calls, short data (RadioFoundry). Not tested on a real system |
| P25 trunked | Phase 1, enabled by default (`CONFIG_P25_TRUNK`): control channel, call following and **trunked TX** (registration, affiliation, voice channel request on PTT) when the channel allows TX, has a unit ID and TG, and the system is not *listen-only* (RadioFoundry). Not tested on a real system |
| Motorola-style talk permit tones | DMR: the MOTOTRBO chirp (four quick notes). P25 and NXDN: the ASTRO 25 permit (three 910 Hz beeps) before transmitting. They are turned off in Settings › Sound › Talk permit tone. The first DMR PTT after NXDN, FM or P25 is no longer silent: voice resumes on its first block on the speaker path the permit tone left on (fix 0043 had been lost when changing base; `3f1c173`, covered by `ambeVoiceTest` on host). Hotspot wake-up and on-air confirmation remain open in [#62](../../issues/62); **on-air confirmation of that first PTT pending** |
| APRS, GPS, hotspot | KISS TNC uses the programming cable at 115200 baud with **Tools → APRS → KISS on USB**. To receive AX.25, tune FM to the configured APRS frequency. AFSK TX separates the analog microphone from the tones and RX releases the audio before leaving the APRS channel. Validated in software. The physical test of this build is pending. |

## Base change: what is lost and what to do

The previous version (`ce281744`) was a series of patches on an older RadioFoundry. This one replaces it. The following are lost for now:

| Before | Now |
|---|---|
| Four AES keys in EEPROM (`0x7C00`) and the per-channel key in byte `0x32` | Keys go in the codeplug keyring (web CPS, Radio tab). **Reload your keys** after updating and check the channels that used AES |
| P25 Phase 2 (TDMA) | Not present. (P25 trunked TX returned with the current base: see the status table) |
| AES-256 on DMR per channel (byte `0x32`) | Per-channel selection in the editor and on the radio. **Radio default** uses the global privacy setting |
| Pink theme, free-text DMR messages | The pink theme returned as the Kawaii layer (`CONFIG_UI_KAWAII`, `7c972f0`): light pink theme across the UI and a boot image. The old series' free-text DMR messages are still out; what this base brings is RadioFoundry DMR SMS/TMS |

On the author's radio, updating from the previous version preserved channels and calibration. Always keep the backup
the flasher offers. The previous patch series remains in `integration/radiofoundry/` and `docs/` as history; it no longer builds.

## Hotspots, repeaters and other radios

The **TX** NAC/RAN must match the other device; Pi-Star uses NAC 293 and RAN 1. NXDN 4800 is Icom's "VN"
(6.25 kHz). If the hotspot needs an offset of hundreds of Hz, correct the radio in **Settings › Advanced › Freq adjust**.

The radio also works as an M17 hotspot for an MMDVMHost with M17 and M17Gateway: the host encodes the frames and
the radio only transmits them and returns what it receives. A DM-32UV with a broken power switch or no speaker
makes a dedicated DMR or M17 hotspot: see [docs/radio-as-hotspot.md](docs/radio-as-hotspot.md) (bridge the
**BAT** and **SW** pads on the main board).
To change the group without editing the codeplug, open **Quick Menu › TG** on the P25 or NXDN channel and enter the ID with the keypad or arrows; in YSF, **Quick Menu › Dest** edits the destination callsign. **Quick Menu › Code** changes NAC, RAN or DG-ID depending on the mode. These values are temporary; use **Save channel** if you want to keep them.

### WIRES-X from the DM-32UV

On a YSF channel or in the VFO, open **Quick menu › 9 WX**. **Find node** asks which node answers and shows the
linked room. To change it, select **Connect by ID**, type the five digits and press **OK**. **Disconnect** asks to
close the link. Wait for the node to confirm before talking with PTT.

For a WPSD or Pi-Star hotspot running YSFGateway, use the hotspot frequencies, the radio's YSF callsign and the
deviation and DG-ID settings the hotspot expects. For a conventional gateway, try **YSF Wide** and **DG-ID 00**.
To link a Yaesu network repeater the local node has to offer WIRES-X over the air. Look the five-digit ID up in the
gateway or network list you use. This implementation covers detection, direct connection and disconnection; on-air
interoperability is still to be tested with a physical radio.

### DMR AES-256 with stock firmware

1. In the Baofeng CPS, open **Digital Encrypt Systems** and note the 32-byte **AES256** key and its number in the **Encryption ID** column. Use the full 64 hexadecimal characters from the key editor. The grid may hide the first eight.
2. In the web CPS, open **Radio → AES-256 Keys**, enter the same value for **DMR** with that **key ID**, and select it on each channel that uses it. For example, a key in row **No. 1** with **Encryption ID 4** must be entered as **ID 4**.
3. Save the codeplug and test a call in each direction with the same group, CC and slot. For this procedure both radios must use AES-256. For AES-128, select the **DMR AES-128** type and a 32-hex-digit key on both radios ([#47](../../issues/47)). **ARC4** uses a 5-byte Motorola DMR key ([#28](../../issues/28)).

The stock backup importer requires reloading and assigning keys manually. The location of **Encryption ID** in the `.data` file is still to be confirmed. [Interoperability report and backup format](../../issues/42)

In DMR, AES protects voice. SMS/TMS and LRRP data are transmitted in the clear. Source and destination IDs, including the talkgroup, and the position sent as GPS Info remain visible in the signaling. [Packet data encryption tracking](../../issues/70).

## Install

**Select one AES-256 key per channel.** Load the keys in **Radio → AES-256 Keys** of the
web CPS. Open a DMR, P25 or NXDN conventional channel and select the ID in its AES-256 field.
You can also choose it with the arrows in **Channels → Edit channel → AES-256 key** on the DM32
and hold **OK** to save. Each mode shows the IDs from its own keyring. DMR allows **Radio
default**, which uses the global privacy setting. P25 and NXDN allow **Off**.

1. Use the **web flasher**: <https://bh8gcj.github.io/DM32-nxdn-p25/flasher/> (desktop Chrome/Edge, or a recent Firefox with Web Serial over HTTPS), or download the codec-free `.bin` image from the latest [release](../../releases). For a newer CI build, download the `.bin` from the latest release.
2. Put the radio in update mode: power it off, hold **PTT + SK1** while turning it on (green LED).
3. The flasher makes a backup, takes the AMBE codec from your own radio (or from the factory firmware file you choose) and installs it together with the firmware.

**About AMBE:** the AMBE+2 codec (DMR and NXDN voice) belongs to DVSI and Baofeng. **It is not distributed here**: neither the release nor the repository contains it. It only passes between your radio, your files and your browser. Without it, FM, AM and P25 (free IMBE) work; DMR and NXDN need the codec from your radio.

If you need the original file, Baofeng offers the [official DM-32UV v1.01.048 firmware (ZIP)](https://baofeng.s3.amazonaws.com/Baofeng_DM-32UV_Firmware_v1.01.048.zip), linked from its [downloads page](https://www.baofengradio.com/pages/download). The flasher recognizes that ZIP in the stock firmware selector. There is no separate AMBE download hosted in this project. The [DVSI public license, section 2.3](https://www.dvsinc.com/papers/DVSI%20End%20User%20Product%20Liceanse%20Agreement.pdf), requires written consent to distribute its software to third parties; we do not have that permission.

## Experimental D-STAR DV

Select **D-STAR** in **Channels → Edit channel → Mode** and hold **OK** to save.
In the VFO it can be selected in **Quick Menu → Mode**. In the [web CPS](https://bh8gcj.github.io/DM32-nxdn-p25/flasher/codeplug/),
open a channel, choose **D-STAR** in **Mode** and write the codeplug. For NXDN, the editor's **Speed** option lets you
choose 4800 or 9600 bit/s.

Set your callsign in **Settings → My radio → Radio name**. For an external hotspot,
set `RPT1` and `RPT2` on the D-STAR channel in the CPS. For simplex, put the same frequency in RX and TX.
See [how to configure D-STAR and test the echo](docs/dstar-experimental.md#external-hotspot).

## Build

Linux (or WSL) with the C-SKY toolchain (`tools/bootstrap_toolchain.sh` and `tools/bootstrap_newlib.sh`, see [docs/build.md](docs/build.md)):

```sh
python3 tools/build_current.py      # build/current: RadioFoundry e89121e9 + integration/current/*.patch
make -C build/current/tests/host voiceCipherTest nxdnEngineTestAes p25EngineTestAes
```

The image is written to `build/current/build/dm32/rfoundry_dm32.bin`. Encryption details: `docs/spec/air-encryption.md` inside the `build/current` tree.

The flasher offers **Full**, **Multimode** (FM, DMR, P25, NXDN and YSF) and **DMR + FM**. All three keep APRS.
To build one of them, use `--variant full`, `--variant multimode` or `--variant dmr-fm`. Reduced variants
are written to `build/current/build/dm32-<variant>/rfoundry_dm32.bin`.

For a custom combination, repeat `--without` with the modules you want to omit. For example,
`python3 tools/build_current.py --without m17 --without dstar`. Available modules are shown with `--help`.
If you omit P25, D-STAR is omitted too. If you omit P25, NXDN and YSF, M17 is omitted too.
MDC-1200 uses the APRS AFSK modulator and is omitted when you disable APRS.
Install the image with **Use my own firmware build** in the flasher.

The default DM-32UV build disables the HTTP status server and the DMR SFR repeater to recover RAM.

Flasher versions include 220–230 MHz bench TX via manual PTT in narrow FM.
The firmware limits drive and checks PLL lock. Use a 50 Ω dummy load to measure the
RF output. The local `--bench-tx-1p25m` option produces an image with the bench name in
`build/current/build/dm32-bench-1p25m/rfoundry_dm32.bin`.
The PA is outside its factory-calibrated range on this band. In Mexico, CNAF assigns 220–225 MHz
to the amateur service and, from 225 MHz, to fixed and mobile. [National Frequency Allocation Table](https://www.ift.org.mx/sites/default/files/c-erro-06-cnaf_06-22_version_accesible.pdf)

If you use `--tree`, choose a dedicated, empty directory the first time. When rebuilding in that directory,
the tool resets the base commit and removes untracked files outside `build/`.

**Automatic build and release:** every commit to `main` runs the host tests and publishes the codec-free
variants, their manifests and `SHA256SUMS` in the same release. The workflow uses the C-SKY source and toolchain.

## Fork and upstream

This fork is maintained by [BH8GCJ](https://github.com/BH8GCJ). The upstream project is [donttellmeimcute/DM32-nxdn-p25](https://github.com/donttellmeimcute/DM32-nxdn-p25), originally by **lyra XE1POC**.

### What this fork adds on top of upstream

- Chinese and English in one image, with no default language: the radio starts in English and Settings > Display >
  Language picks 中文.
- A pinyin input method for channel names, contacts and free text: the old-phone letter pad types the reading, the
  candidate row sits above the hint, and the table holds the 2,500 common characters plus the ones the UI needs.
- An APRS frequency typed on the radio: Settings > APRS > Use custom APRS frequency switches the region row to a
  hand-entered frequency inside an amateur band.
- A slashed zero in the numeric fonts, CJK glyphs on the Latin baseline, and no clear-voice chip in the status strip.

The firmware is free and open (GPL-3.0-or-later). AMBE is not distributed here and still comes from your own radio.

## Credits and license

- **Open25-DM32** original: tylerwatt12 (KD8ZMM).
- **RadioFoundry**: The RadioFoundry Authors (MIT; notices kept in the patch).
- Mode row with AM, extended receive, DMon on P25/NXDN, AES-256 on DMR/P25/NXDN, Motorola-style talk permit tones and the
  previous series: **lyra XE1POC**.

The project is distributed under [GPL-3.0-or-later](LICENSE) unless a file says otherwise (RadioFoundry code is MIT). Source provenance: [docs/licenses.md](docs/licenses.md).

## MDC-1200 ID on FM channels

An FM channel can send its 4-digit hex unit ID when a transmission starts,
ends or both, and can decode the IDs it receives (shown under the signal meter, then as the last ID heard). The settings
are per channel (ID type, Send ID, Own ID, Decode IDs on the radio; the web CPS and CSV carry the same fields). It is
three patches on top of the others, `integration/current/mdc1200-ptt-id.patch`, `mdc1200-decode.patch` and
`mdc1200-editor.patch` (firmware only for the first two; the third changes only `site/`), and off unless built with
`CONFIG_MDC1200=y`. `tools/build_current.py` builds it in by default; `python3 tools/build_current.py --no-mdc1200` leaves it
out. Tested on a DM-32UV against Motorola and Kenwood radios.

## Optional PINs on the DM-32UV

In **Settings → My radio** you can enable each protection separately. Both are off by default.

- **Power-on PIN.** Choose four digits. The radio asks for them before starting normal operation. If you already used a six-digit PIN, it still works after updating. When you change it, the new one will be four digits.
- **CPS read PIN.** Choose six digits. When you press **Read from radio** in the compatible web editor, enter them on the computer. To change or remove this PIN, the current one is requested on the radio. To write or use an old CPS with the protection active, unlock programming from the radio.
