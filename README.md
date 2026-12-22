# Retro SFX MCP

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-pphill00-retro-sfx-mcp-bd2295ee/badge.svg)](https://www.tensorblock.co/mcp/servers/github-pphill00-retro-sfx-mcp-bd2295ee)

An MCP server that lets your AI assistant make 8-bit game sound effects as WAV files, straight into your project folder.

![Waveforms of the six sample sounds](samples/waveforms.png)

Ask for "a coin sound and a jump sound in assets/sfx" and the files appear there. The sounds are synthesised on your computer by one Python file. There is no API key, no account, no download of a sound library and no network access.

Listen first: the WAV files are in [samples](samples), and the [free browser version](https://pipiffy.itch.io/sfx-maker) plays sounds as you click.

## Install

You need Python 3.9 or newer. There is nothing to `pip install`.

**Claude Code**, one line in the chat box:

```
/plugin install retro-sfx --marketplace pphill00/retro-sfx-mcp
```

That line needs Claude Code 2.1.275 or newer. On an older version, use two lines:

```
/plugin marketplace add pphill00/retro-sfx-mcp
/plugin install retro-sfx@retro-sfx
```

**From a clone**

```
git clone https://github.com/pphill00/retro-sfx-mcp
```

```
claude mcp add retro-sfx -- python /full/path/to/retro-sfx-mcp/server.py
```

**Clients that use a JSON config**

```json
{
  "mcpServers": {
    "retro-sfx": {
      "command": "python",
      "args": ["/full/path/to/retro-sfx-mcp/server.py"]
    }
  }
}
```

On macOS and Linux the command is usually `python3`. On Windows, write the path with forward slashes or doubled backslashes.

**Claude Desktop**: download the `.mcpb` file from [Releases](https://github.com/pphill00/retro-sfx-mcp/releases) and open it.

## Tools

| Tool | What it does |
|---|---|
| `list_sound_kinds` | Lists the kinds: click, coin, jump, laser, hit, explosion |
| `make_sound` | Writes one sound. Takes `kind`, `out_dir` and an optional `seed` |

Files are 44.1 kHz, 16-bit, mono, and named `<kind>_<seed>.wav`. The same seed always gives the same sound, so you can commit the seed and rebuild the file later. Change the seed to get a different coin or a different explosion.

An existing file with the same name is overwritten.

## The larger version

[SFX Forge MCP](https://pipiffy.itch.io/sfx-forge-mcp) ($8) is the bigger server by the same author. It has 20 kinds, including soft interface sounds such as pop, chime, notify and success. It makes up to 50 variants in one call, adds pitch and length controls, and has a tool that writes a whole sound pack at once.

## Tests

```
python test_server.py
```

The tests start the server and talk to it over stdio. GitHub Actions runs them on Windows, macOS and Linux. The server has been used in Claude Code on Windows; other clients should work over stdio but have not been tried.

## Licence

The code is under the [MIT licence](LICENSE). Sounds you make are yours to use in any project, including commercial games, with no credit needed.
