"""Extract solids from the seven specific ABB AP214 STEP files without rewriting their geometry."""
import re
from pathlib import Path
D=Path(__file__).resolve().parent/'cad'
def split():
    files=sorted(D.glob('*rev2*.STEP'))
    assert len(files)==7
    (D/'solids').mkdir(exist_ok=True)
    for i,path in enumerate(files):
        header,data=path.read_text(encoding='latin1').split('DATA;',1)
        entities=dict(re.findall(r'(#\d+)\s*=\s*([^;]+;)',data))
        assert len(entities)==len(re.findall(r'#\d+\s*=',data))
        ref=lambda row:re.findall(r'#\d+',row)
        key,=[k for k,v in entities.items() if v.startswith('ADVANCED_BREP_SHAPE_REPRESENTATION')]
        shape=entities[key]
        m=re.search(r'\(\s*(#\d+(?:\s*,\s*#\d+)*)\s*\)',shape)
        members=ref(m.group(1))
        ids=[k for k in members if entities[k].startswith(('MANIFOLD_SOLID_BREP','BREP_WITH_VOIDS'))]
        assert len(ids)==[3,4,2,1,12,1,1][i] and len(members)==len(ids)+1
        roots=[k for k,v in entities.items() if v.startswith(('SHAPE_DEFINITION_REPRESENTATION','APPLICATION_PROTOCOL_DEFINITION','PRODUCT_RELATED_PRODUCT_CATEGORY'))]
        for j,k in enumerate(ids,1):
            code=f'P{i}{j:02d}'
            body=shape[:m.start(1)]+', '.join(x for x in members if x not in ids or x==k)+shape[m.end(1):]
            entities[key]=body
            keep=set()
            todo=roots.copy()
            while todo:
                u=todo.pop()
                if u not in keep:
                    keep.add(u)
                    todo.extend(ref(entities[u]))
            assert set(ids)&keep=={k}
            out=header.replace(path.name,code+'.step')+'DATA;\n'
            out+='\n'.join(u+' = '+v for u,v in entities.items() if u in keep)
            out+='\nENDSEC;\nEND-ISO-10303-21;\n'
            (D/'solids'/(code+'.step')).write_text(out,encoding='latin1',newline='\n')
            print(code,k,len(keep))
if __name__=='__main__':split()
