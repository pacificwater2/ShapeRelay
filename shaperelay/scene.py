"""Convert Sculta scene GLBs into standalone, editable OpenUSD scenes."""
import json
import math
import struct

import numpy as np
from pxr import Gf, Sdf, Tf, Usd, UsdGeom, UsdLux, UsdRender, UsdShade, Vt


def material(stage, path, color, metal=0.0, rough=0.45, emission=None):
    mat = UsdShade.Material.Define(stage, path)
    shader = UsdShade.Shader.Define(stage, path + "/Surface")
    shader.CreateIdAttr("UsdPreviewSurface")
    types = Sdf.ValueTypeNames
    shader.CreateInput("diffuseColor", types.Color3f).Set(Gf.Vec3f(*color[:3]))
    shader.CreateInput("metallic", types.Float).Set(float(metal))
    shader.CreateInput("roughness", types.Float).Set(float(rough))
    if len(color) == 4 and color[3] < 1:
        shader.CreateInput("opacity", types.Float).Set(color[3])
    if emission:
        shader.CreateInput("emissiveColor", types.Color3f).Set(Gf.Vec3f(*emission))
    mat.CreateSurfaceOutput().ConnectToSource(shader.CreateOutput("surface", types.Token))
    return mat


def mesh(stage, path, points, indices, mat):
    obj = UsdGeom.Mesh.Define(stage, path)
    obj.CreateSubdivisionSchemeAttr("none")
    obj.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(points, np.float32)))
    obj.CreateFaceVertexCountsAttr(Vt.IntArray(len(indices) // 3, 3))
    obj.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(np.ascontiguousarray(indices, np.int32)))
    obj.CreateExtentAttr([Gf.Vec3f(*v.tolist()) for v in (points.min(0), points.max(0))])
    UsdShade.MaterialBindingAPI.Apply(obj.GetPrim()).Bind(mat)
    return obj


def import_sculta(stage, glb):
    data = glb.read_bytes()
    length, kind = struct.unpack_from("<I4s", data, 12)
    if kind != b"JSON" or data[:4] != b"glTF":
        raise ValueError("Expected a Sculta GLB")
    doc = json.loads(data[20:20 + length])
    buf = memoryview(data)[28 + length:]

    def array(i):
        acc = doc["accessors"][i]
        view = doc["bufferViews"][acc["bufferView"]]
        dtype = np.dtype({5121:"u1", 5123:"<u2", 5125:"<u4", 5126:"<f4"}[acc["componentType"]])
        size = {"SCALAR":1, "VEC2":2, "VEC3":3, "VEC4":4}[acc["type"]]
        offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = view.get("byteStride", size * dtype.itemsize)
        return np.ndarray((acc["count"], size), dtype, buf, offset, (stride, dtype.itemsize))

    materials = []
    for i, item in enumerate(doc.get("materials", [])):
        pbr = item.get("pbrMetallicRoughness", {})
        name = Tf.MakeValidIdentifier(item.get("name", "Material"))
        materials.append(material(stage, f"/World/Looks/{name}_{i}",
                                  pbr.get("baseColorFactor", [1, 1, 1, 1]),
                                  pbr.get("metallicFactor", 1), pbr.get("roughnessFactor", 1),
                                  item.get("emissiveFactor")))
    default = material(stage, "/World/Looks/Default", (0.44, 0.5, 0.58))
    model = UsdGeom.Xform.Define(stage, "/World/Model")
    triangles = 0

    def visit(index, parent):
        nonlocal triangles
        node = doc["nodes"][index]
        name = Tf.MakeValidIdentifier(node.get("name") or "Part")
        path = f"{parent}/{name}"
        if stage.GetPrimAtPath(path):
            path += f"_{index}"
        xf = UsdGeom.Xform.Define(stage, path)
        if "matrix" in node:
            xf.AddTransformOp().Set(Gf.Matrix4d(*node["matrix"]))
        else:
            if "translation" in node:
                xf.AddTranslateOp().Set(Gf.Vec3d(*node["translation"]))
            if "rotation" in node:
                x,y,z,w = node["rotation"]
                xf.AddOrientOp().Set(Gf.Quatf(w,x,y,z))
            if "scale" in node:
                xf.AddScaleOp().Set(Gf.Vec3f(*node["scale"]))
        if "mesh" in node:
            for j, prim in enumerate(doc["meshes"][node["mesh"]]["primitives"]):
                if prim.get("mode", 4) != 4:
                    raise ValueError("Expected triangle mesh")
                attrs = prim["attributes"]
                pts = array(attrs["POSITION"])
                ids = array(prim["indices"]).ravel() if "indices" in prim else np.arange(len(pts))
                triangles += len(ids) // 3
                mat = materials[prim["material"]] if "material" in prim else default
                obj = mesh(stage, f"{path}/Mesh_{j}", pts, ids, mat)
                if "NORMAL" in attrs:
                    obj.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(array(attrs["NORMAL"]).copy()))
                    obj.SetNormalsInterpolation("vertex")
                if "TEXCOORD_0" in attrs:
                    uv = array(attrs["TEXCOORD_0"]).copy()
                    uv[:,1] = 1 - uv[:,1]
                    UsdGeom.PrimvarsAPI(obj).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray,
                                                         "vertex").Set(Vt.Vec2fArray.FromNumpy(uv))
        for child in node.get("children", []):
            visit(child, path)

    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        visit(root, str(model.GetPath()))
    if not triangles:
        raise ValueError("No triangles to render")
    bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default"]).ComputeWorldBound(model.GetPrim())
    return bounds.ComputeAlignedRange(), triangles


