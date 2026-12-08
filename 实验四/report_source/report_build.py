"""Build the editable report and preserve the exact full workflow appendix."""
from pathlib import Path
import json
from docx import Document
from docx.shared import Mm
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from font_layout_fix import fix_document
sources=Path(__file__).resolve().parent
root=sources.parent if sources.name=='report_source' else sources
out=root/'report_output';out.mkdir(exist_ok=True)
summary=json.loads((root/'test/results/summary.json').read_text(encoding='utf8'))
tests=summary['tests']
ci=json.loads((root/'test/ci/current_run.json').read_text(encoding='utf8'))
assert ci['conclusion']=='success'
values=dict(fixed_total=tests['fixed']['total'],unit=tests['fixed']['unit'],integration=tests['fixed']['integration'],faulty_total=tests['baseline']['total'],baseline_pass=tests['baseline']['passed'],baseline_fail=tests['baseline']['failed'],injected_pass=tests['injected']['passed'],injected_fail=tests['injected']['failed'],ci_run=ci['id'])
text=(sources/'report_content.md').read_text(encoding='utf8')
for key,value in values.items():text=text.replace('{{'+key+'}}',str(value))
assert '{{' not in text
d=Document();sec=d.sections[0]
sec.page_width=Mm(210);sec.page_height=Mm(297)
sec.top_margin=Mm(21);sec.bottom_margin=Mm(21);sec.left_margin=Mm(22);sec.right_margin=Mm(22)
d.styles.add_style('Code',1)
for border in d.styles['Title'].element.xpath('./w:pPr/w:pBdr'):border.getparent().remove(border)
f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),'PAGE');sec.footer.paragraphs[0]._p.append(f)
sec.footer.paragraphs[0].style=d.styles['Footer']
for line in text.splitlines():
    if not line:continue
    if line.startswith('# '):d.add_paragraph(line[2:],'Title')
    elif line.startswith('## '):d.add_heading(line[3:],1)
    elif line.startswith('### '):d.add_heading(line[4:],2)
    elif line.startswith('!CODE '):d.add_paragraph(line[6:],'Code')
    elif line.startswith('!FIG '):
        name,caption=line[5:].split('|')
        d.add_paragraph().add_run().add_picture(str(root/'test/ci'/name),width=Mm(166))
        d.add_paragraph(caption,'Caption')
    else:d.add_paragraph(line)
d.add_heading('附录A  完整CI配置',1)
d.add_paragraph('以下配置与仓库根目录部署副本一致，保留完整缩进和关键注释。工具版本及产物来源见复现说明。')
yaml=(root/'.github/workflows/ci.yml').read_text(encoding='utf8')
lines=yaml.splitlines()
for line in lines:d.add_paragraph(line,'Code')
fix_document(d)
code_paras=[p for p in d.paragraphs if p.style.name=='Code'][-len(lines):]
for i,(p,line) in enumerate(zip(code_paras,lines)):
    p.paragraph_format.keep_with_next=line.rstrip().endswith(':') or line.lstrip().startswith(('#','- name:'))
    if line.strip()=='path: |':
        indent=len(line)-len(line.lstrip())
        j=i+1
        while j<len(lines) and len(lines[j])-len(lines[j].lstrip())>indent:j+=1
        for k in range(i,j-1):code_paras[k].paragraph_format.keep_with_next=True
d.core_properties.title='实验四 软件分析、测试与修复'
d.core_properties.author='王旭东'
d.save(out/'实验报告.docx')
(out/'yaml_expected.txt').write_text(yaml,encoding='utf8')
(out/'report_resolved.md').write_text(text,encoding='utf8')
print(out/'实验报告.docx')
