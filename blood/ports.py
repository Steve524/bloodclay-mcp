# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
Shows which ports are out of date. Each names the upstream files it was written from in ``port-of`` lines,
with the git id that the file had then.

    python blood/ports.py stale         lists upstream files that changed, or that have no port
    python blood/ports.py diff FILE     shows what changed in one of them
    python blood/ports.py stamp         records all of them as up to date
"""

__all__ = ()

import glob
import os
import re
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO_DIR = os.path.dirname(_HERE)
_STAMP = re.compile(r"^// port-of: (\S+)@([0-9a-f]{40})$", re.M)
# These run in Blender, so they stay Python. The server reads them from upstream's files.
_IN_BLENDER = re.compile(r"_toolcode\.py$|/_template_|/tools/__init__\.py$|/data/")


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", _REPO_DIR, *args], check=True, capture_output=True, text=True, encoding="utf-8").stdout


def _current(path: str) -> str:
    return _git("hash-object", path).strip() if os.path.exists(os.path.join(_REPO_DIR, path)) else "deleted"


def main() -> int:
    stamps: dict[str, tuple[str, str]] = {}
    for port in sorted(glob.glob(os.path.join(_HERE, "*.blood"))):
        with open(port, encoding="utf-8") as fh:
            stamps.update((path, (blob, port)) for path, blob in _STAMP.findall(fh.read()))

    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "diff" and len(sys.argv) == 3:
        path = sys.argv[2].replace("\\", "/")
        print(_git("diff", stamps[path][0], _current(path)))
    elif command == "stamp":
        for port in {port for _, port in stamps.values()}:
            with open(port, encoding="utf-8") as fh:
                text = fh.read()
            with open(port, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(_STAMP.sub(lambda m: "// port-of: {:s}@{:s}".format(m[1], _current(m[1])), text))
    elif command == "stale":
        stale = ["{:s} changed, used in {:s}".format(path, os.path.basename(port))
                 for path, (blob, port) in stamps.items() if _current(path) != blob]
        files = _git("ls-files", "mcp/blmcp/*.py").splitlines()
        stale += ["{:s} has no port".format(f) for f in files if f not in stamps and not _IN_BLENDER.search(f)]
        print("\n".join([*stale, "{:d} stale".format(len(stale))]))
        return 1 if stale else 0
    else:
        sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
