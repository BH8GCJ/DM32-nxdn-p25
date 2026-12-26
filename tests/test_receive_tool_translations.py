# SPDX-License-Identifier: MIT
# Copyright (c) 2026 The RadioFoundry Authors

"""Keep the fork's receive tools and selected follow-up catalogs complete."""

import ast
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ("zh", "zh_tw", "es", "fr", "it")
SCOPE = re.compile(r"SCAN|YSF_WX|WIRES|^WX_|^HINT_OK_CONNECT_BACK$|"
                   r"^SATELLITE_STATE_(NO_FREQUENCIES|HOTSPOT_ON)$|^APRS_LABEL_FM_POS_COMPRESS$")


def catalog(path):
    entries = {}
    entry = {}
    field = None
    fuzzy = False
    for line in (path.read_text(encoding="utf-8") + "\n").splitlines():
        if not line.strip():
            if "msgctxt" in entry:
                key = entry["msgctxt"]
                if key in entries:
                    raise ValueError(f"{path}: duplicate key {key}")
                entries[key] = (entry["msgid"], entry.get("msgstr", ""), fuzzy)
            entry, field, fuzzy = {}, None, False
        elif line.startswith("#, ") and "fuzzy" in line:
            fuzzy = True
        elif match := re.fullmatch(r'(msgctxt|msgid|msgstr) (".*")', line):
            field = match[1]
            entry[field] = ast.literal_eval(match[2])
        elif line.startswith('"') and field:
            entry[field] += ast.literal_eval(line)
    return entries


class ReceiveToolTranslationsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalogs = {
            lang: catalog(ROOT / "integration/lang" / (lang + ".po"))
            for lang in LANGUAGES
        }
        cls.keys = {key for key in cls.catalogs["zh"] if SCOPE.search(key)}

    def test_feature_coverage(self):
        self.assertIn("MSCAN_SKIP_UNKNOWN", self.keys)
        self.assertIn("SCAN_ZONE_LIST", self.keys)
        self.assertIn("TONE_SCAN_TITLE", self.keys)
        self.assertEqual(16, sum(key.startswith("YSF_WX_") for key in self.keys))
        for key in ("WX_ROW_ROOMS", "WX_ROW_SEARCH", "WX_ROW_NEXT_PAGE", "WX_ROW_RETRY",
                    "WX_BODY_NOTHING_FOUND", "HINT_OK_CONNECT_BACK"):
            self.assertIn(key, self.keys)
        for lang, entries in self.catalogs.items():
            with self.subTest(lang=lang):
                self.assertEqual(self.keys, {key for key in entries if SCOPE.search(key)})

    def test_translations_are_current_and_nonempty(self):
        for lang, entries in self.catalogs.items():
            for key in self.keys:
                with self.subTest(lang=lang, key=key):
                    english, translated, fuzzy = entries[key]
                    self.assertEqual(self.catalogs["zh"][key][0], english)
                    self.assertTrue(translated.strip(), "English fallback is not a translation")
                    self.assertFalse(fuzzy)

    def test_translations_fit_existing_character_sets(self):
        for lang, entries in self.catalogs.items():
            if lang in ("zh", "zh_tw"):
                filename = "cjk_font_data_tw.c" if lang == "zh_tw" else "cjk_font_data.c"
                source = (ROOT / "integration/fonts" / filename).read_text(encoding="utf-8")
                table = re.search(r"cjk_font_cp\[\]\s*=\s*\{(.*?)\};", source, re.S)
                self.assertIsNotNone(table)
                codepoints = {int(cp, 16) for cp in re.findall(r"0x([0-9A-Fa-f]{1,4})\b", table[1])}
            for key in self.keys:
                with self.subTest(lang=lang, key=key):
                    translated = entries[key][1]
                    if lang in ("zh", "zh_tw"):
                        self.assertTrue(all(0x20 <= ord(ch) < 0x7F or ord(ch) in codepoints
                                            for ch in translated), translated)
                    else:
                        translated.encode("latin-1")


if __name__ == "__main__":
    unittest.main()
