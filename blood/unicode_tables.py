# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
Writes ``unicode_tables.blood``: which characters Python and docutils treat as letters, openers and closers.

Blood's ``std`` has no such tables. Run it with a Python that has docutils, after a docutils update.
"""

__all__ = ()

import os
import re
import sys

from docutils.utils import punctuation_chars as chars

_HEADER = """// SPDX-FileCopyrightText: 2026 Blender Authors
//
// SPDX-License-Identifier: GPL-3.0-or-later

// Written by `unicode_tables.py`. Sorted `first, last` pairs, only for characters after ASCII.

namespace blmcp.chars
"""


def _ranges(codes: list[int]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for c in codes:
        if out and out[-1][1] == c - 1:
            out[-1] = (out[-1][0], c)
        else:
            out.append((c, c))
    return out


def _table(name: str, codes: list[int]) -> str:
    numbers = [str(n) for pair in _ranges(codes) for n in pair]
    rows = [", ".join(numbers[i:i + 16]) for i in range(0, len(numbers), 16)]
    return "\nconst {:s}: [u32; {:d}] = [\n    {:s}\n]\n".format(name, len(numbers), ",\n    ".join(rows))


def _in_class(text: str) -> list[int]:
    pattern = re.compile("[{:s}]".format(text))
    return [c for c in range(128, sys.maxunicode + 1) if pattern.match(chr(c))]


def _pairs() -> str:
    rows = []
    for first in sorted(set(chars.openers)):
        seconds = [s for s in sorted(set(chars.closers)) if chars.match_chars(first, s)]
        rows.extend((ord(first), ord(s)) for s in seconds if first != "\\")
    numbers = [str(n) for pair in rows for n in pair]
    lines = [", ".join(numbers[i:i + 16]) for i in range(0, len(numbers), 16)]
    return "\n// Each opener with a closer that fits it.\nconst PAIRS: [u32; {:d}] = [\n    {:s}\n]\n".format(
        len(numbers), ",\n    ".join(lines))


def main() -> int:
    out = _HEADER
    out += _table("WORD", [c for c in range(128, sys.maxunicode + 1) if chr(c).isalnum()])
    out += _table("BEFORE_START", _in_class(chars.openers + chars.delimiters))
    out += _table("AFTER_END", _in_class(chars.closing_delimiters + chars.delimiters + chars.closers))
    out += _pairs()
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "unicode_tables.blood")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
