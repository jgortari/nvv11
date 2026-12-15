from io import BytesIO
from datetime import date
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from research import SECTIONS

def make_report(question,depth,findings,evidence,coverage):
    d=Document(); sec=d.sections[0];sec.top_margin=sec.bottom_margin=Inches(.8)
    style=d.styles['Normal'];style.font.name='Calibri';style.font.size=Pt(11);style.paragraph_format.space_after=Pt(7)
    sec.header.paragraphs[0].text='CITY OF RENO  |  LEGISLATIVE RESEARCH'
    d.add_heading('Legislative Research Briefing',0)
    d.add_paragraph(f'{date.today().isoformat()}  |  {depth}  |  Draft for staff review')
    d.add_heading('Research question',1);d.add_paragraph(question)
    d.add_paragraph(coverage)
    d.add_paragraph('AI-assisted research. Historical testimony is not a legal determination or an official fiscal note. Source references are automatically checked for existence; interpretation and speaker attribution require staff review.')
    for section in SECTIONS:
        items=[f for f in findings if f['section']==section]
        if not items:continue
        d.add_heading(section,1)
        for f in items:
            p=d.add_paragraph();p.add_run(f['kind']+': ').bold=True;p.add_run(f['text']+' '+ ' '.join('['+x+']' for x in f['sources']))
            if f['quote']:d.add_paragraph('“'+f['quote']+'” — '+f['speaker'],style='Quote')
    d.add_heading('Source references',1)
    used={x for f in findings for x in f['sources']}
    for key,r in evidence.items():
        if key in used:d.add_paragraph(f"[{key}] {r['committee']}, {r['meeting_date']}, PDF p. {r['page']}. File: {r['name']}.")
    out=BytesIO();d.save(out);return out.getvalue()
