#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 lyra XE1POC
"""Build the DM-32UV firmware: RadioFoundry at a pinned public commit plus the patches in integration/current (the DM32
fork: mode row with AM, extended RX, digital monitor on P25/NXDN, AES-256 for P25/NXDN). Never opens a radio and never
fetches the AMBE codec.

    python3 tools/build_current.py [--tree build/current] [--cross PREFIX] [--jobs N]

The image is TREE/build/dm32/rfoundry_dm32.bin; package it with TREE/tools/release.py.
"""
import argparse
import os
import re
import shutil
import sys
from pathlib import Path
import subprocess
import tempfile
import shlex

ROOT = Path(__file__).resolve().parents[1]
PIN = 'e89121e97a314f0ddd0475f848713ba10710d7db'
UPSTREAM = 'https://github.com/RadioFoundry/RadioFoundry.git'
PATCH_DIR = ROOT / 'integration/current'
VARIANT_DIR = ROOT / 'integration/variants'
RELEASE_VARIANTS = ('full', 'multimode', 'dmr-fm')
SIGNAL_MODULES = {'monitor-scan': 'MONITOR_SCAN', 'cw': 'CW'}
OPTIONAL_MODULES = {
	'aprs': 'APRS', 'dstar': 'DSTAR', 'm17': 'M17', 'mdc1200': 'MDC1200',
	'nxdn': 'NXDN', 'p25': 'P25', 'rssi-graph': 'RSSI_GRAPH', 'ysf': 'YSF',
	**SIGNAL_MODULES,
}
EXPERIMENTAL_MODULES = {'monitor-scan': 'MONITOR_SCAN', 'cw': 'CW', 'satellite': 'SATELLITE_TLE'}
PATCHES = (
	'base.patch', 'channel-aes-ysf.patch', 'vfo-rx-bands.patch', 'ysf-tx-pcm.patch',
	'ysf-vfo-identity.patch',
	'vfo-digital.patch',
	'dmr-motorola-privacy.patch',
	'digital-repeater-interop.patch',
	'ysf-dn-narrow.patch',
	'ysf-group-dest.patch',
	'ysf-callsign-fich.patch',
	'fast-scan.patch',
	'unified-tx-splash.patch',
	'radiofoundry-660-audio-fifo.patch',
	# MDC-1200 ID on FM channels (the firmware, then the web editor); off unless CONFIG_MDC1200=y
	'mdc1200-ptt-id.patch',
	'mdc1200-decode.patch',
	'mdc1200-editor.patch',
	# Per-channel FM squelch, including an explicit always-open level 0
	'channel-squelch.patch',
	# Bulk Edit RX Only: apply to every selected row and close without a false Boolean error
	'rxonly-bulk-edit.patch',
	# Bulk Edit: keep Field and Value in labelled form rows, not underneath their selectors
	'bulk-edit-dialog.patch',
	# Quick menu: NAC/RAN/DG-ID and talk group/destination selectors on P25, NXDN and YSF channels
	'quick-digital-selectors.patch',
	# Host tests: the VFO AES flows need CONFIG_AIR_AES (the NoColor build has no air modes)
	'nocolor-aes-flows.patch',
	# DMR: channel-local recent activity, TX hang time, and correct burst-F PI for ARC4/AES late entry
	'dmr-activity-hang-late-entry.patch',
	# Tools: independent, persistent zone-scan dwell; FM 50 ms, digital at least 75 ms
	'zone-scan-speed.patch',
	# DMR scan: discard an unsynchronized carrier after 450 ms; valid sync keeps full late-entry time
	'dmr-scan-probe-speed.patch',
	# Air band AM: use stock's AM audio gain instead of FM's word, and restore FM on exit
	'am-airband-af-gain.patch',
	# P25: alternate the IMBE frame-sync bit through LDU1/LDU2, before FEC and AES
	'p25-imbe-sync.patch',
	# Zone scan: empty digital channels advance after 50 ms; signal probes stay unchanged
	'zone-digital-scan-50ms.patch',
	# Zone scan: 25 ms settle and empty-channel dwell; VFO and dual watch keep their timing
	'zone-scan-25ms.patch',
	# P25/YSF VW: calibrate the software IMBE microphone input to the reference encoder's level
	'p25-tx-voice-level.patch',
	# RadioFoundry #856: dual-watch DMR row fits the full color code beside the PTT pill
	'radiofoundry-856-dual-watch.patch',
	# NXDN dual watch: retain independent digital-monitor latches across same-mode retunes
	'nxdn-dual-monitor.patch',
	# YSF: receive the call's actual AMBE/IMBE mode and restore the configured TX voice path
	'ysf-cross-dt-rx.patch',
	# NXDN96: admit trunked RTCH voice; keep DMon on the selected channel and report its real state
	'nxdn-trunked-dmon.patch',
	# FD6818: clear the FM receive sub-audio on entering DMR; a toned FM channel left it keyed on every digital TX
	'digital-tx-subaudio-off.patch',
	# Codec 2 (LGPL-2.1, 3200 bit/s files only) and M17 stream voice as a per-channel mode; --no-m17 leaves it out
	'codec2-vendor.patch',
	'm17-mode.patch',
	# M17 TX: integer Codec 2 3200 analysis; reference floating-point RX and the 15 ms guard stay in place
	'm17-fixed-tx.patch',
	# DM-32UV: experimental FM RX through 1120 MHz, nine-digit GHz VFO entry, always RX-only
	'dm32-rx-1120.patch',
	# DM-32UV: optional extended RX in Tools, off until the owner enables it and persistent across restarts
	'dm32-rx-tools.patch',
	# CPS CSV: keep conventional NXDN channels as NXDN (rate, RAN and squelch), not FM
	'nxdn-csv-mode.patch',
	# P25 TX (and YSF VW, same voice path): 4:1 soft limiter above a 3/4-scale knee instead of hard clipping
	'p25-tx-limiter.patch',
	# User guide: the ninth VFO digit for GHz RX, and the Tools > RX past bands gate that refuses it while Off
	'vfo-ghz-entry-doc.patch',
	# RX past bands: every mode there (VFO and channels), and GHz channel records with a 0xA/0xB marker nibble
	'rx-ext-ghz-channels.patch',
	# NXDN48/NXDN96 Type-C trunking: follow voice grants, register and request calls on TX-enabled channels
	'nxdn-trunking.patch',
	# The APRS preset uses a new ID so saved Custom settings remain compatible.
	'aprs-brazil.patch',
	# Preserve Fusion channel settings in CSV and use the same deviation rule as the radio.
	'ysf-csv-mode.patch',
	'ysf-cps-deviation.patch',
	'ysf-csv-interop.patch',
	# Restore the selected channel's digital monitor before starting its modem.
	'dual-vfo-monitor.patch',
	'dual-air-monitor.patch',
	'dual-watch-dwell.patch',
	'battery-voltage.patch',
	'scan-carrier-and-persistence.patch',
	'broadcast-fm-scan.patch',
	'gps-position-format.patch',
	'dual-dmr-idle-activity.patch',
	'voice-privacy-indicators.patch',
	'large-channel-name.patch',
	'nxdn-800-diagnostics.patch',
	'issue76-dual-digital-busy.patch',
	'issue63-zone-dwell-observability.patch',
	'issue66-nxdn-dual-monitor-tests.patch',
	'issue26-gps-motion-freshness.patch',
	'issue75-aprs-brazil-menu.patch',
	'issue69-preserve-fusion-mode.patch',
	'issue51-voice-privacy-lock.patch',
	'issue54-ui-settings.patch',
	'issue54-startup-image.patch',
	'issue32-spanish-name-option.patch',
	'issue24-broadcast-fm-vfo.patch',
	'issue53-aes-bulk.patch',
	'issue61-p25-talkgroup.patch',
	'issue33-dmr-dial.patch',
	'issue50-tone-search.patch',
	'issue53-home-display.patch',
	'issue47-dmr-aes128.patch',
	'issue53-lrrp-position.patch',
	'issue61-p25-des.patch',
	'issue53-flasher-startup.patch',
	'issue41-nxdn-scrambler.patch',
	'issue61-des-combined-dropdown.patch',
	'issue53-clear-voice.patch',
	'issue53-zh-glyphs.patch',
	'issue76-dual-preserve-decoded-voice.patch',
	'issue29-p25-rx-wrap.patch',
	'remaining-user-features.patch',
	'dm32-ram-defaults.patch',
	'tier3-codeplug-rx.patch',
	'optional-access-pins.patch',
	# DM-32UV issue regressions: keep scan scheduling responsive and refresh FM, GPS and YSF receive state.
	'issue85-scan-watchdog.patch',
	'issue82-fm-squelch.patch',
	'issue81-gps-session.patch',
	'issue79-ysf-caller.patch',
	'issue80-display-cps.patch',
	'low-band-nfm.patch',
	'air-fm-capture-handoff.patch',
	'hrc7000-air-copy-recovery.patch',
	'dm32-tools-menu.patch',
	'issue79-ysf-channel-deviation.patch',
	'dm32-vfo-broadcast.patch',
	'ysf-caller-crc.patch',
	# CJK bitmap glyphs for the local channel names (the generator's --chars-file source)
	'cjk-channel-names.patch',
	# UTF-8 channel/zone/contact names in the codeplug and the web CPS (Latin-1 names still read)
	'utf8-channel-names.patch',
	# Mixed CJK/Latin lines stay on the 16 px font (a 16x32 Latin 'V' beside 16 px Chinese)
	'cjk-mixed-font.patch',
	# CJK ink sits on the Latin baseline instead of the bottom of the font cell
	'cjk-baseline.patch',
	# The dual-watch status chip is DW in every language
	'dual-chip-dw.patch',
	# ...and the host flow test expects that chip
	'dual-chip-dw-tests.patch',
	# The status chip's IDLE / NO TX are English in every language, like RX / TX / DW
	'status-chip-english.patch',
	# Home zone line clear of the status strip; no stale value text on action rows (CPS lock showed AGC)
	'home-spacing-cps-agc.patch',
	# Slashed zero in JetBrains Mono, and the Zone scan speed / empty-channel dwell Chinese labels
	'slashed-zero-zone-zh.patch',
)


