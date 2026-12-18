"""End-to-end test against a real local stdio process and the NVIDIA GPU."""
import asyncio
import json
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pxr import Usd, UsdGeom, UsdShade, UsdUtils
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent


async def test():
    params = StdioServerParameters(command=sys.executable,
                                   env={k:v for k,v in __import__("os").environ.items() if k.startswith("SHAPERELAY_")},
                                   args=["-X","utf8",str(ROOT / "shaperelay" / "app.py"), "mcp"])
    async with stdio_client(params) as (read, write), ClientSession(read,write) as client:
        await client.initialize()
        print([t.name for t in (await client.list_tools()).tools])
        spec = await client.call_tool("sculta_spec", {})
        assert "Sculta-Pipe" in spec.content[0].text
        for bad in ("bad = wrong()", "a = box(1,2,3)"):
            error = await client.call_tool("model_render", {"source":bad,"name":"../test" if "box" in bad else "test"})
            assert error.isError

        async def generate(source, name, **view):
            result = await client.call_tool("model_render",dict(source=source,name=name,**view))
            assert not result.isError, result.content[0].text
            assert result.content[1].type == "image" and len(result.content[1].data)>1000
            meta = json.loads(result.content[0].text)
            print(meta, flush=True)
            stage = Usd.Stage.Open(meta["usd"])
            asset = Usd.Stage.Open(meta["asset"])
            assert not asset.GetPrimAtPath("/World/Studio")
            assert len(asset.GetPrimAtPath("/World/Model").GetChildren()) == 12
            for key in ("asset", "usd"):
                layers, assets, broken = UsdUtils.ComputeAllDependencies(meta[key])
                assert len(layers) == 1 and not assets and not broken
            assert len(stage.GetUsedLayers()) == 2  # session layer and root, no GLB dependency
            assert stage.GetPrimAtPath("/Render/Camera/LdrColor")
            assert UsdGeom.GetStageMetersPerUnit(stage) == 1
            model = stage.GetPrimAtPath("/World/Model")
            assert len(model.GetChildren()) == meta["parts"] == 12
            assert abs(meta["size_m_y_up"][0]-0.102)<1e-6
            assert UsdShade.MaterialBindingAPI(stage.GetPrimAtPath("/World/Model/base/Mesh_0")).ComputeBoundMaterial()[0]
            assert not meta["warnings"]
            return meta

        src = (ROOT / "examples" / "dial.sculta").read_text(encoding="utf-8")
        a = await generate(src, "dial", width=1440,height=1080,elevation=39,azimuth=18,zoom=1.22,steps=36)
        prior = json.loads((await client.call_tool("model_source", {"job":a["job"]})).content[0].text)
        assert prior["source"] == src
        changed = src.replace("-55)", "50)").replace("1,0.33,0.025", "0.02,0.7,0.95").replace("1,0.35,0.025","0.02,0.77,1").replace("1,0.52,0.07","0.1,0.78,1")
        b = await generate(changed, "dial-blue", steps=36, **prior["view"])
        assert a["worker"] == b["worker"] and a["job"] != b["job"]
        with Image.open(a["png"]) as first, Image.open(b["png"]) as second:
            assert first.size == second.size == (1440,1080)
            assert max(x[1] for x in first.getextrema())>150
            assert max(x[1] for x in ImageChops.difference(first,second).getextrema())>100
        assert not (await client.call_tool("release_gpu", {})).isError
        print("PASS")


if __name__ == "__main__":
    asyncio.run(test())
