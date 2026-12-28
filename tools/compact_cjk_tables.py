# SPDX-License-Identifier: MIT
# Copyright (c) 2026 The RadioFoundry Authors
"""Losslessly compact generated CJK indices without changing glyph encoding.

Checkpoint pairs are uint16_t (codepoint, delta byte offset), every 32 glyphs.
Only the other 31 positive differences are stored, in unsigned LEB128 order.
Glyph block offsets are explicitly little-endian bytes of width 2 or 4, so the
C decoder never depends on a conditional extern type or host byte order.
Original definitions remain verbatim in each #else branch for rollback and
for consumers that read cjk_font_cp directly from generated source.
"""

import re

_BLOCK = 32
_BEGIN = "/* compact-cjk-v1: {name} begin */"
_END = "/* compact-cjk-v1: {name} end */"


def _array(source: str, name: str, ctype: str):
    matches = list(re.finditer(
        rf"const\s+{ctype}\s+{name}\s*\[\s*\]\s*=\s*\{{([^{{}}]*)\}}\s*;", source))
    if len(matches) != 1:
        raise ValueError(f"expected one {ctype} {name}[] definition")
    match = matches[0]
    body = re.sub(r"/\*.*?\*/|//[^\n]*", "", match.group(1), flags=re.S)
    tokens = body.split(",")
    if tokens and not tokens[-1].strip():
        tokens.pop()
    values = []
    for token in tokens:
        token = token.strip()
        if not re.fullmatch(r"(?:0[xX][0-9a-fA-F]+|0|[1-9][0-9]*)[uU]?", token):
            raise ValueError(f"invalid integer in {name}: {token!r}")
        literal = token.rstrip("uU")
        values.append(int(literal, 16 if literal.lower().startswith("0x") else 10))
    if not values:
        raise ValueError(f"{name} must not be empty")
    return match, values


def _bytes(name: str, values: list[int]) -> str:
    rows = ["\t" + ", ".join(str(v) for v in values[i:i + 16]) + ","
            for i in range(0, len(values), 16)]
    # ISO C does not permit empty initializers. No delta is read for singleton blocks.
    return f"const uint8_t {name}[] = {{\n" + "\n".join(rows or ["\t0,"]) + "\n};"


def _unwrap(source: str) -> str:
    for name in ("cjk_font_cp", "cjk_font_block"):
        begin, end = _BEGIN.format(name=name), _END.format(name=name)
        if begin not in source and end not in source:
            continue
        pattern = (re.escape(begin) + r"\n#if CONFIG_UI_COMPACT_TABLES\n.*?\n#else\n"
                   r"(.*?)\n#endif\n" + re.escape(end))
        source, count = re.subn(pattern, lambda m: m.group(1), source, flags=re.S)
        if count != 1 or begin in source or end in source:
            raise ValueError(f"malformed compact wrapper for {name}")
    return source


