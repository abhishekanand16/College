"""Produce the two milestone reports from the verified final-paper content."""
import ast
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate, Frame, Image, KeepTogether, PageTemplate, Paragraph,
    Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "final"
NAVY = colors.HexColor("#223B63")
PALE = colors.HexColor("#EDF2F7")

styles = {
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=16, leading=20,
                            textColor=NAVY, spaceAfter=9, alignment=TA_CENTER),
    "sub": ParagraphStyle("sub", fontName="Times-Italic", fontSize=12, leading=15,
                          alignment=TA_CENTER, spaceAfter=18),
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=14, leading=18,
                         textColor=NAVY, spaceBefore=15, spaceAfter=7, keepWithNext=True),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=14, leading=18,
                         textColor=NAVY, spaceBefore=12, spaceAfter=5, keepWithNext=True),
    "body": ParagraphStyle("body", fontName="Times-Roman", fontSize=12, leading=15.2,
                           spaceAfter=7),
    "cap": ParagraphStyle("cap", fontName="Times-Italic", fontSize=12, leading=15,
                          spaceBefore=8, spaceAfter=5, keepWithNext=True),
    "cell": ParagraphStyle("cell", fontName="Times-Roman", fontSize=12, leading=14),
    "headcell": ParagraphStyle("headcell", fontName="Helvetica-Bold", fontSize=12,
                               leading=14, textColor=colors.white),
    "note": ParagraphStyle("note", fontName="Times-Roman", fontSize=12, leading=15,
                           spaceBefore=8),
}

tree = ast.parse((ROOT / "build_paper.py").read_text())
calls = {}
for node in tree.body:
    if not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call):
        continue
    call = node.value
    if not isinstance(call.func, ast.Name) or call.func.id not in {"h", "p", "tbl", "caption", "fig"}:
        continue
    try:
        args = [ast.literal_eval(a) for a in call.args]
    except (ValueError, TypeError):
        continue
    calls[node.lineno] = (call.func.id, args)

def para(value, style):
    return Paragraph(escape(str(value)).replace("\n", "<br/>"), styles[style])

def border(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(NAVY)
    canvas.setLineWidth(.6)
    canvas.rect(35, 35, letter[0]-70, letter[1]-70)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(NAVY)
    canvas.drawString(48, 25, "UPI FRAUD DETECTION")
    canvas.drawRightString(letter[0]-48, 25, f"Page {doc.page}")
    canvas.restoreState()

def build(name, title, ranges):
    story = [Spacer(1, 7), para(title, "title"),
             para("A chronological evaluation of a synthetic UPI transaction dataset", "sub")]
    for line, (kind, args) in calls.items():
        if not any(lo <= line <= hi for lo, hi in ranges):
            continue
        if kind == "h":
            story.append(para(args[0], "h2" if len(args)>1 and args[1]==2 else "h1"))
        elif kind == "p":
            story.append(para(args[0], "body"))
        elif kind == "caption":
            story.append(para(args[0], "cap"))
        elif kind == "tbl":
            headers, rows = args[:2]
            data = [[para(x, "headcell") for x in headers]]
            data += [[para(x, "cell") for x in row] for row in rows]
            widths = ([252, 258] if len(headers)==2 else
                      [105, 140, 43, 75, 147] if len(headers)==5 else
                      [105, 40, 40, 40, 43, 91, 79, 72])
            table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("BACKGROUND", (0,0), (-1,0), NAVY),
                ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, PALE]),
                ("VALIGN", (0,0), (-1,-1), "TOP"),
                ("LEFTPADDING", (0,0), (-1,-1), 4),
                ("RIGHTPADDING", (0,0), (-1,-1), 4),
                ("TOPPADDING", (0,0), (-1,-1), 5),
                ("BOTTOMPADDING", (0,0), (-1,-1), 5),
                ("LINEBELOW", (0,0), (-1,0), .5, NAVY),
                ("BOX", (0,0), (-1,-1), .45, colors.HexColor("#A9B6C7")),
            ]))
            story.extend([table, Spacer(1, 6)])
        elif kind == "fig":
            path = ROOT / args[0]
            from PIL import Image as PILImage
            w,h = PILImage.open(path).size
            scale = min(505/w, 260/h)
            story.extend([Image(str(path), width=w*scale, height=h*scale),
                          para(args[1], "cap"), Spacer(1, 5)])
    story.extend([
        para("Data source and scope", "h1"),
        para("[2] iamgokulchowdary, UPI Transactions Dataset - Fraud Detection & Spending Analytics, GitHub repository, 2026. https://github.com/iamgokulchowdary/UPI-Fraud-Detection-System. Results refer to synthetic records and are reproduced from the completed research paper.", "note"),
    ])
    target = OUT / name
    doc = BaseDocTemplate(str(target), pagesize=letter, leftMargin=51, rightMargin=51,
                          topMargin=51, bottomMargin=50, title=title,
                          author="Abhishek A, Channaveer S, Roshan Kumar C")
    frame = Frame(51, 50, 510, 691, leftPadding=0, rightPadding=0,
                  topPadding=0, bottomPadding=0)
    doc.addPageTemplates(PageTemplate(id="main", frames=[frame], onPage=border))
    doc.build(story)
    print(target)

build("UPI_Fraud_Methodology_Model_Performance_Report.pdf",
      "Methodology and Model Performance Report", [(283, 295), (309, 331)])
build("UPI_Fraud_Results_Conclusion_Evaluation_Metrics.pdf",
      "Results, Conclusion and Evaluation Metrics", [(296, 331), (344, 345)])
