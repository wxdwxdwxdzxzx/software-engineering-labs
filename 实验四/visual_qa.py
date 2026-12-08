from pathlib import Path
from pypdf import PdfReader
from PIL import Image,ImageDraw
import json,sys,re
root=Path(__file__).resolve().parent
directory=root/'report_output'/ (sys.argv[1] if len(sys.argv)>1 else 'render')
reader=PdfReader(next(directory.glob('*.pdf')))
texts=[]
for i,page in enumerate(reader.pages,1):
 t=page.extract_text() or '';texts.append(t)
 print(i,len(t),repr(t[:45]),repr(t[-65:]))
yaml='\n'.join(texts).split('name: Lab4 analysis and verification',1)[1]
yaml='name: Lab4 analysis and verification'+yaml
# Footer page numbers may appear at either end of each extracted page.
yaml='\n'.join(line for line in yaml.splitlines() if not re.fullmatch(r'\d+',line))
expected=(root/'report_output/yaml_expected.txt').read_text(encoding='utf8').strip('\n')
result=dict(yaml_exact=yaml.strip('\n')==expected,nonascii_hyphens=[c for c in yaml if c in '\u2010\u2011\u2212'])
(root/'report_output/code_check.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(result)
paths=sorted(directory.glob('page-*.png'),key=lambda p:int(p.stem.split('-')[1]))
sheet=Image.new('RGB',(1020,500*((len(paths)+2)//3)),'#dddddd')
for idx,path in enumerate(paths):
 im=Image.open(path).convert('RGB');im.thumbnail((330,465))
 x=idx%3*340;y=idx//3*500
 sheet.paste(im,(x+5,y+25));ImageDraw.Draw(sheet).text((x+7,y+5),str(idx+1),fill='black')
sheet.save(directory/'contact.png')
