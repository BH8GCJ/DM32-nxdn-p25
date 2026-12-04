#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Record DM-32UV receiver state over a programming cable, one JSON object per line."""
import argparse
import json
from pathlib import Path
import re
import sys
import time


SECTIONS = {
    "dmr": ["core", "channel", "dmr", "dmr_call", "dmr_stats"],
    "ysf": ["core", "channel", "ysf"],
    "fm": ["core", "channel"],
}
# Publish only RF and link counters. The same views also contain contact names, IDs and GPS.
FIELDS = frozenset("""
ms state rssi_dbm noise ch.mode ch.rx_hz ch.tx_hz dmr.built dmr.active dmr.cc dmr.ts
dmr.rx_cc dmr.rx_ts dmr.phase dmr.state dmr.hear_all dmr.codec dmr.modem_stalls
dmr.modem_stuck call.rx_ts_dropped call.rx_cc_dropped call.rx_crc_rejected
call.rx_calls call.rx_calls_played call.rx_voice_bursts call.rx_late_entries
call.rx_end_term call.rx_end_sync call.rx_end_fade call.rx_lost_frames call.tx_denied
call.tx_calls call.rx_in_tx call.rx_bs_in_tx call.tx_rpt_drops call.tx_wake_lost
voice.rx_frames voice.rx_lost ysf.built ysf.dt ysf.dgid ysf.tx ysf.deny ysf.tx_dgid
ysf.tx_calls ysf.rx_calls ysf.frames ysf.tx_filler ysf.tx_underruns ysf.tx_syms
ysf.tx_pcm_fails ysf.begins ysf.begin_fails ysf.rx_chunks
""".split())


def write_record(stream, record):
    stream.write(json.dumps(record) + "\n")
    stream.flush()


def record(link, mode, samples, stream, pause=time.sleep):
    version = link.version()
    if version.get("board") != "DM-32UV":
        raise ValueError("Expected a DM-32UV")
    head = {k: version[k] for k in ("board", "git", "git_time", "proto") if k in version}
    _, lines = link.diag()
    for line in lines:
        setup = re.search(r"\brf ([AB-])$", line)
        if setup:
            head["rf_setup"] = setup[1]
            polarity = re.search(r"\biqinv ([01])\b", line)
            if polarity:
                head["rx_iq_inverted"] = int(polarity[1])
            break
    write_record(stream, {"device": head, "mode": mode})
    for i in range(samples):
        view = link.view(SECTIONS[mode])
        write_record(stream, {key: value for key, value in view.items() if key in FIELDS})
        if i + 1 < samples:
            pause(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=SECTIONS)
    parser.add_argument("output", type=Path)
    parser.add_argument("--port", required=True)
    parser.add_argument("--samples", type=int, default=60)
    parser.add_argument("--client-dir", type=Path)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be positive")
    local = Path(__file__).resolve().parent
    origin = args.client_dir or (local if (local / "rfoundry_debug.py").is_file() else local.parent / "build/current/tools")
    sys.path.insert(0, str(origin))
    from rfoundry_debug import DebugLink, DebugLinkError
    try:
        with DebugLink(port=args.port) as link, args.output.open("x", encoding="utf-8") as stream:
            record(link, args.mode, args.samples, stream)
    except (DebugLinkError, OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
