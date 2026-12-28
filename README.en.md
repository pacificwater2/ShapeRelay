# ShapeRelay

[简体中文](README.md)

Render and simulate OpenUSD scenes with NVIDIA Omniverse. Use an AI assistant over MCP or the command line to build models, adjust cameras and render images locally. Sculta handles geometry. No Blender installation is required.

## Watchmaker S3 native macro example

[![Watchmaker S3 actual five-second animated preview (640 × 360, 12 fps)](examples/watchmaker/previews/Watchmaker-S3-5s-preview.gif)](examples/watchmaker/previews/Watchmaker-S3-1080p24-5s.mp4)

[Watch / download the original five-second 1080p24 film (MP4)](examples/watchmaker/previews/Watchmaker-S3-1080p24-5s.mp4)

Sculta builds the turned watch components; procedural OpenUSD geometry and mechanism animation reconstruct the intricate movement. Native OVRTX PathTracing renders it without Blender or Cycles. Measured 1080p and 4K outputs are both five seconds / 120 frames. [Reproduction, source and measured benchmarks](examples/watchmaker/README.en.md). Independent adaptation; no official source film or soundtrack included.

## ABB IRB 1600 workcell demonstration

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

## Installation and first render

Use Windows x64 with a compatible NVIDIA RTX GPU and driver. Setup uses uv to create separate Python 3.13 environments for modeling, rendering and CAD. You can run the libraries without launching Omniverse Kit. OVPhysX in the full workcell also requires an AVX-capable CPU.

If you need uv, run this command in PowerShell and reopen the terminal.

```powershell
winget install --id=astral-sh.uv -e
```

Clone the project with Git. If you already have the source, run just the last two lines from the repository root. Use that directory for all remaining commands.

```powershell
git clone https://github.com/pacificwater2/ShapeRelay.git
Set-Location ShapeRelay
.\setup.ps1
.\shaperelay.cmd make examples\dial.sculta --name dial
```

Open `model.png` at the printed `png` path. The image should show a 12-part dial at 1280 × 960. The first render takes extra time to initialize shaders.

Each run saves its script, geometry, materials, camera and results under `_output/shaperelay/<job>/`. Replace `<job>` with the returned job ID to inspect the scene, camera and lights in OVUI.

```powershell
.\shaperelay.cmd view "_output\shaperelay\<job>\model.usd"
```

<a id="mcp"></a>

## Connect an AI assistant

ShapeRelay accepts modeling and rendering requests over local MCP. For Codex, register the server once from the repository root. Replace `<job>` in the prompt with the previous job ID.

```powershell
codex mcp add shaperelay -- "$PWD\.model-env\Scripts\python.exe" -X utf8 "$PWD\shaperelay\app.py" mcp
```

> Use ShapeRelay to load the dial script and camera from job `<job>`. Change the orange pointer to blue and rotate it 45 degrees. Keep the camera and lights fixed and render the revision with OVRTX.

| Original design | Revision from the same camera |
| --- | --- |
| ![Orange pointer](docs/dial.png) | ![Blue pointer](docs/blue.png) |

Use `sculta_spec` to inspect the modeling syntax, `model_render` to build and render, and `model_source` to recover the script and camera by job ID. The renderer exits after 120 idle seconds. Use `release_gpu` to stop it sooner. Run only trusted scripts.

## ABB IRB 1600 robot workcell

### Try the standalone wrist

Close the viewer and run the command below. This 85-part wrist needs no ABB CAD files. Motors, pulleys, concentric shafts and bevel gears move in a 10-second loop. Drag to orbit, scroll to zoom, press Space to pause or resume and R to reset the camera.

