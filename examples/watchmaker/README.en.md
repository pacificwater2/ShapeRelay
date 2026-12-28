# Watchmaker S3 — native ShapeRelay / OpenUSD / OVRTX example

[中文](README.md) · [Measured benchmarks](BENCHMARKS.md) · [Source and license](NOTICE.md)

![Actual rendered and graded native 4K S3 frame 60, downscaled to 1600×900 for this README](evidence/native-F60-preview.jpg)

An independent technical recreation of the S3 watch-movement macro shot from NVIDIA Research Nanolize. **One native 5-second scene, 120 actual frames at 24 fps**, with independently generated geometry, materials and mechanical motion. The same stage supports 1080p and real 3840×2160 PathTracing: no upscale, image-plane reproduction, prebuilt mesh import, Blender/Cycles rendering, or soundtrack. This is not the original 15-second film, an official NVIDIA port, pixel parity or manufacturing-grade physical simulation.

The CPU building pipeline uses the public pinned original numerical source, executes the allowed AST sections, constructs complex `Part` geometry via native USD and GEOS CDT, generates procedural masks and MDL shading, and authors deterministic source-driven motion. Four independent Sculta stock profile assets (five placements) are made through the installed stock `app.make(render=False)`; complex geometry uses the project's native USD extension. Four stock model text inputs are shown in [models/stock](models/stock/); the builder regenerates the exact profiles. The 225-section ring uses explicit stock loft/cut, not a clamped revolve. No claim that the entire scene is stock Sculta. Native OVRTX offline PathTracing uses actual RenderVars (native floating-point HDR and LDR), source-time stepping, a 64-spp target and explicit convergence checks. The only 4K change is the product's native resolution opinion.

