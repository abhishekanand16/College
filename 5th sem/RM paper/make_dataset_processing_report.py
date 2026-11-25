"""Build the standalone dataset processing assignment from the audited CSV."""
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "final"
OUT.mkdir(exist_ok=True)
NAVY = RGBColor(34, 59, 99)
MUTED = RGBColor(73, 90, 112)
PALE = "EAF0F7"

d = Document()
s = d.sections[0]
s.page_width, s.page_height = Inches(8.5), Inches(11)
s.top_margin, s.bottom_margin = Inches(.68), Inches(.67)
s.left_margin, s.right_margin = Inches(.78), Inches(.78)
s.header_distance, s.footer_distance = Inches(.3), Inches(.3)

styles = d.styles
normal = styles['Normal']
normal.font.name = 'Times New Roman'
normal.font.size = Pt(12)
normal.paragraph_format.line_spacing = 1.12
normal.paragraph_format.space_after = Pt(7)
for name in ('Heading 1', 'Heading 2'):
    st = styles[name]
    st.font.name = 'Arial'
    st.font.size = Pt(14)
    st.font.bold = True
    st.font.color.rgb = NAVY
    st.paragraph_format.space_before = Pt(12)
    st.paragraph_format.space_after = Pt(5)
    st.paragraph_format.keep_with_next = True
title_style = styles['Title']
title_style.font.name = 'Arial'
title_style.font.size = Pt(16)
title_style.font.bold = True
title_style.font.color.rgb = RGBColor(0,0,0)
title_style.paragraph_format.space_after = Pt(10)

def border():
    sectPr = s._sectPr
    b = OxmlElement('w:pgBorders')
    b.set(qn('w:offsetFrom'), 'page')
    for side in ('top','left','bottom','right'):
        e=OxmlElement('w:'+side)
        e.set(qn('w:val'),'single'); e.set(qn('w:sz'),'6')
        e.set(qn('w:color'),'557295'); e.set(qn('w:space'),'22')
        b.append(e)
    sectPr.append(b)
border()

footer=s.footer.paragraphs[0]
footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
rr=footer.add_run('DATASET PROCESSING REPORT  |  22AI51  |  Page ')
rr.font.name='Arial';rr.font.size=Pt(8);rr.font.color.rgb=MUTED
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld)

def p(text='', style=None):
    return d.add_paragraph(text, style)
def h(text, level=1):
    return d.add_heading(text, level)
def table(headers, rows, widths=None):
    t=d.add_table(rows=1, cols=len(headers))
    t.alignment=WD_TABLE_ALIGNMENT.CENTER
    t.autofit=False
    if widths:
        for col,w in zip(t.columns,widths): col.width=Inches(w)
    for i,x in enumerate(headers): t.rows[0].cells[i].text=str(x)
    for row in rows:
        cells=t.add_row().cells
        for i,x in enumerate(row): cells[i].text=str(x)
    for j,row in enumerate(t.rows):
        for i,c in enumerate(row.cells):
            if widths: c.width=Inches(widths[i])
            c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tcPr=c._tc.get_or_add_tcPr()
            shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'223B63' if j==0 else (PALE if j%2==0 else 'FFFFFF'));tcPr.append(shade)
            for pp in c.paragraphs:
                pp.paragraph_format.space_after=Pt(2)
                pp.paragraph_format.space_before=Pt(2)
                for r in pp.runs:
                    r.font.name='Times New Roman';r.font.size=Pt(11)
                    if j==0: r.bold=True;r.font.color.rgb=RGBColor(255,255,255)
    d.add_paragraph().paragraph_format.space_after=Pt(0)
    return t
def cap(text):
    q=p(text);q.paragraph_format.keep_with_next=True
    for r in q.runs:r.italic=True;r.font.size=Pt(10)
def page(): d.add_page_break()

# Cover page
q=p('DAYANANDA SAGAR COLLEGE OF ENGINEERING');q.alignment=WD_ALIGN_PARAGRAPH.CENTER
for r in q.runs:r.bold=True;r.font.size=Pt(14)
q=p('Department of Artificial Intelligence and Machine Learning');q.alignment=WD_ALIGN_PARAGRAPH.CENTER
if (ROOT/'assets/dsce_emblem_from_supplied_cover.png').exists():
    q=d.add_paragraph();q.alignment=WD_ALIGN_PARAGRAPH.CENTER
    q.add_run().add_picture(str(ROOT/'assets/dsce_emblem_from_supplied_cover.png'),width=Inches(.95))
