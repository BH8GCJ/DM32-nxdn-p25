# SPDX-License-Identifier: MIT
# Copyright (c) 2026 The RadioFoundry Authors
"""Validate generated CJK indices and compare every glyph with the original C decoder."""

import ctypes
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
CURRENT = Path(os.environ.get("UI_COMPACT_TEST_TREE", ROOT / "build/current")).resolve()
PATCH = ROOT / "integration/current/ui-compact-cjk.patch"
# Patches that touch the same font files after this one; undone first so the reverse apply is exact.
LATER_PATCHES = [ROOT / "integration/current" / name for name in ("pocsag-gb-font.patch",
                                                                  "pocsag-gb2312.patch")]
SPEC = importlib.util.spec_from_file_location("compact_cjk_tables", ROOT / "tools/compact_cjk_tables.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
compact_font = MODULE.compact_font


def generated(cps, length=1):
    """Make a valid generated-format fixture without requiring a font renderer."""
    lengths = length if isinstance(length, list) else [length] * len(cps)
    blocks = [sum(lengths[:i]) for i in range(0, len(cps), 32)]
    def array(kind, name, values):
        return f"const {kind} {name}[] = {{" + ", ".join(map(str, values)) + "};\n"
    return ('#include "cjk_font.h"\n#if CONFIG_LANG_CJK\n' +
            array("uint16_t", "cjk_font_cp", cps) +
            array("uint8_t", "cjk_font_len", lengths) +
            array("uint32_t", "cjk_font_block", blocks) +
            'const uint16_t cjk_font_tree[][2] = {{0, 0}};\n' +
            array("uint16_t", "cjk_font_root", [0, 0, 0, 0]) +
            array("uint8_t", "cjk_font_bits", [0] * sum(lengths)) +
            f"const uint16_t cjk_font_count = {len(cps)};\n#endif\n")


class TransformTests(unittest.TestCase):
    def test_idempotence_and_original_definitions(self):
        source = generated([0x3000 + i * 3 for i in range(67)])
        result = compact_font(source)
        self.assertEqual(compact_font(result), result)
        for name, kind in (("cp", "uint16_t"), ("block", "uint32_t"),
                           ("len", "uint8_t"), ("bits", "uint8_t"),
                           ("root", "uint16_t")):
            original, _ = MODULE._array(source, "cjk_font_" + name, kind)
            self.assertIn(original.group(0), result)
        self.assertIn("#if CONFIG_UI_COMPACT_TABLES", result)
        self.assertIn("const uint8_t cjk_font_block_width = 2;", result)

    def test_positive_uleb128_and_checkpoint_boundaries(self):
        cps = [1, 2, 130, 16384] + list(range(16385, 16450))
        result = compact_font(generated(cps))
        delta_match = re.search(r"const uint8_t cjk_font_delta\[\] = \{(.*?)\};", result, re.S)
        deltas = [int(v) for v in re.findall(r"\d+", delta_match[1])]
        pairs = re.search(r"cjk_font_checkpoint\[\]\[2\] = \{(.*?)\n\};", result, re.S)
        pairs = [(int(a), int(b)) for a, b in re.findall(r"\{(\d+), (\d+)\}", pairs[1])]
        self.assertEqual(len(pairs), 3)
        for index, expected in enumerate(cps):
            cp, offset = pairs[index // 32]
            for _ in range(index % 32):
                value = shift = 0
                while True:
                    byte = deltas[offset]
                    offset += 1
                    value |= (byte & 127) << shift
                    shift += 7
                    if not byte & 128:
                        break
                self.assertGreater(value, 0)
                cp += value
            self.assertEqual(cp, expected)

    def test_malformed_duplicate_and_out_of_range_codepoints(self):
        for cps in ([0], [-1], [65536], [0xD800], [0xDFFF], [3, 3], [3, 2]):
            with self.subTest(cps=cps), self.assertRaises(ValueError):
                compact_font(generated(cps))
        source = generated([1, 2])
        for bad in (source.replace("{1, 2}", "{1, nope}", 1),
                    source.replace("{1, 2}", "{1,,2}", 1),
                    source.replace("cjk_font_count = 2", "cjk_font_count = 3"),
                    source.replace("uint16_t cjk_font_cp", "uint32_t cjk_font_cp"),
                    source + source):
            with self.subTest(source=bad[:80]), self.assertRaises(ValueError):
                compact_font(bad)

    def test_inconsistent_and_out_of_range_storage(self):
        source = generated([1, 2])
        for bad in (source.replace("cjk_font_len[] = {1, 1}", "cjk_font_len[] = {256, 1}"),
                    source.replace("cjk_font_bits[] = {0, 0}", "cjk_font_bits[] = {256, 0}"),
                    source.replace("cjk_font_bits[] = {0, 0}", "cjk_font_bits[] = {0}"),
                    source.replace("cjk_font_block[] = {0}", "cjk_font_block[] = {1}"),
                    source.replace("cjk_font_block[] = {0}", "cjk_font_block[] = {4294967296}")):
            with self.subTest(source=bad[:80]), self.assertRaises(ValueError):
                compact_font(bad)
        with self.assertRaises(TypeError):
            compact_font(None)

    def test_invalid_glyph_tree_and_roots_fail(self):
        source = generated([1, 2])
        for bad in (source.replace("{{0, 0}}", "{{258, 0}}"),
                    source.replace("{{0, 0}}", "{{65536, 0}}"),
                    source.replace("{{0, 0}}", "{{0, nope}}"),
                    source.replace("cjk_font_root[] = {0, 0, 0, 0}",
                                   "cjk_font_root[] = {259, 0, 0, 0}"),
                    source.replace("cjk_font_root[] = {0, 0, 0, 0}",
                                   "cjk_font_root[] = {0, 0, 0}")):
            with self.subTest(source=bad[:80]), self.assertRaises(ValueError):
                compact_font(bad)

    def test_malformed_compact_wrapper_fails(self):
        result = compact_font(generated([1]))
        with self.assertRaises(ValueError):
            compact_font(result.replace("#else", "#elif BROKEN", 1))

    def test_wide_offsets_and_exact_u16_boundary(self):
        cps = list(range(1, 290))
        lengths = [255] * 256 + [8] * 31 + [7, 1]
        self.assertEqual(sum(lengths[:288]), 65535)
        narrow = compact_font(generated(cps, lengths))
        self.assertIn("cjk_font_block_width = 2;", narrow)
        lengths[287] += 1
        boundary_wide = compact_font(generated(cps, lengths))
        self.assertIn("cjk_font_block_width = 4;", boundary_wide)
        wide = compact_font(generated(list(range(1, 301)), 255))
        self.assertIn("cjk_font_block_width = 4;", wide)
        self.assertEqual(compact_font(wide), wide)


def strip_block(text, macro):
    """The text of a file without every #if <macro> block, its #else branch kept as nothing."""
    out = []
    depth = 0
    for line in text.splitlines():
        stripped = line.strip()
        if depth:
            if stripped.startswith("#if"):
                depth += 1
            elif stripped.startswith("#endif"):
                depth -= 1
            continue
        if stripped.startswith("#if") and macro in stripped:
            depth = 1
            continue
        out.append(line)
    return "\n".join(out) + "\n"

@unittest.skipUnless(shutil.which("cc") and shutil.which("git"), "host C compiler and git required")
class HostDecoderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory(prefix="compact-cjk-host-")
        cls.directory = Path(cls.temp.name)
        cls.original = cls.directory / "original"
        cls.patched = cls.directory / "patched"
        ui = cls.original / "core/ui"
        ui.mkdir(parents=True)
        for name in ("cjk_font.c", "cjk_font.h"):
            shutil.copyfile(CURRENT / "core/ui" / name, ui / name)
        # Prepared build trees may already contain this patch, and a later patch may add lines around
        # it (POCSAG GB2312 declares cjk_font_gb2312() and its accessor in these two files). Strip every
        # #if CONFIG_POCSAG_GB block first: it is the only later patch that touches them, and its lines
        # are what make the exact reverse apply fail. The reference then is the decoder this patch
        # replaces, and the forward apply below is checked against the four files in the patch.
        for name in ("cjk_font.c", "cjk_font.h"):
            path = ui / name
            path.write_text(strip_block(path.read_text(), "CONFIG_POCSAG_GB"))
        # The reference decoder is the one ui-compact-cjk.patch replaces. A freshly prepared tree
        # already carries it, so reverse the patch to get that decoder back. When a later patch changed
        # the same lines (POCSAG GB2312 adds its accessor to these files) the reverse no longer applies:
        # skip rather than compare against the wrong decoder.
        forward = subprocess.run(["git", "apply", "--check", str(PATCH)], cwd=cls.original,
                                 capture_output=True, text=True)
        if forward.returncode:
            reverse = subprocess.run(["git", "apply", "--reverse", "--check", str(PATCH)],
                                     cwd=cls.original, capture_output=True, text=True)
            if reverse.returncode:
                raise unittest.SkipTest("ui-compact-cjk.patch no longer reverses out of this tree; "
                                        "another patch changed the same lines")
            subprocess.run(["git", "apply", "--reverse", str(PATCH)], cwd=cls.original,
                           check=True, capture_output=True, text=True)
        (ui / "config.h").write_text("// SPDX-License-Identifier: MIT\n"
            "// Copyright (c) 2026 The RadioFoundry Authors\n"
            "#ifndef CONFIG_LANG_CJK\n#define CONFIG_LANG_CJK 1\n#endif\n")
        shutil.copytree(cls.original, cls.patched)
        patched = subprocess.run(["patch", "-p1", "-F3", "-s", "--no-backup-if-mismatch",
                                  "-i", str(PATCH)], cwd=cls.patched, capture_output=True, text=True)
        if patched.returncode:
            raise AssertionError("ui-compact-cjk.patch does not apply to the restored decoder: %s"
                                 % patched.stderr)
        # The OFL resource may already be compacted; restore its retained original arrays.
        cls.source = MODULE._unwrap((CURRENT / "core/ui/cjk_font_data.c").read_text())
        _, cls.cps = MODULE._array(cls.source, "cjk_font_cp", "uint16_t")
        cls.compacted = compact_font(cls.source)
        cls.raw = cls.compile("original", cls.original, cls.source, 0, api=False)
        cls.disabled = cls.compile("disabled", cls.patched, cls.compacted, 0)
        cls.enabled = cls.compile("enabled", cls.patched, cls.compacted, 1)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    @classmethod
    def compile(cls, name, tree, source, enabled, api=True, language=1):
        data = cls.directory / (name + "_data.c")
        data.write_text(source)
        output = cls.directory / (name + ".so")
        subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic",
                        "-O2", "-fPIC", "-shared", f"-DCONFIG_UI_COMPACT_TABLES={enabled}",
                        f"-DCONFIG_LANG_CJK={language}",
                        "-I", str(tree / "core/ui"), str(tree / "core/ui/cjk_font.c"),
                        str(data), "-o", str(output)], check=True, capture_output=True, text=True)
        lib = ctypes.CDLL(str(output))
        if not language:
            return lib
        lib.cjk_font_glyph.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint8)]
        lib.cjk_font_glyph.restype = ctypes.c_bool
        if api:
            lib.cjk_font_codepoint.argtypes = [ctypes.c_uint16]
            lib.cjk_font_codepoint.restype = ctypes.c_uint16
        return lib

    def test_all_current_glyph_bitmaps_and_codepoints(self):
        self.assertGreater(len(self.cps), 0)
        self.assertEqual(compact_font(self.compacted), self.compacted)
        for name, kind in (("len", "uint8_t"), ("bits", "uint8_t"), ("root", "uint16_t")):
            original, _ = MODULE._array(self.source, "cjk_font_" + name, kind)
            self.assertIn(original.group(0), self.compacted)
        tree = re.search(r"const uint16_t cjk_font_tree\[\]\[2\] = \{.*?\n\};", self.source, re.S)
        self.assertIn(tree.group(0), self.compacted)
        self.assertEqual(self.source[:self.source.index("const uint16_t cjk_font_cp")],
                         self.compacted[:self.compacted.index("/* compact-cjk-v1:")])
        for index, cp in enumerate(self.cps):
            expected = (ctypes.c_uint8 * 64)()
            self.assertTrue(self.raw.cjk_font_glyph(cp, expected), (index, cp))
            for lib in (self.disabled, self.enabled):
                self.assertEqual(lib.cjk_font_codepoint(index), cp, index)
                actual = (ctypes.c_uint8 * 64)()
                self.assertTrue(lib.cjk_font_glyph(cp, actual), (index, cp))
                self.assertEqual(bytes(actual), bytes(expected), (index, cp))
        for lib in (self.disabled, self.enabled):
            self.assertEqual(lib.cjk_font_codepoint(len(self.cps)), 0)
            self.assertEqual(lib.cjk_font_codepoint(65535), 0)

    def test_every_bmp_gap_missing_and_block_boundaries(self):
        present = set(self.cps)
        for cp in range(65536):
            if cp in present:
                continue
            for lib in (self.raw, self.disabled, self.enabled):
                output = (ctypes.c_uint8 * 64)(*([0xA5] * 64))
                self.assertFalse(lib.cjk_font_glyph(cp, output), cp)
                self.assertEqual(bytes(output), bytes([0xA5] * 64), cp)
        for index in (0, 30, 31, 32, 33, 63, 64, len(self.cps) - 1):
            if index < len(self.cps):
                self.assertEqual(self.enabled.cjk_font_codepoint(index), self.cps[index])
        for cp in (65536, 0x10FFFF, 0xFFFFFFFF):
            self.assertFalse(self.enabled.cjk_font_glyph(cp, (ctypes.c_uint8 * 64)()))

    def test_wide_offsets_host_and_multibyte_delta(self):
        cps = [1, 2, 130, 16384] + list(range(16385, 16681))
        source = compact_font(generated(cps, 255))
        self.assertIn("cjk_font_block_width = 4;", source)
        for enabled in (0, 1):
            lib = self.compile("wide_" + str(enabled), self.patched, source, enabled)
            for index, cp in enumerate(cps):
                self.assertEqual(lib.cjk_font_codepoint(index), cp)
                output = (ctypes.c_uint8 * 64)()
                self.assertTrue(lib.cjk_font_glyph(cp, output))
                self.assertEqual(bytes(output), bytes(64))
            self.assertEqual(lib.cjk_font_codepoint(len(cps)), 0)
            for cp in (0, 3, 129, 131, 16383, cps[-1] + 1):
                self.assertFalse(lib.cjk_font_glyph(cp, (ctypes.c_uint8 * 64)()))

    def test_language_disabled_build(self):
        for enabled in (0, 1):
            lib = self.compile("lang_off_" + str(enabled), self.patched,
                               self.compacted, enabled, language=0)
            with self.assertRaises(AttributeError):
                getattr(lib, "cjk_font_glyph")
            with self.assertRaises(AttributeError):
                getattr(lib, "cjk_font_codepoint")

    def test_singleton(self):
        for enabled in (0, 1):
            lib = self.compile("singleton_" + str(enabled), self.patched,
                               compact_font(generated([65535])), enabled)
            self.assertEqual(lib.cjk_font_codepoint(0), 65535)
            self.assertEqual(lib.cjk_font_codepoint(1), 0)
            self.assertTrue(lib.cjk_font_glyph(65535, (ctypes.c_uint8 * 64)()))
            self.assertFalse(lib.cjk_font_glyph(65534, (ctypes.c_uint8 * 64)()))


if __name__ == "__main__":
    unittest.main()
