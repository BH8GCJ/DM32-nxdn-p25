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
DEFAULT_TOOLS = {**SIGNAL_MODULES, 'pocsag-tx': 'POCSAG_TX'}
OPTIONAL_MODULES = {
	'aprs': 'APRS', 'dstar': 'DSTAR', 'm17': 'M17', 'mdc1200': 'MDC1200',
	'nxdn': 'NXDN', 'p25': 'P25', 'rssi-graph': 'RSSI_GRAPH', 'ysf': 'YSF',
	**DEFAULT_TOOLS,
}
EXPERIMENTAL_MODULES = {
	'monitor-scan': 'MONITOR_SCAN', 'cw': 'CW', 'satellite': 'SATELLITE_TLE', 'pocsag-tx': 'POCSAG_TX',
}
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
	# GPLv3 identity: drop the MIT / clean-room policy files (keep the source notices), state the
	# derivative's GPL-3.0-or-later status, and align the site, manual and checks
	'gplv3-identity.patch',
	# GPLv3 license: the root LICENSE is the GNU GPL v3, REUSE and README follow it
	'gplv3-license.patch',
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


FAILED_PATCHES = []


def git_apply(tree, patch, *flags):
	"""Applies one patch: git apply, which refuses any context drift, then GNU patch -F3, which places a hunk within
	three lines. A failing patch is recorded and the build goes on, so one run reports every conflict rather than
	the first (RFOUNDRY_PATCH_TOLERANT=1 makes it tolerate them; a release build must not)."""
	try:
		run('git', 'apply', '--binary', *flags, PATCH_DIR / patch, cwd=tree)
	except subprocess.CalledProcessError:
		try:
			gnu_patch(tree, patch)
		except subprocess.CalledProcessError:
			FAILED_PATCHES.append(str(patch))
			print('patch failed: %s' % patch, file=sys.stderr)


