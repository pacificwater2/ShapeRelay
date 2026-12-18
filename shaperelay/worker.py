"""Private JSON-lines child. Only this interpreter loads NVIDIA native DLLs."""
import os
import sys
import json
import traceback

# Keep native renderer diagnostics out of the protocol stream.
reply = os.fdopen(os.dup(1), "w", encoding="utf-8")
os.dup2(2, 1)
os.environ.setdefault("NVIDIA_OMNIVERSE_PRODUCT_TELEMETRY_DISABLED", "1")
import numpy as np
from PIL import Image
import ovrtx
import ovstage

PRODUCT = "/Render/Camera"


def pixels(renderer, steps):
    for _ in range(steps):
        products = renderer.step({PRODUCT}, 1 / 60, ordinal=1)
    frame = products[PRODUCT].frames[-1]
    mapped = frame.render_vars[PRODUCT + "/LdrColor"].map(device=ovrtx.Device.CPU)
    try:
        return np.from_dlpack(mapped).copy()
    finally:
        mapped.unmap()


def render(renderer, usd, png, steps):
    stage = ovstage.Stage("shaperelay")
    try:
        renderer.attach_ovstage(stage)
        try:
            ovstage.population.open_usd(stage, usd, ordinal=1)
            stage.advance_write_floor(1, ovstage.Scope.ALL).wait()
            image = Image.fromarray(pixels(renderer, steps)).convert("RGB")
            image.save(png)
            return {"size": image.size, "worker": os.getpid()}
        finally:
            renderer.detach_ovstage()
    finally:
        stage.destroy()


def main():
    renderer = ovrtx.Renderer()
    try:
        for line in sys.stdin:
            try:
                result = render(renderer, **json.loads(line))
            except Exception as exc:
                traceback.print_exc()
                print(json.dumps({"error": str(exc)}), file=reply, flush=True)
                break
            print(json.dumps(result), file=reply, flush=True)
    finally:
        renderer.destroy()


if __name__ == "__main__":
    main()
