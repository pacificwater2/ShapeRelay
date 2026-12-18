"""Build local, searchable cross-reference from the same records as the renderer."""
from pathlib import Path
import json,html
out=Path(__file__).resolve().parent/'service'
pm='https://carolinamotioncontrols.com/content/abb-robotics/IRB-1660ID/ABB-IRB-1660ID-Manual.pdf'
sp='https://www.uzivatelskadokumentace.cz/Robots/Articulated%20robots/IRB%201600%201660/en/3HAC049104-001.pdf'
def page(which,n):
    return f'<a href="{pm if which=="PM" else sp}#page={n}" target="_blank" rel="noopener">{which} {n}</a>'
def links(txt):
    result=[]
    for part in txt.split(' · '):
        if not part:continue
        book,pages=part.split()
        result.extend(page(book,n) for n in pages.split('/'))
    return '　'.join(result) or '—'
def generate():
    records=json.loads((out/'items.json').read_text('utf8'))
    rows=[]
    for d in records:
        vals=[d['id'],'J'+str(d['axis']),d['group'],d['title'],d['grade'],d['ref'] or '—',d['known'] or '—']
        rows.append('<tr>'+''.join('<td>'+html.escape(v)+'</td>' for v in vals)+'<td>'+links(d['source'])+'</td></tr>')
    body="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>IRB 1600　传动拆解与资料索引</title>