def gnu_patch(tree, patch):
	"""GNU patch -F3: places a hunk up to three lines off, which git apply never does. Failures are recorded like
	git_apply's."""
	try:
		run('patch', '-p1', '-F3', '-s', '--no-backup-if-mismatch', '-i', PATCH_DIR / patch, cwd=tree)
	except subprocess.CalledProcessError:
		FAILED_PATCHES.append(str(patch))
		print('patch failed: %s' % patch, file=sys.stderr)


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
		git_apply(tree, patch)
	if dstar:
		git_apply(tree, 'dstar-mode.patch')
		git_apply(tree, 'dstar-channels.patch')
		git_apply(tree, 'dstar-hotspot-routing.patch')
		git_apply(tree, 'dstar-channel-editor.patch')
		git_apply(tree, 'dstar-gmsk-rx.patch')
		shutil.copytree(ROOT / 'src/dstar', tree / 'core/dstar')
	git_apply(tree, 'rssi-graph.patch')
	git_apply(tree, 'scan-delay-monitor-fields.patch')
	git_apply(tree, 'dmr-roger.patch')
	git_apply(tree, 'scan-monitor-roger-tests.patch')
	git_apply(tree, 'dm32-preset-stacks.patch')
	git_apply(tree, 'mbe-q15-speed.patch')
	if dstar:
		git_apply(tree, 'dstar-voice-deadline.patch')
	git_apply(tree, 'vfo-ysf-label.patch')
	git_apply(tree, 'vfo-ysf-voice.patch')
	git_apply(tree, 'vfo-ysf-quick-data-type.patch')
	git_apply(tree, 'vfo-scan-limits-and-digital-sweep.patch')
	git_apply(tree, 'dmr-fast-empty-scan.patch')
	git_apply(tree, 'low-band-fm-bandwidth.patch')
	if dstar:
		git_apply(tree, 'dstar-quick-width.patch')
	git_apply(tree, 'dm32-bench-tx-1p25m.patch')
	git_apply(tree, 'vfo-am-rx.patch')
	git_apply(tree, 'ysf-auto-vfo-deviation.patch')
	git_apply(tree, 'dm32-satcom-rx-memories.patch')
	git_apply(tree, 'release-decode-captures.patch')
	git_apply(tree, 'release-mmdvm-captures.patch')
	if dstar:
		git_apply(tree, 'release-decode-dstar.patch')
		git_apply(tree, 'issue108-dstar-mic-gain.patch')
	git_apply(tree, 'issue105-channel-tx-contact.patch')
	git_apply(tree, 'fm-mdc-roger.patch')
	git_apply(tree, 'signaling-tones.patch')
	# Optional speaker-only startup sequence (key 0x000C), from upstream
	git_apply(tree, 'custom-tones.patch')
	git_apply(tree, 'issue117-tx-mic-gain.patch')
	git_apply(tree, 'dm32-color-startup-image.patch')
	if dstar:
		git_apply(tree, 'issue117-dstar-mic-gain-tests-docs.patch')
	for name in RELEASE_VARIANTS[1:]:
		shutil.copyfile(VARIANT_DIR / (name + '.mk'), tree / 'config/variants' / (name + '.mk'))
	git_apply(tree, 'issue120-module-config.patch')
	for header in ('monitor_cw.h', 'monitor_session.h'):
		shutil.copyfile(ROOT / 'experimental/monitor-cw' / header, tree / 'core/radio' / header)
	for patch in ('monitor-scan-runtime.patch', 'issue120-cw-envelope.patch', 'issue120-monitor-cw-ui.patch',
	              'monitor-scan-air-validation.patch'):
		git_apply(tree, patch)
	git_apply(tree, 'dm32-kiss-tnc-afsk.patch')
	git_apply(tree, 'nxdn-scan-call-replay.patch')
	git_apply(tree, 'issue121-aprs-dual-watch.patch')
	git_apply(tree, 'issue119-tier3-rx.patch')
	# Upstream 4ebc641: Motorola SMS prefix, M17 voice deadline, mic-gain range, FM squelch.
	git_apply(tree, 'dmr-tms-text-prefix.patch')
	git_apply(tree, 'issue118-m17-voice-deadline.patch')
	git_apply(tree, 'issue117-mic-gain-range.patch')
	if dstar:
		git_apply(tree, 'issue117-dstar-gain-range-test.patch')
	git_apply(tree, 'dm32-fm-rx-squelch.patch')
	git_apply(tree, 'issue130-scan-digital-monitor.patch')
	if dstar:
		git_apply(tree, 'issue133-dstar-pcm-preamp.patch')
	git_apply(tree, 'nearby-repeaters-aprs-frame.patch')
	git_apply(tree, 'aprs-scope-waterfall.patch')
	git_apply(tree, 'gps-list-mixed-rx.patch')
	shutil.copyfile(ROOT / 'experimental/sonde/imet.h', tree / 'core/aprs/imet.h')
	git_apply(tree, 'imet-sonde-rx.patch')
	git_apply(tree, 'issue127-131-139-dmr.patch')
	git_apply(tree, 'issue125-pin-migration.patch')
	git_apply(tree, 'zone-priority-caller-display.patch')
	git_apply(tree, 'scan-channel-number.patch')
	git_apply(tree, 'ui-zone-scratch.patch')
	if dstar:
		git_apply(tree, 'dstar-tx-destination.patch')
	git_apply(tree, 'dmr-rx-id48.patch')
	run('python3', ROOT / 'tools/adapt_portrait_ui.py', tree)
	git_apply(tree, 'issue-fixes-nov29.patch')
	git_apply(tree, 'satellite-tracking.patch', '-C2')
	git_apply(tree, 'monitor-dmr-control.patch')
	# P25/NXDN: contact names for the called group; a late-entered trunked call keeps its grant's group; an NXDN
	# channel with no contact calls all (#155, #156)
	# -C1: the Chinese mixed-font hunk sits in this patch's three-line context (draw_talk).
	git_apply(tree, 'issue155-156-air-talk-names.patch', '-C1')
	git_apply(tree, 'issue159-radio-regressions.patch')
	if dstar:
		git_apply(tree, 'issue159-dstar-integration-tests.patch')
	# Digital RX level "Auto": a gain for quiet decoded voice (DMR, NXDN, YSF, P25, M17, D-STAR)
	git_apply(tree, 'digital-rx-auto-level.patch')
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'apply', '--binary', '--unidiff-zero', PATCH_DIR / 'issue159-chinese-translations.patch', cwd=tree)
	git_apply(tree, 'ysf-wiresx.patch')
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	git_apply(tree, 'dmr-crc-diagnostics.patch', '-C1')
	git_apply(tree, 'm17-fixed-rx.patch', '-C1')
	git_apply(tree, 'nxdn48-hotspot-interop.patch')
	git_apply(tree, 'issue155-nxdn-rx-list.patch')
	git_apply(tree, 'fm-mdc-ptt-default.patch')
	# Dual watch: the selected VFO keeps its manual AM RX in the UI while the receiver is on the other channel (#166)
	git_apply(tree, 'issue166-dual-watch-vfo-am.patch')
	git_apply(tree, 'vox-talkaround-nxdn-ran-only.patch')
	# Keep live caller and destination names visible in monitored and Large Text Home layouts (#174).
	git_apply(tree, 'issue174-home-caller.patch')
	# Show M17 RX metadata, preserve scan stops, and expose D-STAR DV slow-data settings.
	git_apply(tree, 'issue187-m17-rx-metadata.patch')
	git_apply(tree, 'scan-dstar-am-ui.patch')
	if dstar:
		git_apply(tree, 'dstar-slow-data-tests.patch')
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	git_apply(tree, 'scan-dstar-translations.patch')
	git_apply(tree, 'monitor-dmr-voice-without-lc.patch')
	git_apply(tree, 'p25-trunk-rx-groups.patch')
	git_apply(tree, 'm17-hotspot-voice.patch')
	# Retain received D-STAR text/positions and expose monitor toggle / scan skip on short or held keys.
	git_apply(tree, 'dstar-rx-side-keys.patch')
	if dstar:
		git_apply(tree, 'dstar-rx-integration-tests.patch')
	git_apply(tree, 'remove-diagnostic-logging.patch')
	# Optional, persistent Classic visual style; no factory assets or codec material.
	git_apply(tree, 'classic-ui.patch')
	git_apply(tree, 'about-maintainers.patch')
	# Fuzz: the Classic UI follow-up descends into draw_home, where this fork's Chinese text and P25 activity list
	# moved the lines it quotes, and git apply -C2 refuses what patch -F3 places.
	gnu_patch(tree, 'classic-ui-multimode-followup.patch')
	git_apply(tree, 'tools-visible-shortcuts.patch', '-C1')
	git_apply(tree, 'dec02-radio-cps.patch', '-C1')
	# M17 RX: the high-fidelity integer Codec 2 3200 decoder (CONFIG_M17_HIFI_DEC, on with M17), not the fixed-point
	# spectral synthesis: 18 dB SNR against the floating-point decoder instead of 5 to 6, full level, 19 KB more flash
	git_apply(tree, 'm17-codec2-hifi-decoder.patch', '-C2')
	# Debug link view section m17: the call heard, Codec 2's encode and decode times, the voice path counters
	git_apply(tree, 'm17-debug-view.patch')
	# MMDVM hotspot as an M17 modem (CONFIG_HOTSPOT_M17): host-coded frames on air, raw frames up, no FEC in the radio.
	# Its screen: M17, the CAN and the last call from each LSF; RX locks only on an LSF or a confirmed stream sync
	git_apply(tree, 'hotspot-m17.patch')
	# M17 '#' addresses: "#PARROT" is 40^9 plus base-40 of the up to 8 characters after the '#', sent and shown
	git_apply(tree, 'm17-hash-address.patch')
	git_apply(tree, 'dm32-dtmf-gnss-home-frequency.patch')
	git_apply(tree, 'dm32-gps-bds-default.patch')
	# RadioFoundry 108d464b (Spencer Fowler N4NQV): admit fast simplex replies.
	git_apply(tree, 'dmr-simplex-echo.patch')
	git_apply(tree, 'dm32-rx-iq-readback.patch')
	git_apply(tree, 'dec04-dm32-issue-fixes.patch', '-C2')
	if dstar:
		git_apply(tree, 'dec04-dstar-callsign.patch')
	git_apply(tree, 'compact-last-heard-callsigns.patch', '-C2')
	git_apply(tree, 'codeplug-general-identity.patch')
	# Key editor contributed by javibri in #241, adapted to the current settings layout.
	git_apply(tree, 'vfo-key-types.patch')
	git_apply(tree, 'vfo-monitor-default.patch')
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	git_apply(tree, 'vfo-key-types-es.patch', '-C1')
	# Manual Type-C grants table contributed by javibri in #251.
	git_apply(tree, 'nxdn-trunk-table.patch')
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	git_apply(tree, 'nxdn-trunk-table-es.patch')
	git_apply(tree, 'home-monitor-ysf-cps.patch')
	# -F3: the fork's CJK and UTF-8 patches add catalog entries before this one's, and git apply has no fuzz
	gnu_patch(tree, 'digital-speaker-eq.patch')
	git_apply(tree, 'clone-roger-mode.patch')
	git_apply(tree, 'dmr-return-ysf-frame-total.patch')
	git_apply(tree, 'dm32-dtmf-mic.patch')
	git_apply(tree, 'ysf-auto-channel-deviation.patch', '-C0')
	git_apply(tree, 'ysf-hotspot-deviation.patch', '-C0')
	# Orange text on black across Home and menus, compatible with older saved preferences.
	git_apply(tree, 'black-orange-theme.patch')
	# Optional D-STAR microphone tone, preserving the existing sound at Normal.
	if dstar:
		git_apply(tree, 'dstar-tx-eq.patch')
	git_apply(tree, 'ysf-hotspot-channel.patch', '-C0')
	# Privacy editor contributed on DM-32 issue 262.
	git_apply(tree, 'channel-privacy-keys.patch')
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	git_apply(tree, 'channel-privacy-keys-es.patch')
	git_apply(tree, 'dec05-radio-fixes.patch')
	# Tier III owns the system ID, granted slot and access; never send a conventional repeater wake-up.
	git_apply(tree, 'tier3-grant-parameters.patch')
	git_apply(tree, 'tier3-access-alignment.patch')
	git_apply(tree, 'tier3-send-completion.patch')
	# Scan every enabled receive band, including analog-only ranges, while keeping the selected VFO mode.
	git_apply(tree, 'scanner-all-rx-bands.patch')
	git_apply(tree, 'dm32-scan-full-range.patch')
	git_apply(tree, 'frequency-scan-morse-ui.patch')
	git_apply(tree, 'signal-tools-defaults.patch')
	git_apply(tree, 'signal-tools-docs.patch')
	# Morse listens to received FM audio independently of APRS, with explicit RF-envelope fallback.
	for patch in ('morse-fm-rx-platform.patch', 'morse-audio-dsp.patch',
	              'morse-audio-receive.patch', 'morse-rx-source-ui.patch', 'morse-request-test.patch'):
		git_apply(tree, patch)
	git_apply(tree, 'ysf-station-info.patch')
	git_apply(tree, 'auto-digital.patch', '-C1')
	run('git', 'apply', '--binary', '-C1', PATCH_DIR / ('auto-digital-dstar.patch' if dstar else 'auto-digital-nodstar.patch'), cwd=tree)
	git_apply(tree, 'auto-mappings.patch', '-C1')
	git_apply(tree, 'aprs-gps-beacon.patch')
	git_apply(tree, 'dm32-fm-noise-scale.patch')
	git_apply(tree, 'dual-am-ysf-dgid.patch')
	git_apply(tree, 'p25-grant-diagnostics.patch')
	git_apply(tree, 'nxdn-trunk-scrambler-rx.patch')
	git_apply(tree, 'morse-send-key-tone.patch')
	git_apply(tree, 'aprs-rx-mute.patch')
	git_apply(tree, 'monitor-analog-listen.patch')
	git_apply(tree, 'squelch-default-quick-menu.patch')
	git_apply(tree, 'dtmf-sidetone.patch')
	git_apply(tree, 'p25-hotspot-rx-padding.patch')
	# P25 Phase 1: receive Motorola patch grants through the configured talkgroup filter.
	git_apply(tree, 'p25-motorola-patch-rx.patch')
	git_apply(tree, 'dm32-defer-keyed-rx-status.patch')
	git_apply(tree, 'cps-bulk-dmr-privacy.patch')
	git_apply(tree, 'cps-protected-backup.patch')
	git_apply(tree, 'p25-ignore-stale-voice-terminator.patch')
	git_apply(tree, 'nxdn-encrypted-voice-rx.patch')
	git_apply(tree, 'aprs-fm-dmr-setup.patch')
	# vfo-key-types-es.patch is not applied: its context no longer matches after the i18n sync above (CI: es.po:450),
	# and the fork keeps no Spanish catalog to carry its entries. The key types themselves come with vfo-key-types.patch.
	# Pinyin text entry's index, rebased on this stack (the older per-feature patches were folded in when the
	# author's WIRES-X and Classic UI work landed). The catalogs themselves are copied in further down.
	gnu_patch(tree, 'zh-data.patch')
	# The glyph table is generated (tools/cjkfont.py over the catalogs and tools/cjk_names_zh.txt) and kept as a file:
	# rebuilding it needs the CJK font, which a release build should not depend on.
	shutil.copyfile(ROOT / 'integration/fonts/cjk_font_data.c', tree / 'core/ui/cjk_font_data.c')
	# Pinyin text entry, the APRS frequency the operator types, and the host tests for both.
	gnu_patch(tree, 'pinyin-aprs.patch')
	# The portrait call helpers are only used by the YSF screens: the DMR portrait TX above them is switched off
	# with #if 0, so a DMR-only build saw them as unused (zero warnings, docs/dev/contributing.md).
	gnu_patch(tree, 'portrait-helper-guard.patch')
	# Home's P25 activity list: the calls heard on the channel, as the DMR Home screen already lists them, and its
	# uiFlowTest flows.
	gnu_patch(tree, 'p25-home-recent.patch')
	# Text messages outside Latin-1: the radio's text is UTF-8, and TMS, ETSI IP text and short data text carry it
	# as UTF-16 (short data only when the text is not Latin-1).
	gnu_patch(tree, 'sms-utf8.patch')
	# 'portrait_calls' has no caller left once the DMR portrait TX is off: the guard above only narrowed the build
	# that warned, so remove the function ('a definition takes the guard of its callers', and it has none).
	gnu_patch(tree, 'portrait-calls-unused.patch')
	# A message of your own from the Messages screen: a DMR ID typed there, the text kept under the presets until it is
	# sent, and "New APRS message" always there so an APRS message can be started without a station heard.
	# Our text-entry change (DMR ID as a message prefix) rides in fork-features.patch now: upstream moved the
	# guard around text_draw twice, and a patch of its own broke on every move
	# gnu_patch(tree, 'msg-compose.patch')
	# The strip marks encryption only: the clear-voice square that issue53-clear-voice.patch put after the mode is gone,
	# and the ID composer's title no longer repeats the "To" its prefix already says.
	gnu_patch(tree, 'clear-voice-off.patch')
	# Every digital mode opens the call page DMR has (who calls, where it goes, the signal), from one drawing code
	# and each mode's own fields: the P25/YSF pages only showed a call the strip did not fit.
	gnu_patch(tree, 'call-page-all-modes.patch')
	# The DM-32UV names its power levels in watts and ramps the PA on the calibration rows (upstream #1049): five
	# levels, 500 mW to 8 W UHF / 9 W VHF, the lowest a fixed drive over the PA's turn-on
	gnu_patch(tree, 'dm32-power-watts.patch')
	# The status strip has a clock: the RTC on I2C2 (the DM-32UV carries one on a coin cell), the battery figure
	# inside its icon when the owner wants it, and the icon flush right.
	gnu_patch(tree, 'rtc-strip-clock.patch')
	# The CJK face: 2,571 characters at 16x16, two bits a pixel, packed with a per-column Huffman code and a
	# repeat-the-line above code, so Chinese text stays sharp in 61 KB of flash instead of a 1-bit 82 KB table.
	gnu_patch(tree, 'cjk-aa-font.patch')
	# One unprotected bit in a voice burst's slot type used to mark a whole call encrypted and silence it, and the
	# marking stuck after the next clear link control arrived: a clear talker was muted after a few words.
	gnu_patch(tree, 'dmr-privacy-noise.patch')
	# The received signal reads on the S meter's scale on Home and the call page (S9 -93 dBm, 6 dB a unit below, 10 dB
	# steps above, S0 for no reading), the bar beside it the relative strength it always was; the tools that measure,
	# the RSSI graph and the lists in the menus, keep dBm.
	gnu_patch(tree, 's-meter.patch')
	# The idle heartbeat is a switch of its own, not a fourth Status LEDs value, and the LEDs dim to Low, Medium, High
	# or Maximum through a software duty cycle in the platform (their pins have no PWM channel): the core hands the
	# board one brightness, and a board without hal_power_t.led_brightness keeps them at full.
	gnu_patch(tree, 'led-blink-brightness.patch')
	# The startup image covers the whole panel: 240x320 at 8 bits a pixel with 256 colors, past the codeplug's span
	# in the open-firmware flash, read a band of rows at a time and written straight to the panel so the insets do
	# not crop it. The 128x128 16-color record stays as the fallback.
	gnu_patch(tree, 'splash-full-256.patch')
	# The site is published for the one radio this fork ships: site/build.py --board leaves the others out of the
	# radio list, and RFOUNDRY_SITE_URL puts the fork's address in og:url and the hreflang links.
	gnu_patch(tree, 'site-dm32-only.patch')
	# The fork's own features on top of everything above: the callsigns learned from talker aliases
	# (core/dmr/dmr_alias_db.c, the learned-callsign page under Advanced), the idle light's breathe mode, the
	# "Radio's" and TS2 " late" wording, and the block of the old tree's LED UI it replaces.
	gnu_patch(tree, 'fork-features.patch')
	# The Home strip's plasma polish: the selected tab a quarter dimmer than the text so the black labels read on the
	# tube, the GPS dish redrawn at the panel's own resolution (the fork drew it from lines, which muddle below five
	# rows), and the gate icon's color test. It sits after every patch that writes a catalog, so it rewrites zh.po in
	# the tree the sync below accepts.
	gnu_patch(tree, 'plasma-strip-polish.patch')
	# The beep timing work: a pattern's rate from the audio driver's own drop count (the radio task's poll and the
	# audio blocks are different clocks), the stream-lost handshake so a stopped stream ends its pattern cleanly
	# (core/radio/beep.c beep_stream_lost, called from ambeVoice.c's stop paths), the voice stream taking the beep's
	# PCM route over, and the debug link's beep.preempted/beep.skipped view lines. The host tests
	# (tests/host/radioFeaturesTest.c, tests/host/ambeVoiceTest.c) carry the rollback-verified cases.
	# The beep timing work: a pattern's rate from the audio driver's own drop count (the radio task's poll and the
	# audio blocks are different clocks), the stream-lost handshake so a stopped stream ends its pattern cleanly
	# Busy channel lockout sees the open squelch (upstream #1372, 2e8d41eb0): ptt_down() ran tx_check()
	# after end_reception(), so carrier-mode BCL keyed over the call the radio was playing. The host test
	# carries the noise-between-lines and the squelch-0 cases.
	gnu_patch(tree, 'bcl-open-squelch.patch')
	# Dual watch Home: no DW strip chip (Home's A/B blocks say the watch), and a pane with a call
	# lights its whole block in the RX color; a busy pane with no call decoded keeps its colors
	gnu_patch(tree, 'dual-watch-ui.patch')
	# Dual watch fixes backported from upstream: shown_mode() names a Tier III channel's record's DMR (defensive;
	# the watch refuses a trunked channel on both layers), the view a key acts on is the selected channel's even
	# when the receiver just moved (#1013), and Up/Down set to Talk target steps the talk targets on dual Home.
	# The tests carry the Tier III refusal and the hop cases (the hop:a|b sim directive).
	gnu_patch(tree, 'dw3-fixes.patch')
	# The mic PCM's digital gain and peak limiter before the AMBE+2 encoder (upstream #1036, adapted): the board
	# gives mic_pcm_db (DM-32: 12 dB, this radio's AMBE speech decoded about 13 dB faint), the encoder's block runs
	# dsp/miclimit.h — a quiet voice lifted unchanged, a shout held under the ceiling with a slow release. DMR only:
	# this fork's P25 path keeps its own soft-knee calibration. miclimitTest.c and the ambeVoiceTest Q8 cases ride
	# along.
	# The beep's stream handoff (the fork's own; the retired beep-timing patch's timing anchor is gone): the voice
	# stream takes the speaker route over from a beep's own stream before its first block, and a stream the voice
	# path stops tells beep.c so a half-played pattern is dropped rather than hung. No timing anchor here — the
	# beep service runs on the tick, as upstream's does.
	gnu_patch(tree, 'beep-stream-handoff.patch')
	# The mic PCM's digital gain and peak limiter before the AMBE+2 encoder (upstream #1036, adapted): the board
	# gives mic_pcm_db (DM-32: 12 dB, this radio's AMBE speech decoded about 13 dB faint), the encoder's block runs
	# dsp/miclimit.h — a quiet voice lifted unchanged, a shout held under the ceiling with a slow release. DMR only:
	# this fork's P25 path keeps its own soft-knee calibration. miclimitTest.c and the ambeVoiceTest Q8 cases ride
	# along.
	gnu_patch(tree, 'mic-pcm-limiter.patch')
	# DMR: the EMB PI bit is not a privacy flag (upstream f96c21ce0, #1524): it is the pre-emption and power control
	# indicator, which a repeater sets on burst F with a reverse channel, clear calls too. The fork's own debounce
	# against the same symptom goes with it. The tests carry the clear call with the bit set playing whole.
	gnu_patch(tree, 'emb-pi-not-privacy.patch')
	# FM squelch: hold through voice peaks (upstream 18fdd2923, #918): on a 12.5 kHz channel a fricative raised the
	# noise reading over the close line while the carrier stayed put, so the squelch chopped the audio. The hold rides
	# the fork's own open/close margins.
	gnu_patch(tree, 'fm-squelch-peaks.patch')
	# Shared PTT: noise on the programming cable's serial line no longer keys the radio (upstream 3af567842, #1525):
	# the gate looked at flagged characters only after a press, so a low-reading square pressed after the 20 ms hold.
	# Flagged characters during the hold now restart it; the host test carries the square and a bouncing key.
	gnu_patch(tree, 'shared-ptt-noise.patch')
	# Radio: the DMR target is fixed while the radio is busy (upstream f334507df, #1548): a target chosen mid-over
	# changed the screen while the air kept the old destination.
	gnu_patch(tree, 'dmr-target-fixed.patch')
	# DMR: a dedicated reverse channel burst's cease is obeyed the first time (upstream 468d9bc25, #1559; ETSI TS 102
	# 361-2 6.3.4/6.3.5). An embedded RC still needs its second copy (its 7-bit CRC alone is 1 in 128).
	gnu_patch(tree, 'dmr-rc-cease.patch')
	# DMR: direct-mode calls stay on their own timeslot (upstream 00850f128, #1551, #509): a TS2 late-entry LC could
	# open a busy call on the other slot, and a modem relabeling its slot mid-call cut the last bursts.
	gnu_patch(tree, 'dmr-direct-slot.patch')
	# Host link: the task rests when the idle task (the watchdog's feeder) is shut out (upstream eb6b0e365, #1361): a
	# long codeplug read on a busy CPU tripped the hang check.
	gnu_patch(tree, 'hostlink-idle-rest.patch')
	# P25 trunking: Home says when a Phase 2 call is skipped (upstream 16d5ab0e5, #1694) — the follower refuses a TDMA
	# grant and the radio sat on the control channel with nothing on the screen saying why.
	gnu_patch(tree, 'p25-phase2-notice.patch')
	# DMR Tier III: registration, de-registration and random access (upstream c4a675d79, #1557): barred slots cost no
	# try, de-registration has its own T_Dereg, and a registration with no answer resumes hunting.
	gnu_patch(tree, 't3-registration.patch')
	# APRS: the wait after a failed transmission is cleared once, not compared again (upstream 7fe2fbab3, #1504): an old
	# stamp 24.8 days on reads as still to come and nothing is sent.
	gnu_patch(tree, 'aprs-retry-uptime.patch')
	# The master power no longer shows as a temporary setting (upstream 95db89f93, #1388): the dot follows the radio's
	# RADIO_TEMP_POWER flag instead of a comparison with the channel's own level.
	gnu_patch(tree, 'power-dot-flag.patch')
	# HR_C7000: CTCSS at 375 Hz and the 1750 Hz burst at 1.5 kHz (upstream 72242ab0c, #1420); DCS steps aside while a
	# tone plays, since the chip reads the deviation field as signed with DCS on.
	gnu_patch(tree, 'hrc7000-tone-levels.patch')
	# APRS: the settings copy out of the radio task's deepest path (upstream 3bbaa6bb3's APRS half, #945); the host
	# task's stack half is already covered by this configuration.
	gnu_patch(tree, 'aprs-stack-depth.patch')
	# DM-32UV: DMR receive levels on the classic RF section (upstream 3c06a5aab #1755, 606f3fe3a #1763) — the AF level
	# into the modem at 8 instead of FM's 15 and the modem's receive gain at 0x4C: a strong carrier no longer puts the
	# AF input on its rails and DMR holds sync out to 2.5 kHz off.
	gnu_patch(tree, 'dm32-dmr-rx-level.patch')
	# DMR data: reject invalid block coding rates (upstream cb61ae59d, #1567). A peer could hand us a 3/4 block after
	# 1/2 blocks and the receive path copied 6 octets past what it expected into the packet buffer; a response's data
	# is Rate 1/2 and is checked now too. Memory safety, so it rides before anything else of its kind.
	gnu_patch(tree, 'dmr-data-rates.patch')
	# Dual watch: the arrows stay the zone keys where the board has an A/B key (upstream c39cf39f8, #1526); the
	# A/B test is the ui_svc_ab_key() hook dw3-fixes.patch declares.
	gnu_patch(tree, 'dw-zone-keys.patch')
	# The 13 Dec upstream batch, one patch because the pieces share files and review: #1442 (DMR-glue poll read),
	# #1761 (no beep fault without a modem), #1790 (the CPS open firmware request's header count), #1609 (leaving a
	# scan stop ends its DMR reply window), #1432 (battery saver keeps an RX tone's channel open), #891 (P25 voice
	# sends its speaker route on start), #703 (USRP stays off), #1452 (the lowest power level follows the radio's own
	# calibrated rows), plus the HIL and spec text they brought.
	gnu_patch(tree, 'upstream-batch.patch')
	# Status bar: the GPS satellite, 11 columns by 13 rows. The fork draws its own instead of upstream's dish, and a
	# satellite drawn as outlines merges into a block at this height, so the shape is three bars joined by single dots.
	gnu_patch(tree, 'gps-status-icon.patch')
	# Settings > Display: a seventh theme, P1, the amber tube's drawing under the green phosphor an older scope tube
	# wears (10.5 / 7.0 / 5.2 / 3.4 / 1.6 : 1 on its face, the same ladder). Its own home_flags bit keeps the original
	# theme byte at Dark for older firmware, the way themes 4 and 5 do.
	# Tests name what the board does, not the board: check_generic.py (AGENTS.md rule 4) reads these files too.
	gnu_patch(tree, 'test-names.patch')
	gnu_patch(tree, 'p1-theme.patch')
	# APRS news reaches the owner the way a DMR message does: a banner (message with its text, a station the
	# engine has never heard) with the message tone, # opens the reply or the heard list (ui_app.c's poll reads
	# the engine's station and unread counts; the sim stands in with "aprs:newstation" and a one-shot pulse).
	gnu_patch(tree, 'aprs-banner.patch')
	# The APRS tocall moves from the experimental APZRDF to the registered APRDF? block, one character per
	# radio (docs/spec/aprs.md 4.2): board.toml carries it, the Makefile passes it to C and refuses a build
	# without a valid one, the bench talks APZTST, and the debug link answers aprs.tocall (HIL test_aprs.py).
	gnu_patch(tree, 'aprs-tocall.patch')
	# POCSAG 1200 baud paging (core/pocsag, docs/spec/pocsag.md): the codeword and batch layers, the
	# codeword test, and Settings > Advanced > Paging test, which builds one batch and decodes it back so
	# the codec can be tried on the radio. The receive half follows the board's FM audio; nothing transmits.
	gnu_patch(tree, 'pocsag-debug-ui.patch')
	# The receiver behind that screen (core/pocsag/pocsag_rx.c): the board's FM receive audio (hal_afsk.h, the
	# path APRS RX reads) sliced at zero into 1200 baud NRZ, the batch found by its sync code, and the screen's
	# listening state. Receive only; nothing renders a batch for transmit (docs/spec/pocsag.md 6, 8).
	gnu_patch(tree, 'pocsag-receive.patch')
	# The catalogs are fork assets: upstream rewrites them as it adds keys, and a patch that carries one has to be
	# rebased on every catalog change (a sync moves every entry, so the diff is the whole file). They go in whole,
	# and the sync below adds whatever is new. Spanish, French and Italian are not built here (LANG_ES is off below),
	# but the check reads every catalog, so their entries for the fork's keys live here too.
	# DM-32UV: DTMF digits go out without the local sidetone (upstream bbb873d34).
	gnu_patch(tree, 'dtmf-sidetone-off-air.patch')
	# Stock codeplugs store DCS as BCD; decode it instead of reading decimal (upstream 0cf343db9).
	gnu_patch(tree, 'stock-dcs-bcd.patch')
	# Zone scan lists on the DM-32 (upstream 44d977882).
	gnu_patch(tree, 'dm32-zone-scan-lists.patch')
	# APRS AFSK: equalise mark and space deviation on the DM-32 (upstream dcacb2a59, re-added 3edd0a45c).
	gnu_patch(tree, 'afsk-twist.patch')
	# YSF: start voice after the frame that carries it (upstream 6e0d6a1ba).
	gnu_patch(tree, 'ysf-voice-start.patch')
	# DM-32 air band: unmute the receive audio (upstream dm32-airband-unmute).
	gnu_patch(tree, 'dm32-airband-unmute.patch')
	# APRS: the beacon carries the symbol the channel asks for (upstream 597872960).
	gnu_patch(tree, 'aprs-symbol-comment.patch')
	# APRS: the heard station's card, and the last hops it arrived through.
	gnu_patch(tree, 'aprs-station-card.patch')
	# The new-station alert, and every message banner, as a popup centered on the screen.
	gnu_patch(tree, 'aprs-popup.patch')
	# Home from a menu returns to the home screen, not one level up (upstream d34f75758).
	gnu_patch(tree, 'fast-keys-home.patch')
	# GPS: show the grid square as MGRS as well as Maidenhead (upstream 6e65ccf4b).
	gnu_patch(tree, 'gps-mgrs.patch')
	gnu_patch(tree, 'hrc7000-air-tx-pre-on.patch')		# HR_C7000: an air transmission uses the chip's tx_pre_on
	gnu_patch(tree, 'fd6818-afc.patch')  # AFC off in the FM table: air band, issue #701
	gnu_patch(tree, 'dmr-sfr-hangtime-terminator.patch')  # a terminator ends the hang time
	gnu_patch(tree, 'zone-rose.patch')
	gnu_patch(tree, 'aprs-split.patch')
	gnu_patch(tree, 'aprs-position-popup.patch')
	gnu_patch(tree, 'pocsag-auto-rx.patch')
	gnu_patch(tree, 'pocsag-baseband.patch')
	gnu_patch(tree, 'ui-ptt-recent-highlight.patch')  # the recent-call row stays lit under PTT
	gnu_patch(tree, 'pocsag-text-choice.patch')  # preserve the numeric and text candidates across batches
	gnu_patch(tree, 'pocsag-tools.patch')  # Tools entry and receiver diagnostics
	gnu_patch(tree, 'pocsag-menu.patch')  # Paging menu and receive screen; transmit is added after the receive patches
	gnu_patch(tree, 'pocsag-bb-only.patch')  # Paging uses the baseband receiver, not the APRS audio tap
	gnu_patch(tree, 'pocsag-tx.patch')  # separately gated 1200/2400-baud digital paging transmit
	# Shared position popups, per-mode display switches, and paging TX's channel-policy checks.
	gnu_patch(tree, 'popup-and-paging-fixes.patch')
	if dstar:
		gnu_patch(tree, 'popup-and-paging-dstar.patch')  # checked D-STAR position ingestion and its source-dependent tests
	# Classic flows must find the actual style row after protocol-dependent position-popup switches.
	git_apply(tree, 'classic-popup-navigation.patch')
	# Upstream fixes ported 2026-12-23 (the upstream commits are noted per patch).
	# DMR: a changed TX time-out takes effect without reselecting the channel (#1845).
	git_apply(tree, 'dmr-tot-setting-live.patch')
	# DMR TX: voice LC first and through long overs (#904).
	git_apply(tree, 'dmr-tx-voice-lc-priority.patch')
	# Radio: the FM monitor latch ends when the channel changes (#2092).
	git_apply(tree, 'fm-monitor-latch-channel-change.patch')
	# Radio: field bug fixes (#2171).
	git_apply(tree, 'radio-field-bug-fixes.patch')
	# Radio: a full queue keeps a settings change (#2166).
	git_apply(tree, 'radio-full-queue-settings.patch')
	# Air: fit search and framer sync-match shortcuts from the P25 Phase 2 restart fix (#2177); the fork has no
	# Phase 2 air path, so only the shared air files ride along.
	git_apply(tree, 'air-softmodem-fit-search-perf.patch')
	# Upstream fixes ported 2026-12-23 (second batch; the upstream commits are noted per patch).
	# P25: receive Tier III without a radio ID (#1290).
	git_apply(tree, 'p25-tier3-receive-without-id.patch')
	# P25: hear the RX group list on trunked channels (#1808).
	git_apply(tree, 'p25-trunk-rx-group-list.patch')
	# P25 trunking: follow patch and simulselect calls for the selected talkgroups (#1887).
	git_apply(tree, 'p25-trunk-follow-patch-simulselect.patch')
	# The follower now owns manufacturer regroup messages; the bench uses the public TSBK API.
	git_apply(tree, 'p25-bench-tsbk-api.patch')
	# Radio: receive and message fixes (#2146).
	git_apply(tree, 'radio-receive-message-fixes.patch')
	# Quick menu Tone: show both tones, apply what the editor shows (#2095).
	git_apply(tree, 'quick-menu-tone-editor.patch')
	# Codeplug: fast trunked loads and key lookups (#2156).
	git_apply(tree, 'codeplug-fast-trunked-loads.patch')
	# Position: a fix long out of date is forgotten (#1505).
	git_apply(tree, 'position-expiry-forgotten.patch')
	# Position: altitude of the fixed position (#1640).
	git_apply(tree, 'position-fixed-altitude.patch')
	# GPS: degrees and decimal minutes (#1901).
	git_apply(tree, 'gps-degrees-decimal-minutes.patch')
	# UI: hide GPS receiver controls without GPS (#1840).
	git_apply(tree, 'ui-hide-gps-without-gps.patch')
	# UI: signal meter keeps its length (#1477).
	git_apply(tree, 'ui-signal-meter-width.patch')
	# UI: signal icon visible in High contrast (#2124).
	git_apply(tree, 'ui-signal-icon-high-contrast.patch')
	# Receive tools: explicit unknown-signal policy and a compact, custom-frequency paging form.
	git_apply(tree, 'receive-tools-usability.patch')
	# Selected upstream scan and dual-watch correctness fixes, preserving the fork's receive paths.
	git_apply(tree, 'upstream-scan-sync.patch')
	# YSF Rooms: node directory, search, paging, and long/multiblock reply compatibility.
	git_apply(tree, 'ysf-rooms-sync.patch')
	# Keep the fixed replay window in bounds and the full-mode radio stack above its checked chain.
	git_apply(tree, 'scan-wx-memory-budget.patch')
	# The startup preview shows the same picture startup draws, the full-panel image straight to the panel when the
	# radio has one: the frame doesn't go through the frame buffer, so the UI loop ends it with gfx_frame_direct
	# instead of a flush, and a preview-return frame repaints every row.
	gnu_patch(tree, 'splash-preview-full.patch')
	# YSF: independent RX/TX DG-ID tiles and the existing Rooms/local controls in one menu.
	git_apply(tree, 'ysf-quick-sync.patch')
	# FM start tone on a board whose speaker cannot sound while transmitting FM: play it before keying (#974).
	git_apply(tree, 'fm-prekey-start-tone.patch')
	# The mic gate: a beep's echo kept off the air until the speaker has dropped for 60 ms (#561, #2057).
	git_apply(tree, 'beep-mic-echo-gate.patch')
	# DMR emergency: a failed alarm repeat still reports when the sequence ends, and received emergency calls are
	# published every poll, with a 30 s window for each of the eight most recently active sources (#1549, #2191).
	git_apply(tree, 'dmr-emergency-alerts.patch')
	# FM tones: save on OK or *, discard on BACK (#2095).
	git_apply(tree, 'fm-tone-docs.patch')
	# RTC: the strip reads the chip once a minute, just after the minute ticks, and at once after a write.
	git_apply(tree, 'rtc-minute-read.patch')
	# Host tests: the radio-core link has no UI task, so it stubs the clock's next-read reset.
	git_apply(tree, 'rtc-host-link.patch')
	# POCSAG: receive rate selector, accepted-page alert, and APRS settings lifetime; keep the existing TX/RX paths.
	git_apply(tree, 'pocsag-aprs.patch')
	# FM quick-squelch save on OK or * (#2095-style save/discard), docs and a host test.
	git_apply(tree, 'ui-misc.patch')
	# Zone members: long-press a zone to edit its channel list in bulk, one atomic write (#zone bulk edit).
	git_apply(tree, 'zone-bulk.patch')
	# NXDN: a green LED only for a played call, never for a control-channel burst (#546).
	git_apply(tree, 'ui-nxdn.patch')
	# YSF on the Factory Classic Home: the zone title row carries its position (upstream 3772f937, #582, #597).
	git_apply(tree, 'ui-home.patch')
	# Signal tools: the iMet sonde shortcut reuses the existing sonde screen (upstream iMet shortcut, #546).
	git_apply(tree, 'ui-imet.patch')
	# AUTO/monitor-scan: protocol mapping for DMR/P25/NXDN only, and a DTMF queue instead of dropping a key.
	git_apply(tree, 'auto-dtmf.patch')
	# Selected satellite correctness, diagnostics, and TLE client fixes; keep the existing store size.
	git_apply(tree, 'satellite-followups-20261226.patch')
	# APRS message parsing, selected-channel scheduling, CPS frequency sync, and the FM position-format switch.
	git_apply(tree, 'aprs-followups-compression-20261226.patch')
	# APRS: the digits run 1..N without wrapping to 0, and Frequency, Symbol and Path open a page of their own (as
	# Paging's rows do) instead of cycling a value on one row. Apply after the APRS patches that add rows.
	gnu_patch(tree, 'aprs-ui-submenus.patch')
	# APRS messages: preserve UTF-8 in the composer and validate encoded text before queueing it.
	git_apply(tree, 'aprs-message-utf8.patch')
	# Selected author follow-up: fit long DMR callers in the large-caller layout.
	git_apply(tree, 'author-followups-20261226.patch')
	# POCSAG Chinese (docs/spec/pocsag.md 4): the composer sends a character of the body as its GB2312
	# pair of 7-bit characters; cjk_font_gb_data.c is generated per build (main, Simplified only).
	# Part 1 runs before the compact table patches, part 2 after them: ui-compact-cjk.patch inserts
	# cjk_font_codepoint() where part 1 would otherwise change the context.
	git_apply(tree, 'pocsag-gb-font.patch')
	# Lossless, switchable read-only table packing; leave all previous patches intact.
	git_apply(tree, 'ui-compact-cjk.patch')
	git_apply(tree, 'ui-compact-pinyin.patch')
	git_apply(tree, 'ui-compact-integration.patch')
	git_apply(tree, 'ui-compact-render-scratch.patch')
	git_apply(tree, 'pocsag-gb2312.patch')
	git_apply(tree, 'pocsag-pager-profiles.patch')
	git_apply(tree, 'menu-options.patch')
	# Rows whose value is a plain two-state switch (on/off, channel/custom, private/group, 1/2) act on OK again;
	# rows whose alternatives need names (protocol, pager, byte order, baud, theme) keep the choice list. Also turns
	# the paging frequency, invert and alert rows into direct toggles, and applies the docs and flow tests.
	git_apply(tree, 'menu-cycles.patch')
	# Upstream fixes ported onto the pinned tree: the HR_C7000 timeslot handlers clear their own interrupt request, so
	# a slot interrupt no longer drops the other slot's, and a direct-mode reply 25 to 125 ms after our last burst is
	# heard (the receive slot sync is released as that burst goes on air).
	git_apply(tree, 'hrc7000-upstream-2027-01.patch')
	git_apply(tree, 'hrc7000-late-calls.patch')
	# Upstream P25 fixes: the control-channel loss check reads the clock inside the follower guard (a newer block can no
	# longer look like a timeout), and while hunting or holding a control channel voice units are ignored until a grant.
	git_apply(tree, 'p25-upstream-2027-01.patch')
	# The preemption test of the port lands between a function head and its body, and it names a trunk type
	# the other mode builds do not have: restore the function and run the check where the trunk is up.
	git_apply(tree, 'p25-upstream-2027-01-fix.patch')
	git_apply(tree, 'p25-control-acquisition.patch')
	# Upstream 2027-01-01: five ID lookups, T_Nosig 10 s, a Tier III system ends dual watch, FM tone burst after a start
	# tone hold
	git_apply(tree, 'upstream-2027-01-01.patch')
	shutil.copytree(ROOT / 'integration/rooms-gallery/docs/ux/screens', tree / 'docs/ux/screens', dirs_exist_ok=True)
	shutil.copytree(ROOT / 'integration/followups-gallery/docs/ux/screens', tree / 'docs/ux/screens', dirs_exist_ok=True)
	for lang in ('zh', 'es', 'fr', 'it'):
		shutil.copyfile(ROOT / 'integration/lang' / (lang + '.po'), tree / 'core/ui/lang' / (lang + '.po'))
	# Signaling tones: air-framed modes can follow the P25 set, and a set start tone replaces the own permit sound.
	git_apply(tree, 'digital-tones.patch')
	# One generator, one stream: the own and the voice streams both read the beep pattern, and two of them advancing
	# it run the tone at twice its rate (the second tone of a double press came out short and fast).
	git_apply(tree, 'beep-owner.diff.patch')
	# Tone audit: a voice stream that stops tells the beep (P25, M17, D-STAR), a permit already sounding is not
	# restarted by the tick's second event, the startup record may name both outputs, and the speaker-only helper is
	# the local one.
	git_apply(tree, 'tone-audit.patch')
	# The P25 records belong to the signaling tone sets, not to DMR: with DMR off and the tones on, the
	# struct member and its helper must still exist.
	git_apply(tree, 'tone-guards.patch')
	# Upstream #1170: a refused PTT silences the broadcast station the radio was hearing.
	git_apply(tree, 'fm-refused-ptt-silence.patch')

	# The patches above moved where a key is first used, and a catalog lists its keys in that order: sync once more so
	# the tree `tools/i18n.py --check` accepts is the tree that is built.
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)
	run('git', 'submodule', 'update', '--init', '--depth=1', 'third_party/FreeRTOS-Kernel', cwd=tree)


