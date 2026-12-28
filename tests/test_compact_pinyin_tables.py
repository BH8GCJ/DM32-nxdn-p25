# SPDX-License-Identifier: MIT
# Copyright (c) 2026 The RadioFoundry Authors
"""Lossless compact pinyin generation and native lookup equivalence checks."""

import ctypes
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TREE = Path(os.environ.get("UI_COMPACT_TEST_TREE", ROOT / "build/current")).resolve()
UI = TREE / "core/ui"
PINYIN_PATCH = ROOT / "integration/current/ui-compact-pinyin.patch"
SPEC = importlib.util.spec_from_file_location("compact_pinyin_tables", ROOT / "tools/compact_pinyin_tables.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
compact_pinyin = MODULE.compact_pinyin


def font_source(points):
    return "const uint16_t cjk_font_cp[] = {" + ",".join(map(str, points)) + "};\nconst uint16_t cjk_font_count = " + str(len(points)) + ";\n"


def small_source(chars=(1, 2, 3)):
    return ('#include "config.h"\n#include "pinyin_data.h"\n'
            'const uint16_t pinyin_syllable_count = 2u;\n'
            f'const uint16_t pinyin_char_count = {len(chars)}u;\n'
            'const char pinyin_names[] = "a\\000z\\000";\n'
            'const pinyin_syll_t pinyin_syllables[] = {{0, 0, 1}, {2, 1, ' + str(len(chars) - 1) + '}};\n'
            'const uint16_t pinyin_chars[] = {' + ','.join(map(str, chars)) + '};\n')


def prepare_lookup_sources(work, input_ui):
    """Recover an actual old implementation, then patch a separate test copy.

    All probes and reversals happen in the disposable fixture. Already patched
    source trees are accepted, but partial or unrelated changes fail closed.
    """
    original_tree = work / "original"
    original_ui = original_tree / "core/ui"
    original_ui.mkdir(parents=True)
    for name in ("pinyin.c", "pinyin_data.h"):
        shutil.copyfile(input_ui / name, original_ui / name)
    command = ["patch", "--batch", "-p1", "-i", str(PINYIN_PATCH)]
    forward = subprocess.run(command + ["--forward", "--dry-run"], cwd=original_tree, capture_output=True)
    if forward.returncode:
        reverse = subprocess.run(command + ["--reverse", "--dry-run"], cwd=original_tree, capture_output=True)
        if reverse.returncode:
            raise AssertionError("Pinyin sources neither match the original nor the fully patched implementation: " + reverse.stderr.decode())
        subprocess.run(command + ["--reverse"], cwd=original_tree, check=True, capture_output=True)
    ui = work / "core/ui"
    ui.mkdir(parents=True)
    for name in ("pinyin.c", "pinyin_data.h"):
        shutil.copyfile(original_ui / name, ui / name)
    subprocess.run(command + ["--forward"], cwd=work, check=True, capture_output=True)
    config = "// SPDX-License-Identifier: MIT\n// Copyright (c) 2026 The RadioFoundry Authors\n#define CONFIG_LANG_CJK 1\n#ifndef CONFIG_UI_COMPACT_TABLES\n#define CONFIG_UI_COMPACT_TABLES 0\n#endif\n"
    (ui / "config.h").write_text(config)
    (original_ui / "config.h").write_text(config)
    (ui / "cjk_font.h").write_text("// SPDX-License-Identifier: MIT\n// Copyright (c) 2026 The RadioFoundry Authors\n#include <stdint.h>\nuint16_t cjk_font_codepoint(uint16_t index);\n")
    return ui, original_ui


def compile_lookup(ui, name, source, font, enabled, stub=True, zh=1, original_lookup=False):
    data = ui / f"{name}_data.c"
    data.write_text(source)
    lookup_ui = ui.parents[1] / "original/core/ui" if original_lookup else ui
    command = ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared", f"-DCONFIG_UI_COMPACT_TABLES={enabled}", f"-DCONFIG_LANG_ZH={zh}", f"-DCONFIG_LANG_ZH_TW={1 - zh}", "-I", str(ui), str(lookup_ui / "pinyin.c"), str(data)]
    if stub:
        stub_path = ui / f"{name}_font.c"
        points = MODULE._numbers(MODULE._array(font, "cjk_font_cp", "uint16_t").group("body"))
        stub_path.write_text("// SPDX-License-Identifier: MIT\n// Copyright (c) 2026 The RadioFoundry Authors\n#include <stdint.h>\n" + font_source(points) + '\nuint16_t cjk_font_codepoint(uint16_t i) { return i < cjk_font_count ? cjk_font_cp[i] : 0; }\n')
        command.append(str(stub_path))
    library = ui / f"{name}.so"
    subprocess.run(command + ["-o", str(library)], check=True, capture_output=True)
    lib = ctypes.CDLL(str(library))
    if zh:
        for fn_name in ("pinyin_candidates", "pinyin_candidates_t9"):
            fn = getattr(lib, fn_name)
            fn.argtypes = [ctypes.c_char_p, ctypes.c_uint8, ctypes.POINTER(ctypes.c_uint16), ctypes.c_uint8]
            fn.restype = ctypes.c_uint8
    return lib


def lookup(lib, query, maximum, t9=False):
    output = (ctypes.c_uint16 * 257)(*([0xDEAD] * 257))
    fn = lib.pinyin_candidates_t9 if t9 else lib.pinyin_candidates
    count = fn(query.encode("ascii"), len(query), output, maximum)
    if output[count] != 0xDEAD:
        raise AssertionError("Lookup wrote beyond the reported candidate count")
    return list(output[:count])


class CompactPinyinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = ROOT.parent / ".scratch/ui-compact-pinyin"
        scratch.mkdir(parents=True, exist_ok=True)
        cls.temp = tempfile.TemporaryDirectory(prefix="host-test-", dir=scratch)
        work = Path(cls.temp.name)
        cls.ui, cls.original_ui = prepare_lookup_sources(work, UI)
        # Retained #else arrays remain the authoritative original generated data.
        cls.source = MODULE._unwrap((UI / "pinyin_data.c").read_text())
        cls.font = (UI / "cjk_font_data.c").read_text()
        cls.syllable_count = MODULE._count(cls.source, "pinyin_syllable_count")
        cls.char_count = MODULE._count(cls.source, "pinyin_char_count")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_fixture_accepts_raw_and_patched_implementations(self):
        for label, input_ui in (("raw", self.original_ui), ("patched", self.ui)):
            with self.subTest(input=label), tempfile.TemporaryDirectory(prefix="fixture-check-", dir=self.ui.parents[1]) as directory:
                ui, original_ui = prepare_lookup_sources(Path(directory), input_ui)
                for name in ("pinyin.c", "pinyin_data.h"):
                    self.assertEqual((original_ui / name).read_bytes(), (self.original_ui / name).read_bytes())
                    self.assertEqual((ui / name).read_bytes(), (self.ui / name).read_bytes())
                self.assertNotIn("pinyin_candidate(", (original_ui / "pinyin.c").read_text())
                self.assertIn("pinyin_candidate(", (ui / "pinyin.c").read_text())
        compacted = compact_pinyin(self.source, self.font)
        self.assertEqual(MODULE._unwrap(compacted), self.source)

    def test_current_tables_and_all_prefixes(self):
        source = self.source
        font = self.font
        compact = compact_pinyin(source, font)
        self.assertEqual(compact_pinyin(compact, font), compact)
        self.assertEqual(MODULE._count(compact, "pinyin_syllable_count"), self.syllable_count)
        self.assertEqual(MODULE._count(compact, "pinyin_char_count"), self.char_count)
        for name, ctype in (("pinyin_syllables", "pinyin_syll_t"), ("pinyin_chars", "uint16_t")):
            self.assertIn(MODULE._array(source, name, ctype)[0], compact)
        self.assertIn(re.search(r"const char pinyin_names\[\].*?;", source, re.S)[0], compact)
        original = compile_lookup(self.ui, "original", source, font, 0, stub=False, original_lookup=True)
        disabled = compile_lookup(self.ui, "disabled", compact, font, 0, stub=False)
        enabled = compile_lookup(self.ui, "enabled", compact, font, 1)
        names_block = re.search(r"const char pinyin_names\[\]\s*=\s*(.*?);", source, re.S)[1]
        names = bytes("".join(re.findall(r'"(.*?)"', names_block)), "ascii").decode("unicode_escape").split("\0")
        prefixes = {"", "zzz", "zhongguo", "zh", "z"}
        prefixes.update(name[:end] for name in names for end in range(1, len(name) + 1))
        digit_map = {letter: str(digit) for digit, letters in enumerate(("abc", "def", "ghi", "jkl", "mno", "pqrs", "tuv", "wxyz"), 2) for letter in letters}
        digits = {"", "111", "94664", "0"}
        digits.update("".join(digit_map[letter] for letter in prefix) for prefix in prefixes if all(letter in digit_map for letter in prefix))
        for is_t9, queries in ((False, prefixes), (True, digits)):
            for query in queries:
                for maximum in (0, 1, 255):
                    expected = lookup(original, query, maximum, is_t9)
                    self.assertEqual(lookup(disabled, query, maximum, is_t9), expected, (query, maximum, is_t9))
                    self.assertEqual(lookup(enabled, query, maximum, is_t9), expected, (query, maximum, is_t9))
        self.assertEqual(ctypes.c_uint16.in_dll(enabled, "pinyin_char_count").value, self.char_count)
        # Ensure every stored candidate, including polyphonic duplicates and the
        # final odd packed entry, is decoded identically to the original table.
        points = MODULE._numbers(MODULE._array(font, "cjk_font_cp", "uint16_t").group("body"))
        expected_chars = MODULE._numbers(MODULE._array(source, "pinyin_chars", "uint16_t").group("body"))
        packed = MODULE._numbers(MODULE._array(compact, "pinyin_glyph_indices", "uint8_t").group("body"))
        bits = 12 if len(points) <= 4096 else 16
        self.assertEqual(len(packed), (self.char_count * bits + 7) // 8)
        decoded = []
        for at in range(self.char_count):
            if bits == 12:
                byte = (at // 2) * 3
                glyph = ((packed[byte + 1] >> 4) | (packed[byte + 2] << 4)) if at & 1 else (packed[byte] | ((packed[byte + 1] & 15) << 8))
            else:
                glyph = packed[at * 2] | (packed[at * 2 + 1] << 8)
            decoded.append(points[glyph])
        self.assertEqual(decoded, expected_chars)

    def test_glyph_boundary_and_odd_tail(self):
        for glyph_count, bits in ((3, 12), (4096, 12), (4097, 16)):
            with self.subTest(glyph_count=glyph_count):
                font = font_source(list(range(1, glyph_count + 1)))
                source = small_source((1, glyph_count - 1, glyph_count))
                converted = compact_pinyin(source, font)
                self.assertIn(f"#define PINYIN_GLYPH_INDEX_BITS {bits}", converted)
                packed = MODULE._numbers(MODULE._array(converted, "pinyin_glyph_indices", "uint8_t").group("body"))
                self.assertEqual(len(packed), 5 if bits == 12 else 6)
                lib = compile_lookup(self.ui, f"boundary_{glyph_count}", converted, font, 1)
                self.assertEqual(lookup(lib, "a", 255), [1])
                self.assertEqual(lookup(lib, "z", 255), [glyph_count - 1, glyph_count])
                self.assertEqual(compact_pinyin(converted, font), converted)

    def test_malformed_pinyin_rejected(self):
        changes = [
            ("{2, 1, 2}", "{2, 2, 2}"),
            ("{2, 1, 2}", "{2, 1, 1}"),
            ("{0, 0, 1}", "{0, 0, 0}"),
            ("pinyin_char_count = 3u", "pinyin_char_count = 4u"),
            ("pinyin_syllable_count = 2u", "pinyin_syllable_count = 1u"),
            ("{1,2,3}", "{1,2,65536}"),
            ("{1,2,3}", "{1,2,bad}"),
            ("{2, 1, 2}", "{2, 1, 2, 3}"),
        ]
        for old, new in changes:
            with self.subTest(new=new), self.assertRaises(ValueError):
                compact_pinyin(small_source().replace(old, new), font_source([1, 2, 3]))

    def test_missing_non_bmp_or_invalid_font_rejected(self):
        for points in ([1, 2], [1, 2, 65536], [1, 2, 0], [1, 3, 2], [1, 2, 2]):
            with self.subTest(points=points), self.assertRaises(ValueError):
                compact_pinyin(small_source(), font_source(points))

    def test_compacted_font_else_branch_supported(self):
        font = '#if CONFIG_UI_COMPACT_TABLES\nconst uint8_t font_runs[] = {0};\n#else\n' + font_source([1, 2, 3]) + '#endif\n'
        self.assertEqual(compact_pinyin(small_source(), font), compact_pinyin(small_source(), font_source([1, 2, 3])))

    def test_font_count_mismatch_rejected(self):
        with self.assertRaises(ValueError):
            compact_pinyin(small_source(), font_source([1, 2, 3]).replace("count = 3", "count = 4"))

    def test_native_host_suite_and_sanitized_decoder(self):
        source = self.source
        font = self.font
        converted = compact_pinyin(source, font)
        # Build files are owned by this fixture, independent of the shared host Makefile.
        compile_lookup(self.ui, "native", converted, font, 1)
        common = ["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-DCONFIG_LANG_ZH=1", "-DCONFIG_UI_COMPACT_TABLES=1", "-I", str(self.ui), "-I", str(self.ui.parent)]
        executable = self.ui / "pinyinTest"
        subprocess.run(common + [str(UI.parents[1] / "tests/host/pinyinTest.c"), str(self.ui / "pinyin.c"), str(self.ui / "native_data.c"), str(self.ui / "native_font.c"), "-o", str(executable)], check=True, capture_output=True)
        result = subprocess.run([str(executable)], check=True, capture_output=True, text=True)
        self.assertIn(f"pinyinTest: ok ({self.syllable_count} syllables, {self.char_count} characters)", result.stdout)
        expected = MODULE._numbers(MODULE._array(source, "pinyin_chars", "uint16_t").group("body"))
        harness = self.ui / "decode_all.c"
        harness.write_text('// SPDX-License-Identifier: MIT\n// Copyright (c) 2026 The RadioFoundry Authors\n#include <assert.h>\n#include "pinyin.c"\nconst uint16_t expected[] = {' + ','.join(map(str, expected)) + '};\nint main(void) { assert(sizeof(pinyin_syll_t) == 4); for (uint16_t i = 0; i < pinyin_char_count; i++) assert(pinyin_candidate(i) == expected[i]); assert(pinyin_candidate(pinyin_char_count) == 0); assert(cjk_font_codepoint(65535) == 0); return 0; }\n')
        sanitized = self.ui / "decode_all"
        subprocess.run(common + ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", str(harness), str(self.ui / "native_data.c"), str(self.ui / "native_font.c"), "-o", str(sanitized)], check=True, capture_output=True)
        subprocess.run([str(sanitized)], check=True, capture_output=True)

    def test_traditional_mode_raw_or_converted_tables(self):
        source = self.source
        font = self.font
        for name, data in (("raw_traditional", source), ("converted_traditional", compact_pinyin(source, font))):
            lib = compile_lookup(self.ui, name, data, font, 1, stub=False, zh=0)
            self.assertEqual(ctypes.c_uint16.in_dll(lib, "pinyin_char_count").value, self.char_count)
            self.assertEqual((ctypes.c_uint16 * self.char_count).in_dll(lib, "pinyin_chars")[-1], MODULE._numbers(MODULE._array(source, "pinyin_chars", "uint16_t").group("body"))[-1])


if __name__ == "__main__":
    unittest.main()