def studio(stage, bounds, width, height, azimuth, elevation, zoom, floor):
    center = bounds.GetMidpoint()
    size = bounds.GetSize()
    span = max(size)
    if not math.isfinite(span) or span <= 0:
        raise ValueError("Invalid model dimensions")
    UsdGeom.Xform.Define(stage, "/World/Studio")
    if floor:
        plane = np.array([[x, 0, z] for x,z in [(-1,-1),(-1,1),(1,1),(1,-1)]]) * span * 100
        plane += [center[0], bounds.GetMin()[1] - span * 0.0001, center[2]]
        mat = material(stage, "/World/Looks/Ground", (0.085, 0.103, 0.137), rough=0.62)
        mesh(stage, "/World/Studio/Floor", plane, [0,1,2,0,2,3], mat)
    dome = UsdLux.DomeLight.Define(stage, "/World/Studio/Sky")
    dome.CreateIntensityAttr(320.0)
    dome.CreateColorAttr(Gf.Vec3f(0.82, 0.9, 1))
    up = Gf.Vec3d(0,1,0)
    for name, pos, w, h, power, tint in [
        ("Softbox", (-1.35,1.65,0.95), 1.8,1.1, 11, (1,0.91,0.8)),
        ("Edge", (0.5,1.25,-1.65), 1.75,0.6, 18, (0.71,0.84,1)),
        ("Front", (-0.55,0.34,1.45), 0.72,1.3, 3.2, (0.85,0.93,1)),
        ("Strip", (1.55,0.45,0.8), 0.48,1.6, 6, (0.87,0.93,1))]:
        light = UsdLux.RectLight.Define(stage, "/World/Studio/" + name)
        light.CreateWidthAttr(span*w)
        light.CreateHeightAttr(span*h)
        light.CreateIntensityAttr(power * 580)
        light.CreateColorAttr(Gf.Vec3f(*tint))
        eye = center + Gf.Vec3d(*pos) * span
        light.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(eye, center, up).GetInverse())
    a, e = map(math.radians, (azimuth, elevation))
    direction = Gf.Vec3d(math.sin(a)*math.cos(e), math.sin(e), math.cos(a)*math.cos(e))
    right = Gf.Cross(up, direction).GetNormalized()
    vertical = Gf.Cross(direction, right)
    f = 55
    distance = 0
    for i in range(8):
        v = bounds.GetCorner(i) - center
        footprint = max(abs(Gf.Dot(v, right)), abs(Gf.Dot(v, vertical))*width/height)
        distance = max(distance, Gf.Dot(v, direction) + footprint*f/18)
    eye = center + direction * (1.13 * distance / zoom)
    cam = UsdGeom.Camera.Define(stage, "/World/Camera")
    cam.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(eye, center, up).GetInverse())
    cam.CreateHorizontalApertureAttr(36)
    cam.CreateVerticalApertureAttr(36 * height / width)
    cam.CreateFocalLengthAttr(f)
    cam.CreateClippingRangeAttr(Gf.Vec2f(span*0.0005, span*500))
    cam.CreateFocusDistanceAttr((eye-center).GetLength())
    product = UsdRender.Product.Define(stage, "/Render/Camera")
    product.CreateCameraRel().SetTargets([cam.GetPath()])
    product.CreateResolutionAttr(Gf.Vec2i(width,height))
    var = UsdRender.Var.Define(stage, "/Render/Camera/LdrColor")
    var.CreateSourceNameAttr("LdrColor")
    product.CreateOrderedVarsRel().SetTargets([var.GetPath()])


def build(glb, usd, **view):
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    stage.SetDefaultPrim(UsdGeom.Xform.Define(stage, "/World").GetPrim())
    UsdGeom.Scope.Define(stage, "/World/Looks")
    bounds, count = import_sculta(stage, glb)
    asset = usd.with_name("asset.usd")
    if not stage.GetRootLayer().Export(str(asset)):
        raise IOError("USD asset export failed")
    studio(stage, bounds, **view)
    if not stage.GetRootLayer().Export(str(usd)):
        raise IOError("USD export failed")
    return {"asset":str(asset), "triangles":count, "size_m_y_up":list(bounds.GetSize())}