**Actual validation:** on a 5090 Laptop GPU, 120×1080p proof guard time 444.634 s, warm 3.4517 s/frame; native 4K guard observations ≥1755.705 s, warm 13.6966 s/frame, 120 decoded unique frames each. Read [BENCHMARKS.md](BENCHMARKS.md) for scope, recovery, independent actual image comparison and reproducibility check (the interrupted guard's last observation is not a fabricated completed timing).

## 1. Requirements and exact external input (CPU)

- Install ShapeRelay on Windows using the repository's [installation guide](../../INSTALL.en.md). Tested with Sculta 0.4.7, OVStage 0.4.0.1794520352 and OVRTX 0.7.0.1794596436; no runtime binary is included here. The stock repo must be installed and its `app.make` and `app.GPU.run` available.
- Use a Python environment with the packages in `requirements.txt` (tested Python 3.13, USD Core 26.11, NumPy 2.2.6, SciPy 1.18.1, Shapely 2.1.2, Pillow 13.0.0). Separate CPU model and renderer environments are supported by passing their installed ShapeRelay root; no environment is modified by this example. You can use an isolated CPU venv or install the native author dependencies in your own model environment.
- Obtain the original Apache-2.0 source separately, exact pinned commit `069c75e3cdf15ff0638cf0b319ef4e1b5efcc05a`. We deliberately **do not vendor the original source files, cover, textures, film or audio**. In a PowerShell terminal at the example directory, the following sparse checkout selects only the pinned numerical source and license from [NVlabs/nanolize](https://github.com/NVlabs/nanolize/tree/069c75e3cdf15ff0638cf0b319ef4e1b5efcc05a):

```powershell
$manifest = Get-Content upstream-manifest.json -Raw | ConvertFrom-Json
$checkout = Join-Path $PWD '..\..\..\nanolize-watchmaker-source'
git clone --filter=blob:none --no-checkout --single-branch --branch code2video-watchmaker $manifest.repo $checkout
git -C $checkout config core.autocrlf false  # exact source bytes on Windows
git -C $checkout sparse-checkout init --no-cone
$paths = @($manifest.files | ForEach-Object { '/' + $_.path })
git -C $checkout sparse-checkout set --no-cone @paths
git -C $checkout checkout --detach $manifest.revision
```

The example verifies the exact selected files' SHA-256 before numerical evaluation and copies only those inputs into ignored local `upstream/`. It will also accept an exact hash-verified source snapshot. See [NOTICE.md](NOTICE.md) and the full [upstream Apache license](UPSTREAM-LICENSE.txt); no original source program is executed in Blender.

## 2. Build the actual native stages (no GPU required)

Work in a fresh local project/example directory with no existing generated output; retain previous versions rather than deleting files automatically. Set paths to your own installed ShapeRelay checkout and CPU python environment. `Build.ps1` runs source pin check, GPU-free stock Sculta, procedural geometry, source motion, camera/lights/MDL, shared stock slots, stage and dependency seal, and a thin 4K root above the 1080p stage.

```powershell
$ShapeRelay = (Resolve-Path '..\..').Path  # or your installed runtime repo
$Python = Join-Path $ShapeRelay '.model-env\Scripts\python.exe'  # has all requirements
# If needed, use a separate CPU environment satisfying requirements.txt.
.\Build.ps1 -UpstreamPath $checkout -ShapeRelayRoot $ShapeRelay -Python $Python
```

Generated `build/watchmaker-s3.usda` (1920×1080) and `build/watchmaker-s3-4k.usda` (3840×2160) have identical base model, animation, camera/material settings and source clock. Check `receipts/native-stage-seal.json` and local geometry/motion manifests. The repo's candidate was actually rebuilt from zero on Windows and produced 79 meshes, 725,594 vertices, 537,492 polygon faces, 63 bound materials, 13 resolved dependencies and both historical root-layer SHA values. Outputs/receipts are ignored; do not commit generated data or local runtime diagnostics.

The optional benchmark color transform requires legitimate external OpenColorIO source data. Install `requirements-grade.txt` (OpenColorIO 2.6.0) in your chosen isolated CPU environment. Use an OCIO config that provides Linear Rec.709 → sRGB / AgX / AgX - Medium High Contrast, preserving its license/credit. The external config used in the benchmark has SHA256 `6a072a5e34fb520a35ee858b3b46271504ddd325fc112d2a78a8be75ea333f56`; the resulting 97³ LUT has SHA256 `faac68a1ac355513fcc5c5ef88e88d32ebf875d526de695d59ba1619f3293f6e`. Neither actual LUT/config is shipped. Without it, use explicitly different `--raw-ldr` preview finishing, not the benchmark grade.

```powershell
& $Python -X utf8 -B src/bake_watchmaker_agx.py --config '<your-legitimate-config.ocio>'
```

## 3. Real GPU render (separate, explicitly invoked)

Use an idle compatible NVIDIA single GPU and local SSD workspace. Check resources before full work; stop on a guard warning. The Windows guard uses one cooperative per-user file lease by default (use an agreed shared `--lease-dir` for processes across accounts) and a JobObject for owned children, checks free RAM/disk, GPU memory, temperature and time. Select one physical GPU (`--gpu` index or UUID); it exposes only this GPU to the worker. Defaults target a 24 GiB card; set an appropriate `--max-vram-mib` on smaller cards. Shoot short validation samples before a long render; output paths must not exist. CPU broker protocol-only check validates the real stock app.GPU.run requests without invoking OVRTX or creating fake frames:

```powershell
& $Python -X utf8 -B src/render/watchmaker_film.py --shaperelay $ShapeRelay --stage build/watchmaker-s3.usda --out runs/check --first 1 --last 3 --chunk 2 --check-only
```

Choose either stage, e.g. native 4K. Render 3 real frames; inspect actual LDR/HDR, clocks and quality. Only after the gate passes, render the remaining 117 frames into a **new** directory. This is actual work on the GPU, not a quick protocol check:

```powershell
$Stage = 'build/watchmaker-s3-4k.usda' # or build/watchmaker-s3.usda
& $Python -X utf8 -B src/render/guard_watchmaker.py --shaperelay $ShapeRelay --stage $Stage --out runs/prefix --first 1 --last 3 --chunk 3 --limit 240 --gpu 0
# After visual and performance verification, explicitly start the full remainder:
& $Python -X utf8 -B src/render/guard_watchmaker.py --shaperelay $ShapeRelay --stage $Stage --out runs/remainder --first 4 --last 120 --chunk 6 --limit 2400 --gpu 0
```

The renderer writes the original native LDR PNG and floating point native `HdrColor` NumPy array, source clock, actual iterations and SHA per frame. The publication wrapper adds durable **per-frame** receipts as well as chunk commit, and fingerprints the complete resolved USD/asset closure (sorted relative paths and actual SHA256 bytes) in every session, checkpoint and finish. Keep all active stage dependencies immutable. Changing a sublayer, texture or material asset is a new version even if the root file hash stays the same. Old benchmark receipts predate this fingerprint and cannot be mixed across rebuilds. On interruption inspect `status.json`, `session.json` and checkpoint files; never start a second renderer while the first is running. Once the original guard/worker is confirmed stopped, recover only verified existing per-frame/checkpoint receipts to a separate new directory; no file without a durable receipt is inferred complete. Use `next_source_frame` to start a new run with only missing frames. If the original machine lost a lease due to disconnection, `release_stale_lease.py --guard-dir runs/<old>-guard` preserves **only the matching stale old lease** under the original lock and refuses to act if ownership or process absence cannot be verified. It never terminates a process or deletes outputs. Inspect output before continuation; use the same `--lease-dir` if you configured it.

```powershell
& $Python -X utf8 -B src/render/resume_checkpoint.py --input runs/remainder --out runs/recovered
# Run the same guard into a new output directory, --first from next_source_frame in recovery-receipt.json, --last 120.
```

## 4. Encode the actual frames and verify the video (CPU)

Use FFmpeg with `libx264` and `zscale`, version tested 9.0.2. Finish consumes the exact native raw/checkpoint sources, verifies all source hashes, linear HDR dtype/dimensions, unique frame content and source time; no interpolation or rescaling of the master. Specify 3840 for the 4K stage or 1920 for the 1080p stage; choose `--raw-ldr` if not using the external LUT (different color finish).

```powershell
& $Python -X utf8 -B src/render/finish_watchmaker.py --stage $Stage --batches runs/prefix runs/remainder --first 1 --last 120 --out runs/master --width 3840 --ffmpeg '<path-to-ffmpeg>'
# After an interrupted run, pass actual recovered and resumed directories instead of the interrupted one.
```

Grade reuse is accepted only when the source dependency closure, actual generated LUT SHA and OCIO config SHA recorded by the checked LUT bake receipt all match (or the exact raw-LDR finish). Old/unknown grade receipts are refused. The resulting H.264 master is silent, 24 fps, exact source frame count, correct color conversion and faststart; the decoder checks distinct output frames and PTS. Independent runtime QA and source-frame differences from the measured prior completed films are recorded in `BENCHMARKS.md`. No large video, raw frame stack, generated USD/GLB, original upstream assets, third-party runtime or LUT is tracked. Local generated directories are ignored. See `NOTICE.md` before redistribution; the wider ShapeRelay project's license choice is unchanged.
CPU-only provenance regression (no real GPU or fabricated media):

```powershell
& $Python -X utf8 -B tests/test_provenance.py --scratch runs/provenance-regression
```
