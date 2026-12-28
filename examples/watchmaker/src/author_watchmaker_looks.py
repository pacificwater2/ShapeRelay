# Source adaptation: NVIDIA Research Nanolize Watchmaker (pinned revision in upstream-manifest.json), Apache-2.0.
# Modified for independent ShapeRelay/OpenUSD native modeling; see NOTICE.md and UPSTREAM-LICENSE.txt.
"""Create editable native USD MDL alloy looks from the pinned public source.
No bpy, model bake, reference image, or source scene import.
"""
import ast, json, math, argparse, hashlib
from pathlib import Path
from verify_upstream import verify_upstream
verify_upstream(Path(__file__).resolve().parents[1])
from pxr import Usd,UsdShade,Sdf,Gf
P=Path(__file__).resolve().parent.parent
source=P/'upstream/scenes/show_watchmaker'
def fn(tree,name):
    return next(x for x in ast.walk(tree) if isinstance(x,ast.FunctionDef) and x.name==name)
def vals(call): return [ast.literal_eval(x) for x in call.args]
def read_materials():
    tree=ast.parse((source/'region_heart.py').read_text())
    m={}
    def add(key,col,rough=.3,met=.84,grain=1.,stretch=1.,coat=0.):
        m[key]=dict(base_color=col,rough=rough,metal=met,grain=grain,stretch=stretch,coat=coat,ior=1.5,transmission=0.)
    for call in ast.walk(tree):
        if isinstance(call,ast.Call) and isinstance(call.func,ast.Name) and call.func.id in ('metal','turned_finish'):
            if not call.args or not isinstance(call.args[0],ast.Constant) or not isinstance(call.args[0].value,str):continue
            a=vals(call)
            if call.func.id=='metal':add(*a)
            else:add(*a[:3],.904,.839,1.2)
    m['crystal'].update(ior=1.758,transmission=.862)
    gemstone_loop=next(z for z in ast.walk(fn(tree,'metallurgy')) if isinstance(z,ast.For))
    for key,tint,r,ior,t in ast.literal_eval(gemstone_loop.iter):
        add(key,tint,r,.018,0,1,.073)
        m[key].update(ior=ior,transmission=t)
    add('bench_felt',(.075,.168,.125),.92,.0,.22,1.24,0)
    brushed=set('ormolu maillechort frost lemon champagne rose_gold damas sterling nickel'.split())
    tempered=set('steel straw plum storm blue peacock indigo spring brass honey'.split())
    tints=dict(ormolu=.31,rose_gold=.23,brass=.28,index_sector=.25,honey=.24,frost=.19,lemon=.14,edge=.13,brightcut=.13)
    masks={k:('HEART_Oxydation.png',.847 if k=='maillechort' else 1.) for k in 'frost maillechort ormolu lemon champagne rose_gold'.split()}
    masks.update(damas=('HEART_Sulfure.png',.667),sterling=('HEART_Sulfure.png',.84),index_sector=('HEART_Sulfure.png',.91))
    for k,b in m.items():
        def ramp(factors):
            c=[min(1,v*(1+b['grain']*(f-1))) for v,f in zip(b['base_color'],factors)]
            grey=sum(x*w for x,w in zip(c,(.2126,.7152,.0722)))
            return tuple(x+tints.get(k,0)*(grey-x) for x in c)
        b.update(ramp_low=ramp((.60,.46,.38)),ramp_high=ramp((1.24,1.27,1.3)),
          pitch=14.85 if k in brushed|tempered else 21., angle=0.,
          stain_mix=.442 if k in brushed else .292 if k in tempered else 1.,
          bump_strength=.57 if k in brushed else .43 if k in tempered else .32,
          turned=2 if k in ('pearls','smoked') else 1 if k=='damas' else 0)
        if k in masks:
            mp,w=masks[k];b.update(patina='../assets/materials/'+mp,mask_strength=w)
        else:b.update(mask_strength=0.)
    shot=ast.parse((source/'shot_s3.py').read_text())
    loop=next(n for n in ast.walk(fn(shot,'_screw_heads')) if isinstance(n,ast.For))
    variants={}
    for part,finish,degrees,pitch in ast.literal_eval(loop.iter):
        b=dict(m[finish]);b.update(pitch=b['pitch']*pitch,angle=math.radians(degrees))
        variants['S3_Polish_'+part+'_'+finish]=b
    return {'HEART_'+k:v for k,v in m.items()}|variants
