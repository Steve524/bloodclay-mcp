# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
Writes ``tools_list.blood``: the tools of the Python server with their schemas, exactly as it lists them.

The Blood server lists the same, and checks arguments with it. Run this after an upstream sync, with the packages of
the Python server and Python 3.13 or newer (older versions keep the indent of doc-strings).
"""

__all__ = ()

import json
import os
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))

_HEADER = """// SPDX-FileCopyrightText: 2026 Blender Authors
//
// SPDX-License-Identifier: GPL-3.0-or-later

// Written by `tools_list.py`, from what the Python server answers to `tools/list`.

namespace blmcp.tools

pub const TOOLS: str = r###"{:s}"###
"""


def main() -> int:
    if sys.version_info < (3, 13):
        sys.exit("Use Python 3.13 or newer.")
    env = os.environ | {"PYTHONPATH": os.pathsep.join(
        [os.path.join(os.path.dirname(_HERE), "mcp"), os.environ.get("PYTHONPATH", "")])}
    start = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "tools_list", "version": "1"}}
    with subprocess.Popen(
        [sys.executable, "-m", "blmcp"], env=env,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    ) as server:
        assert server.stdin is not None and server.stdout is not None
        for message in (
                {"id": 1, "method": "initialize", "params": start},
                {"method": "notifications/initialized"},
                {"id": 2, "method": "tools/list"},
        ):
            server.stdin.write(json.dumps({"jsonrpc": "2.0"} | message).encode("utf-8") + b"\n")
            server.stdin.flush()
        server.stdout.readline()
        line = server.stdout.readline().decode("utf-8")
        server.stdin.close()
    tools = json.loads(line)["result"]["tools"]
    text = json.dumps(tools, ensure_ascii=False, separators=(",", ":"))
    assert text in line and '"###' not in text
    with open(os.path.join(_HERE, "tools_list.blood"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(_HEADER.format(text))
    print("{:d} tools".format(len(tools)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
