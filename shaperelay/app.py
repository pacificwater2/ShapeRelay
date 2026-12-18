"""One-shot CLI and local stdio MCP front end to Sculta → OpenUSD → RTX."""
import argparse
import atexit
import base64
import io
import json
import math
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "_output" / "shaperelay"
SCULTA = Path(os.environ.get("SHAPERELAY_SCULTA", ROOT / "sculta-0.4.7" / "sculta.exe")).resolve()
RTX_PY = Path(os.environ.get("SHAPERELAY_RTX_PY", ROOT / ".venv" / "Scripts" / "python.exe")).resolve()


class GPU:
    """Serialize all requests, keep the native context warm for a short burst."""
    def __init__(self):
        self.lock = threading.RLock()
        self.proc = self.timer = None

    def close(self):
        with self.lock:
            if self.timer:
                self.timer.cancel()
                self.timer = None
            p, self.proc = self.proc, None
            if p:
                try:
                    p.stdin.close()
                except OSError:
                    pass
                try:
                    p.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
                p.stdout.close()

    def expire(self, token):
        with self.lock:
            if self.timer == token:
                self.close()

    def run(self, usd, png, steps):
        with self.lock:
            if self.timer:
                self.timer.cancel()
            if not self.proc or self.proc.poll() is not None:
                self.close()
                self.log = usd.parent / "rtx.log"
                with self.log.open("ab") as log:
                    self.proc = subprocess.Popen(
                        [RTX_PY, "-u", HERE / "worker.py"], cwd=ROOT,
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                        creationflags=subprocess.CREATE_NO_WINDOW)
            p = self.proc
            request = dict(usd=usd.as_posix(), png=png.as_posix(), steps=steps)
            try:
                p.stdin.write((json.dumps(request) + "\n").encode())
                p.stdin.flush()
                replies = queue.Queue()
                threading.Thread(target=lambda: replies.put(p.stdout.readline()), daemon=True).start()
                try:
                    line = replies.get(timeout=480)
                except queue.Empty:
                    raise TimeoutError("RTX timed out after 480s")
                if not line:
                    raise RuntimeError("RTX process closed unexpectedly")
                result = json.loads(line)
                if "error" in result:
                    raise RuntimeError(result["error"])
            except Exception as exc:
                self.close()
                raise RuntimeError(f"{exc}. See {self.log}") from exc
            token = threading.Timer(120, lambda: self.expire(token))
            self.timer = token
            token.daemon = True
            token.start()
            return result


gpu = GPU()
atexit.register(gpu.close)


