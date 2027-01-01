# SPDX-FileCopyrightText: 2026 Blender Authors
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""
Runs upstream's tests, unedited, against the Blood server.

    python blood/run_tests.py server            (no Blender needed)
    python blood/run_tests.py search            (no Blender needed)
    python blood/run_tests.py blender [names]   (BLENDER_BIN says which one, it gets a settings folder of its own)

Needs the packages of the Python server, because upstream's tests use its MCP client. The ``blender`` tests open windows.
Use ``blender TestBackgroundServer`` to go without. ``--python`` runs the same tests against the Python server instead.

Left out are the tests that look inside the Python code: ``TestMainConfiguration`` and ``test_rst_parse.py``.
``check_parser.py`` covers the parser.
"""

__all__ = ()

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from typing import Any
from unittest import mock

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO_DIR = os.path.dirname(_HERE)
_EXE = "blender-mcp.exe" if os.name == "nt" else "blender-mcp"
_SERVER = os.path.join(_HERE, "build", _EXE)
# Not upstream's ports, which a Blender that is already open may use.
_PORTS = {"TestBackgroundServer": 19876, "TestForegroundServer": 19877, "TestInteractiveServer": 19878}

sys.path.insert(0, _REPO_DIR)


def _ask(server: str, name: str, arguments: dict[str, object]) -> dict[str, Any]:
    """
    Start *server*, call one tool, and return the ``result`` of the call.
    """
    start = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}
    messages = (
        {"id": 1, "method": "initialize", "params": start},
        {"id": 2, "method": "tools/call", "params": {"name": name, "arguments": arguments}},
    )
    text = "".join(json.dumps({"jsonrpc": "2.0"} | m) + "\n" for m in messages)
    out = subprocess.run([server], input=text.encode("utf-8"), capture_output=True, check=True, timeout=60).stdout
    result = json.loads(out.decode("utf-8").splitlines()[1])["result"]
    assert isinstance(result, dict)
    return result


def _search_suite(loader: unittest.TestLoader) -> unittest.TestSuite:
    """
    Upstream's tests call ``search`` with files of their own. Give the server the same files, beside a copy of it.
    """
    from tests import test_rst_search
    module, _ = test_rst_search._import_search_modules()

    def search(**kwargs: Any) -> Any:
        scope = kwargs.pop("scope")
        with tempfile.TemporaryDirectory() as tmp:
            data = os.path.join(tmp, "blmcp", "data")
            shutil.copytree(module.data_dir(), data)
            for folder in ("api", "manual"):
                os.makedirs(os.path.join(data, folder), exist_ok=True)
            shutil.copy(os.path.join(_REPO_DIR, "mcp", "blmcp", "data", "prompts.yml"), data)
            server = shutil.copy(_SERVER, tmp)
            result = _ask(server, "search_{:s}_docs".format(scope), kwargs)
        if result["isError"]:
            raise ValueError(result["content"][0]["text"])
        return result["structuredContent"]

    mock.patch.object(module, "search", search).start()
    suite = loader.loadTestsFromModule(test_rst_search)
    return suite


def _server_suite(loader: unittest.TestLoader, server: list[str]) -> unittest.TestSuite:
    from tests import test_mcp_server, test_tool_listing
    from mcp import StdioServerParameters

    def parameters(**kwargs: Any) -> StdioServerParameters:
        return StdioServerParameters(command=server[0], args=server[1:], env=kwargs["env"])

    suite = unittest.TestSuite()
    for module in (test_mcp_server, test_tool_listing):
        mock.patch.object(module, "StdioServerParameters", parameters).start()
        for name in dir(module):
            case = getattr(module, name)
            if isinstance(case, type) and issubclass(case, unittest.TestCase) and name != "TestMainConfiguration":
                suite.addTests(loader.loadTestsFromTestCase(case))
    return suite


def _blender_suite(loader: unittest.TestLoader, server: list[str], names: list[str]) -> unittest.TestSuite:
    from tests import mcp_client, test_blender_mcp_with_blender as module
    if not (os.environ.get("BLENDER_BIN") and module.test_blender_version()):
        sys.exit("Set BLENDER_BIN to the Blender that you want to test with.")
    os.environ["BLENDER_MCP"] = " ".join(s.replace("\\", "/") for s in server)
    env_for = module._blender_env

    def isolated(tmpdir: str) -> dict[str, str]:
        # `HOME` isn't enough on Windows.
        settings = {"BLENDER_USER_RESOURCES": os.path.join(tmpdir, "user"), "PYTHONPATH": os.path.join(_REPO_DIR, "mcp")}
        os.makedirs(settings["BLENDER_USER_RESOURCES"], exist_ok=True)
        return env_for(tmpdir) | settings

    mock.patch.object(module, "_blender_env", isolated).start()
    for name, port in _PORTS.items():
        getattr(module, name)._port = port
    if os.name == "nt":
        # There is no Weston, and `select` only takes sockets. Without it the client waits for as long as it takes.
        os.environ["BLENDER_MCP_FOREGROUND"] = "1"
        mock.patch.object(mcp_client.select, "select", lambda r, w, x, timeout=None: (r, w, x)).start()
    return loader.loadTestsFromNames(names or list(_PORTS), module)


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--python"]
    python = len(args) + 1 < len(sys.argv)
    server = [sys.executable, "-m", "blmcp"] if python else [_SERVER]
    if not args or args[0] not in {"server", "search", "blender"}:
        sys.exit(__doc__)
    if not python and not os.path.exists(_SERVER):
        sys.exit("Build the server first: see blood/README.md.")
    loader = unittest.TestLoader()
    if args[0] == "search":
        suite = _search_suite(loader)
    elif args[0] == "server":
        suite = _server_suite(loader, server)
    else:
        suite = _blender_suite(loader, server, args[1:])
    return 0 if unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
