# SPDX-License-Identifier: MIT
# Copyright (c) 2026 The RadioFoundry Authors
"""Integration, failure safety, and regeneration tests for compact UI assets."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
try:
    import compact_ui_assets as assets
    from compact_pinyin_tables import _unwrap as unwrap_pinyin
finally:
    sys.path.pop(0)


class AssetIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.tree = Path(self.temporary.name)
        self.ui = self.tree / 'core/ui'
        self.ui.mkdir(parents=True)
        fixtures = {
            'core/config.h': '#ifndef CONFIG_UI_COMPACT_TABLES\n',
            'core/ui/cjk_font.h': 'uint16_t cjk_font_codepoint(uint16_t index);\n',
            'core/ui/cjk_font.c': '#if CONFIG_UI_COMPACT_TABLES\ncjk_font_checkpoint\ncjk_font_block_bytes\ncjk_font_codepoint(uint16_t index)\n',
            'core/ui/pinyin.c': '#if CONFIG_UI_COMPACT_TABLES && CONFIG_LANG_ZH\npinyin_glyph_indices\ncjk_font_codepoint(glyph)\n',
            'core/ui/pinyin_data.h': '#if CONFIG_UI_COMPACT_TABLES && CONFIG_LANG_ZH\npinyin_glyph_index_bits\n',
        }
        for name, text in fixtures.items():
            (self.tree / name).write_text(text)
        selected = Path(os.environ.get('UI_COMPACT_TEST_TREE', ROOT / 'build/current'))
        self.original_font = (ROOT / 'integration/fonts/cjk_font_data.c').read_text()
        self.original_pinyin = unwrap_pinyin(
            (selected / 'core/ui/pinyin_data.c').read_text())
        (self.ui / 'cjk_font_data.c').write_text(self.original_font)
        (self.ui / 'pinyin_data.c').write_text(self.original_pinyin)

    def snapshot(self):
        return {str(path.relative_to(self.tree)): path.read_bytes()
                for path in self.tree.rglob('*') if path.is_file()}

    def test_idempotence_and_generator_regeneration(self):
        assets.compact_assets(self.tree)
        expected = self.snapshot()
        self.assertIn(b'compact-cjk-v1', expected['core/ui/cjk_font_data.c'])
        self.assertIn(b'compact_pinyin: generated branch', expected['core/ui/pinyin_data.c'])
        assets.compact_assets(self.tree)
        self.assertEqual(self.snapshot(), expected)
        # The unchanged generator can replace either output with its raw source.
        (self.ui / 'cjk_font_data.c').write_text(self.original_font)
        (self.ui / 'pinyin_data.c').write_text(self.original_pinyin)
        assets.compact_assets(self.tree)
        self.assertEqual(self.snapshot(), expected)

    def test_invalid_pinyin_leaves_both_original_files_unchanged(self):
        with (self.ui / 'pinyin_data.c').open('a') as stream:
            stream.write('\nconst uint16_t pinyin_char_count = 1u;\n')
        before = self.snapshot()
        with self.assertRaises(ValueError):
            assets.compact_assets(self.tree)
        self.assertEqual(self.snapshot(), before)

    def test_partial_patch_installation_rejected_before_writing(self):
        for name in ('core/config.h', 'core/ui/cjk_font.c', 'core/ui/cjk_font.h',
                     'core/ui/pinyin.c', 'core/ui/pinyin_data.h'):
            path = self.tree / name
            previous = path.read_bytes()
            path.write_text('unpatched')
            before = self.snapshot()
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'complete compact UI patches'):
                assets.compact_assets(self.tree)
            self.assertEqual(self.snapshot(), before)
            path.write_bytes(previous)

    def test_traditional_font_does_not_transform_pinyin(self):
        (self.ui / 'cjk_font_data.c').write_bytes((ROOT / 'integration/fonts/cjk_font_data_tw.c').read_bytes())
        candidates = self.ui / 'pinyin_data.c'
        candidates.write_text('not a Simplified pinyin table\n')
        before = candidates.read_bytes()
        assets.compact_assets(self.tree, pinyin=False)
        self.assertEqual(candidates.read_bytes(), before)
        self.assertIn('compact-cjk-v1', (self.ui / 'cjk_font_data.c').read_text())

    def test_first_replace_failure_preserves_sources_and_cleans_staging(self):
        before = self.snapshot()
        with patch.object(assets.os, 'replace', side_effect=OSError('injected replacement failure')):
            with self.assertRaisesRegex(OSError, 'injected replacement failure'):
                assets.compact_assets(self.tree)
        self.assertEqual(self.snapshot(), before)

    def test_second_replace_failure_aborts_and_retry_recovers(self):
        original_replace = assets.os.replace
        calls = 0

        def replace(source, target):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError('injected second-file failure')
            original_replace(source, target)

        with patch.object(assets.os, 'replace', side_effect=replace):
            with self.assertRaisesRegex(OSError, 'injected second-file failure'):
                assets.compact_assets(self.tree)
        self.assertEqual(len(self.snapshot()), 7)
        assets.compact_assets(self.tree)
        recovered = self.snapshot()
        self.assertIn(b'compact-cjk-v1', recovered['core/ui/cjk_font_data.c'])
        self.assertIn(b'compact_pinyin: generated branch', recovered['core/ui/pinyin_data.c'])
        assets.compact_assets(self.tree)
        self.assertEqual(self.snapshot(), recovered)


if __name__ == '__main__':
    unittest.main()
