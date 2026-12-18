# ShapeRelay

[简体中文](README.md) · **English**　 /　 [Robot workcell](examples/abb-irb1600/README.en.md) · [Virtual PLC guide](examples/abb-irb1600/PLC.en.md) · [MCP setup](#mcp) · [Omniverse installation guide](INSTALL.en.md)

**Model with Sculta, render and simulate with [NVIDIA Omniverse](https://github.com/NVIDIA-Omniverse).** ShapeRelay lets an AI agent create, revise and render 3D models over MCP. You can also run scripts from a terminal to build editable OpenUSD scenes locally without Blender.

Start with a dial. Ask an agent to change its pointer, then render the revised design from the same camera. In the [ABB IRB 1600 example](examples/abb-irb1600/README.en.md), a virtual PLC controls a six-axis arm over **Modbus TCP** and checks grip and seating feedback before advancing.

[![ABB IRB 1600 transfers the workpiece from A to B with two synchronized X-ray views](docs/irb1600-cover.jpg)](https://raw.githubusercontent.com/pacificwater2/ShapeRelay/main/docs/irb1600-transfer.mp4)

**[Watch or download the 9-second MP4](https://raw.githubusercontent.com/pacificwater2/ShapeRelay/main/docs/irb1600-transfer.mp4)** · 1080p · 30 fps · 8.8 MB

On the left, the gripper picks up a 1.25 kg cube at A and releases it at B. The two right views track the motor shafts and wrist gears through a translucent shell. All three cameras use the same simulation time.

| Original | Same camera, revised pointer |
| --- | --- |
| ![Orange pointer](docs/dial.png) | ![Blue pointer](docs/blue.png) |

Both images come from [the same 12-part dial](examples/dial.sculta). Each job retains the script, camera settings and output files for future edits.

## NVIDIA Omniverse libraries

| Library | Role in ShapeRelay | Code |
| --- | --- | --- |
| [**OVStage**](https://github.com/NVIDIA-Omniverse/ovstage) | Loads OpenUSD and updates transforms from animation time or joint feedback | [rtx.py](examples/abb-irb1600/rtx.py) |
| [**OVRTX**](https://github.com/NVIDIA-Omniverse/ovrtx) | Renders PNG previews and interactive views. The workcell blends shell and interior passes from the same pose for adjustable X-ray views | [worker.py](shaperelay/worker.py) |
| [**OVPhysX**](https://nvidia-omniverse.github.io/PhysX/ovphysx/latest/ovphysx_overview.html) | Simulates gravity, contact and static and dynamic friction on the workpiece | [physics.py](examples/abb-irb1600/physics.py) |
| [**OVUI**](https://github.com/NVIDIA-Omniverse/ovui) | Opens a USD inspector for scene hierarchy and properties with `shaperelay.cmd view` | [app.py](shaperelay/app.py) |

## Engineering example · ABB IRB 1600

The **standalone wrist** has 85 illustrative parts. Watch the motors, pulleys, concentric shafts and bevel gears in a 10-second loop. Pause, orbit or zoom at any time. You need the RTX environment only. No vendor CAD or PLC is required.

The **full workcell** uses separately obtained ABB STEP files. Jog six axes or let the local virtual PLC move a 1.25 kg workpiece from station A to B and back.

| Feature | What to try |
| --- | --- |
| [Virtual PLC and Modbus TCP](examples/abb-irb1600/PLC.en.md) | Step through a move, run a transfer or request a round trip. Observe heartbeat, acknowledgements, grip and seating. An alternative client on the same computer can take over command writes. |
| [Contact and friction](examples/abb-irb1600/README.en.md#physics) | Follow the workpiece as the jaws close, lift, transfer and release it in a 120 Hz OVPhysX simulation. |
| [Torque and transmission](examples/abb-irb1600/README.en.md#drives) | Apply joint torque pulses, inspect estimated motor speed, current and power, and compare backlash settings. |
| [Collisions and interlocks](examples/abb-irb1600/README.en.md#checks) | Check 58 mesh pairs and test guard opening, simulated emergency stops, speed, workspace and overload limits, and reconnection behavior. |
| [Parts and X-ray views](examples/abb-irb1600/README.en.md#explore) | Inspect 24 STEP solids and a catalog of 724 illustrative drive parts. Select a joint, adjust the exploded view or change shell transparency. |
| [Recording and verification](examples/abb-irb1600/README.en.md#tests) | Save poses, log each simulation step to CSV and rerun motion, dynamics, communication and transmission tests. |

[![A round trip showing jaw gap, grip state and estimated J2 torque](docs/cycle-en.png)](examples/abb-irb1600/PLC.en.md)

This chart comes from a PLC integration run. Green bars mark detected grips and the orange line tracks estimated J2 torque against simulation time. Automatic replay is separate from the controller and sends no PLC commands.

## Quick start

**[Installation guide](INSTALL.en.md)** · Choose `-ModelOnly` for USD export, the default setup for OVStage, OVRTX and the OVUI viewer, or `-Workcell` to add OVPhysX, PhysX USD schemas, CAD import and the virtual PLC.

Tested on Windows x64. Install [uv](https://docs.astral.sh/uv/) and run PowerShell from the repository root. Setup uses Python 3.13, verifies the [Sculta 0.4.7](https://github.com/wrong-nebula/sculta/releases/tag/v0.4.7) download and isolates modeling and rendering in separate environments.

**Model only, no RTX required**

```powershell
.\setup.ps1 -ModelOnly
.\shaperelay.cmd make examples\dial.sculta --name dial --usd-only
```

**Render the dial and start the wrist demo**

Use a compatible NVIDIA RTX GPU. The runtime downloads are large and the first render can take longer while shaders initialize.

```powershell
.\setup.ps1
.\shaperelay.cmd make examples\dial.sculta --name dial --width 1440 --height 1080 --azimuth 18 --elevation 39 --zoom 1.22 --steps 36
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

**Virtual PLC** requires the [full workcell build](examples/abb-irb1600/README.en.md#build). Close any running workcell, launch the command below and wait for the heartbeat to change. Enable the station and request a round trip.

```powershell
.\examples\abb-irb1600\Start-PLC.cmd
```

### Outputs and scene inspection

Each job prints JSON and keeps a separate directory under `_output/shaperelay/<job>/`. Replace `<job>` with the job ID.

| File | Purpose |
| --- | --- |
| `model.sculta` | Editable modeling script |
| `asset.usd` | Reusable geometry and materials |
| `model.usd` | Scene with camera and lights |
| `model.png` | Preview when rendering is enabled |
| `model.glb` and `result.json` | Intermediate mesh, dimensions, camera settings and job metadata |

```powershell
.\shaperelay.cmd view "_output\shaperelay\<job>\model.usd"
```

<a id="mcp"></a>
## Connect an AI agent

Use `shaperelay.cmd mcp` for local stdio. To use Codex, register the server once from the repository root.

```powershell
codex mcp add shaperelay -- "$PWD\.model-env\Scripts\python.exe" -X utf8 "$PWD\shaperelay\app.py" mcp
```

> Use ShapeRelay to make a 60 mm aluminum knob with a blue pointer. Render it from above. Then rotate the pointer 45 degrees and render a second version from the same camera.

| Tool | Purpose |
| --- | --- |
| `sculta_spec` | Read the installed modeling grammar |
| `model_render` | Build a complete script. Use `render=false` to skip rendering |
| `model_source` | Retrieve source and camera settings by job ID |
| `release_gpu` | Release the idle renderer immediately |

The agent writes a Sculta-Pipe script. Sculta exports a GLB and Python creates a Y-up OpenUSD scene in meters. The renderer handles one job at a time and exits after 120 idle seconds. File imports are disabled in Sculta scripts. Run only trusted code.

## Scope and tests

```powershell
.\.model-env\Scripts\python.exe -X utf8 shaperelay\test_mcp.py
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py --test
```

ShapeRelay covers scripted modeling, basic PBR materials, scene assembly, rendering and engineering simulation. Sculpting, character rigging and complex texture networks are outside its scope. The robot geometry and torque parameters are illustrative. The virtual PLC uses loopback only. No physical controller is connected. The software interlocks have no industrial safety certification.

[Workcell test results](examples/abb-irb1600/README.en.md#tests) · [Third-party notices](NOTICE.en.md)
