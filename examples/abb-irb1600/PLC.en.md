# Virtual PLC and Modbus TCP

[简体中文](PLC.md) · [Workcell setup](README.en.md#build) · [Project home](../../README.en.md)

The [virtual PLC](plc_scan.py) is a Python sequence controller on its own thread. It reads feedback and writes commands through a TCP socket. The [station](plc_bus.py) routes requests to the motion, interlock and physics code. Both endpoints run on the same computer. This setup uses no physical PLC, Siemens firmware, PLCSIM or TIA project.

## Run a round trip

After the [full build](README.en.md#build), close any existing station and launch [Start-PLC.cmd](Start-PLC.cmd). Wait for the online indicator and a changing heartbeat on the right. The interlock panel opens on the left.

1. Enable the station at the top right and press the round-trip button on the right below the single-step bar. Starting or enabling alone does not initiate motion.
2. From home the sequence is pick at A → move to B → place → pick at B → move to A → place. The program can first open the jaws or return to the source station if needed.
3. Each confirmed placement increments the counter. At the end, expect two transfers, an empty gripper and the workpiece seated at A. Use the one-way button for a single transfer or press Space after each completed step.

![A recorded virtual PLC simulation cycle](../../docs/cycle-en.png)

The last three acknowledgement words were `[6, 2, 4]`, meaning request six, completed, place. The workpiece center read back as `[520.0, -480.0, 200.0] mm`. The graph uses the per-step simulation log, which is more granular than panel refreshes. All values are simulated.

## Stop, disconnect and recover

- PLC Stop sends code 7 over Modbus. Esc cancels locally and changes the session. F12 latches the simulated emergency stop.
- While enabled, press the disconnect test button. If the heartbeat stops changing for more than 1.5 seconds, the next station poll latches a timeout, clears motion and disables the station. Expired pending commands also trip the watchdog.
- Reconnect, release any emergency stop and close the guard. Reset the interlock and enable. Confirm there is no automatic restart. Reset the scene if the workpiece is misplaced, then issue a new request.
- Scheduling and rendering affect timing. These software interlocks serve simulation only and provide no physical safety function.

## Another local client

Close the old instance and launch [Start-PLC-External.cmd](Start-PLC-External.cmd). The built-in panel becomes read-only. The other local client must provide heartbeat and commands. Send a heartbeat before enabling locally. The station binds only to loopback. Connection ownership and session IDs prevent accidental command overlap and provide no authentication.

| Setting | Value |
| --- | --- |
| Endpoint and unit | `127.0.0.1:1502`, unit ID `1` |
| Built-in scan | Nominal 50 ms with panel updates about every 200 ms |
| FC03 | Read 32 holding registers from offset 100 |
| FC16 (0x10) | Write all four words together at offset 0. Single writes are rejected. |
| Ownership | One active writer. Other connections may monitor. |

## Holding registers

The 4xxxx labels are human-readable addresses. Use zero-based offsets in code. Each word is 16 bits. For signed telemetry, decode two’s complement then divide by 10 as in [signed](plc_scan.py).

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

## Command handshake

1. Check the station signature. Enable transitions, local stops or trips may change the session. Discard stale requests on change and resynchronize. Even while disabled, send `[session, new heartbeat, 0, 0]`.
2. When permitted and idle, write `[session, new heartbeat, next sequence, command]`. Increment the acknowledged sequence, wrapping from 65535 to 1. Duplicate sequence and command pairs do not retrigger motion. Only a new stop command is accepted during motion.
3. An FC16 success acknowledges receipt. Keep sending heartbeats until the sequence and code match and status is 2. Check grip, station or seat feedback before continuing. End the sequence on state 3, lost permit or mismatched feedback. The built-in PLC requests a stop after 60 seconds on one pending move.

[Run integration and UI tests](README.en.md#tests) · [Station registers](plc_bus.py) · [Scanning and sequencing](plc_scan.py)
