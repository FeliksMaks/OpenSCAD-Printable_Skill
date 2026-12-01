# openscad-printable

An agent skill for modelling objects for FDM 3D printing in OpenSCAD: the result is **one closed solid that prints
upright without supports**, and that is proven from the files, not assumed. It works with any agent that can run a
shell (Claude Code, Codex, Cline and others) and with any LLM, local or hosted, through an OpenAI-compatible API.

![example: an incense burner modelled by a local LLM with this skill - one piece, every overhang at 45 degrees or steeper](docs/example.png)

## What it does

- **Rules that make printable geometry from the start:** one top-level union with overlapping parts, no overhang
  flatter than 45 degrees (flared bases, pointed roofs, teardrop holes, rings and handles in vertical planes with
  pointed bottoms, plugs under parts that start inside a hollow), inner cuts that follow the outer shape, and the
  OpenSCAD pitfalls that silently break a model.
- **A checker that reads the result itself** (`scripts/check_scad.py`, Python standard library only): it renders with
  OpenSCAD and reports the `ERROR` lines that mean a part was **dropped although OpenSCAD exited with 0**, whether the
  mesh is watertight, how many separate pieces there are (and which one floats), the lowest point, the size against a
  limit, and a preview image.
- **A fix loop for any model** (`scripts/llm_loop.py`): the skill's rules go in as the system prompt, each answer is
  checked, and the checker's problems go back until the model passes. It also handles the usual failure of reasoning
  models on CAD work: deliberating over open choices instead of writing code.

## Contents

```
skills/openscad-printable/
  SKILL.md                          spec first, the rules, the check, the fix loop, what to report
  templates/printable_template.scad teardrop, radial hole, vertical loop and 45-degree base modules
  scripts/check_scad.py             render + prove: dropped parts, watertight, pieces, z = 0, size, preview PNG
  scripts/llm_loop.py               any OpenAI-compatible model writes the program; checked and fed back each round
```

Requirements: [OpenSCAD](https://openscad.org) 2021.01 or newer (found on PATH, in the standard install folders, or
via `--openscad` / the `OPENSCAD` environment variable) and Python 3.9+. Nothing else.

## Install

The skill is a folder with a `SKILL.md`; each agent finds it in its own skills directory. Clone this repository and
link or copy `skills/openscad-printable` there.

| Agent | Skills directory |
|---|---|
| Claude Code | `~/.claude/skills/` |
| Codex CLI | `~/.agents/skills/` |
| Cline | `~/.cline/skills/` (or `.cline/skills/` in a project) |
| Hermes Agent | `~/.hermes/skills/` on Linux and macOS, `%LOCALAPPDATA%\hermes\skills\` on Windows |
| DeepSeek Harness (dsh) | `~/.dsh/skills/` |
| oh-my-pi (omp) | `~/.omp/agent/skills/` |
| pi | `~/.pi/agent/skills/` |

`install.ps1` (Windows) and `install.sh` (Linux, macOS) link the skill into every directory above whose agent is
installed:

```powershell
.\install.ps1            # directory junctions; -Copy copies instead
```

```bash
./install.sh             # symbolic links; --copy copies instead
```

An agent without a skills directory can be pointed at `skills/openscad-printable/SKILL.md` directly (for example from
an `AGENTS.md` or a system prompt).

Then ask, for example: "Model this mug holder for printing: max 90 x 90 x 120 mm, no supports."

## Use the checker and the loop on their own

```bash
python skills/openscad-printable/scripts/check_scad.py model.scad --max 90,90,120
```

```bash
# a local server (llama.cpp, Ollama, vLLM, LM Studio) or a hosted API with --api-key / OPENAI_API_KEY
python skills/openscad-printable/scripts/llm_loop.py spec.txt work --base-url http://127.0.0.1:8080/v1 \
    --model my-model --max 90,90,120 --temp 0.5 --max-tokens 24000
# after it passes, look at the preview; send what you see back from the last file:
python skills/openscad-printable/scripts/llm_loop.py spec.txt work2 --base-url http://127.0.0.1:8080/v1 \
    --model my-model --start work/r4.scad --feedback "the dome has no vent holes"
```

`spec.txt` is your description in millimetres (see "Turn the request into a spec" in `SKILL.md`).

## License

MIT, see [LICENSE](LICENSE).