q=p('DATASET PROCESSING FOR SYNTHETIC UPI FRAUD DETECTION', 'Title');q.alignment=WD_ALIGN_PARAGRAPH.CENTER
q=p('Assignment for Data Science 22AI51');q.alignment=WD_ALIGN_PARAGRAPH.CENTER
for r in q.runs:r.bold=True;r.font.size=Pt(14)
p('')
q=p('Submitted by');q.alignment=WD_ALIGN_PARAGRAPH.CENTER
table(['Student','USN'], [('Abhishek A','1DS24AI001'),('Channaveer S','1DS24AI011'),('Roshan Kumar C','1DS24AI043')],[3.1,1.8])
p('')
q=p('Guided by Dr. Kusumika Krori Dutta');q.alignment=WD_ALIGN_PARAGRAPH.CENTER
for r in q.runs:r.bold=True
q=p('Research Methodology  |  November 2026');q.alignment=WD_ALIGN_PARAGRAPH.CENTER
page()

# The instructor requested this content on page 2.
q=p('Paper title and dataset plan', 'Title')
h('Proposed paper title')
p('Testing What a Synthetic UPI Fraud Detector Learns from Transaction and Behavioral Signals')
h('Problem statement')
p('A fraud detector is useful only if its inputs exist when a payment is screened and its labels represent the event it claims to detect. Public UPI-like data are often simulated, and risk indicators may also help generate their fraud labels. This project asks whether the selected transaction table supports a credible, reproducible test of fraud screening. The dataset task is to verify its source, structure, missing values and anomalies; decide which fields can be used at decision time; and prepare a chronological split without leaking later information.')
h('Full data life cycle followed')
table(['Stage','Action in this project'],[
 ('1  Acquire','Download the public transactions.csv and record the repository and file identity.'),
 ('2  Understand','Inspect schema, time span, entity counts, label balance and field meanings.'),
 ('3  Audit quality','Check uniqueness, timestamps, amounts, missingness, invalid values and suspicious fields.'),
 ('4  Clean and transform','Parse time, preserve raw rows, remove unusable or post-event predictors, and build past-only history.'),
 ('5  Split and validate','Sort by time; use 70% train, 15% validation and 15% future test. Fit preprocessing on training only.'),
 ('6  Evaluate and report','Compare later-period results against prevalence and document dataset limits and provenance.'),
],[1.3,5.4])
p('The present report covers stages 1 through 5 and the dataset-quality outcome of stage 6. It does not present model performance.')
page()

h('1  Dataset description')
p('One dataset was used in the final experiment: transactions.csv from the public GitHub repository UPI Transactions Dataset - Fraud Detection & Spending Analytics [1]. The file is a simulated, structured transaction table; it is not an NPCI or bank extract. Other repository tables were not joined because the timing of profile fields could not be verified for this transaction-time study. The downloaded file was checked against Git blob SHA-1 1acf1d37abf4868696a65de6115499bd731b3d4c.')
cap('Table 1  Source and structure verified from the local CSV')
table(['Property','Observed value'],[
 ('Datasets used','1 transaction CSV; no external joins'),
 ('Rows and columns','20,000 rows; 30 columns'),
 ('Time span','1 Jan 2024 00:21:17 to 30 Dec 2024 22:31:52'),
 ('Entities','2,000 distinct user IDs; 2,227 distinct receiver IDs'),
 ('Target','is_fraud: 763 positive and 19,237 negative records (3.815% positive)'),
 ('Data type','Tabular, simulated payment events; identifiers, numeric values, categories and timestamps'),
],[2.1,4.6])
p('Common attributes include transaction_id, user_id, receiver_id, amount, timestamp, transaction_type, payment_app, device_type, receiver_type, user_city_tier, transaction_velocity and is_fraud. The CSV also has status and balance_after_transaction, which describe outcomes or later account state and are not valid payment-authorization inputs.')
h('2  Missing data profile')
p('Across 600,000 cells, 3,095 are blank (0.516%). A total of 2,995 rows (14.975%) contain at least one blank. Only three of the 30 columns have blanks; the other 27 have none. The table reports exact column counts and percentages.')
cap('Table 2  Missing values by attribute')
table(['Attribute','Missing','Percent of 20,000 rows'],[
 ('time_since_last_txn_min','2,335','11.675%'),
 ('transaction_velocity','393','1.965%'),
 ('amount_deviation_score','367','1.835%'),
 ('All other 27 columns','0','0%'),
],[2.9,1.1,2.7])
page()