def compact_font(source: str) -> str:
    """Return a validated, idempotent compact/raw generated font translation unit.

    Raise ValueError for unsupported or inconsistent generated tables rather than
    truncating codepoints, block offsets, checkpoint offsets, or glyph counts.
    The original len/tree/root/bits definitions and licensing remain untouched.
    """
    if not isinstance(source, str):
        raise TypeError("font source must be text")
    source = _unwrap(source)
    cp_match, cps = _array(source, "cjk_font_cp", "uint16_t")
    block_match, blocks = _array(source, "cjk_font_block", "uint32_t")
    _, lengths = _array(source, "cjk_font_len", "uint8_t")
    _, bits = _array(source, "cjk_font_bits", "uint8_t")
    _, roots = _array(source, "cjk_font_root", "uint16_t")
    trees = list(re.finditer(
        r"const\s+uint16_t\s+cjk_font_tree\s*\[\s*\]\s*\[\s*2\s*\]\s*=\s*\{(.*?)\}\s*;",
        source, re.S))
    if len(trees) != 1:
        raise ValueError("expected one uint16_t cjk_font_tree[][2] definition")
    tree_body = re.sub(r"/\*.*?\*/|//[^\n]*", "", trees[0].group(1), flags=re.S)
    pair_pattern = r"\{\s*(?:0[xX][0-9a-fA-F]+|0|[1-9][0-9]*)[uU]?\s*,\s*(?:0[xX][0-9a-fA-F]+|0|[1-9][0-9]*)[uU]?\s*\}"
    pairs = re.findall(pair_pattern, tree_body)
    if not re.fullmatch(r"\s*(?:" + pair_pattern + r"\s*,\s*)*(?:" + pair_pattern + r")?\s*", tree_body):
        raise ValueError("malformed glyph decoding tree")
    if len(pairs) > 65536 - 258:
        raise ValueError("glyph decoding tree exceeds uint16_t references")
    for index, pair in enumerate(pairs):
        refs = re.findall(r"0[xX][0-9a-fA-F]+|[0-9]+", pair)
        if any(int(v, 16 if v.lower().startswith("0x") else 10) >= 258 + index for v in refs):
            raise ValueError("glyph tree must reference leaves or earlier nodes")
    if len(roots) != 4 or any(not 0 <= ref < 258 + len(pairs) for ref in roots):
        raise ValueError("glyph roots are out of range or inconsistent")
    counts = re.findall(r"const\s+uint16_t\s+cjk_font_count\s*=\s*([0-9]+)\s*;", source)
    if len(counts) != 1 or not 1 <= len(cps) <= 65535 or int(counts[0]) != len(cps):
        raise ValueError("glyph count is missing, out of range, or inconsistent")
    if any(not 0 < cp <= 65535 or 0xD800 <= cp <= 0xDFFF for cp in cps):
        raise ValueError("codepoints must be nonzero BMP scalar values")
    if any(a >= b for a, b in zip(cps, cps[1:])):
        raise ValueError("codepoints must be strictly increasing")
    if len(lengths) != len(cps) or any(not 0 <= n <= 255 for n in lengths):
        raise ValueError("glyph lengths are out of range or inconsistent")
    if any(not 0 <= n <= 255 for n in bits) or sum(lengths) != len(bits):
        raise ValueError("glyph byte stream is out of range or inconsistent")
    expected, offset = [], 0
    for i, length in enumerate(lengths):
        if i % _BLOCK == 0:
            expected.append(offset)
        offset += length
    if blocks != expected or any(not 0 <= n <= 0xFFFFFFFF for n in blocks):
        raise ValueError("glyph block offsets are out of range or inconsistent")

    checkpoints, deltas = [], []
    for i, cp in enumerate(cps):
        if i % _BLOCK == 0:
            if len(deltas) > 65535:
                raise ValueError("checkpoint delta offset exceeds uint16_t")
            checkpoints.append((cp, len(deltas)))
        else:
            delta = cp - cps[i - 1]
            while delta >= 128:
                deltas.append((delta & 127) | 128)
                delta >>= 7
            deltas.append(delta)
    compact_cp = ("const uint16_t cjk_font_checkpoint[][2] = {\n" +
                  "\n".join(f"\t{{{cp}, {offset}}}," for cp, offset in checkpoints) +
                  "\n};\n" + _bytes("cjk_font_delta", deltas))
    width = 2 if max(blocks) <= 65535 else 4
    block_bytes = [byte for offset in blocks for byte in offset.to_bytes(width, "little")]
    compact_blocks = (f"const uint8_t cjk_font_block_width = {width};\n" +
                      _bytes("cjk_font_block_bytes", block_bytes))
    for match, compact, name in sorted(
            [(cp_match, compact_cp, "cjk_font_cp"),
             (block_match, compact_blocks, "cjk_font_block")],
            key=lambda item: item[0].start(), reverse=True):
        wrapped = (_BEGIN.format(name=name) + "\n#if CONFIG_UI_COMPACT_TABLES\n" +
                   compact + "\n#else\n" + match.group(0) + "\n#endif\n" +
                   _END.format(name=name))
        source = source[:match.start()] + wrapped + source[match.end():]
    return source
