"""Apply explicit fonts to every script slot; eliminate theme-font fallback."""
from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def set_font(rpr, latin, cjk, size, bold=False):
    fonts=rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts=OxmlElement("w:rFonts");rpr.insert(0,fonts)
    fonts.attrib.clear()
    for slot,value in [("ascii",latin),("hAnsi",latin),("eastAsia",cjk),("cs",latin)]:
        fonts.set(qn("w:"+slot),value)
    for name,value in [("sz",str(round(size*2))),("szCs",str(round(size*2))),
                       ("b","1" if bold else "0"),("bCs","1" if bold else "0"),
                       ("i","0"),("iCs","0"),("color","000000")]:
        el=rpr.find(qn("w:"+name))
        if el is None:el=OxmlElement("w:"+name);rpr.append(el)
        el.set(qn("w:val"),value)
    for name in ["spacing","kern","position"]:
        for el in list(rpr.findall(qn("w:"+name))):rpr.remove(el)
    lang=rpr.find(qn("w:lang"))
    if lang is None:lang=OxmlElement("w:lang");rpr.append(lang)
    lang.set(qn("w:val"),"en-US");lang.set(qn("w:eastAsia"),"zh-CN")


def fix_document(doc):
    # Clear theme references in unused/linked styles too, so future edits stay stable.
    for style in doc.styles:
        set_font(style.element.get_or_add_rPr(),"Times New Roman","SimSun",12)
    for defaults in doc.styles.element.xpath("./w:docDefaults/w:rPrDefault/w:rPr"):
        set_font(defaults,"Times New Roman","SimSun",12)
    configs={
        "Normal":("Times New Roman","SimSun",12,False),
        "Title":("SimHei","SimHei",16,False),
        "Heading 1":("Times New Roman","SimHei",14,True),
        "Heading 2":("Times New Roman","SimHei",12,True),
        "Heading 3":("SimHei","SimHei",12,False),
        "Code":("Consolas","SimSun",9.5,False),
        "Caption":("Times New Roman","SimSun",10.5,False),
        "Footer":("Times New Roman","SimSun",9,False),
    }
    for name,config in configs.items():
        if name in doc.styles:set_font(doc.styles[name].element.get_or_add_rPr(),*config)
    paragraphs=list(doc.paragraphs)
    for table in doc.tables:
        paragraphs.extend(p for row in table.rows for cell in row.cells for p in cell.paragraphs)
    for section in doc.sections:
        paragraphs.extend(section.header.paragraphs)
        paragraphs.extend(section.footer.paragraphs)
    for para in paragraphs:
        name=para.style.name
        is_figure=para.text.startswith(("图1","图2","图 1","图 2"))
        if is_figure:para.style=doc.styles["Caption"];name="Caption"
        config=configs.get(name,configs["Normal"])
        ppr=para._p.get_or_add_pPr()
        grid=ppr.find(qn('w:snapToGrid'))
        if grid is None:grid=OxmlElement('w:snapToGrid');ppr.append(grid)
        grid.set(qn('w:val'),'0')
        rpr=ppr.find(qn("w:rPr"))
        if rpr is None:rpr=OxmlElement("w:rPr");ppr.append(rpr)
        set_font(rpr,*config)
        for run in para.runs:
            set_font(run._r.get_or_add_rPr(),*config)
        fmt=para.paragraph_format
        if name=="Footer":
            fmt.alignment=WD_ALIGN_PARAGRAPH.CENTER
            fmt.line_spacing=1;fmt.space_before=Pt(0);fmt.space_after=Pt(0)
        else:
            fmt.alignment=WD_ALIGN_PARAGRAPH.LEFT
            fmt.space_after=Pt(0 if name=="Code" else 6)
            fmt.space_before=Pt(9 if name.startswith("Heading") else 0)
            fmt.line_spacing=1 if name in ("Code","Caption") else 1.20
            if name=='Normal' and not para._p.xpath('.//w:drawing'):fmt.line_spacing=Pt(18)
            fmt.keep_with_next=name.startswith("Heading") or name=="Title" or bool(para._p.xpath(".//w:drawing"))
            fmt.keep_together=True
        # Do not change text, pictures, fields, section dimensions or substantive content.
    for font in doc.element.xpath(".//w:rFonts"):
        assert not any("Theme" in k or "theme" in k for k in font.attrib)
    for section in doc.sections:
        for grid in section._sectPr.findall(qn('w:docGrid')):grid.set(qn('w:type'),'default')
    for font in doc.styles.element.xpath(".//w:rFonts"):
        for key in list(font.attrib):
            if "theme" in key.lower():del font.attrib[key]
        for slot,value in [("ascii","Times New Roman"),("hAnsi","Times New Roman"),
                           ("eastAsia","SimSun"),("cs","Times New Roman")]:
            if qn("w:"+slot) not in font.attrib:font.set(qn("w:"+slot),value)
    return doc


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("input",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    fix_document(Document(args.input)).save(args.output)