<style>
*{box-sizing:border-box}body{font:16px/1.75 "Microsoft YaHei UI",sans-serif;margin:0;background:#10161d;color:#dce6ee}main{max-width:1170px;padding:4vw;margin:auto}
a,b,small{color:#63e0c8}small{letter-spacing:2px}h1,h2{line-height:1.25;color:white}h1{font-size:clamp(26px,4vw,42px)}h2{margin-top:2em}
strong{color:#ffc36c}article{background:#1b2530;border-left:4px solid #ffc36c;padding:14px 22px}
figure{margin:0}img{width:100%;display:block}figcaption{padding:10px;color:#afc0d0;font-size:14px}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}
table{width:100%;border-collapse:collapse;text-align:left;font-size:14px}td,th{padding:9px 10px;border-bottom:1px solid #30404f}
th{background:#243443;position:sticky;top:0}tr:hover{background:#1b2c39}div{overflow:auto;max-height:68vh}
select,input{color:#edf6ff;background:#1c2933;border:1px solid #435463;padding:10px;font:inherit;margin:0 5px 12px 0}
#list td{white-space:nowrap}#list td:first-child{font-family:monospace;color:#97c4eb}p{max-width:86ch}
</style><main>
<small>SCULTA　 /　 OPENUSD　 /　 OVRTX</small>
<h1>IRB 1600-10/1.45　传动拆解</h1>
<p>在工作站点击「内部传动」，或双击项目目录里的 Start-Drives.cmd。选择 J1 至 J6，再点击右侧「前轴承」或「传动」。按空格拆合，拖动底部滑杆调节间距。双击模型查看单件，↑ ↓ 逐件切换，Esc 返回轴组。拖动旋转，滚轮缩放。</p>
<p><a href="#search">检索模型目录</a>　<a href="BOM.csv">下载 CSV</a>　<a href="Drives.usd">六组 OpenUSD</a>　<a href="#source">查阅手册</a></p>
<article><strong>仅供虚拟拆解。</strong> 本目录按独立模型记录尺寸。在整机窗口点击 J1–J6 可看随动剖面。整机显示副本按内部模型开腔，J1 至 J6 显示比例分别为 100%、87%、78%、67%、76%、76%。这些腔体与运动比例均未经 ABB 原厂图纸核验。拆解距离和顺序仅用于观看。内部零件不参与工作站的碰撞、力矩或 PLC 计算。ABB 在 @329 明确禁止打开或维修 J3–J6 减速箱。J3、J4 的更换单元为整支上臂，J5、J6 为整个腕部。</article>
<h2>模型里能确认什么</h2>
<section><figure><img src="bearing.png" alt="滚珠轴承拆解"><figcaption>深沟球轴承示例，双侧环和 12 颗滚珠</figcaption></figure>
<figure><img src="gears.png" alt="齿轮示例"><figcaption>20 齿与 60 齿演示齿轮，实际减速比未知</figcaption></figure>
<figure><img src="belt.png" alt="带传动示例"><figcaption>J5 同步带，带长、齿距和轮距为示意</figcaption></figure></section>
<p><b>规格有据 · 26</b>　22 颗电机安装螺钉及 4 个 O 形圈。仅确认标注的数量和公称规格。螺钉头部、螺纹及安装孔位均简化。清单中的 XYZ 是模型包围盒，含螺钉头部。</p>
<p><b>总成有据 · 36</b>　手册可定位关联总成或部件。料号可能指整套带小齿轮的电机，不能用于单独订购外壳或小齿轮。几何外形按示意建模。</p>
<p><strong>示意 · 662</strong>　含滚道、保持架侧环、滚珠、定转子、绕组、齿轮等。未知实际轴承型号、齿数、级数、磁极数及公差。模型省略制动器细节和完整线束。724 是可选对象数，含重复件。此目录不能作为 ABB 采购清单或加工依据。</p>
<h2 id="source">ABB 手册与爆炸图索引</h2>
<p>PM 为产品维修手册 3HAC026660-001，AJ 版，按标准 IRB 1600 的章节索引。SP 为备件手册 3HAC049104-001，P 版。备件镜像可能重定向至 <a href="https://one.robotics.abb.com/en/knowledge-hub">ABB Knowledge Hub</a>，可按文档号检索。不同修订版的页码会变化。</p>
<p>备件配对见 @s13、@s14。这里选择 SAMP 与 Graphite White 作为示例，未核对具体序列号。Premium Stephan 为另一种配置。请勿混用不同供应商的关联料号。机架爆炸图见 @s22，下臂见 @s24，上臂见 @s27、@s28。</p>
<div><table><thead><tr><th>轴</th><th>关联电机</th><th>结构与图号</th><th>维修图</th></tr></thead><tbody>
<tr><td>J1 / J2</td><td>3HAC050383-001</td><td>两轴共用一个减速箱总成 3HAC062042-002。两组模型分别展示局部。@s21 的 20、27、28 项</td><td>@252　@257　@323</td></tr>
<tr><td>J3</td><td>3HAC044557-001</td><td>@s25 的 68、69 项。减速箱 3HAC039803-001 随上臂 3HAC062072-002 配套</td><td>@262</td></tr>
<tr><td>J4</td><td>3HAC021799-003</td><td>@s25 的 61、62 项，带小齿轮的电机及密封圈</td><td>@273</td></tr>
<tr><td>J5</td><td>3HAC021800-003</td><td>上臂壳体内，@s25 的 63、65 项，同步带 3HAC021304-001</td><td>@282</td></tr>
<tr><td>J6</td><td>3HAC021800-003</td><td>上臂壳体内，@s25 的 63、64 项，同步带 3HAC6779-1</td><td>@305　@306</td></tr>
</tbody></table></div>
<h2 id="search">按型号、零件名或证据检索</h2>
<input id="q" type="search" aria-label="查找零件" placeholder="例如 21522012、滚珠">
<select id="axis" aria-label="选择轴"><option value="">全部轴</option><option>J1</option><option>J2</option><option>J3</option><option>J4</option><option>J5</option><option>J6</option></select>
<select id="grade" aria-label="资料级别"><option value="">全部级别</option><option>规格有据</option><option>总成有据</option><option>示意</option></select>　<b id="total" aria-live="polite"></b>
<div><table><thead><tr><th>编号</th><th>轴</th><th>组</th><th>模型</th><th>资料级别</th><th>关联料号</th><th>确认规格</th><th>手册页码</th></tr></thead><tbody id="list">@ROWS</tbody></table></div>
<p>每个 Sculta 对象通过封闭性、法向一致性及正体积检查。<a href="validation.txt">合拢检查记录</a>依次列出轴号、三角面数、相交对数和明细。检查仅针对每组模型在合拢位置的网格表面，包围盒重叠小于 0.001 mm 的对被跳过。未验证运动啮合、完全包容、内部配合或制造间隙。</p>
</main>
<script>
const byId=id=>document.getElementById(id);
const rows=Array.from(byId('list').rows);
function filter(){
 let count=0;
 const q=byId('q').value.trim().toLowerCase(),a=byId('axis').value,g=byId('grade').value;
 for(const r of rows){
  r.hidden=Boolean((a && r.cells[1].textContent!==a)||(g && r.cells[4].textContent!==g)||!r.textContent.toLowerCase().includes(q));
  if(!r.hidden)count++;
 }
 byId('total').textContent=count+' / '+rows.length;
}
for(const id of ['q','axis','grade'])byId(id).addEventListener('input',filter);
filter();
</script></html>"""
    import re
    body=re.sub(r'@(s?)([0-9]+)',lambda m:page('SP' if m[1] else 'PM',m[2]),body)
    assert len(records)==724
    (out/'sources.html').write_text(body.replace('@ROWS','\n'.join(rows)),encoding='utf8')
if __name__=='__main__':generate()