```powershell
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

<a id="build"></a>

### Build and control the full arm

Close the wrist demo. For the full workcell, get both X-145 IRC5 archives from the [ABB CAD catalog](https://new.abb.com/products/robotics/nl/onze-robots/articulated-robots/irb-1600). Rename the original ZIPs as shown and place them in `examples/abb-irb1600/cad/`. The importer verifies SHA-256 digests for these STEP revisions. Building replaces previously generated scenes and playback data.

| ABB identifier | Filename | Purpose |
| --- | --- | --- |
| 9AKK107045A3820 | `3820.zip` | Complete STEP reference |
| 9AKK107045A3821 | `3821.zip` | Base and six moving groups |

```powershell
.\setup.ps1 -Workcell
.\.model-env\Scripts\python.exe -X utf8 examples\abb-irb1600\build.py --full
.\examples\abb-irb1600\Start-IRB1600.cmd
```

`-Workcell` adds OVPhysX, CAD import tools and Modbus TCP dependencies. The whole arm starts in replay mode with 1,200 recorded poses. Press Space to pause, X for the X-ray view or scrub the timeline. Replay sends no PLC commands. Use the top-right control to enter manual mode. The workcell UI is in Chinese.

- The CAD browser shows 24 vendor STEP solids across the base and six axes. A separate 724-part illustrative catalog and the 85-part wrist present different views of the drives. Adding these counts would misrepresent the OEM bill of materials.
- Select a joint to inspect its motor, rotor, gear train or front bearing. Adjust the explosion slider or shell transparency. OVRTX renders two layers from the same pose. Transparency leaves collision geometry unchanged.
- In manual mode, enable motion and drag the joint sliders or tool-center marker. Operate the jaws or select a station. Saving a pose writes JSON and USD to `examples/abb-irb1600/saved/`.

The launchers are in `examples/abb-irb1600/`. Close the current window before switching modes. Use `Start-Demo.cmd` for wrist-first replay, `Start-Parts.cmd` for the CAD browser or `Start-Drives.cmd` for the drive catalog.

### Gripper contact and friction

`physics.py` runs in a separate process. OVStage updates five kinematic collision shapes for the jaws, two retaining lips and palm. OVPhysX resolves the workpiece motion, contacts and friction and returns its position and orientation. The workpiece moves independently. The retaining lips also support the load, so lift success alone cannot isolate friction.

| Simulation parameter | Value |
| --- | --- |
| Workpiece | 128 mm cube, 1.25 kg |
| Time step and gravity | 1/120 s, 9.81 m/s² along negative Z |
| Contact material | Static friction 0.85, dynamic friction 0.75, restitution 0 |
| Gripper and stations | Gap 132–228 mm, station spacing 1,040 mm |
| Recorded workpiece center height | About 200 mm seated and 467 mm lifted |

Grip feedback is derived from a gap below 148 mm and a workpiece center within 16 mm of the tool center. Seating requires no grip and a workpiece center within 6 mm of the station reference. These are simulated signals.

### Joint torque and transmission

Select a joint in the monitor and use the torque buttons to observe displacement and recovery. The drive model accounts for gravity, inertia, velocity coupling, reflected rotor inertia and viscous damping. It approximates the held part as a rigid payload. Masses, centers of mass, inertia and trip thresholds in `lab.json` are estimates.

The transmission model estimates motor angle, speed, torque, equivalent current and mechanical power. J1–J6 overall ratios of 130, 130, 104, 60.1, 66.8 and 64.1 come from the research arm in [Paes et al., Table 1](https://lirias.kuleuven.be/retrieve/aeab1c07-6c27-4cd9-a20e-58fb4754f53e#page=2). The J5 outer tube, J6 inner shaft, 2:1 belts, bevel stages and coupling signs are illustrative. OEM dimensions, tooth counts and individual tooth contacts are unverified.

The independent backlash experiment freezes the other axes and compares a zero-gap baseline with adjustable gap and stiffness in a two-inertia system. The default unloaded J5 case produced peak transmitted torques of about 0.71 N·m at zero gap and 2.67 N·m at four arcminutes. Export the curves to CSV. The experiment leaves workcell motion unchanged.

### Collisions and simulated interlocks

Mesh checks use bounding boxes followed by discrete FCL triangle tests across 58 pairs. Selected joint seams, fixed interfaces and expected contacts are excluded. The tests detect folded-arm collisions and tool-to-cell interference, but can miss contacts between samples.

The supervisor checks joint limits, joint and tool speeds, workspace, torque overload and invalid feedback. Try 25% speed, collision self-test, overload injection, guard opening or F12 emergency stop. Clear the cause, reset the latch, enable and issue a new request. The simulation omits physical braking distances and provides no industrial safety function.

## Virtual PLC and Modbus TCP

The virtual PLC is a Python sequence controller on its own thread. It reads feedback and writes commands through a TCP socket. The station routes requests to the motion, interlock and physics code. Both endpoints run on the same computer. This setup uses no physical PLC, Siemens firmware, PLCSIM or TIA project.

### Run a round trip from A to B and back

After building the full workcell, close the current instance and run the command below. Wait for the online indicator and a changing heartbeat on the right.

```powershell
.\examples\abb-irb1600\Start-PLC.cmd
```

1. Enable the station at the top right and press the round-trip button on the right below the single-step bar. Starting or enabling alone does not initiate motion.
2. From home the sequence is pick at A → move to B → place → pick at B → move to A → place. The program can first open the jaws or return to the source station if needed.
3. Each confirmed placement increments the counter. At the end, expect two transfers, an empty gripper and the workpiece seated at A. Use the one-way button for a single transfer or press Space after each completed step.

![A recorded virtual PLC simulation cycle](docs/cycle-en.png)

The last three acknowledgement words were `[6, 2, 4]`, meaning request six, completed, place. The workpiece center read back as `[520.0, -480.0, 200.0] mm`. Green intervals indicate grip and the orange curve shows estimated J2 torque. The graph uses the per-step simulation log, which is more granular than panel refreshes. All values are simulated.

### Stop, disconnect and recover

- PLC Stop sends code 7 over Modbus. Esc cancels locally and changes the session. F12 latches the simulated emergency stop.
- While enabled, press the disconnect test button. If the heartbeat stops changing for more than 1.5 seconds, the next station poll latches a timeout, clears motion and disables the station. Expired pending commands also trip the watchdog.
- Reconnect, release any emergency stop and close the guard. Reset the interlock and enable. Confirm there is no automatic restart. Reset the scene if the workpiece is misplaced, then issue a new request.
- Scheduling and rendering affect timing. These software interlocks serve simulation only and provide no physical safety function.

### Connect another local client

Close the old instance and launch `Start-PLC-External.cmd`. The built-in panel becomes read-only. The other local client must provide heartbeat and commands. Send a heartbeat before enabling locally. The station binds only to loopback. Connection ownership and session IDs prevent accidental command overlap and provide no authentication.

| Setting | Value |
| --- | --- |
| Endpoint and unit | `127.0.0.1:1502`, unit ID `1` |
| Built-in scan | Nominal 50 ms with panel updates about every 200 ms |
| FC03 | Read 32 holding registers from offset 100 |
| FC16 (0x10) | Write all four words together at offset 0. Single writes are rejected. |
| Ownership | One active writer. Other connections may monitor. |

### Holding registers and command handshake

Use zero-based offsets in code. Each word is 16 bits. For signed telemetry, decode two’s complement and divide by 10.

| Address | Offset | PLC access | Signal |
| --- | --- | --- | --- |
| 40001 | 0 | Write | Echo the session from 40102 |
| 40002 | 1 | Write | Changing heartbeat, cycle through 1–65535 |
| 40003 | 2 | Write | Command sequence, 0 for heartbeat only |
| 40004 | 3 | Write | 0 heartbeat, 1 move A, 2 move B, 3 pick, 4 place, 5 open, 6 close, 7 stop |
| 40101 | 100 | Read | Station signature `0x1600` |
| 40102 | 101 | Read | Current session |
| 40103 | 102 | Read | Motion permit, 1 when allowed |
| 40104 | 103 | Read | Heartbeat echo |
| 40105–40107 | 104–106 | Read | Acknowledged sequence, status and command code. Status 0 idle, 1 running, 2 finished, 3 rejected |
| 40108–40111 | 107–110 | Read | Fault, emergency stop, open guard, held. One word each, 1 for true |
| 40112–40113 | 111–112 | Read | Tool XY station and workpiece seat. 0 neither, 1 A, 2 B |
| 40114 | 113 | Read | Jaw gap, 0.1 mm |
| 40115–40117 | 114–116 | Read | Tool center XYZ, signed, 0.1 mm |
| 40118–40123 | 117–122 | Read | J1–J6 angles, signed, 0.1° |
| 40124–40129 | 123–128 | Read | J1–J6 estimated torque, signed, 0.1 N·m |
| 40130–40132 | 129–131 | Read | Workpiece center XYZ, signed, 0.1 mm |

1. Check the station signature. Enable transitions, local stops or trips may change the session. Discard stale requests on change and resynchronize. Even while disabled, send `[session, new heartbeat, 0, 0]`.
2. When permitted and idle, write `[session, new heartbeat, next sequence, command]`. Increment the acknowledged sequence, wrapping from 65535 to 1. Duplicate sequence and command pairs do not retrigger motion. Only a new stop command is accepted during motion.
3. An FC16 success acknowledges receipt. Keep sending heartbeats until the sequence and code match and status is 2. Check grip, station or seat feedback before continuing. End the sequence on state 3, lost permit or mismatched feedback. The built-in PLC requests a stop after 60 seconds on one pending move.

<a id="tests"></a>

## Test records and reproduction

With the default RTX installation, verify MCP rendering and the standalone wrist.

```powershell
.\.model-env\Scripts\python.exe -X utf8 shaperelay\test_mcp.py
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py --test
```

Close the workcell after the full build and run each test from the repository root. The results below describe a local simulation and do not measure hardware performance.

```powershell
$cell = 'examples\abb-irb1600'
.\.venv\Scripts\python.exe -X utf8 "$cell\plc_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\plc_gui_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\lab_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\transmission_test.py"
.\.model-env\Scripts\python.exe -X utf8 "$cell\verify.py"
```

| Test | Checks passed in the recorded run |
| --- | --- |
| `plc_test.py` | Loopback TCP, six-command cycle, stepping, stop, duplicate suppression, disconnect latch and fresh request after reset |
| `plc_gui_test.py` | RTX panel round trip, disconnect, reset, enable and return to manual |
| `lab_test.py` | 40 dynamics states, 58 mesh pairs, 1,842-step transfer cycle, six torque pulses, fault injection and 25% speed transfer |
| `transmission_test.py` | Backlash integration-rate comparison and cross-group interference sampling at 256 wrist poses |
| `verify.py` | Cross-check against ROS-Industrial joint frames and dependency checks on three generated scenes |

The station writes events and per-step data to `examples/abb-irb1600/logs/`. To reproduce the plots, substitute the CSV from `plc_test.py` below. The PLC run includes waits between commands, so its length differs from the continuous 1,842-step baseline.

```powershell
.\.venv\Scripts\python.exe -X utf8 "$cell\plot_cycle.py" "$cell\logs\<timestamp>.csv"
```

### Check dependencies and troubleshoot setup

The default installation pins OVStage `0.4.0.1794520352`, OVRTX `0.7.0.1794596436` and OVUI components `0.3.1`. If RTX initialization fails, check the GPU and driver with `nvidia-smi`, then inspect the reported `rtx.log`.

The full workcell adds OVPhysX `0.8.1.45833638316` and `physx-usd-schemas` `25.11.2.72696984`. Rerun `.\setup.ps1 -Workcell` if the schemas are missing. Retry the original setup command after an interrupted download.

```powershell
uv pip check --python .\.model-env\Scripts\python.exe
uv pip check --python .\.venv\Scripts\python.exe
```

## Third-party sources and licenses

ShapeRelay is an independent project. References to ABB, NVIDIA, Blender and Sculta identify products and examples. No endorsement is implied.

- Sculta 0.4.7 is installed separately by the setup script. The repository contains no Sculta executables.
- OpenUSD, OVStage, OVRTX, OVPhysX, OVUI and other installed packages retain their own terms. NVIDIA runtime binaries are not included.
- Joint validation uses the ROS-Industrial `abb_irb1600_support` Xacro file under Apache 2.0, credited to Ahmed Abdelmawgoud, Austin Deric and Levi Armstrong. The original license and credits are in `examples/abb-irb1600/source/`. ROS meshes are excluded.
- The ABB CAD archives, extracted solids, derived full workcell meshes and frame caches are excluded. Obtain source CAD separately and observe the supplier's terms. The standalone wrist is an illustrative Sculta model created for this example.

No general license has been selected for the original ShapeRelay code yet.