def run(*args, cwd=None):
	command = [str(a) for a in args]
	if args[:2] == ('git', 'apply'):
		# The build tree is checked out with LF. Some overlay patches have CRLF in the repository.
		patch = Path(args[-1]).read_bytes().replace(b'\r\n', b'\n')
		subprocess.run([*command[:-1], '-'], input=patch, cwd=cwd, check=True)
	else:
		subprocess.run(command, cwd=cwd, check=True)


def out(*args, cwd=None):
	return subprocess.check_output([str(a) for a in args], cwd=cwd, text=True).strip()


def prepare(tree, dstar=False):
	if not (tree / '.git').exists():
		tree.mkdir(parents=True, exist_ok=True)
		if any(tree.iterdir()):
			raise SystemExit(f'{tree} is not empty: choose a separate build tree')
		run('git', 'init', '-q', tree)
		run('git', 'config', 'core.autocrlf', 'false', cwd=tree)
		run('git', 'remote', 'add', 'origin', UPSTREAM, cwd=tree)
		run('git', 'fetch', '-q', '--depth=1', 'origin', PIN, cwd=tree)
		run('git', 'checkout', '-q', '--detach', PIN, cwd=tree)
	# Always from the pin: a tree left by an earlier build is reset, so the image is the patch's and nothing else
	if out('git', 'rev-parse', 'HEAD', cwd=tree) != PIN:
		raise SystemExit('%s is not at %s: remove it and build again' % (tree, PIN))
	run('git', 'reset', '-q', '--hard', PIN, cwd=tree)
	run('git', 'clean', '-q', '-fdx', '-e', 'build/', cwd=tree)
	for patch in PATCHES:
		run('git', 'apply', '--binary', PATCH_DIR / patch, cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-mode.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-channels.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-hotspot-routing.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-channel-editor.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-gmsk-rx.patch', cwd=tree)
		shutil.copytree(ROOT / 'src/dstar', tree / 'core/dstar')
	run('git', 'apply', '--binary', PATCH_DIR / 'rssi-graph.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'scan-delay-monitor-fields.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-roger.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'scan-monitor-roger-tests.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-preset-stacks.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'mbe-q15-speed.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-voice-deadline.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-ysf-label.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-ysf-voice.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-ysf-quick-data-type.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-scan-limits-and-digital-sweep.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-fast-empty-scan.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'low-band-fm-bandwidth.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-quick-width.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-bench-tx-1p25m.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-am-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-auto-vfo-deviation.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-satcom-rx-memories.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'release-decode-captures.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'release-mmdvm-captures.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'release-decode-dstar.patch', cwd=tree)
		run('git', 'apply', '--binary', PATCH_DIR / 'issue108-dstar-mic-gain.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue105-channel-tx-contact.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'fm-mdc-roger.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'signaling-tones.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue117-tx-mic-gain.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-color-startup-image.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'issue117-dstar-mic-gain-tests-docs.patch', cwd=tree)
	for name in RELEASE_VARIANTS[1:]:
		shutil.copyfile(VARIANT_DIR / (name + '.mk'), tree / 'config/variants' / (name + '.mk'))
	run('git', 'apply', '--binary', PATCH_DIR / 'issue120-module-config.patch', cwd=tree)
	for header in ('monitor_cw.h', 'monitor_session.h'):
		shutil.copyfile(ROOT / 'experimental/monitor-cw' / header, tree / 'core/radio' / header)
	for patch in ('monitor-scan-runtime.patch', 'issue120-cw-envelope.patch', 'issue120-monitor-cw-ui.patch',
	              'monitor-scan-air-validation.patch'):
		run('git', 'apply', '--binary', PATCH_DIR / patch, cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-kiss-tnc-afsk.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-scan-call-replay.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue121-aprs-dual-watch.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue119-tier3-rx.patch', cwd=tree)
	# Upstream 4ebc641: Motorola SMS prefix, M17 voice deadline, mic-gain range, FM squelch.
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-tms-text-prefix.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue118-m17-voice-deadline.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue117-mic-gain-range.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'issue117-dstar-gain-range-test.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-fm-rx-squelch.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue130-scan-digital-monitor.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'issue133-dstar-pcm-preamp.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nearby-repeaters-aprs-frame.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'aprs-scope-waterfall.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'gps-list-mixed-rx.patch', cwd=tree)
	shutil.copyfile(ROOT / 'experimental/sonde/imet.h', tree / 'core/aprs/imet.h')
	run('git', 'apply', '--binary', PATCH_DIR / 'imet-sonde-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue127-131-139-dmr.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue125-pin-migration.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'zone-priority-caller-display.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'scan-channel-number.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ui-zone-scratch.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-tx-destination.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-rx-id48.patch', cwd=tree)
	run('python3', ROOT / 'tools/adapt_portrait_ui.py', tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue-fixes-nov29.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C2', PATCH_DIR / 'satellite-tracking.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'monitor-dmr-control.patch', cwd=tree)
	# P25/NXDN: contact names for the called group; a late-entered trunked call keeps its grant's group; an NXDN
	# channel with no contact calls all (#155, #156)
	# -C1: the Chinese mixed-font hunk sits in this patch's three-line context (draw_talk).
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'issue155-156-air-talk-names.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue159-radio-regressions.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'issue159-dstar-integration-tests.patch', cwd=tree)
	# Digital RX level "Auto": a gain for quiet decoded voice (DMR, NXDN, YSF, P25, M17, D-STAR)
	run('git', 'apply', '--binary', PATCH_DIR / 'digital-rx-auto-level.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', '--unidiff-zero', PATCH_DIR / 'issue159-chinese-translations.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-wiresx.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'dmr-crc-diagnostics.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'm17-fixed-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn48-hotspot-interop.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue155-nxdn-rx-list.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'fm-mdc-ptt-default.patch', cwd=tree)
	# Dual watch: the selected VFO keeps its manual AM RX in the UI while the receiver is on the other channel (#166)
	run('git', 'apply', '--binary', PATCH_DIR / 'issue166-dual-watch-vfo-am.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vox-talkaround-nxdn-ran-only.patch', cwd=tree)
	# Keep live caller and destination names visible in monitored and Large Text Home layouts (#174).
	run('git', 'apply', '--binary', PATCH_DIR / 'issue174-home-caller.patch', cwd=tree)
	# Show M17 RX metadata, preserve scan stops, and expose D-STAR DV slow-data settings.
	run('git', 'apply', '--binary', PATCH_DIR / 'issue187-m17-rx-metadata.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'scan-dstar-am-ui.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-slow-data-tests.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'scan-dstar-translations.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'monitor-dmr-voice-without-lc.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-trunk-rx-groups.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'm17-hotspot-voice.patch', cwd=tree)
	# Retain received D-STAR text/positions and expose monitor toggle / scan skip on short or held keys.
	run('git', 'apply', '--binary', PATCH_DIR / 'dstar-rx-side-keys.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-rx-integration-tests.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'remove-diagnostic-logging.patch', cwd=tree)
	# Optional, persistent Classic visual style; no factory assets or codec material.
	run('git', 'apply', '--binary', PATCH_DIR / 'classic-ui.patch', cwd=tree)
	# Fuzz: the Classic UI follow-up descends into draw_home, where this fork's Chinese text and P25 activity list
	# moved the lines it quotes, and git apply -C2 refuses what patch -F3 places.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'classic-ui-multimode-followup.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'tools-visible-shortcuts.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'dec02-radio-cps.patch', cwd=tree)
	# M17 RX: the high-fidelity integer Codec 2 3200 decoder (CONFIG_M17_HIFI_DEC, on with M17), not the fixed-point
	# spectral synthesis: 18 dB SNR against the floating-point decoder instead of 5 to 6, full level, 19 KB more flash
	run('git', 'apply', '--binary', '-C2', PATCH_DIR / 'm17-codec2-hifi-decoder.patch', cwd=tree)
	# Debug link view section m17: the call heard, Codec 2's encode and decode times, the voice path counters
	run('git', 'apply', '--binary', PATCH_DIR / 'm17-debug-view.patch', cwd=tree)
	# MMDVM hotspot as an M17 modem (CONFIG_HOTSPOT_M17): host-coded frames on air, raw frames up, no FEC in the radio.
	# Its screen: M17, the CAN and the last call from each LSF; RX locks only on an LSF or a confirmed stream sync
	run('git', 'apply', '--binary', PATCH_DIR / 'hotspot-m17.patch', cwd=tree)
	# M17 '#' addresses: "#PARROT" is 40^9 plus base-40 of the up to 8 characters after the '#', sent and shown
	run('git', 'apply', '--binary', PATCH_DIR / 'm17-hash-address.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-dtmf-gnss-home-frequency.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-gps-bds-default.patch', cwd=tree)
	# RadioFoundry 108d464b (Spencer Fowler N4NQV): admit fast simplex replies.
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-simplex-echo.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-rx-iq-readback.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C2', PATCH_DIR / 'dec04-dm32-issue-fixes.patch', cwd=tree)
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dec04-dstar-callsign.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C2', PATCH_DIR / 'compact-last-heard-callsigns.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'codeplug-general-identity.patch', cwd=tree)
	# Key editor contributed by javibri in #241, adapted to the current settings layout.
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-key-types.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'vfo-monitor-default.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'vfo-key-types-es.patch', cwd=tree)
	# Manual Type-C grants table contributed by javibri in #251.
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-trunk-table.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-trunk-table-es.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'home-monitor-ysf-cps.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'digital-speaker-eq.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'clone-roger-mode.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dmr-return-ysf-frame-total.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-dtmf-mic.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C0', PATCH_DIR / 'ysf-auto-channel-deviation.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C0', PATCH_DIR / 'ysf-hotspot-deviation.patch', cwd=tree)
	# Orange text on black across Home and menus, compatible with older saved preferences.
	run('git', 'apply', '--binary', PATCH_DIR / 'black-orange-theme.patch', cwd=tree)
	# Optional D-STAR microphone tone, preserving the existing sound at Normal.
	if dstar:
		run('git', 'apply', '--binary', PATCH_DIR / 'dstar-tx-eq.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C0', PATCH_DIR / 'ysf-hotspot-channel.patch', cwd=tree)
	# Privacy editor contributed on DM-32 issue 262.
	run('git', 'apply', '--binary', PATCH_DIR / 'channel-privacy-keys.patch', cwd=tree)
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'channel-privacy-keys-es.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dec05-radio-fixes.patch', cwd=tree)
	# Tier III owns the system ID, granted slot and access; never send a conventional repeater wake-up.
	run('git', 'apply', '--binary', PATCH_DIR / 'tier3-grant-parameters.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'tier3-access-alignment.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'tier3-send-completion.patch', cwd=tree)
	# Scan every enabled receive band, including analog-only ranges, while keeping the selected VFO mode.
	run('git', 'apply', '--binary', PATCH_DIR / 'scanner-all-rx-bands.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-scan-full-range.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'frequency-scan-morse-ui.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'signal-tools-defaults.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'signal-tools-docs.patch', cwd=tree)
	# Morse listens to received FM audio independently of APRS, with explicit RF-envelope fallback.
	for patch in ('morse-fm-rx-platform.patch', 'morse-audio-dsp.patch',
	              'morse-audio-receive.patch', 'morse-rx-source-ui.patch', 'morse-request-test.patch'):
		run('git', 'apply', '--binary', PATCH_DIR / patch, cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'ysf-station-info.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'auto-digital.patch', cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / ('auto-digital-dstar.patch' if dstar else 'auto-digital-nodstar.patch'), cwd=tree)
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / 'auto-mappings.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'aprs-gps-beacon.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-fm-noise-scale.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dual-am-ysf-dgid.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-grant-diagnostics.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-trunk-scrambler-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'morse-send-key-tone.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'aprs-rx-mute.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'monitor-analog-listen.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'squelch-default-quick-menu.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dtmf-sidetone.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-hotspot-rx-padding.patch', cwd=tree)
	# P25 Phase 1: receive Motorola patch grants through the configured talkgroup filter.
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-motorola-patch-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'dm32-defer-keyed-rx-status.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'cps-bulk-dmr-privacy.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'cps-protected-backup.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'p25-ignore-stale-voice-terminator.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'nxdn-encrypted-voice-rx.patch', cwd=tree)
	run('git', 'apply', '--binary', PATCH_DIR / 'aprs-fm-dmr-setup.patch', cwd=tree)
	# vfo-key-types-es.patch is not applied: its context no longer matches after the i18n sync above (CI: es.po:450),
	# and the fork keeps no Spanish catalog to carry its entries. The key types themselves come with vfo-key-types.patch.
	# Pinyin text entry's index, rebased on this stack (the older per-feature patches were folded in when the
	# author's WIRES-X and Classic UI work landed). The catalogs themselves are copied in further down.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'zh-data.patch', cwd=tree)
	# The glyph table is generated (tools/cjkfont.py over the catalogs and tools/cjk_names_zh.txt) and kept as a file:
	# rebuilding it needs the CJK font, which a release build should not depend on.
	shutil.copyfile(ROOT / 'integration/fonts/cjk_font_data.c', tree / 'core/ui/cjk_font_data.c')
	# Pinyin text entry, the APRS frequency the operator types, and the host tests for both.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'pinyin-aprs.patch', cwd=tree)
	# The portrait call helpers are only used by the YSF screens: the DMR portrait TX above them is switched off
	# with #if 0, so a DMR-only build saw them as unused (zero warnings, docs/dev/contributing.md).
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'portrait-helper-guard.patch', cwd=tree)
	# Home's P25 activity list: the calls heard on the channel, as the DMR Home screen already lists them, and its
	# uiFlowTest flows.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'p25-home-recent.patch', cwd=tree)
	# Text messages outside Latin-1: the radio's text is UTF-8, and TMS, ETSI IP text and short data text carry it
	# as UTF-16 (short data only when the text is not Latin-1).
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'sms-utf8.patch', cwd=tree)
	# 'portrait_calls' has no caller left once the DMR portrait TX is off: the guard above only narrowed the build
	# that warned, so remove the function ('a definition takes the guard of its callers', and it has none).
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'portrait-calls-unused.patch', cwd=tree)
	# A message of your own from the Messages screen: a DMR ID typed there, the text kept under the presets until it is
	# sent, and "New APRS message" always there so an APRS message can be started without a station heard.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'msg-compose.patch', cwd=tree)
	# The strip marks encryption only: the clear-voice square that issue53-clear-voice.patch put after the mode is gone,
	# and the ID composer's title no longer repeats the "To" its prefix already says.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'clear-voice-off.patch', cwd=tree)
	# Every digital mode opens the call page DMR has (who calls, where it goes, the signal), from one drawing code
	# and each mode's own fields: the P25/YSF pages only showed a call the strip did not fit.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'call-page-all-modes.patch', cwd=tree)
	# The DM-32UV names its power levels in watts and ramps the PA on the calibration rows (upstream #1049): five
	# levels, 500 mW to 8 W UHF / 9 W VHF, the lowest a fixed drive over the PA's turn-on
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'dm32-power-watts.patch', cwd=tree)
	# The status strip has a clock: the RTC on I2C2 (the DM-32UV carries one on a coin cell), the battery figure
	# inside its icon when the owner wants it, and the icon flush right.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'rtc-strip-clock.patch', cwd=tree)
	# The CJK face: 2,571 characters at 16x16, two bits a pixel, packed with a per-column Huffman code and a
	# repeat-the-line above code, so Chinese text stays sharp in 61 KB of flash instead of a 1-bit 82 KB table.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'cjk-aa-font.patch', cwd=tree)
	# One unprotected bit in a voice burst's slot type used to mark a whole call encrypted and silence it, and the
	# marking stuck after the next clear link control arrived: a clear talker was muted after a few words.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'dmr-privacy-noise.patch', cwd=tree)
	# Settings > Display: the strip's battery is the icon alone or the figure alone (an older record's 0 keeps the
	# icon), and Status LEDs gains Blink, both LEDs for 100 ms every 3 s, the update mode's yellow-green, so an idle
	# radio is found in the dark. Its uiFlowTest flows and the core's LED check.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'battery-and-led.patch', cwd=tree)
	# The received signal reads on the S meter's scale on Home and the call page (S9 -93 dBm, 6 dB a unit below, 10 dB
	# steps above, S0 for no reading), the bar beside it the relative strength it always was; the tools that measure,
	# the RSSI graph and the lists in the menus, keep dBm.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 's-meter.patch', cwd=tree)
	# The reading is a setting of its own (S meter or dBm), the battery shows the icon, the figure or both, and the
	# meter's nine segments leave the reading its room: the S report tops out at S9+40 whatever the receiver pins at.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'signal-reading.patch', cwd=tree)
	# The idle heartbeat is a switch of its own, not a fourth Status LEDs value, and the LEDs dim to Low, Medium, High
	# or Maximum through a software duty cycle in the platform (their pins have no PWM channel): the core hands the
	# board one brightness, and a board without hal_power_t.led_brightness keeps them at full.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'led-blink-brightness.patch',
	    cwd=tree)
	# The startup image covers the whole panel: 240x320 at 8 bits a pixel with 256 colors, past the codeplug's span
	# in the open-firmware flash, read a band of rows at a time and written straight to the panel so the insets do
	# not crop it. The 128x128 16-color record stays as the fallback.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'splash-full-256.patch',
	    cwd=tree)
	# The site is published for the one radio this fork ships: site/build.py --board leaves the others out of the
	# radio list, and RFOUNDRY_SITE_URL puts the fork's address in og:url and the hreflang links.
	run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / 'site-dm32-only.patch',
	    cwd=tree)
	# The Chinese catalog is a fork asset: upstream rewrites it as it adds keys, and a patch that carries it has to be
	# rebased on every upstream catalog change. Ours goes in whole, and the sync below adds whatever is new. The other
	# catalogs are upstream's, plus the entries the patches above carry: this build has no Spanish, French or Italian
	# table (LANG_ES is off below), so the fork does not keep them and their new keys stay in English.
	shutil.copyfile(ROOT / 'integration/lang' / 'zh.po', tree / 'core/ui/lang' / 'zh.po')
	# The patches above moved where a key is first used, and a catalog lists its keys in that order: sync once more so
	# the tree `tools/i18n.py --check` accepts is the tree that is built.
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'submodule', 'update', '--init', '--depth=1', 'third_party/FreeRTOS-Kernel', cwd=tree)


