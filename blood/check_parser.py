# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
Compares the Blood parser with the Python one on every bundled ``.rst`` file: paragraphs, sections and definitions.

    python blood/check_parser.py <blmcp.dump.main, built>
    python blood/check_parser.py <blmcp.dump.main, built> --scramble 2000 [seed]

``--scramble`` also cuts up and mixes files, to try markup that the docs don't have yet. Some of those differ: docutils
has more corners than the docs need. What matters there is that the program never stops.

Needs the packages of the Python server. Run it after an update of the docs or of docutils.
"""

__all__ = ()

import concurrent.futures
import json
import os
import random
import re
import subprocess
import sys
import tempfile

_MCP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp")
_DATA = os.path.join(_MCP, "blmcp", "data")
sys.path.insert(0, _MCP)

# docutils notes when two links in a file have the same name. The Blood parser leaves that out.
_NOTE = re.compile(r'(?:\n\n)?x:\d+: \(INFO/1\) Duplicate (?:(?!\n\n).)*', re.S)


def _parse(path: str) -> tuple[list[object], list[str], dict[str, str]]:
    from blmcp.tools_helpers import rst_parse_docs as docs
    with open(path, encoding="utf-8", errors="replace") as fh:
        tree = docs._rst_to_doctree(fh.read(), "x")
    names = docs.list_doctree_definitions(tree)
    paragraphs: list[object] = [[_NOTE.sub("", p), list(s)] for p, s in docs._walk_paragraphs_with_sections(tree)]
    return paragraphs, names, {n: _NOTE.sub("", docs.find_definition_in_doctree(tree, n) or "") for n in names}


def _try_parse(path: str) -> object:
    try:
        return _parse(path)
    except Exception as ex:  # docutils itself fails on some scrambled files.
        return "{:s}: {:s}".format(type(ex).__name__, str(ex))


def _scramble(files: list[str], folder: str, count: int, seed: int) -> list[str]:
    rng = random.Random(seed)
    texts = []
    for name in rng.sample(files, 300):
        with open(os.path.join(_DATA, name), encoding="utf-8") as fh:
            texts.append(fh.read().split("\n")[:400])
    marks = ["*", "**", "`", "``", "|", "_", "__", ":", "::", "\\", "..", "   ", "- ", "#. ", "a) ", "+--+", "===", "----",
             ">>> ", "| ", "[1]_", "\u00e9", "\u4e2d", "\t", ":a: ", "-x  ", ".. _a: b", ".. |s| replace:: t", "\u00a0"]
    out = []
    for i in range(count):
        lines: list[str] = []
        for _ in range(rng.randint(1, 4)):
            part = rng.choice(texts)
            at = rng.randrange(len(part))
            lines += part[at:at + rng.randint(1, 25)]
        for _ in range(rng.randint(0, 8)):
            at = rng.randrange(len(lines))
            line = lines[at]
            k = rng.randint(0, len(line))
            lines[at] = rng.choice([
                line[:k] + rng.choice(marks) + line[k:], line[:k], line[k:], " " * rng.randint(1, 4) + line, "",
                line.strip(), line + "\n" + rng.choice(marks) * rng.randint(1, 9),
            ])
        out.append("{:d}.rst".format(i))
        with open(os.path.join(folder, out[-1]), "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines))
    return out


def _compare(program: str, folder: str, names: list[str], show: int) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        listing = os.path.join(tmp, "names.txt")
        with open(listing, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(names))
        done = subprocess.run([program, folder, listing], capture_output=True, check=False)
    ours = {}
    for line in done.stdout.decode("utf-8").split("\n"):
        if line:
            name, *rest = json.loads(line)
            ours[name] = rest
    if done.returncode != 0:
        print("The program stopped after", len(ours), "files:", done.stderr.decode("utf-8", "replace")[-800:])
        print("It was reading", next(os.path.join(folder, n) for n in names if n not in ours))
        return len(names)
    different = 0
    with concurrent.futures.ProcessPoolExecutor(min(16, os.cpu_count() or 1)) as pool:
        for name, theirs in zip(names, pool.map(_try_parse, [os.path.join(folder, n) for n in names], chunksize=8)):
            if isinstance(theirs, str) or json.loads(json.dumps(theirs)) == ours[name]:
                continue
            different += 1
            if different <= show:
                print("==", name)
                pairs = [(a, b) for a, b in zip(theirs[0], ours[name][0]) if a != b]  # type: ignore[index]
                print("  Python:", ascii(pairs[0][0] if pairs else theirs)[:600])
                print("  Blood: ", ascii(pairs[0][1] if pairs else ours[name])[:600])
    print("{:d} of {:d} files differ".format(different, len(names)))
    return different


def main() -> int:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    files = sorted(
        os.path.relpath(os.path.join(folder, name), _DATA).replace(os.sep, "/")
        for folder, _, names in os.walk(_DATA) for name in names if name.endswith(".rst")
    )
    if "--scramble" in sys.argv:
        rest = [int(a) for a in sys.argv[sys.argv.index("--scramble") + 1:]]
        folder = tempfile.mkdtemp(prefix="scrambled_")
        names = _scramble(files, folder, rest[0], rest[1] if len(rest) > 1 else 1)
        print("The files are in", folder)
        _compare(sys.argv[1], folder, names, 12)
        return 0
    return 1 if _compare(sys.argv[1], _DATA, files, 5) else 0


if __name__ == "__main__":
    sys.exit(main())
