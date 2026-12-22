#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 lyra XE1POC
"""Check merged release tools, legacy CLI selections and release packaging."""
import contextlib
import io
from pathlib import Path
import shlex
import unittest
from unittest.mock import patch

import build_current
import build_mode_presets


class SignalToolsDefaultsTest(unittest.TestCase):
    def command(self, *args):
        with patch("sys.argv", ["build_current.py", *args]), \
                patch.object(build_current, "check_monitor_cw"), \
                patch.object(build_current, "prepare"), \
                patch.object(build_current, "out", return_value="test"), \
                patch.object(build_current, "run") as run:
            build_current.main()
        return set(run.call_args.args)

    def test_standard_profiles_have_both_tools(self):
        for preset in ("full", "multimode", "dmr-fm"):
            with self.subTest(preset=preset):
                command = self.command("--variant", preset)
                self.assertIn("CONFIG_MONITOR_SCAN=y", command)
                self.assertIn("CONFIG_CW=y", command)
                self.assertIn("CONFIG_POCSAG_TX=" + ("n" if preset == "dmr-fm" else "y"), command)
                self.assertIn("CONFIG_SATELLITE_TLE=n", command)

    def test_satellite_includes_tools_and_keeps_ram_tradeoff(self):
        command = self.command("--with", "satellite")
        for option in ("MONITOR_SCAN=y", "CW=y", "POCSAG_TX=y", "SATELLITE_TLE=y", "M17=n", "DSTAR=n"):
            self.assertIn("CONFIG_" + option, command)

    def test_paging_tx_can_be_omitted(self):
        self.assertIn("CONFIG_POCSAG_TX=n", self.command("--without", "pocsag-tx"))

    def test_paging_tx_needs_air_provider(self):
        command = self.command("--without", "p25", "--without", "nxdn", "--without", "ysf")
        self.assertIn("CONFIG_POCSAG_TX=n", command)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            self.command("--variant", "dmr-fm", "--with", "pocsag-tx")
        self.assertEqual(error.exception.code, 2)

    def test_explicit_omission_is_independent(self):
        scan_only = self.command("--without", "cw")
        self.assertIn("CONFIG_MONITOR_SCAN=y", scan_only)
        self.assertIn("CONFIG_CW=n", scan_only)
        morse_only = self.command("--without", "monitor-scan")
        self.assertIn("CONFIG_MONITOR_SCAN=n", morse_only)
        self.assertIn("CONFIG_CW=y", morse_only)
        neither = self.command("--without", "cw", "--without", "monitor-scan")
        self.assertIn("CONFIG_MONITOR_SCAN=n", neither)
        self.assertIn("CONFIG_CW=n", neither)

    def test_legacy_explicit_enabling_is_accepted(self):
        command = self.command("--with", "monitor-scan", "--with", "cw", "--with", "pocsag-tx")
        self.assertIn("CONFIG_MONITOR_SCAN=y", command)
        self.assertIn("CONFIG_CW=y", command)
        self.assertIn("CONFIG_POCSAG_TX=y", command)

    def test_conflicting_selection_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            self.command("--with", "cw", "--without", "cw")
        self.assertEqual(error.exception.code, 2)

    def test_digital_combinations_include_tools(self):
        for name, enabled in build_mode_presets.mode_variants():
            with self.subTest(variant=name):
                self.assertTrue({"monitor-scan", "cw", "pocsag-tx"} <= enabled)

    def test_named_single_tool_builds_still_match_their_names(self):
        variants = dict(build_mode_presets.experimental_variants())
        self.assertEqual(variants["modes-monitor-scan"], {"monitor-scan"})
        self.assertEqual(variants["modes-cw"], {"cw"})
        self.assertEqual(variants["modes-monitor-scan-cw"], {"monitor-scan", "cw"})
        self.assertTrue({"monitor-scan", "cw", "pocsag-tx", "satellite"} <= variants["modes-p25-nxdn-ysf-satellite"])
        self.assertNotIn("modes-pocsag-tx", variants)

    def test_workflow_has_only_original_release_packages(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/firmware.yml").read_text()
        self.assertNotIn("dist-exp", workflow)
        self.assertNotIn("dist-sat-exp", workflow)
        self.assertNotIn("rfoundry-dm32-experimental-", workflow)
        self.assertNotIn("rfoundry-dm32-satellite-experimental-", workflow)
        flags = [line for line in workflow.splitlines() if "MAKEFLAGS=" in line]
        self.assertEqual(len(flags), 2)
        for line, args in zip(flags, ((), ("--with", "satellite"))):
            for option in ("MONITOR_SCAN=y", "CW=y", "POCSAG_TX=y", "NET_PPP=n"):
                self.assertIn("CONFIG_" + option, line)
            self.assertNotIn("CONFIG_DMR_IP_GATEWAY=", line)
            manifest_flags = set(shlex.split(line.split('MAKEFLAGS="', 1)[1].split('"', 1)[0]))
            actual_flags = {flag for flag in self.command(*args)
                            if flag.startswith(("CONFIG_", "RFOUNDRY_PRESET="))}
            self.assertEqual(manifest_flags - {flag for flag in manifest_flags if flag.startswith("CROSS=")},
                             actual_flags)


if __name__ == "__main__":
    unittest.main()