FONT_EDITOR_CHARS = ROOT / 'tools/font_editor_chars.txt'
FONT_EDITOR_FONT = Path(os.environ.get('FONT_EDITOR_FONT', '/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc'))


def apply_font_editor_extras(tree):
	"""Fold the local font editor's extra characters into the glyph table.

	The editor writes tools/font_editor_chars.txt; a full build appends it to the channel-name
	list and regenerates the bitmap, so a character added in the editor survives the next build.
	"""
	if not FONT_EDITOR_CHARS.exists():
		return
	chars = ''.join(ch for ch in FONT_EDITOR_CHARS.read_text(encoding='utf-8') if ord(ch) >= 0x80)
	if not chars:
		return
	if not FONT_EDITOR_FONT.exists():
		raise SystemExit('font editor: %s is missing (set FONT_EDITOR_FONT)' % FONT_EDITOR_FONT)
	names = tree / 'tools/cjk_names_zh.txt'
	text = names.read_text(encoding='utf-8') if names.exists() else ''
	# Replace the editor block rather than appending one per build, so the list never grows a copy of itself.
	text = text.split('\n# Font editor additions')[0].rstrip('\n') + '\n'
	with open(names, 'w', encoding='utf-8') as f:
		f.write(text + '\n# Font editor additions\n' + chars + '\n')
	run('python3', tree / 'tools/cjkfont.py',
	    '--font', FONT_EDITOR_FONT, '--font-index', '2',
	    '--font-name', 'Noto Sans CJK SC 2.004 (NotoSansCJK-Regular.ttc, index 2)',
	    '--copyright', "2014-2021 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'.",
	    '--license', 'LICENSES/OFL-1.1.txt', '--spdx', 'OFL-1.1',
	    '--po', tree / 'core/ui/lang/zh.po', '--chars-file', names,
	    '--out-c', tree / 'core/ui/cjk_font_data.c', cwd=tree)
	# The pinyin table reads the same character set, so the IME knows a character the editor just added. pypinyin
	# is a developer-only dependency: without it the committed table stays as it is and the build still works.
	py = tree / 'core/ui/pinyin_data.c'
	if py.exists() and subprocess.run([sys.executable, '-c', 'import pypinyin'], capture_output=True).returncode == 0:
		run(sys.executable, ROOT / 'tools/pinyin_data.py', '--cjk-tree', tree, '--out-c', py,
		    '--rank-file', ROOT / 'tools/pinyin_rank.txt', cwd=tree)
	else:
		print('font editor: pinyin table left as it is (install pypinyin to rebuild it)')