def make(source: str, name: str = "model", width: int = 1280, height: int = 960,
         azimuth: float = 28, elevation: float = 30, zoom: float = 1,
         floor: bool = True, steps: int = 20, render: bool = True) -> dict:
    """Build all named Sculta-Pipe parts, save an independent USD and optionally render."""
    start = time.monotonic()
    if not source.strip() or len(source.encode()) > 512000:
        raise ValueError("Pass 1–512000 bytes of Sculta-Pipe source")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,54}", name):
        raise ValueError("Use 1–54 ASCII letters, numbers, underscores or hyphens for name")
    if not (128 <= width <= 4096 and 128 <= height <= 4096 and 1 <= steps <= 128):
        raise ValueError("Dimensions must be 128–4096 px, steps must be 1–128")
    if not (math.isfinite(azimuth) and -89.99 <= elevation <= 89.99 and 0.2 <= zoom <= 4):
        raise ValueError("Use a finite azimuth, elevation ±89.99 and zoom 0.2–4")
    job = name + "-" + uuid.uuid4().hex[:12]
    path = OUT / job
    path.mkdir(parents=True)
    script, glb, usd, png = [path / ("model." + suffix) for suffix in ("sculta","glb","usd","png")]
    script.write_text(source, encoding="utf-8")
    result = subprocess.run([SCULTA, "eval", "--no-fs", "--strict", "--scene",
                             "--json", "--out", glb, "-"], input=source, cwd=path,
                            encoding="utf-8", capture_output=True, timeout=60)
    if result.returncode:
        raise ValueError((result.stderr or result.stdout or "Sculta failed")[:3000])
    info = json.loads(result.stdout)
    from scene import build
    view = dict(width=width, height=height, azimuth=azimuth, elevation=elevation, zoom=zoom, floor=floor)
    stats = build(glb, usd, **view)
    output = dict(job=job, source=str(script), usd=str(usd), glb=str(glb),
                  parts=len(info["parts"]), warnings=info.get("warnings", []), **stats, view=view)
    if render:
        result = gpu.run(usd, png, steps)
        if result["size"] != [width, height]:
            raise RuntimeError(f"Unexpected RTX output {result['size']}")
        output.update(png=str(png), steps=steps, **result)
    output["seconds"] = round(time.monotonic()-start, 3)
    (path / "result.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    return output


def serve():
    # Initialize numeric and USD native modules before the stdio reader starts.
    import scene
    from mcp.server.fastmcp import FastMCP
    from mcp.types import TextContent, ImageContent
    from PIL import Image

    server = FastMCP("shaperelay", instructions="Use sculta_spec to learn syntax, then model_render. For edits use model_source and send the revised script to model_render.")

    @server.tool()
    def sculta_spec(topic: str = "") -> str:
        """Return the installed Sculta-Pipe grammar. Optional topic: deform, curves, uv, remesh or scene."""
        if topic not in ("", "deform", "curves", "uv", "remesh", "scene"):
            raise ValueError("Unknown topic")
        args = ["--topic",topic] if topic else []
        return subprocess.check_output([SCULTA, "spec", *args], encoding="utf-8", timeout=10)

    @server.tool()
    def model_source(job: str) -> str:
        """Read an earlier job's editable Sculta source and view parameters by job ID."""
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,54}-[a-f0-9]{12}", job):
            raise ValueError("Invalid job ID")
        path = OUT / job
        settings = json.loads((path / "result.json").read_text(encoding="utf-8"))
        return json.dumps({"source":(path/"model.sculta").read_text(encoding="utf-8"),
                           "view":settings["view"]}, ensure_ascii=False)

    @server.tool(structured_output=False)
    def model_render(source: str, name: str = "model", width: int = 1280, height: int = 960,
                     azimuth: float = 28, elevation: float = 30, zoom: float = 1,
                     floor: bool = True, steps: int = 20, render: bool = True):
        """Create or revise a 3D model. Send complete Sculta-Pipe code (Z-up, meters unless units("mm")), e.g. part = box(2,1,0.3) | cut(cyl(0.24,1)). All named parts exported. Returns new job ID, file paths, OpenUSD and RTX preview. Name uses ASCII letters, digits, hyphens, underscores. Angles in degrees, azimuth 0 faces from -Y. Zoom >1 moves closer. Use render=false for USD only."""
        output = make(source, name, width, height, azimuth, elevation, zoom, floor, steps, render)
        blocks = [TextContent(type="text", text=json.dumps(output))]
        if render:
            with Image.open(output["png"]) as img:
                img.thumbnail((960,960))
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=91)
            blocks.append(ImageContent(type="image", mimeType="image/jpeg",
                                       data=base64.b64encode(buf.getvalue()).decode()))
        return blocks

    @server.tool()
    def release_gpu() -> str:
        """Immediately release this server's idle RTX context. Otherwise expires after 120 seconds."""
        gpu.close()
        return "Released"

    server.run(transport="stdio")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("mcp", help="Serve over local stdio")
    sub.add_parser("spec", help="Print modeling syntax")
    viewer = sub.add_parser("view", help="Open a local USD in NVIDIA USD Viewer")
    viewer.add_argument("usd", type=Path)
    run = sub.add_parser("make", help="Build and render a .sculta file or stdin (-)")
    run.add_argument("file")
    run.add_argument("--name", default="model")
    run.add_argument("--width", type=int, default=1280)
    run.add_argument("--height", type=int, default=960)
    run.add_argument("--elevation", type=float, default=30)
    run.add_argument("--azimuth", type=float, default=28)
    run.add_argument("--zoom", type=float, default=1)
    run.add_argument("--steps", type=int, default=20)
    run.add_argument("--no-floor", dest="floor", action="store_false")
    run.add_argument("--usd-only", dest="render", action="store_false")
    args = vars(parser.parse_args())
    action = args.pop("action")
    if action == "mcp":
        serve()
    elif action == "view":
        usd = args["usd"].resolve(strict=True)
        env = dict(os.environ, OVUI_DATA_ADAPTER_PROVIDER="ovstage",
                   NVIDIA_OMNIVERSE_PRODUCT_TELEMETRY_DISABLED="1",
                   WARP_CACHE_PATH=str(ROOT / ".warp-cache"))
        raise SystemExit(subprocess.call([RTX_PY, "-X", "utf8", "-m", "ovui_widgets.app",
                                         str(usd), "--/app/window/width=1440",
                                         "--/app/window/height=900"], cwd=ROOT, env=env))
    elif action == "spec":
        subprocess.run([SCULTA,"spec"],check=True)
    else:
        path = args.pop("file")
        source = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8-sig")
        try:
            print(json.dumps(make(source, **args), indent=2), flush=True)
        except Exception as exc:
            print(json.dumps({"error":str(exc)}), file=sys.stderr)
            sys.exit(1)
        finally:
            gpu.close()


if __name__ == "__main__":
    main()
