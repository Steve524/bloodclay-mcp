# Blender MCP in Blood

This folder holds the MCP server of this repository, written in Blood. It does the same as the Python server in
`mcp/blmcp/`, but starts in 7 ms instead of about 1 s and doesn't need Python.

Only the server is ported. The add-on and the `*_toolcode.py` files run inside Blender with `bpy`, so they stay Python.
The server reads `*_toolcode.py`, the docs and `prompts.yml` from upstream's folder while it runs.

| | Python | Blood |
|---|---|---|
| Start to first answer | about 1,000 ms | 7 ms |
| First docs search, API / manual | 1,100 / 1,300 ms | 210 / 220 ms |
| The same search again | 670 / 480 ms | 5 / 2 ms |
| Look up `bpy.ops.object` | 340 ms | 6 ms |
| Small tool call to Blender, on average | 15 ms | 9 ms |
| Size with everything it needs | 84 MB | 30 MB |

Measured on Windows 11 with an i9-14900K, on its slow cores. Most of a tool call is waiting for Blender.

## Build

Needs Blood 0.0.30 and Clang 16 or newer. With another version of Blood, run `blood pkg update` first, then the checks
below. Run this in this folder. In PowerShell:

```powershell
$env:BLOOD_CC = "C:\Program Files\LLVM\bin\clang.exe"  # If Clang isn't on the PATH.
$env:BLOOD_CPU = "x86-64-v2"                           # Blender supports computers without AVX2 too.
blood build blmcp.main -o build/blender-mcp.exe
```

It finds `mcp/blmcp` by itself while it is in this repository. To use it elsewhere, put a folder `blmcp` beside the
program, with upstream's `mcp/blmcp/data` and `mcp/blmcp/tools` in it.

## Use it with Bloodclay

1. Start a Blender without a window that waits for the server. The add-on from `addon/` has to be installed in it, as it
   is in the [Bloodclay package](https://github.com/Steve524/bloodclay/releases).

   ```powershell
   & "C:\bloodclay\blender\blender.exe" --background --online-mode --command blender_mcp --port 9876
   ```

   With a window works too: turn on the add-on, and start its server in the add-on's preferences.
2. Tell your AI program about the server. For Claude Code:

   ```powershell
   claude mcp add bloodclay -e BLENDER_PATH=C:\bloodclay\blender\blender.exe -e BLENDER_MCP_PORT=9876 -- C:\path\to\blood\build\blender-mcp.exe
   ```

   Others want JSON:

   ```json
   {"mcpServers": {"bloodclay": {
     "command": "C:\\path\\to\\blood\\build\\blender-mcp.exe",
     "env": {"BLENDER_PATH": "C:\\bloodclay\\blender\\blender.exe", "BLENDER_MCP_PORT": "9876"}}}}
   ```

`BLENDER_PATH` is the Blender for background jobs (the tools that end in `_for_cli`). `BLENDER_MCP_HOST` and
`BLENDER_MCP_PORT` say where the open one is. To see which server answers, look at the version it reports:
this one says `1.0.2+blood`.

For clients in a browser there is `--transport http --port 8000`. As in the Python server, any web page that is open on
this computer can then run code in Blender, so only use it when you need it.

Agents can run any Python code through this server, so they can also read, change and delete your files.

## What is different from the Python server

On purpose:

- **Background jobs don't hang on Windows.** There the Python server shares its input with Blender, which then waits
  forever. This one gives Blender an empty input.
- It reports its own version, where the Python server reports the version of its `mcp` package.
- docutils' notes about links with the same name don't show up in the docs (2 of 4,508 files).
- Text with broken characters comes back with `�`. The Python server answers with an error.
- A script that is too long for the command line gets an error that says so, not "Blender executable not found".
- It has no log on stderr, and lines end with `\n` on Windows too.
- With `--transport http`, `GET` is refused. The Python server keeps it open, but never sends anything.

Also, messages about broken JSON, failed connections other than a refused one, and refused HTTP requests use other words.

## Get upstream changes

1. Merge: `git fetch upstream`, then `git merge upstream/main`. Our only edit to an upstream file is the block at the top
   of `readme.md`.
2. `python blood/ports.py stale` lists the upstream files that changed since they were ported. `ports.py diff FILE` shows
   how. Make the same change in the port, then run `python blood/ports.py stamp`.
   - A new tool that only sends its `*_toolcode.py` needs no code here. Add its `port-of` line to `tools.blood`.
   - `*_toolcode.py`, the docs and `prompts.yml` never need a change here.
3. Tools, or only their descriptions: `python blood/tools_list.py` writes `tools_list.blood` again.
4. Run the checks.

## Checks

The Python ones need Python 3.13 or newer with the packages of the original: `pip install "mcp[cli]<2" docutils pyyaml`.

| Command | What it does |
|---|---|
| `blood check`, `blood lint`, `blood test` | Quick checks, in this folder |
| `python blood/run_tests.py server` | Upstream's tests of the server and its tools list |
| `python blood/run_tests.py search` | Upstream's tests of the docs search |
| `python blood/run_tests.py blender` | Upstream's tests with a real Blender, set `BLENDER_BIN`. It opens windows |
| `python blood/check_parser.py <program>` | Compares all docs with docutils. Build the program from `blmcp.dump.main` |

Tested on Windows x64. Linux and macOS haven't been tried yet.

## Files

| File | Job |
|---|---|
| `main.blood`, `protocol.blood`, `web.blood` | Start, the protocol, and HTTP |
| `tools.blood`, `tools_list.blood`, `arguments.blood`, `toolcode.blood` | Run the tools |
| `blender.blood` | Talks to an open Blender, and starts background jobs |
| `search.blood`, `api_docs.blood` | Search the docs, and look up one name |
| `rst.blood`, `block.blood`, `inline.blood`, `explicit.blood`, `table.blood` | Read reStructuredText. The original uses docutils 0.23 |
| `json.blood`, `chars.blood`, `docs.blood` | JSON, characters and files, the way Python does them |
| `unicode_tables.blood` | Written by `unicode_tables.py` from Python and docutils |