def check_monitor_cw():
	"""Run portable RX scan and Morse tests using a native compiler, not C-SKY."""
	root = ROOT / 'experimental/monitor-cw'
	with tempfile.TemporaryDirectory(prefix='dm32-monitor-cw-') as tmp:
		binary = Path(tmp) / 'monitor-cw-test'
		run(*shlex.split(os.environ.get('HOSTCC', 'cc')), '-std=c11',
		    '-Wall', '-Wextra', '-Werror', '-pedantic', '-Os',
		    root / 'test.c', '-o', binary)
		run(binary)
	with tempfile.TemporaryDirectory(prefix='dm32-imet-') as tmp:
		binary = Path(tmp) / 'imet-test'
		run(*shlex.split(os.environ.get('HOSTCC', 'cc')), '-std=c11',
		    '-Wall', '-Wextra', '-Werror', '-pedantic', '-Os',
		    ROOT / 'experimental/sonde/test_imet.c', '-lm', '-o', binary)
		run(binary)


def main():
	ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument('--tree', type=Path, default=ROOT / 'build/current',
	                help='dedicated build directory (must be empty on first use)')
	ap.add_argument('--cross', default=os.environ.get('CROSS', str(ROOT / 'toolchain/bin/csky-elf-')))
	ap.add_argument('--jobs', type=int, default=min(os.cpu_count() or 2, 8))
	ap.add_argument('--variant', choices=RELEASE_VARIANTS, default='full', help='firmware preset')
	ap.add_argument('--without', action='append', choices=OPTIONAL_MODULES, default=[], metavar='MODULE',
	                help='omit a module (repeatable): ' + ', '.join(OPTIONAL_MODULES))
	ap.add_argument('--with', dest='with_modules', action='append', choices=EXPERIMENTAL_MODULES, default=[],
	                metavar='EXPERIMENTAL_MODULE',
	                help='enable a module (repeatable; Frequency Scan and Morse are already on): ' + ', '.join(EXPERIMENTAL_MODULES))
	ap.add_argument('--dstar', action=argparse.BooleanOptionalAction, default=True,
	                help='build experimental D-STAR DV for the VFO and stored channels (RF unverified)')
	ap.add_argument('--no-m17', action='store_true', help='build with CONFIG_M17=n (M17 voice; Codec 2 real time on the MCU unverified)')
	ap.add_argument('--no-mdc1200', action='store_true', help='build with CONFIG_MDC1200=n (MDC-1200 ID on FM channels)')
	ap.add_argument('--bench-tx-1p25m', action='store_true',
	                help='write the 220–230 MHz bench build with a separate name and output directory')
	ap.add_argument('--monitor-cw-tests-only', action='store_true',
	                help='run native Monitor Scan/CW regression tests without fetching or building firmware')
	ap.add_argument('--no-prepare', action='store_true',
	                help='reuse an already prepared tree (skip reset and patch application)')
	args = ap.parse_args()
	if set(args.without) & set(args.with_modules):
		ap.error('the same module cannot be both enabled and disabled')
	check_monitor_cw()
	if args.monitor_cw_tests_only:
		return
	tree = args.tree.resolve()
	disabled = set(args.without)
	if not args.dstar or args.variant != 'full' or 'p25' in disabled:
		disabled.add('dstar')
	if 'satellite' in args.with_modules:
		disabled.update(('dstar', 'm17'))
	if args.no_m17 or args.variant != 'full' or {'p25', 'nxdn', 'ysf'} <= disabled:
		disabled.add('m17')
	if args.no_mdc1200 or 'aprs' in disabled:
		disabled.add('mdc1200')
	dstar = 'dstar' not in disabled
	if args.no_prepare:
		if not (tree / 'core/ui/cjk_font_data.c').exists():
			raise SystemExit('%s is not prepared; run once without --no-prepare' % tree)
	else:
		prepare(tree, dstar)
		apply_font_editor_extras(tree)
	# The version is this repository's commit, the time its commit time: the patched tree is never committed
	version = out('git', 'rev-parse', '--short=8', 'HEAD', cwd=ROOT)
	git_time = out('git', 'log', '-1', '--format=%ct', 'HEAD', cwd=ROOT)
	# Reserve more main RAM for the private D-STAR build while keeping the host link and APRS enabled.
	dstar_options = ('CONFIG_NET_HTTP=n', 'CONFIG_SFR=n') if dstar or 'satellite' in args.with_modules else ()
	variant = ('VARIANT=' + args.variant,) if args.variant != 'full' else ()
	bench_options = ()
	if args.bench_tx_1p25m:
		variant_suffix = '' if args.variant == 'full' else '-' + args.variant
		bench_options = (f'BUILD=build/dm32{variant_suffix}-bench-1p25m',)
		version += '-bench-1p25m'
	custom = args.without or args.with_modules or not args.dstar or args.no_m17 or args.no_mdc1200 or bench_options
	preset = 'custom' if custom else args.variant
	options = {name: 'n' for key, name in OPTIONAL_MODULES.items() if key in disabled}
	options['M17'] = 'n' if 'm17' in disabled else 'y'
	options['MDC1200'] = 'n' if 'mdc1200' in disabled else 'y'
	options['DSTAR'] = 'y' if dstar else 'n'
	# English and Chinese only: no Spanish table in the image. The radio still starts in English,
	# because CONFIG_LANG_DEFAULT_ZH stays at its default n (no language default is set here).
	options['LANG_ES'] = 'n'
	# Chinese is built in so Settings > Display > Language offers it.
	options['LANG_ZH'] = 'y'
	# No Pink/Kawaii theme: only the native RadioFoundry and Centered Home styles are built.
	options['UI_KAWAII'] = 'n'
	# KISS TNC on the programming cable (Tools > APRS > KISS on USB): the APRS AFSK backend.
	if 'aprs' not in disabled:
		options['APRS_AFSK'] = 'y'
	# No IP services: the browser CPS and flasher, the serial KISS TNC and the APRS iGate helper (tools/aprs_gate.py)
	# all run on the programming cable's host link, and its 115200 baud gives about 10 KB/s at best. NET_PPP off
	# (platform/hrc7000/config.mk) leaves no network link, so CONFIG_DMR_IP_GATEWAY resolves to n on its own and PPP,
	# TCP, KISS over TCP, mDNS, TFTP and the DMR IP gateway stay out of the image. APRS itself is untouched:
	# APRS_AFSK, APRS_RX, APRS_DMR and APRS_IGATE stay on. DMR_IP_GATEWAY itself is never named on a command line: make
	# hands such an assignment to the per-board `make print-vars` that tools/boards.py runs, and a board that keeps
	# NET_PPP on fails its own validation there.
	options['NET_PPP'] = 'n'
	options.update({name: 'y' if key in args.with_modules or (key in SIGNAL_MODULES and key not in disabled)
	                else 'n' for key, name in EXPERIMENTAL_MODULES.items()})
	run('make', '-j%d' % args.jobs, 'BOARD=dm32', 'CROSS=' + args.cross, 'GITVERSION=' + version,
	    'GITDIRTY=', 'RFOUNDRY_GIT_TIME=' + git_time, 'RFOUNDRY_PRESET=' + preset, *variant, *bench_options,
	    *(f'CONFIG_{name}={value}' for name, value in options.items()), *dstar_options, 'all', 'stack-check', cwd=tree)


if __name__ == '__main__':
	main()
