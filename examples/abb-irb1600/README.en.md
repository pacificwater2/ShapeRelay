# ABB IRB 1600 · Wrist and workcell simulation

[简体中文](README.md) · [Project home](../../README.en.md) · [Virtual PLC guide](PLC.en.md) · [Transmission references](TRANSMISSION.html) · [Omniverse installation guide](../../INSTALL.en.md)

**Choose what to observe.** Run the standalone wrist to see the motors and gears move together. Build the full workcell to test whether the gripper holds the load, how the PLC confirms a transfer and what happens if communication drops.

[![ABB IRB 1600 transfers the workpiece from A to B with two synchronized X-ray views](../../docs/irb1600-cover.jpg)](https://raw.githubusercontent.com/pacificwater2/ShapeRelay/main/docs/irb1600-transfer.mp4)

**[Watch or download the 9-second MP4](https://raw.githubusercontent.com/pacificwater2/ShapeRelay/main/docs/irb1600-transfer.mp4)** · 1080p · 30 fps · 8.8 MB

On the left, the gripper picks up a 1.25 kg cube at A and releases it at B. The two right views track the motor shafts and wrist gears through a translucent shell. All three cameras use the same simulation time.

This clip uses the outbound leg of the OVPhysX transfer in [physics.py](physics.py). The two close-ups show a kinematic illustration. The standalone wrist loop below is a separate animation.

## Standalone wrist without vendor CAD

Open [Wrist.usd](service/Wrist.usd) in an animation-capable OpenUSD viewer or use the commands below. Run all commands in PowerShell from the **repository root** on Windows with [uv](https://docs.astral.sh/uv/) installed.

```powershell
.\setup.ps1
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

OVStage reads the animation and OVRTX renders the current view. The 10-second loop starts automatically. Drag to orbit, scroll to zoom, press Space to pause or resume, and R to reset the camera. The [Sculta script](service/Wrist.sculta) defines 85 parts. Edit [wrist_model.py](wrist_model.py) and rebuild to regenerate the geometry, part map and USD with 1,201 time samples.

```powershell
.\.model-env\Scripts\python.exe -X utf8 examples\abb-irb1600\build.py
```

<a id="build"></a>
## Full workcell setup

Get the X-145 IRC5 archives from the [ABB CAD catalog](https://new.abb.com/products/robotics/nl/onze-robots/articulated-robots/irb-1600). Rename the original ZIPs as shown and place them in `examples/abb-irb1600/cad/`. The importer verifies SHA-256 digests for these STEP revisions. Building replaces previously generated scenes and playback data.

| ABB identifier | Filename | Purpose |
| --- | --- | --- |
| 9AKK107045A3820 | `3820.zip` | Complete STEP reference |
| 9AKK107045A3821 | `3821.zip` | Base and six moving groups |

```powershell
.\setup.ps1 -Workcell
.\.model-env\Scripts\python.exe -X utf8 examples\abb-irb1600\build.py --full
.\examples\abb-irb1600\Start-Demo.cmd
```

| Launcher | What to expect |
| --- | --- |
| [Start-Demo.cmd](Start-Demo.cmd) | Wrist replay. Space pauses, X toggles X-ray and the timeline seeks to a pose. |
| [Start-IRB1600.cmd](Start-IRB1600.cmd) | Whole-arm replay. Use the top-right button for manual control. The workcell UI is in Chinese. |
| [Start-PLC.cmd](Start-PLC.cmd) | Built-in virtual PLC. Wait for heartbeat, enable at the top and select the round trip. |
| [Start-PLC-External.cmd](Start-PLC-External.cmd) | Read-only panel with commands from another Modbus client on the same computer. |
| [Start-Parts.cmd](Start-Parts.cmd) / [Start-Drives.cmd](Start-Drives.cmd) | Open the CAD browser or drive catalog alongside the PLC station. |

Close the previous station before changing launch modes. You can also connect the built-in PLC from the manual toolbar. Automatic replay uses 1,200 recorded poses and runs independently of manual and PLC commands. With the viewer closed, optionally build 30 fps X-ray caches for the four fixed views.

```powershell
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\demo_cache.py
```

## How a round trip works

![PLC sequence and feedback](../../docs/cycle-en.png)

The virtual PLC sends six Modbus TCP commands. The gripper picks at A, moves to B, confirms placement and repeats in reverse. A transfer counts only after grip release and confirmed seating at the destination. One round trip counts as two transfers. [See the register map, handshake and disconnect test](PLC.en.md).

<a id="physics"></a>
## Contact, gravity and friction

[physics.py](physics.py) runs in a separate process. OVStage updates five kinematic collision shapes for the jaws, two retaining lips and palm. OVPhysX resolves the workpiece motion, contacts and friction and returns its position and orientation. The workpiece moves independently. The retaining lips also support the load, so lift success alone cannot isolate friction.

| Simulation parameter | Value |
| --- | --- |
| Workpiece | 128 mm cube, 1.25 kg |
| Time step and gravity | 1/120 s, 9.81 m/s² along negative Z |
| Contact material | Static friction 0.85, dynamic friction 0.75, restitution 0 |
| Gripper and stations | Gap 132–228 mm, station spacing 1,040 mm |
| Recorded workpiece center height | About 200 mm seated and 467 mm lifted |

[Grip feedback](control.py) is derived from a gap below 148 mm and a workpiece center within 16 mm of the tool center. Seating requires no grip and a workpiece center within 6 mm of the station reference. These are simulated signals.

<a id="explore"></a>
## Parts, X-ray and controls

- The CAD browser shows 24 vendor STEP solids across the base and six axes. A separate [724-part illustrative catalog](service/BOM.csv) and the 85-part wrist present different views of the drives. Adding these counts would misrepresent the OEM bill of materials.
- Select a joint to inspect its motor, rotor, gear train or front bearing. Adjust the explosion slider or shell transparency. OVRTX renders two layers from the same pose. Transparency leaves collision geometry unchanged.
- In manual mode, enable motion and drag the joint sliders or tool-center marker. Operate the jaws or select a station. Saving a pose writes JSON and USD to `saved/`.

<a id="drives"></a>
## Torque, shaft motion and backlash

The [drive model](drives.py) includes gravity, inertia, velocity coupling, reflected rotor inertia and viscous joint friction. It approximates a held workpiece as a rigid payload. Select an axis in the monitor and apply a positive or negative torque pulse to observe recovery. Joint damping is separate from contact friction. [lab.json](lab.json) contains estimated masses, centers of mass, inertia inputs and trip thresholds.

The [transmission model](transmission.py) estimates motor angle, speed, torque, equivalent current and mechanical power. J1–J6 overall ratios of 130, 130, 104, 60.1, 66.8 and 64.1 come from the research arm in [Paes et al., Table 1](https://lirias.kuleuven.be/retrieve/aeab1c07-6c27-4cd9-a20e-58fb4754f53e#page=2). The J5 outer tube, J6 inner shaft, 2:1 belts, bevel stages and coupling signs are illustrative. OEM dimensions, tooth counts and individual tooth contacts are unverified.

The independent backlash experiment freezes the other axes and compares a zero-gap baseline with adjustable gap and stiffness in a two-inertia system. The default unloaded J5 case produced peak transmitted torques of about 0.71 N·m at zero gap and 2.67 N·m at four arcminutes. Export the curves to CSV. The experiment leaves workcell motion unchanged.

<a id="checks"></a>
## Collision checks and simulated interlocks

[Mesh checks](collision.py) use bounding boxes followed by discrete FCL triangle tests across 58 pairs. Selected joint seams, fixed interfaces and expected contacts are excluded. The tests detect folded-arm collisions and tool-to-cell interference, but can miss contacts between samples.

The [supervisor](supervisor.py) checks joint limits, joint and tool speeds, workspace, torque overload and invalid feedback. Try 25% speed, collision self-test, overload injection, guard opening or F12 emergency stop. Clear the cause, reset the latch, enable and issue a new request. The simulation omits physical braking distances and provides no industrial safety function.

<a id="tests"></a>
## Results and reproduction

Close the workcell after the full build and run each test from the repository root. The results below describe a local simulation and do not measure hardware performance.

```powershell
$cell = 'examples\abb-irb1600'
.\.venv\Scripts\python.exe -X utf8 "$cell\plc_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\plc_gui_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\lab_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\transmission_test.py"
.\.model-env\Scripts\python.exe -X utf8 "$cell\verify.py"
```

| Test | Checks passed in this run |
| --- | --- |
| [plc_test.py](plc_test.py) | Loopback TCP, six-command cycle, stepping, stop, duplicate suppression, disconnect latch and fresh request after reset |
| [plc_gui_test.py](plc_gui_test.py) | RTX panel round trip, disconnect, reset, enable and return to manual |
| [lab_test.py](lab_test.py) | 40 dynamics states, 58 mesh pairs, 1,842-step transfer cycle, six torque pulses, fault injection and 25% speed transfer |
| [transmission_test.py](transmission_test.py) | Backlash integration-rate comparison and cross-group interference sampling at 256 wrist poses |
| [verify.py](verify.py) | Cross-check against ROS-Industrial joint frames and dependency checks on three generated scenes |

The station writes events and per-step data to `logs/`. To reproduce the plots, substitute the CSV from `plc_test.py` below. The PLC run includes waits between commands, so its length differs from the continuous 1,842-step baseline.

```powershell
.\.venv\Scripts\python.exe -X utf8 "$cell\plot_cycle.py" "$cell\logs\<timestamp>.csv"
```
