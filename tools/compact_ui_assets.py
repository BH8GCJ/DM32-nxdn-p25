#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 The RadioFoundry Authors
"""Losslessly repack generated UI tables after selecting the final font."""
import argparse
import os
from pathlib import Path
import tempfile

from compact_cjk_tables import compact_font
from compact_pinyin_tables import compact_pinyin


def compact_assets(tree: Path, *, pinyin: bool = True) -> None:
    font = tree / 'core/ui/cjk_font_data.c'
    candidates = tree / 'core/ui/pinyin_data.c'
    required = {
        'core/config.h': ('#ifndef CONFIG_UI_COMPACT_TABLES',),
        'core/ui/cjk_font.h': ('uint16_t cjk_font_codepoint(uint16_t index);',),
        'core/ui/cjk_font.c': ('#if CONFIG_UI_COMPACT_TABLES', 'cjk_font_checkpoint',
                               'cjk_font_block_bytes', 'cjk_font_codepoint(uint16_t index)'),
        'core/ui/pinyin.c': ('#if CONFIG_UI_COMPACT_TABLES && CONFIG_LANG_ZH',
                             'pinyin_glyph_indices', 'cjk_font_codepoint(glyph)'),
        'core/ui/pinyin_data.h': ('#if CONFIG_UI_COMPACT_TABLES && CONFIG_LANG_ZH',
                                 'pinyin_glyph_index_bits'),
    }
    for relative, markers in required.items():
        path = tree / relative
        if not path.is_file() or any(marker not in path.read_text(encoding='utf-8')
                                     for marker in markers):
            raise ValueError(f'tree lacks the complete compact UI patches ({relative}); '
                             'prepare a new dedicated tree first')
    original_font = font.read_text(encoding='utf-8')
    # Validate all inputs before writing either file. The original definitions
    # remain in the generated sources for switch-off and generator compatibility.
    outputs = {font: compact_font(original_font)}
    if pinyin:
        outputs[candidates] = compact_pinyin(candidates.read_text(encoding='utf-8'), original_font)
    staged = []
    try:
        for path, text in outputs.items():
            if text == path.read_text(encoding='utf-8'):
                continue
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                             prefix=path.name + '.', delete=False) as temp:
                staged.append((Path(temp.name), path))
                temp.write(text)
        for temporary, destination in staged:
            os.replace(temporary, destination)
    finally:
        for temporary, _ in staged:
            temporary.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tree', required=True, type=Path)
    parser.add_argument('--no-pinyin', action='store_true', help='font-only Traditional Chinese build')
    args = parser.parse_args()
    compact_assets(args.tree.resolve(), pinyin=not args.no_pinyin)


if __name__ == '__main__':
    main()
