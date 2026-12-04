# SPDX-License-Identifier: GPL-3.0-or-later
import io
import json
import unittest
from tools.capture_rx import record


class Link:
    def version(self):
        return {"board": "DM-32UV", "git": "cafe", "serial": "private"}

    def diag(self):
        return 10, ["flash 852018 cal factory iqinv 0 rf B", "other diagnostics"]

    def view(self, sections):
        assert "dmr_stats" in sections
        return {"ms": 25, "call.rx_calls": 2, "call.src_name": "private", "call.gps_lat": "private"}


class CaptureTest(unittest.TestCase):
    def test_rf_revision_and_selected_counters_only(self):
        stream = io.StringIO()
        delays = []
        record(Link(), "dmr", 2, stream, delays.append)
        head, first, second = map(json.loads, stream.getvalue().splitlines())
        self.assertEqual(head["device"], {"board": "DM-32UV", "git": "cafe", "rf_setup": "B", "rx_iq_inverted": 0})
        self.assertEqual(first, {"ms": 25, "call.rx_calls": 2})
        self.assertEqual(first, second)
        self.assertEqual(delays, [1])
