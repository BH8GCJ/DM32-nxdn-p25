# SPDX-License-Identifier: MIT
# Copyright (c) 2026 The RadioFoundry Authors
"""Losslessly encode pinyin candidates as explicitly sized CJK glyph indices.

The original arrays remain verbatim in the disabled branch, including when
compact_font has already wrapped the original font codepoint array.
"""

import re


_ARRAY = r"const\s+{type}\s+{name}\s*\[\s*\]\s*=\s*\{{(?P<body>.*?)\}};"
_MARKER = "// compact_pinyin: generated branch"


def _array(source: str, name: str, ctype: str) -> re.Match:
    matches = list(re.finditer(_ARRAY.format(type=ctype, name=name), source, re.S))
    if len(matches) != 1:
        raise ValueError(f"Expected one original {name} array")
    return matches[0]


def _numbers(body: str) -> list[int]:
    body = re.sub(r"/\*.*?\*/|//[^\n]*", "", body, flags=re.S)
    body = body.strip()
    if not body:
        return []
    tokens = body.split(",")
    if not tokens[-1].strip():
        tokens.pop()  # C permits one trailing comma, not missing entries.
    result = []
    for token in tokens:
        token = token.strip()
        if not re.fullmatch(r"(?:0[xX][0-9a-fA-F]+|[0-9]+)[uUlL]*", token):
            raise ValueError(f"Invalid integer in table: {token!r}")
        number = re.sub(r"[uUlL]+$", "", token)
        result.append(int(number, 16 if number.lower().startswith("0x") else 10))
    return result


def _count(source: str, name: str) -> int:
    values = re.findall(r"const\s+uint16_t\s+" + name + r"\s*=\s*(\d+)[uU]?\s*;", source)
    if len(values) != 1:
        raise ValueError(f"Expected one {name}")
    return int(values[0])


def _unwrap(source: str) -> str:
    return re.sub(re.escape(_MARKER) + r"\n#if CONFIG_UI_COMPACT_TABLES && CONFIG_LANG_ZH\n.*?\n#else\n(.*?)\n#endif /\* compact_pinyin \*/", r"\1", source, flags=re.S)


def compact_pinyin(source: str, font_source: str) -> str:
    """Return switch-guarded compact tables; reject lossy or malformed inputs."""
    source = _unwrap(source)
    syllables = _array(source, "pinyin_syllables", "pinyin_syll_t")
    chars = _array(source, "pinyin_chars", "uint16_t")
    font = _numbers(_array(font_source, "cjk_font_cp", "uint16_t").group("body"))
    candidates = _numbers(chars.group("body"))
    if any(cp <= 0 or cp > 0xFFFF for cp in candidates):
        raise ValueError("Pinyin candidate codepoints must be nonzero BMP values")
    if not font or len(font) > 65535 or any(cp <= 0 or cp > 0xFFFF for cp in font):
        raise ValueError("Font codepoints must be nonzero BMP values with at most 65535 glyphs")
    if font != sorted(set(font)):
        raise ValueError("Font codepoints must be unique and sorted")
    if _count(font_source, "cjk_font_count") != len(font):
        raise ValueError("Font count does not match codepoints")
    total = _count(source, "pinyin_char_count")
    if not 0 < total <= 65535 or total != len(candidates):
        raise ValueError("Pinyin character total does not match array")
    body = re.sub(r"/\*.*?\*/|//[^\n]*", "", syllables.group("body"), flags=re.S)
    if not re.fullmatch(r"\s*\{[^{}]*\}(?:\s*,\s*\{[^{}]*\})*\s*,?\s*", body):
        raise ValueError("Invalid syllable row separators")
    rows = [_numbers(match[1]) for match in re.finditer(r"\{([^{}]*)\}", body)]
    if len(rows) != _count(source, "pinyin_syllable_count") or not rows:
        raise ValueError("Invalid syllable table or count")
    end = 0
    for row in rows:
        if len(row) != 3 or any(v > 65535 for v in row):
            raise ValueError("Invalid syllable fields")
        _, first, count = row
        if first != end or count == 0:
            raise ValueError("Syllable first/count must be positive and contiguous")
        end = first + count
    if end != total:
        raise ValueError("Final syllable end does not match total")
    glyphs = {cp: index for index, cp in enumerate(font)}
    try:
        indices = [glyphs[cp] for cp in candidates]
    except KeyError as exc:
        raise ValueError(f"Missing candidate codepoint in font: U+{exc.args[0]:04X}") from None
    if len(font) <= 4096:
        # Little-endian 12-bit pairs: low byte A, high A | low B, high B.
        # An odd final index needs only two bytes; the reader never reads byte 3.
        values = []
        for i in range(0, len(indices), 2):
            a = indices[i]
            values.extend((a & 255, a >> 8))
            if i + 1 < len(indices):
                b = indices[i + 1]
                values[-1] |= (b & 15) << 4
                values.append(b >> 4)
        char_definition = "#define PINYIN_GLYPH_INDEX_BITS 12\nconst uint8_t pinyin_glyph_indices[] = {\n"
        width = 2
    else:
        values = [byte for index in indices for byte in (index & 255, index >> 8)]
        char_definition = "#define PINYIN_GLYPH_INDEX_BITS 16\nconst uint8_t pinyin_glyph_indices[] = {\n"
        width = 2
    for i in range(0, len(values), 16):
        char_definition += "\t" + ", ".join(f"0x{value:0{width}X}" for value in values[i:i + 16]) + ",\n"
    char_definition += "};"
    syllable_definition = "const pinyin_syll_t pinyin_syllables[] = {\n"
    syllable_definition += "".join(f"\t{{ {name}u, {first}u }},\n" for name, first, _ in rows) + "};"
    # The format macro is needed by the separately compiled lookup source too;
    # expose its value via a small constant rather than a private preprocessor flag.
    char_definition += f"\nconst uint8_t pinyin_glyph_index_bits = {12 if len(font) <= 4096 else 16}u;"
    replacements = [(syllables, syllable_definition), (chars, char_definition)]
    for match, definition in sorted(replacements, key=lambda item: item[0].start(), reverse=True):
        wrapped = f"{_MARKER}\n#if CONFIG_UI_COMPACT_TABLES && CONFIG_LANG_ZH\n{definition}\n#else\n{match[0]}\n#endif /* compact_pinyin */"
        source = source[:match.start()] + wrapped + source[match.end():]
    return source
