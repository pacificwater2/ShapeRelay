# ShapeRelay

[简体中文](README.md)

Render and simulate OpenUSD scenes with NVIDIA Omniverse. Use an AI assistant over MCP or the command line to build models, adjust cameras and render images locally. Sculta handles geometry. No Blender installation is required.

https://github.com/user-attachments/assets/4221dbbd-d954-48b9-a06b-fcb731eaa4dd

An ABB IRB 1600 picks up a 1.25 kg part at A and releases it at B. Two synchronized close-ups reveal the shafts and wrist gears through the translucent housing. The transfer follows an OVPhysX trajectory. The gears follow a kinematic model.

## How NVIDIA Omniverse powers the workcell

| Library | Role in the workcell |
| --- | --- |
| OVStage | Loads OpenUSD scenes and updates part poses from animation time or joint feedback |
| OVRTX | Renders camera views and blends the housing and internals at the same pose for adjustable transparency |
| OVPhysX | Simulates gravity, contact, static friction and sliding friction on the part at 120 Hz |
| OVUI | Opens the USD viewer for inspecting the scene hierarchy, parts and properties |

Jog six axes manually or let a local virtual PLC command the transfer over Modbus TCP. It checks grip feedback before lifting and waits for seating feedback before advancing.

<details>
<summary>Explore a recorded PLC round trip and workcell features</summary>

![Gripper opening, grip feedback and estimated J2 torque](docs/cycle-en.png)

The horizontal axis shows simulation time. Green intervals indicate a detected grip. The orange curve shows estimated J2 torque. Automatic replay runs independently of the PLC and sends no commands.

| Feature | What to try |
| --- | --- |
| Virtual PLC and Modbus TCP | Step through a move, run a transfer or request a round trip. Observe heartbeat, acknowledgements, grip and seating. An alternative client on the same computer can take over command writes. |
| Contact and friction | Follow the workpiece as the jaws close, lift, transfer and release it in a 120 Hz OVPhysX simulation. |
| Torque and transmission | Apply joint torque pulses, inspect estimated motor speed, current and power, and compare backlash settings. |
| Collisions and interlocks | Check 58 mesh pairs and test guard opening, simulated emergency stops, speed, workspace and overload limits, and reconnection behavior. |
| Parts and X-ray views | Inspect 24 STEP solids and a catalog of 724 illustrative drive parts. Select a joint, adjust the exploded view or change shell transparency. |
| Recording and verification | Save poses, log each simulation step to CSV and rerun motion, dynamics, communication and transmission tests. |

</details>

## Quick start

### Render your first image

Use Windows x64 with a compatible NVIDIA RTX GPU, driver and uv. From the repository root, run these PowerShell commands to install OVStage, OVRTX and OVUI, then render a 12-part dial.

```powershell
.\setup.ps1
.\shaperelay.cmd make examples\dial.sculta --name dial
```

Open `model.png` at the printed `png` path. The default resolution is 1280 × 960. Shader initialization may take longer on the first run.

### Run the wrist demo

```powershell
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

Watch 85 illustrative parts move in a 10-second loop. Drag to orbit, scroll to zoom and press Space to pause or resume. This demo requires no ABB CAD files.

To run the full arm shown in the video, use `.\setup.ps1 -Workcell` to add OVPhysX, CAD import and virtual PLC dependencies. Follow the workcell guide below to supply two ABB STEP archives and build the scene.

<details>
<summary>Start the virtual PLC and run a round trip</summary>

After building the full workcell, close any running instance and run the command below. Wait for the heartbeat to change, enable the station and request a round trip.

```powershell
.\examples\abb-irb1600\Start-PLC.cmd
```

</details>

<a id="mcp"></a>
## Connect an AI assistant

Use `shaperelay.cmd mcp` for local stdio. To use Codex, register the server once from the repository root.

```powershell
codex mcp add shaperelay -- "$PWD\.model-env\Scripts\python.exe" -X utf8 "$PWD\shaperelay\app.py" mcp
```

> Use ShapeRelay to open the dial we just made. Change the orange pointer to blue and rotate it 45 degrees. Keep the camera and lights fixed and render the revision with OVRTX.

| Original design | Revision from the same camera |
| --- | --- |
| ![Orange pointer](docs/dial.png) | ![Blue pointer](docs/blue.png) |

<details>
<summary>Inspect the output files and open the USD scene</summary>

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

</details>

<details>
<summary>MCP tools and renderer lifecycle</summary>

| Tool | Purpose |
| --- | --- |
| `sculta_spec` | Read the installed modeling grammar |
| `model_render` | Build a complete script. Use `render=false` to skip rendering |
| `model_source` | Retrieve source and camera settings by job ID |
| `release_gpu` | Release the idle renderer immediately |

The agent writes a Sculta-Pipe script. Sculta exports a GLB and Python creates a Y-up OpenUSD scene in meters. The renderer handles one job at a time and exits after 120 idle seconds. File imports are disabled in Sculta scripts. Run only trusted code.

</details>

<details>
<summary>Implementation and local tests</summary>

Scene loading in [rtx.py](examples/abb-irb1600/rtx.py) · Rendering in [worker.py](shaperelay/worker.py) · Physics in [physics.py](examples/abb-irb1600/physics.py) · Viewer in [app.py](shaperelay/app.py)

```powershell
.\.model-env\Scripts\python.exe -X utf8 shaperelay\test_mcp.py
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py --test
```

ShapeRelay supports scripted modeling, basic PBR materials, assembly, rendering and engineering simulation. Sculpting, character rigging and complex texture networks are outside its scope.

</details>

The robot internals and torque parameters are illustrative. The virtual PLC uses loopback only, with no physical robot or PLC connected. The software interlocks have no industrial safety certification.

---

[Installation](INSTALL.en.md) · [Robot workcell](examples/abb-irb1600/README.en.md) · [Virtual PLC](examples/abb-irb1600/PLC.en.md) · [Test results](examples/abb-irb1600/README.en.md#tests) · [Third-party notices](NOTICE.en.md)
