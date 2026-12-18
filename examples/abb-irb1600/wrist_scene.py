"""Shared USD authoring utilities for the standalone wrist. No ABB CAD dependency."""
import sys
from motion import D, usd
from pxr import Gf, Vt, Usd, UsdGeom
sys.path.insert(0, str(D.parents[1] / 'shaperelay'))
from scene import material, mesh, studio

def xform(stage, path, pair):
    node = UsdGeom.Xform.Define(stage, path)
    node.AddTransformOp().Set(Gf.Matrix4d(*usd(*pair).ravel().tolist()))
    return node.GetPrim()