def make(output):
    layer=Usd.Stage.CreateNew(str(output))
    layer.DefinePrim('/Watchmaker','Xform')
    layer.DefinePrim('/Watchmaker/Looks','Scope')
    params=read_materials()
    for name,b in params.items():
        mp='/Watchmaker/Looks/'+name
        material=UsdShade.Material.Define(layer,mp)
        sh=UsdShade.Shader.Define(layer,mp+'/Shader')
        sh.SetSourceAsset(Sdf.AssetPath('../src/WatchmakerSurface.mdl'),'mdl')
        sh.SetSourceAssetSubIdentifier('Alloy','mdl')
        for k,v in b.items():
            typ=Sdf.ValueTypeNames.Color3f if k in ('base_color','ramp_low','ramp_high') else Sdf.ValueTypeNames.Asset if k=='patina' else Sdf.ValueTypeNames.Int if k=='turned' else Sdf.ValueTypeNames.Float
            val=Gf.Vec3f(*v) if typ==Sdf.ValueTypeNames.Color3f else Sdf.AssetPath(v) if k=='patina' else v
            inp=sh.CreateInput(k,typ);inp.Set(val)
            if k=='patina':inp.GetAttr().SetColorSpace('raw')
        surf=sh.CreateOutput('out',Sdf.ValueTypeNames.Token);surf.GetAttr().SetMetadata('renderType','material')
        material.CreateSurfaceOutput('mdl').ConnectToSource(sh.ConnectableAPI(),'out')
        # Alternate generic PreviewSurface is not the OVRTX render material.
        pr=UsdShade.Shader.Define(layer,mp+'/Preview');pr.CreateIdAttr('UsdPreviewSurface')
        for k,t,v in [('diffuseColor',Sdf.ValueTypeNames.Color3f,Gf.Vec3f(*b['base_color'])),('roughness',Sdf.ValueTypeNames.Float,b['rough']),('metallic',Sdf.ValueTypeNames.Float,b['metal']),('ior',Sdf.ValueTypeNames.Float,b['ior'])]:pr.CreateInput(k,t).Set(v)
        pr.CreateOutput('surface',Sdf.ValueTypeNames.Token)
        material.CreateSurfaceOutput().ConnectToSource(pr.ConnectableAPI(),'surface')
    layer.GetRootLayer().Save()
    assert len(params)>=55
    check=Usd.Stage.Open(str(output)); assert check
    for k,b in params.items():
        sh=UsdShade.Shader(check.GetPrimAtPath('/Watchmaker/Looks/'+k+'/Shader'))
        assert sh.GetInput('ior').Get() is not None
        assert abs(sh.GetInput('transmission').Get()-b['transmission'])<1e-5
    receipt={'material_count':len(params),'source_commit':'069c75e3cdf15ff0638cf0b319ef4e1b5efcc05a','shader_sha256':hashlib.sha256((P/'src/WatchmakerSurface.mdl').read_bytes()).hexdigest(),'source_parameters':params,'missing_maps':[b['patina'] for b in params.values() if 'patina' in b and not (output.parent/b['patina']).exists()],'limitations':['MDL source numeric parameters mapped with approximate smooth value-noise and ring sampling, not exact Cycles shader parity','S3 optics must be validated by actual OVRTX test and image, not this CPU receipt','bench_felt uses documented source base proxy color until full textile shader available']}
    output.with_suffix('.receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({k:receipt[k] for k in ('material_count','missing_maps')},indent=2))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,default=P/'build/looks.usda');a=ap.parse_args()
    make(a.output.resolve())
