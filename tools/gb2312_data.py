#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 The RadioFoundry Authors
"""The GB2312 code of every character the CJK face has, as core/ui/cjk_font_gb_data.c.

POCSAG carries a Chinese page in the same alphanumeric format as an ASCII one: a GB2312 pager
rebuilds each pair of 7-bit characters it receives into the double byte it looks up, so the sender
turns one character of the body into its GB2312 pair with the high bit of each byte stripped, high
byte first (docs/spec/pocsag.md 4). What the firmware needs is that pair for every character it can
show: the table is index-aligned with cjk_font_data.c (same characters, same order), so a lookup
shares the face's binary search. CONFIG_POCSAG_GB packs it out of builds that do not send Chinese.

Sources: gb2312_7bit_table.csv (the standard's 6763 hanzi, 区 16..87) and Python's own 'gb2312'
codec for the face's symbol characters (the CSV has hanzi only). The CSV is checked against the
codec, so a drifted file stops the build, and a character the face has but GB2312 does not gets no
entry: the composer refuses a page that would need one.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

SYMBOL_LEAD = range(0xA1, 0xAA)		# GB2312 rows 1..9: symbols, Greek, Cyrillic, pinyin


def read_gb_table(csv_path):
	"""The hanzi of the CSV, checked against the codec: {character: (high, low)}."""
	table = {}
	with open(csv_path, encoding='utf-8-sig', newline='') as f:
		for row in csv.DictReader(f):
			ch = row['汉字']
			pair = row['GB2312'].split()
			if len(pair) != 2 or len(ch) != 1 or ch in table:
				raise SystemExit('%s: bad row for %r' % (csv_path.name, ch))
			gb = (int(pair[0], 16), int(pair[1], 16))
			if bytes(gb).decode('gb2312') != ch:
				raise SystemExit('%s: %r is %s, the codec says otherwise' %
					(csv_path.name, ch, row['GB2312']))
			table[ch] = gb
	if len(table) != 6763:
		raise SystemExit('%s: %d hanzi, expected 6763' % (csv_path.name, len(table)))
	return table


def codec_pair(ch):
	"""The GB2312 pair of a symbol character (the CSV covers hanzi only), or None."""
	try:
		gb = ch.encode('gb2312')
	except UnicodeEncodeError:
		return None
	if not (0xA1 <= gb[0] <= 0xF7 and 0xA1 <= gb[1] <= 0xFE and gb[0] in SYMBOL_LEAD):
		return None
	return (gb[0], gb[1])


def read_face_cps(cjk_data):
	"""The code points of the face, in its order: the cjk_font_cp[] array of cjk_font_data.c."""
	text = cjk_data.read_text(encoding='utf-8')
	at = text.find('const uint16_t cjk_font_cp[] = {')
	if at < 0:
		raise SystemExit('%s: no cjk_font_cp[]' % cjk_data.name)
	end = text.find('};', at)
	if end < 0:
		raise SystemExit('%s: cjk_font_cp[] does not close' % cjk_data.name)
	cps = [int(m, 16) for m in re.findall(r'0x([0-9A-Fa-f]{4})', text[at:end])]
	if len(cps) != len(set(cps)) or cps != sorted(cps):
		raise SystemExit('%s: cjk_font_cp[] is not sorted and unique' % cjk_data.name)
	return cps


def main():
	ap = argparse.ArgumentParser(description=__doc__,
		formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument('--cjk-data', type=Path, required=True,
		help='the face the table pairs with (core/ui/cjk_font_data.c of the build tree)')
	ap.add_argument('--csv', type=Path, required=True,
		help='the GB2312 hanzi table (gb2312_7bit_table.csv)')
	ap.add_argument('--out-c', type=Path, required=True,
		help='where to write core/ui/cjk_font_gb_data.c')
	args = ap.parse_args()

	cps = read_face_cps(args.cjk_data)
	table = read_gb_table(args.csv)
	missing_face = []		# the face has it, GB2312 does not
	out = ['// SPDX-License-Identifier: MIT',
	       '// Copyright (c) 2026 The RadioFoundry Authors',
	       '// The GB2312 code of each glyph in cjk_font_data.c, in the same order: built by',
	       '// tools/gb2312_data.py from gb2312_7bit_table.csv, do not edit. A pair\u2019s bytes with',
	       '// their high bits stripped are the two 7-bit characters the page carries, high byte first',
	       '// (docs/spec/pocsag.md 4).',
	       '#include "cjk_font.h"',
	       '',
	       '#if CONFIG_POCSAG_GB',
	       '',
	       'const uint16_t cjk_font_gb_count = %d;' % len(cps),
	       'const uint16_t cjk_font_gb[] = {']
	for cp in cps:
		ch = chr(cp)
		gb = table.get(ch) or codec_pair(ch)
		if gb is None:
			missing_face.append(ch)
			continue
		out.append('\t0x%02X%02X,\t// %s' % (gb[0], gb[1], ch))
	out.append('};')
	out.append('')
	out.append('#endif')
	args.out_c.write_text('\n'.join(out) + '\n', encoding='utf-8')
	if missing_face:
		print('%s: %d of %d face characters have no GB2312 code, they cannot be paged: %s' %
			(args.out_c.name, len(missing_face), len(cps), ' '.join(missing_face)))
	print('%s: %d pairs for %d face characters' % (args.out_c.name, len(cps) - len(missing_face), len(cps)))


if __name__ == '__main__':
	main()