def traditional_assets(tree):
	"""The zh_tw image's two fork assets: its catalog and its glyph table (Noto Sans CJK TC, made by
	tools/cjkfont.py --font-index 3 --solid from the Simplified pool converted and the catalog's own text)."""
	shutil.copyfile(ROOT / 'integration/lang/zh_tw.po', tree / 'core/ui/lang/zh_tw.po')
	shutil.copyfile(ROOT / 'integration/fonts/cjk_font_data_tw.c', tree / 'core/ui/cjk_font_data.c')
	run('python3', tree / 'tools/i18n.py', '--sync', cwd=tree)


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


def asset_language(tree, language, *, reuse=False, required=True):
	"""Keep reused generated fonts paired with their selected language."""
	marker = tree / '.rfoundry-ui-language'
	if reuse:
		if not marker.is_file():
			if required:
				raise SystemExit('reused tree has no UI language marker; prepare a new dedicated tree first')
			return
		if marker.read_text(encoding='utf-8').strip() != language:
			raise SystemExit('reused tree has a different UI language; prepare a separate tree for --lang ' + language)
	elif tree.is_dir():
		# A mocked prepare() (the flag-building tests) has no tree to mark yet.
		marker.write_text(language + '\n', encoding='utf-8')


def main():
	ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument('--tree', type=Path, default=ROOT / 'build/current',
	                help='dedicated build directory (must be empty on first use)')
	ap.add_argument('--cross', default=os.environ.get('CROSS', str(ROOT / 'toolchain/bin/csky-elf-')))
	ap.add_argument('--jobs', type=int, default=min(os.cpu_count() or 2, 8))
	ap.add_argument('--variant', choices=RELEASE_VARIANTS, default='full', help='firmware preset')
	ap.add_argument('--lang', choices=('zh', 'zh_tw'), default='zh',
	                help='Chinese script the image carries: zh (Simplified) or zh_tw (Traditional, its own font)')
	ap.add_argument('--without', action='append', choices=OPTIONAL_MODULES, default=[], metavar='MODULE',
	                help='omit a module (repeatable): ' + ', '.join(OPTIONAL_MODULES))
	ap.add_argument('--with', dest='with_modules', action='append', choices=EXPERIMENTAL_MODULES, default=[],
	                metavar='MODULE',
	                help='enable a module (repeatable; Frequency Scan, Morse and paging TX are already on): ' + ', '.join(EXPERIMENTAL_MODULES))
	ap.add_argument('--dstar', action=argparse.BooleanOptionalAction, default=True,
	                help='build experimental D-STAR DV for the VFO and stored channels (RF unverified)')
	ap.add_argument('--no-m17', action='store_true', help='build with CONFIG_M17=n (M17 voice; Codec 2 real time on the MCU unverified)')
	ap.add_argument('--no-mdc1200', action='store_true', help='build with CONFIG_MDC1200=n (MDC-1200 ID on FM channels)')
	ap.add_argument('--bench-tx-1p25m', action='store_true',
	                help='write the 220–230 MHz bench build with a separate name and output directory')
	ap.add_argument('--monitor-cw-tests-only', action='store_true',
	                help='run native Monitor Scan/CW regression tests without fetching or building firmware')
	ap.add_argument('--ui-table-compact', action=argparse.BooleanOptionalAction, default=True,
	                help='losslessly pack UI indices; --no-ui-table-compact restores the original arrays')
	ap.add_argument('--shared-render-scratch', action=argparse.BooleanOptionalAction, default=None,
	                help='share synchronous UI scratch RAM; defaults to the UI table compact switch')
	ap.add_argument('--no-prepare', action='store_true',
	                help='reuse an already prepared tree (skip reset and patch application)')
	args = ap.parse_args()
	if set(args.without) & set(args.with_modules):
		ap.error('the same module cannot be both enabled and disabled')
	air_available = args.variant != 'dmr-fm' and not {'p25', 'nxdn', 'ysf'} <= set(args.without)
	if 'pocsag-tx' in args.with_modules and not air_available:
		ap.error('paging TX needs a P25, NXDN or YSF air-interface provider')
	check_monitor_cw()
	if args.monitor_cw_tests_only:
		return
	tree = args.tree.resolve()
	disabled = set(args.without)
	if not air_available:
		disabled.add('pocsag-tx')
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
		if args.lang == 'zh' and not (tree / 'core/ui/cjk_font_gb_data.c').exists():
			raise SystemExit('%s has no GB2312 table; run once without --no-prepare' % tree)
		asset_language(tree, args.lang, reuse=True, required=args.ui_table_compact)
	else:
		# Reconstruct one complete source tree for every profile. Conditional source
		# omission changes later shared-patch contexts; CONFIG_DSTAR below alone
		# decides whether the D-STAR code is compiled into the selected image.
		prepare(tree, True)
		# The font editor's extra glyphs are Simplified (index 2, zh.po): they belong to the zh image only
		if args.lang == 'zh':
			apply_font_editor_extras(tree)
		else:
			traditional_assets(tree)
		asset_language(tree, args.lang)
	# The POCSAG Chinese table is Simplified only: it pairs with the face this image ships, and the
	# composer turns a character of the body into its GB2312 pair (docs/spec/pocsag.md 4). A zh_tw
	# image has no Simplified catalog, so it packs POCSAG_GB out (options below).
	if args.lang == 'zh':
		run(sys.executable, ROOT / 'tools/gb2312_data.py',
		    '--cjk-data', tree / 'core/ui/cjk_font_data.c',
		    '--csv', ROOT / 'gb2312_7bit_table.csv',
		    '--out-c', tree / 'core/ui/cjk_font_gb_data.c', cwd=tree)
	# Repack only after font-editor additions or the Traditional font selection.
	# Also validate reused trees, so an old prepared tree never silently ignores the switch.
	if args.ui_table_compact:
		run(sys.executable, ROOT / 'tools/compact_ui_assets.py', '--tree', tree,
		    *(('--no-pinyin',) if args.lang == 'zh_tw' else ()), cwd=tree)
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
	# Chinese is built in so Settings > Display > Language offers it: the Simplified catalog and glyph table, or the
	# Traditional pair for a zh_tw image. One script a build (config/features.mk checks it): two catalogs and two glyph
	# tables do not fit in the image.
	options['LANG_ZH'] = 'y' if args.lang == 'zh' else 'n'
	options['LANG_ZH_TW'] = 'y' if args.lang == 'zh_tw' else 'n'
	# A Traditional image starts in Traditional: nothing else is in it, and a settings record from a Simplified
	# build holds that language's value, which this image folds into its own (core/ui/i18n.c lang_find)
	options['LANG_DEFAULT_ZH_TW'] = 'y' if args.lang == 'zh_tw' else 'n'
	# No Pink/Kawaii theme: only the native RadioFoundry and Centered Home styles are built.
	options['UI_KAWAII'] = 'n'
	options['UI_COMPACT_TABLES'] = 'y' if args.ui_table_compact else 'n'
	# POCSAG Chinese (docs/spec/pocsag.md 4): Simplified only, with its GB2312 table (cjk_font_gb_data.c).
	# It rides on POCSAG_TX, so a variant with the air interface off packs it out with the transmitter.
	options['POCSAG_GB'] = 'y' if args.lang == 'zh' and 'pocsag-tx' not in disabled else 'n'
	shared_scratch = args.ui_table_compact if args.shared_render_scratch is None else args.shared_render_scratch
	options['UI_SHARED_RENDER_SCRATCH'] = 'y' if shared_scratch else 'n'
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
	if 'satellite' not in args.with_modules and not bench_options:
		options['DEBUGLINK'] = 'n'
	options.update({name: 'y' if key in args.with_modules or (key in DEFAULT_TOOLS and key not in disabled)
	                else 'n' for key, name in EXPERIMENTAL_MODULES.items()})
	run('make', '-j%d' % args.jobs, 'BOARD=dm32',
	    'CROSS=' + args.cross.replace(' ', r'\ '),  # the recipe shell splits on a bare space
	    'GITVERSION=' + version,
	    'GITDIRTY=', 'RFOUNDRY_GIT_TIME=' + git_time, 'RFOUNDRY_PRESET=' + preset, *variant, *bench_options,
	    *(f'CONFIG_{name}={value}' for name, value in options.items()), *dstar_options, 'all', 'stack-check', cwd=tree)

	# A patch that no longer applies is a silent feature loss: the tree still
	# builds, so nothing else notices, and none of them is a no-op any more — the
	# two that restated lines another patch had already written lost those hunks
	# in this round, so a failure here must stop a release build.
	# RFOUNDRY_PATCH_TOLERANT=1 keeps the old behaviour for archaeology runs.
	unexpected = list(FAILED_PATCHES)
	if unexpected:
		message = 'patches no longer apply: ' + ', '.join(unexpected)
		if os.environ.get('RFOUNDRY_PATCH_TOLERANT') == '1':
			print('warning: ' + message, file=sys.stderr)
		else:
			raise SystemExit(message)


if __name__ == '__main__':
	main()
