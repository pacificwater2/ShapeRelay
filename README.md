# ShapeRelay

**Script a part. Inspect the OpenUSD scene. Render it with RTX.**

[中文说明](README.zh-CN.md) · [Robot wrist demo](examples/abb-irb1600/) · [MCP tools](#use-with-an-ai-agent)

ShapeRelay gives AI agents and developers a local 3D modeling and rendering workflow. Run it from a terminal or a standard MCP client. It works without Blender.

| First design | Same camera, revised geometry and materials |
| --- | --- |
| ![Dial with an orange indicator](docs/dial.png) | ![Dial with a blue indicator](docs/blue.png) |

These two images came from the [same 12-part dial](examples/dial.sculta). An MCP client retrieved the original script, changed the indicator angle and color, then rendered a second job. Both versions remain editable.

## Quick start on Windows x64

Install [uv](https://docs.astral.sh/uv/) and run the following from the repository root in PowerShell. The setup script uses Python 3.13, downloads [Sculta 0.4.7](https://github.com/wrong-nebula/sculta/releases/tag/v0.4.7) with a checksum check and installs Python packages in local environments.

```powershell
.\setup.ps1 -ModelOnly
.\shaperelay.cmd make examples\dial.sculta --name dial --usd-only
```

For an NVIDIA RTX system, add the rendering environment. This downloads large NVIDIA packages. The first render can take longer while shaders initialize.

```powershell
.\setup.ps1
.\shaperelay.cmd make examples\dial.sculta --name dial --width 1440 --height 1080 --azimuth 18 --elevation 39 --zoom 1.22 --steps 36
```

Each run prints JSON and creates a folder in `_output/shaperelay/`. Use `asset.usd` to reference the model, `model.usd` to open the lit scene and `model.sculta` to edit the design. The folder also contains a GLB, job metadata and, if rendering was enabled, a PNG.

## Use with an AI agent

Start the server with `shaperelay.cmd mcp`. For Codex, register the Python entry point once from the repository root.

```powershell
codex mcp add shaperelay -- "$PWD\.model-env\Scripts\python.exe" -X utf8 "$PWD\shaperelay\app.py" mcp
```

> Use ShapeRelay to make a 60 mm aluminum knob with a blue pointer. Render it from above. Then rotate the pointer 45 degrees and render a second version with the same camera.

| Tool | Purpose |
| --- | --- |
| `sculta_spec` | Read the installed modeling grammar. |
| `model_render` | Build a complete Sculta script. Use `render=false` for USD only. |
| `model_source` | Retrieve source and camera settings by job ID. |
| `release_gpu` | Shut down the idle worker immediately. |

The agent writes the Sculta-Pipe script. Sculta exports a GLB and the Python authoring process creates Y-up, meter-based OpenUSD scenes. The separate [OVStage](https://github.com/NVIDIA-Omniverse/ovstage) and [OVRTX](https://github.com/NVIDIA-Omniverse/ovrtx) worker serializes renders and exits after 120 idle seconds. The server uses local stdio. Scripts run with Sculta's file imports disabled. Run only trusted code.

## Engineering example

[![Illustrative two-channel wrist transmission](docs/wrist.png)](examples/abb-irb1600/)

The [ABB IRB 1600 study](examples/abb-irb1600/) includes an independently modeled, 85-part wrist. With the RTX environment installed, start the interactive loop with one command.

```powershell
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

The optional full workcell adds X-ray views, joint controls, PhysX object handling and a local Modbus TCP simulator. It requires separately obtained CAD files. Transmission geometry and coupling are illustrative. No hardware control is provided.

## Scope and tests

This project covers code-driven modeling, basic PBR materials, scene assembly and rendering. Sculpting, character rigging and complex texture networks are outside its scope. Only Windows x64 has been tested.

```powershell
.\.model-env\Scripts\python.exe -X utf8 shaperelay\test_mcp.py
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py --test
```

See [third-party notices](NOTICE.md) for attribution and distribution boundaries.