h('3  Missingness bands and common attributes')
p('The requested percentage bands are evaluated per attribute, using 20,000 rows as the denominator. Only the supplied recency field crosses 10%; no attribute crosses 20%, 30%, 40%, 50%, 60% or 70%. Most attributes are complete, but completeness alone does not make a field suitable for prediction.')
cap('Table 3  Count of attributes meeting each missingness threshold')
table(['Threshold','Number of columns','Columns'],[
 ('At least 10%','1','time_since_last_txn_min'),
 ('At least 20%','0','None'),('At least 30%','0','None'),('At least 40%','0','None'),
 ('At least 50%','0','None'),('At least 60%','0','None'),('More than 70%','0','None'),
],[1.5,1.7,3.5])
h('4  Data cleaning method and justification')
table(['Check or action','Reason and treatment'],[
 ('Transaction keys','No duplicate transaction_id or fully duplicated rows were found. Keep one row per unique key.'),
 ('Timestamp','All timestamps parse. Sort by timestamp and transaction_id before forming history or splits.'),
 ('Amounts','All amounts are positive; retain values and log-transform amount for downstream modeling.'),
 ('Supplied recency','8,877 nonmissing values are negative and 2,335 are blank. Exclude this column; derive nonnegative elapsed time from the preceding sender event.'),
 ('Other blanks','transaction_velocity and amount_deviation_score have 393 and 367 blanks. In the diagnostic feature set only, use training-fitted median imputation with missingness indicators.'),
 ('Feature timing','Exclude final status, balance_after_transaction, target and numeric ID encodings from predictors. Use identifiers solely to build prior-event summaries.'),
 ('Leakage control','At each row, read earlier unlabeled transactions before updating sender or receiver history. Fit preprocessing on train only.'),
],[1.75,4.95])
page()

h('5  Processing results')
p('The audit retained 20,000 unique transaction records. No row was removed for a missing value or nonpositive amount. It identified one unusable supplied recency field, three columns with any blanks, and outcome-time fields that should be excluded from authorization-time inputs. The 763 positive labels were preserved; no resampling changed their frequency.')
cap('Table 4  Chronological partitions after sorting')
table(['Partition','Rows','Positive labels','Purpose'],[
 ('Train','14,000','517','Fit preprocessing and models'),
 ('Validation','3,000','122','Choose operating threshold'),
 ('Future test','3,000','124','Final held-out evaluation'),
],[1.2,1.0,1.5,3.0])
p('The test period begins 6 Nov 2024 at 19:09:24 and ends 30 Dec 2024 at 22:31:52. Its positive-label prevalence is 124/3,000 = 4.13%. This is a dataset property, not evidence of real-world UPI fraud prevalence. History features use only earlier transaction rows, so later test activity does not enter earlier feature values.')
h('6  Conclusion')
p('The selected CSV is large enough for a reproducible classroom experiment, with complete IDs and timestamps and a documented chronological split. Its most serious quality defect is the supplied recency field: 8,877 negative values plus 2,335 blanks make direct use unjustified. The source is simulated, and some fields are label-rule inputs or become available only after a transaction. The cleaned dataset therefore supports a controlled study of synthetic labels, while conclusions about live fraud prevention require independently verified real transaction data and confirmed outcomes.')
h('References')
p('[1] iamgokulchowdary, UPI Transactions Dataset - Fraud Detection & Spending Analytics, GitHub repository, 2026. https://github.com/iamgokulchowdary/UPI-Fraud-Detection-System')
p('[2] Project transaction audit and reproducibility files, source_transactions.csv and source_experiment_results.json, 2026.')

target=OUT/'UPI_Fraud_Dataset_Processing_Report.docx'
d.save(target)
print(target)
