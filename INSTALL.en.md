# Install ShapeRelay and the NVIDIA Omniverse libraries

[简体中文](INSTALL.md) · [Project home](README.en.md) · [Full workcell](examples/abb-irb1600/README.en.md#build)

**Choose the second option to see the wrist move.** Choose the third for contact physics or the virtual PLC. Each option includes the modeling tools. Run only the one you need.

| Goal | PowerShell command | What it installs |
| --- | --- | --- |
| Build and export USD | `.\setup.ps1 -ModelOnly` | Sculta, OpenUSD and MCP. No RTX required. |
| Render, inspect USD and play the wrist | `.\setup.ps1` | Modeling tools, OVStage, OVRTX and OVUI viewer components |
| Contact simulation, full workcell and virtual PLC | `.\setup.ps1 -Workcell` | Everything above plus OVPhysX, PhysX schemas, collision checks, Modbus TCP and CAD tools |

## 1. Prepare Windows

Tested on Windows x64 with Python 3.13. Rendering and interactive viewing require an NVIDIA RTX-capable GPU and compatible driver. The x86-64 OVPhysX binaries require an AVX-capable CPU. ShapeRelay uses Python packages directly. No Blender or running Omniverse Kit app is required.

If you do not have [uv](https://docs.astral.sh/uv/getting-started/installation/), run this in PowerShell, then open a new terminal.

```powershell
winget install --id=astral-sh.uv -e
```

Clone the repository with Git or extract a downloaded ZIP. Run all remaining commands in the folder containing `setup.ps1`. Skip cloning if you already have the project.

```powershell
git clone https://github.com/pacificwater2/ShapeRelay.git
Set-Location ShapeRelay
uv --version
```

## 2. Install dependencies

For rendering and the wrist demo, run the single command below. Allow time for the large initial download. To upgrade later, run `.\setup.ps1 -Workcell` in the same folder.

```powershell
.\setup.ps1
```

The [setup script](setup.ps1) verifies the Sculta 0.4.7 download and uses uv to create virtual environments and install packages. No manual activation is needed. Keep the environments separate.

| Environment | Contents and pinned versions | Requirements |
| --- | --- | --- |
| `.model-env` | USD authoring and MCP, with assembly tools in workcell mode | [Base](requirements/model.txt) · [Assembly](requirements/assembly.txt) |
| `.venv` | [OVStage](https://github.com/NVIDIA-Omniverse/ovstage) `0.4.0.1794520352`, [OVRTX](https://github.com/NVIDIA-Omniverse/ovrtx) `0.7.0.1794596436` and the [OVUI](https://github.com/NVIDIA-Omniverse/ovui) packages `ovui-widgets-app` and `ovui-data-adapters-ovstage` `0.3.1` | [Rendering](requirements/rtx.txt) |
| `.venv` in workcell mode | [OVPhysX](https://nvidia-omniverse.github.io/PhysX/ovphysx/latest/ovphysx_overview.html) `0.8.1.45833638316`, `physx-usd-schemas` `25.11.2.72696984`, `python-fcl` and `pyModbusTCP` | [Physics and control](requirements/workcell.txt) |
| `.cad-env` | STEP import in workcell mode only | [CAD](requirements/cad.txt) |

## 3. Verify the installation

**All modes** can generate the dial. Look for 12 parts and paths to `asset.usd` and `model.usd`.

```powershell
uv pip check --python .\.model-env\Scripts\python.exe
.\shaperelay.cmd make examples\dial.sculta --name dial --usd-only
```

**Rendering and workcell modes** can also check the three library versions, render a PNG and start the standalone wrist. The first run may take longer while shaders initialize.

```powershell
uv pip check --python .\.venv\Scripts\python.exe
.\.venv\Scripts\python.exe -c "from importlib.metadata import version; print({p: version(p) for p in ('ovstage', 'ovrtx', 'ovui')})"
.\shaperelay.cmd make examples\dial.sculta --name dial-rtx
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

**Workcell mode** can verify the physics simulation before you acquire ABB CAD. The commands below regenerate the local contact scene and replace the test trajectory. The payload center should rise from about 200 mm to 467 mm, reach B and return to A.

```powershell
uv pip check --python .\.cad-env\Scripts\python.exe
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\physics.py
```

For the full arm and virtual PLC, [supply the two STEP archives and build the workcell](examples/abb-irb1600/README.en.md#build), then follow the [virtual PLC guide](examples/abb-irb1600/PLC.en.md).

## Troubleshooting

- **uv is missing.** Reopen PowerShell and check `uv --version`.
- **Interrupted download.** Check access to GitHub, PyPI and its file hosts, then rerun the same setup command. To reuse a trusted wheel cache, point `UV_FIND_LINKS` at a single directory containing the wheels.
- **Missing PhysX schemas.** Update the checkout and rerun `.\setup.ps1 -Workcell`. Installing `ovphysx` alone leaves out `physx-usd-schemas`, which this example uses. Keep OVPhysX and OVStage on matched versions.
- **RTX initialization fails.** Check the GPU and driver with `nvidia-smi`, review [OVRTX requirements](https://github.com/NVIDIA-Omniverse/ovrtx) and inspect the reported `rtx.log`. Use `--usd-only` when you only need a model.
