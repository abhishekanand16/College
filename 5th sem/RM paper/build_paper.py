"""Build the editable submission paper from verified experiment outputs."""
from pathlib import Path
import json
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "final"
OUT.mkdir(exist_ok=True)
R = json.loads((ROOT / "analysis/source_experiment_results.json").read_text())
T = R["results"]

doc = Document()
cover_sec = doc.sections[0]
cover_sec.page_width, cover_sec.page_height = Inches(8.5), Inches(11)
cover_sec.top_margin, cover_sec.bottom_margin = Inches(.62), Inches(.60)
cover_sec.left_margin, cover_sec.right_margin = Inches(.72), Inches(.72)
cover_sec.header_distance, cover_sec.footer_distance = Inches(.28), Inches(.32)

def page_border(section, color="223B63", size="8"):
    """Put a restrained page frame inside the paper edge."""
    sect_pr = section._sectPr
    old = sect_pr.find(qn("w:pgBorders"))
    if old is not None:
        sect_pr.remove(old)
    borders = OxmlElement("w:pgBorders")
    borders.set(qn("w:offsetFrom"), "page")
    for edge in ("top", "left", "bottom", "right"):
        line = OxmlElement(f"w:{edge}")
        line.set(qn("w:val"), "single")
        line.set(qn("w:sz"), size)
        line.set(qn("w:space"), "18")
        line.set(qn("w:color"), color)
        borders.append(line)
    sect_pr.append(borders)

page_border(cover_sec, "1B1B1B", "14")

styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(12)
normal.font.color.rgb = RGBColor(25, 33, 40)
normal.paragraph_format.space_after = Pt(6)
normal.paragraph_format.line_spacing = 1.10
for name, size, before, after in [("Title", 15.3, 0, 8), ("Heading 1", 14, 14, 7), ("Heading 2", 14, 10, 5)]:
    st = styles[name]
    st.font.name = "Times New Roman" if name == "Title" else "Aptos"
    st.font.size = Pt(size)
    st.font.bold = True
    st.font.color.rgb = RGBColor(30, 56, 93) if name != "Title" else RGBColor(0, 0, 0)
    st.paragraph_format.space_before = Pt(before)
    st.paragraph_format.space_after = Pt(after)
    st.paragraph_format.keep_with_next = True

def p(text="", boldlead=None, style=None):
    x = doc.add_paragraph(style=style)
    if boldlead and text.startswith(boldlead):
        x.add_run(boldlead).bold = True
        x.add_run(text[len(boldlead):])
    else:
        x.add_run(text)
    return x

def h(text, level=1):
    return doc.add_heading(text, level=level)

def tbl(headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    t.style = "Table Grid"
    for i, val in enumerate(headers):
        c = t.rows[0].cells[i]
        c.text = val
        c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        tcPr = c._tc.get_or_add_tcPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "243B63")
        tcPr.append(shd)
        for r in c.paragraphs[0].runs:
            r.bold = True
            r.font.color.rgb = RGBColor(255, 255, 255)
    header_props = t.rows[0]._tr.get_or_add_trPr()
    header_props.append(OxmlElement("w:tblHeader"))
    for row_idx, row in enumerate(rows):
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = str(val)
            cells[i].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if row_idx % 2:
                shd = OxmlElement("w:shd")
                shd.set(qn("w:fill"), "EAF0F7")
                cells[i]._tc.get_or_add_tcPr().append(shd)
    for row in t.rows:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for cell in row.cells:
            for para in cell.paragraphs:
                para.paragraph_format.space_after = Pt(1.5)
                para.paragraph_format.line_spacing = 1.0
                for run in para.runs:
                    run.font.name = "Times New Roman"
                    run.font.size = Pt(12)
    if widths:
        for column, width in zip(t.columns, widths):
            column.width = Inches(width)
        for row in t.rows:
            for c, w in zip(row.cells, widths):
                c.width = Inches(w)
        table_width = t._tbl.tblPr.find(qn("w:tblW"))
        table_width.set(qn("w:w"), str(int(Inches(sum(widths)).twips)))
        table_width.set(qn("w:type"), "dxa")
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t

def caption(text, before_table=False):
    x = doc.add_paragraph()
    x.alignment = WD_ALIGN_PARAGRAPH.LEFT
    x.paragraph_format.space_before = Pt(2)
    x.paragraph_format.space_after = Pt(5)
    x.paragraph_format.keep_with_next = before_table
    x.add_run(text).italic = True
    for r in x.runs: r.font.size = Pt(12)
    return x

def fig(path, cap, width=6.35):
    x = doc.add_paragraph()
    x.alignment = WD_ALIGN_PARAGRAPH.CENTER
    x.paragraph_format.space_after = Pt(0)
    x.paragraph_format.keep_with_next = True
    x.add_run().add_picture(str(ROOT / path), width=Inches(width))
    caption(cap)

def field(paragraph, instruction):
    r = paragraph.add_run()
    a = OxmlElement("w:fldChar"); a.set(qn("w:fldCharType"), "begin"); r._r.append(a)
    r = paragraph.add_run()
    a = OxmlElement("w:instrText"); a.set(qn("xml:space"), "preserve"); a.text = instruction; r._r.append(a)
    r = paragraph.add_run()
    a = OxmlElement("w:fldChar"); a.set(qn("w:fldCharType"), "end"); r._r.append(a)

def cover_line(text, size, *, bold=False, italic=False, before=0, after=0, style=None):
    line = doc.add_paragraph(style=style)
    line.alignment = WD_ALIGN_PARAGRAPH.CENTER
    line.paragraph_format.space_before = Pt(before)
    line.paragraph_format.space_after = Pt(after)
    line.paragraph_format.line_spacing = 1.02
    run = line.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)
    return line

def cover_logo(path, width, *, before=0, after=0):
    line = doc.add_paragraph()
    line.alignment = WD_ALIGN_PARAGRAPH.CENTER
    line.paragraph_format.space_before = Pt(before)
    line.paragraph_format.space_after = Pt(after)
    line.add_run().add_picture(str(ROOT / path), width=Inches(width))

cover_line("DAYANANDA SAGAR COLLEGE OF ENGINEERING", 15, bold=True, before=18, after=5)
cover_line("An Autonomous Institute affiliated to Visvesvaraya Technological University, Belagavi", 8.6, after=2)
cover_line("Approved by AICTE and UGC  |  Accredited by NAAC with A Grade", 8.1, after=2)
cover_line("Shavige Malleshwara Hills, Kumaraswamy Layout, Bengaluru 560 111, India", 8.1, after=18)
cover_line("DEPARTMENT OF ARTIFICIAL INTELLIGENCE & MACHINE LEARNING", 11.2, bold=True, after=10)
cover_logo("assets/vtu_emblem_from_supplied_cover.png", 0.90, after=20)
cover_line("Research Paper on", 12, italic=True, after=8)
cover_line("TESTING WHAT A SYNTHETIC UPI FRAUD DETECTOR\nLEARNS FROM TRANSACTION AND\nBEHAVIORAL SIGNALS", 14.7, bold=True, style="Title", after=6)
cover_line("A chronological evaluation of a synthetic UPI transaction dataset", 9.3, italic=True, after=22)
cover_line("Submitted by", 11, italic=True, after=7)

authors = doc.add_table(rows=3, cols=2)
authors.alignment = WD_TABLE_ALIGNMENT.CENTER
authors.autofit = False
authors.columns[0].width = Inches(2.2)
authors.columns[1].width = Inches(1.3)
table_width = authors._tbl.tblPr.find(qn("w:tblW"))
table_width.set(qn("w:w"), str(int(Inches(3.5).twips)))
table_width.set(qn("w:type"), "dxa")
for row, (name, identifier) in zip(authors.rows, [
    ("Abhishek A", "1DS24AI001"),
    ("Channaveer S", "1DS24AI011"),
    ("Roshan Kumar C", "1DS24AI043"),
]):
    row.cells[0].text = name
    row.cells[1].text = identifier
    row.cells[0].width = Inches(2.2)
    row.cells[1].width = Inches(1.3)
    for cell in row.cells:
        for paragraph in cell.paragraphs:
            paragraph.paragraph_format.space_after = Pt(1)
            for run in paragraph.runs:
                run.font.name = "Times New Roman"
                run.font.size = Pt(11)
                run.bold = True

cover_line("Guided by", 11, italic=True, before=28, after=6)
cover_line("Prof. Padmapriya Ravikumar", 11.5, bold=True, after=3)
cover_line("Department of Artificial Intelligence & Machine Learning", 9.7, after=1)
cover_line("DSCE, Bengaluru", 9.7, after=9)
cover_logo("assets/dsce_emblem_from_supplied_cover.png", 0.88, after=20)
cover_line("VISVESVARAYA TECHNOLOGICAL UNIVERSITY", 10.5, bold=True, after=2)
cover_line("JNANA SANGAMA, BELAGAVI 590 018, KARNATAKA, INDIA", 9.1, bold=True, after=3)
cover_line("2026-27", 10, bold=True)

body_sec = doc.add_section(WD_SECTION_START.NEW_PAGE)
body_sec.page_width, body_sec.page_height = Inches(8.5), Inches(11)
body_sec.top_margin, body_sec.bottom_margin = Inches(.70), Inches(.75)
body_sec.left_margin, body_sec.right_margin = Inches(.78), Inches(.78)
body_sec.header_distance, body_sec.footer_distance = Inches(.30), Inches(.35)
page_border(body_sec, "557295", "5")
body_sec.footer.is_linked_to_previous = False
footer = body_sec.footer.paragraphs[0]
footer.paragraph_format.tab_stops.add_tab_stop(Inches(6.9), WD_TAB_ALIGNMENT.RIGHT)
footer.paragraph_format.space_after = Pt(0)
footer.add_run("UPI FRAUD DETECTION")
footer.add_run("\tPage ")
field(footer, "PAGE")
footer_border = OxmlElement("w:pBdr")
top_line = OxmlElement("w:top")
top_line.set(qn("w:val"), "single")
top_line.set(qn("w:sz"), "5")
top_line.set(qn("w:color"), "557295")
top_line.set(qn("w:space"), "4")
footer_border.append(top_line)
footer._p.get_or_add_pPr().append(footer_border)
for r in footer.runs:
    r.font.name = "Aptos"
    r.font.size = Pt(7.6)
    r.font.color.rgb = RGBColor(72, 91, 114)

toc_path = OUT / "toc_pages.json"
toc_pages = json.loads(toc_path.read_text()) if toc_path.exists() else {}
toc_heading = h("Index")
toc_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
toc_heading.paragraph_format.space_before = Pt(18)
toc_heading.paragraph_format.space_after = Pt(18)

def toc_entry(label, key=None):
    x = doc.add_paragraph()
    x.paragraph_format.space_after = Pt(9)
    x.paragraph_format.tab_stops.add_tab_stop(Inches(6.75), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    x.add_run(label)
    x.add_run("\t" + str(toc_pages.get(key or label, "-")))
    for run in x.runs:
        run.font.name = "Times New Roman"
        run.font.size = Pt(12)

for label in ["Abstract", "1 Introduction", "2 Literature Review", "3 Methodology", "4 Results", "5 Discussion", "6 Conclusion", "Acknowledgments", "Declarations", "References", "Appendix A  Annotated literature matrix"]:
    toc_entry(label)

toc_subhead = h("Tables and figures")
toc_subhead.paragraph_format.space_before = Pt(18)
for label in ["Table 1  Dataset profile", "Table 2  Model ranking", "Table 3  Confusion matrices", "Figure 1  Precision-recall curves", "Figure 2  Review capacity"]:
    toc_entry(label, label.split("  ")[0])
doc.add_page_break()

h("Abstract")
p("Fraud detectors for instant payments are often evaluated on synthetic labels created from the same risk signals supplied to the model. We examine what such an evaluation can establish using the 20,000-transaction UPI-like dataset selected in our earlier project reports. We audit data quality and decision-time feature availability, construct sender and receiver history from earlier transactions only, and compare Logistic Regression, Random Forest, and XGBoost on a 70/15/15 chronological split. We then add the dataset's stated label-generation fields to a diagnostic XGBoost model. In the 3,000-transaction future test period, 124 records are fraud-labelled (4.13%). XGBoost with transaction and past-behavior features reaches average precision 0.045, close to the 0.041 prevalence baseline; adding label-rule fields raises it to 0.098. At a 5% review capacity, these models identify 5 and 23 of 124 fraud-labelled transactions, respectively. The source time-since-last-transaction column contains 8,877 negative values and is excluded. These results show that the dataset can test a transparent research workflow but offers weak evidence of deployable fraud detection. The contribution is a reproducible evaluation protocol that measures label-mechanism dependence and alert capacity before any claim of real-time protection.")
kw = p("Keywords: UPI fraud detection; synthetic data; target leakage; chronological validation; precision-recall; behavioral features")
kw.paragraph_format.space_after = Pt(9)

h("1 Introduction")
p("India's Unified Payments Interface (UPI) handled about 24.07 billion transactions in September 2026 [1]. A detector operating at that scale must rank rare suspicious payments before authorization, while keeping legitimate customers and investigators from being overwhelmed by false alerts. Most publicly accessible transaction data are simulated because financial records are sensitive. Our chosen repository explicitly describes its 20,000 records as synthetic and says the fraud labels were generated from a weighted combination of risk signals [2]. Consequently, a high score against those labels could reflect recovery of the generator's rule rather than recognition of actual fraud.")
p("The team's prior dataset and research reports established the source, its 3.82% overall fraud-label prevalence, missingness, negative recency values, and a plan to compare three tabular models. They did not report trained-model results. This paper completes that plan and asks a more precise question: which information is truly available at the screening decision, and how much do the labels depend on fields that helped create them? This distinction matters because static transaction features, prior behavior, post-outcome information, and generator inputs have different evidentiary value [3]-[7].")
p("We address three research questions. RQ1: Do causal sender and receiver history features improve future-period ranking over transaction context alone? RQ2: How much does ranking change when fields named in the synthetic label rule are included? RQ3: At a fixed 5% review capacity, how many fraud-labelled transactions and false alerts result? Our contribution is an empirical audit of this specific dataset and a reusable evaluation procedure. We do not claim that our models detect live UPI fraud or that the procedure is unique in the market.")

h("2 Literature Review")
h("2.1 Transaction context and temporal behavior", 2)
p("Whitrow et al. [6] showed why aggregating earlier card transactions can improve fraud screening, and Bahnsen et al. [7] extended aggregation with periodic transaction features and cost-aware evaluation. Jurgovsky et al. [8] modeled sequences with an LSTM; Lucas et al. [9] quantified day-level dataset shift. These studies motivate history features and time-respecting testing. They do not imply that every synthetic generator actually encodes a learnable history mechanism. The wider surveys by Lucas and Jurgovsky [17] and Bockel-Rickermann et al. [18] identify imbalance, drift, and scarce public data as recurring obstacles.")
h("2.2 Model families and operational decisions", 2)
p("Mobile-payment work has evaluated XGBoost with class-balancing and financial impact in mind [3]. Delayed-label fraud systems use separate investigator feedback and later customer reports [4], while hybrid supervised and unsupervised detection can improve alert ranking [5]. FraudJudger [10] uses unlabeled behavior to reduce dependence on labels; Spade [11] maintains graph signals as transactions arrive; FiFAR [14] explicitly models finite analyst capacity. These approaches show that a classifier's aggregate score is only one part of a screening system. Prior work on precision-recall analysis [15], [16], imbalance [23], [26], and expert deferral [22] supports reporting the actual alert burden.")
h("2.3 Synthetic benchmarks and the gap in this study", 2)
p("PaySim [20] illustrates how synthetic financial transactions can support reproducible experiments. The Fraud Dataset Benchmark [19] and a broad fraud-analytics review [18] emphasize standardized evaluation and dataset quality. Explainable symbolic models [21] and leakage-safe temporal graph features [12] illustrate other ways to make fraud evidence more inspectable; temporal motif work [13] shows the appeal of richer relational structure. Standard algorithms such as Random Forest [24] and XGBoost [25] are powerful, but their capacity cannot compensate for a weak or circular target. Our focused gap is the gap between a label-generated benchmark result and a defensible pre-authorization screening claim. Appendix A gives two-sentence methodology and conclusion notes for 25 relevant papers, including concept drift [27].")

h("3 Methodology")
h("3.1 Design and data source", 2)
p("This is a retrospective computational study of the publicly available UPI Transactions Dataset - Fraud Detection & Spending Analytics [2]. We used the repository's transactions.csv, verified its Git blob SHA-1 as 1acf1d37abf4868696a65de6115499bd731b3d4c, and kept one row per unique transaction_id. It contains 20,000 simulated transactions spanning 1 January to 30 December 2024, 2,000 sender IDs, 2,227 receiver IDs, and 763 positive is_fraud labels. The dataset is not an NPCI or bank extract. We did not join user and merchant files because the experiment tests transaction-time information without relying on profile fields whose historical timing cannot be checked from the available table.")
h("3.2 Data quality and feature availability", 2)
p("We parsed timestamps, sorted by timestamp and transaction ID, checked key uniqueness and positive amounts, and retained the original class distribution. The supplied time_since_last_txn_min has 2,335 missing and 8,877 negative values; transaction_velocity has 393 missing and amount_deviation_score has 367. We excluded the supplied recency column and reconstructed positive elapsed time from the immediately preceding sender transaction. We excluded final status, balance_after_transaction, target labels, IDs as numeric predictors, and the separate fraud_labels table. Identifier strings were used only to build earlier-event summaries.")
p("The restricted feature set uses current amount (log-transformed), cyclic hour, weekend, receiver type, transaction type, payment app, device type, and user city tier. The history set additionally uses strictly prior 24-hour sender count and spend, receiver count, sender minutes since prior payment, prior mean amount, and whether the sender-receiver pair was seen before. At each row, earlier unlabeled transactions are read before the current transaction is appended to history. A diagnostic set then adds new_device_flag, ip_location_mismatch, failed_attempts_last_24h, transaction_velocity, amount_deviation_score, is_night_transaction, and user_kyc_status. The repository says these signals participate in its synthetic label rule [2]. Diagnostic results therefore measure label-mechanism dependence, not independent real-world fraud evidence.")
h("3.3 Split, models, and decision rule", 2)
p("After sorting, rows 1-14,000 (70%) train the models, rows 14,001-17,000 (15%) select the decision threshold, and rows 17,001-20,000 (15%) are held out for final evaluation. Median imputation, missingness indicators, standardization, and one-hot encoding are fitted within each training pipeline. Logistic Regression uses balanced class weights; Random Forest uses 200 trees, minimum leaf size 5, and balanced subsampling; XGBoost uses 220 trees, depth 3, learning rate 0.05, subsampling 0.9, column sampling 0.9, L2 regularization 3, and the training negative-to-positive ratio as positive weight. Random seed is 42. These fixed settings were selected before looking at test metrics; there was no test-set hyperparameter search.")
p("The operating threshold is the validation probability cut-off maximizing fraud-class F1, with ties resolved toward the higher threshold. On the test set we report average precision (AP, area under the precision-recall curve), ROC-AUC, precision, recall, F1, false-positive rate, and the four confusion-matrix counts. Because an organization may review only a limited queue, we also rank all test transactions and inspect the highest-scoring 5% (150 alerts). A prevalence-only random ranking has expected AP equal to the test fraud share, 124/3,000 = 0.0413. We use the average precision definition implemented in scikit-learn. Validation and test thresholds are not re-tuned after the held-out results are seen.")
p("Implementation: Python 3.13.1, pandas 2.3.3, NumPy 2.4.6, scikit-learn 1.8.0, and XGBoost 3.1.3. The accompanying script records the complete feature list and model settings.")
h("3.4 Ethics and study boundaries", 2)
p("The source repository describes the records as fully synthetic and CC0 [2]. No personal financial records, human participants, or live payment decisions are involved. The study cannot measure actual fraud loss, consumer friction, latency at payment-network scale, or generalization to unseen attackers. A model with synthetic labels should not be used to block payments without an independently governed real-data evaluation.")

h("4 Results")
h("4.1 Dataset audit", 2)
p("Table 1 confirms the earlier reports' core counts and documents the chronological partitions. The test period contains 124 fraud-labelled transactions, a 4.13% prevalence. The negative supplied recency values are too common to treat as isolated noise, so the field is not used.")
caption("Table 1. Verified transaction-table profile and chronological split. All counts refer to synthetic records.", before_table=True)
tbl(["Measure", "Observed value"], [
    ("Total transactions / positive labels", "20,000 / 763 (3.815%)"),
    ("Train / validation / test", "14,000 / 3,000 / 3,000"),
    ("Positive labels by split", "517 / 122 / 124"),
    ("Supplied recency: negative / missing", "8,877 / 2,335"),
    ("Missing velocity / deviation", "393 / 367"),
    ("Test period", "6 Nov 2024 19:09 to 30 Dec 2024 22:31"),
], [3.1,3.7])
p("The repository states that new-device, IP-location mismatch, and night indicators are label-rule inputs [2]. Their positive-label rates differ within the data: new_device_flag = 1 has 160/1,296 (12.35%) versus 603/18,704 (3.22%) when 0; IP mismatch = 1 has 75/769 (9.75%) versus 688/19,231 (3.58%). These are descriptive associations with generated labels, not causal effects or estimates of real fraud.")
h("4.2 Future-period model ranking", 2)
p("Table 2 and Figure 1 answer RQ1 and RQ2. The restricted XGBoost history model has AP 0.045, near the 0.041 prevalence baseline and below the Random Forest history model's 0.051. Adding strictly past sender and receiver history does not improve XGBoost AP over its core-only version (0.045 versus 0.048). In contrast, the XGBoost diagnostic model that receives label-rule fields reaches AP 0.098 and ROC-AUC 0.689. A paired 1,500-resample bootstrap by sender ID gives a descriptive 95% interval of 0.030 to 0.085 for its AP difference over restricted XGBoost; this interval measures test-sample variation under the same synthetic generator, not deployment uncertainty.")
caption("Table 2. Final held-out test ranking. AP is average precision; all values were computed on 3,000 future synthetic transactions.", before_table=True)
tbl(["Model", "Inputs", "AP", "ROC-AUC", "Top 5% true labels"], [
    ("Logistic Regression", "Core + past behavior", "0.045", "0.524", "7 / 150"),
    ("Random Forest", "Core + past behavior", "0.051", "0.539", "7 / 150"),
    ("XGBoost", "Core only", "0.048", "0.531", "9 / 150"),
    ("XGBoost", "Core + past behavior", "0.045", "0.503", "5 / 150"),
    ("XGBoost diagnostic", "History + label-rule fields", "0.098", "0.689", "23 / 150"),
], [1.45,1.95,.55,.90,1.90])
fig("analysis/figure_1_precision_recall.png", "Figure 1. Test precision-recall curves. The dashed line is the test positive-label prevalence (0.0413).", width=6.35)
h("4.3 Thresholded results and review capacity", 2)
p("Table 3 reports the validation-selected F1 threshold applied unchanged to the held-out test set. The diagnostic model finds 41 of 124 fraud labels but produces 302 false alerts; its precision is 11.95%. The restricted XGBoost history model finds 15 and produces 316 false alerts. These thresholded results show why ROC-AUC alone would be insufficient. At a 5% review capacity, Figure 2 shows that the diagnostic model retrieves 23 of 124 positive labels, leaving 101 outside the queue. Of its 150 alerts, 127 are false relative to the synthetic label.")
caption("Table 3. Held-out confusion matrices and fraud-class metrics at thresholds chosen on validation F1.", before_table=True)
tbl(["Model", "TP", "FP", "FN", "TN", "Precision", "Recall", "F1"], [
    ("Logistic + history", 33, 622, 91, 2254, "0.050", "0.266", "0.085"),
    ("Forest + history", 44, 782, 80, 2094, "0.053", "0.355", "0.093"),
    ("XGB core", 33, 654, 91, 2222, "0.048", "0.266", "0.081"),
    ("XGB + history", 15, 316, 109, 2560, "0.045", "0.121", "0.066"),
    ("XGB diagnostic", 41, 302, 83, 2574, "0.120", "0.331", "0.176"),
], [1.45,.62,.62,.62,.72,1.13,.99,.75])
p("Raw scores are not calibrated probabilities: test Brier scores are 0.205 for restricted XGBoost history and 0.170 for the diagnostic model, compared with 0.0396 for a constant score equal to training prevalence. All five models scored the 3,000-row test batch in under 0.05 seconds on this laptop; that batch timing is not a measurement of end-to-end payment-system latency.")
fig("analysis/figure_2_review_capacity.png", "Figure 2. Fraud-labelled transactions in a fixed 150-alert test queue. The remainder of each queue is false alerts against the synthetic label.")

h("5 Discussion")
h("5.1 Interpretation and comparison with earlier work", 2)
p("The expected value of earlier transaction aggregation [6]-[8] does not appear in this dataset under the tested features and split. This is a result about this generator, not a refutation of behavioral fraud detection. The dataset documentation describes fraud labels as a weighted function of present risk indicators [2]; the improvement from 0.045 to 0.098 AP when such fields are supplied is consistent with that mechanism. The remaining modest AP suggests that the documented signals are incomplete or noisy proxies for the underlying label process. We cannot reconstruct the full generator rule from the CSV alone.")
p("The result supports warnings in prior work about dataset quality [18], [19], temporal shift [9], [27], and delayed operational feedback [4]. It also explains why higher-capacity models, deep sequences, or temporal graphs [8], [11]-[13] should not be assumed to fix this benchmark: the key uncertainty is what the label means. Even the strongest diagnostic model yields 127 false alerts in a 150-case review queue, connecting the result to capacity-aware human review [14], [22].")
h("5.2 Practical implications", 2)
p("A useful research or deployment gate should have three stages. First, record precisely when each feature becomes available; final status and after-transaction balance are not valid authorization-time inputs. Second, map each label's provenance and separate inputs used to create synthetic labels from independent predictors. Third, assess precision, recall, and cost at an explicit review capacity and on later time periods. The present experiment passes the transparency and reproducibility gate but does not pass an evidence gate for automatic blocking. If a prototype is built, its output should be a research risk score for analyst review, with no claim of live fraud prevention.")
h("5.3 Limitations and future research", 2)
p("This study uses one synthetic transaction table from a single source. The source repository's synthetic labels are not adjudicated fraud outcomes, and its generator code and unobserved random process are not independently validated here. Several profile values may themselves summarize the entire simulated year, so we deliberately omitted the user and merchant joins. The 3,000-row test set contains only 124 positive labels, and its distribution may resemble training because all rows come from one generator. The bootstrap interval is descriptive and cannot cover dataset shift, adversarial adaptation, changing label prevalence, or reviewer actions. We used fixed model settings and a validation F1 threshold; other configurations might change the within-dataset ranking.")
p("The next study should obtain a permissioned, de-identified transaction stream with authorization-time feature timestamps, delayed confirmed outcomes, and documented review decisions. Evaluation should use multiple future windows, a held-out institution or region where possible, analyst capacity and consumer-friction costs, calibration, and label-delay sensitivity.")
p("An independent simulator could test whether the protocol detects a changed attack mechanism. Such work is required before any real-time deployment claim.")

h("6 Conclusion")
p("On the 20,000-row synthetic UPI-like dataset, the strongest restricted history model achieved only 0.051 average precision, and XGBoost with causal history achieved 0.045 against a 0.041 test prevalence baseline. XGBoost supplied with fields named in the label rule reached 0.098 AP and found 23 of 124 fraud-labelled cases in a 150-alert queue. The dataset is therefore useful for an auditable student experiment, but its labels and measured alert burden do not support a claim of reliable live UPI fraud detection. The paper's substantive result is the measured dependence on synthetic label-generation signals and a replicable way to expose it.")

h("Acknowledgments")
p("The authors thank their course instructor for the staged research-paper guidance. No external funding or proprietary financial data were used.")
h("Declarations")
p("Funding: None reported. Conflicts of interest: None reported. Data availability: The synthetic source dataset is public at [2]; the exact transaction CSV is identified by the Git blob SHA-1 in Section 3.1. Code and test outputs accompanying this paper reproduce all reported numbers. Author contributions: The authors are listed as in the dataset finalization report; individual contribution roles were not documented.")

ref_heading = h("References")
ref_heading.paragraph_format.page_break_before = True
refs = [
    "[1] National Payments Corporation of India, UPI Product Statistics, FY 2026-27, September 2026. https://www.npci.org.in/product/upi/product-statistics?financialYear=2026-27",
    "[2] iamgokulchowdary, UPI Transactions Dataset - Fraud Detection & Spending Analytics, GitHub repository, 2026. https://github.com/iamgokulchowdary/UPI-Fraud-Detection-System",
    "[3] P. Hajek, M. Z. Abedin, and U. Sivarajah, Fraud Detection in Mobile Payment Systems using an XGBoost-based Framework, Information Systems Frontiers 25, 1985-2003, 2023. https://doi.org/10.1007/s10796-022-10346-6",
    "[4] A. Dal Pozzolo et al., Credit card fraud detection and concept-drift adaptation with delayed supervised information, IJCNN, 2015. https://doi.org/10.1109/IJCNN.2015.7280527",
    "[5] F. Carcillo et al., Combining unsupervised and supervised learning in credit card fraud detection, Information Sciences 557, 317-331, 2021. https://doi.org/10.1016/j.ins.2019.05.042",
    "[6] C. Whitrow, D. J. Hand, P. Juszczak, D. Weston, and N. M. Adams, Transaction aggregation as a strategy for credit card fraud detection, Data Mining and Knowledge Discovery 18, 30-55, 2009. https://doi.org/10.1007/s10618-008-0116-z",
    "[7] A. Correa Bahnsen, D. Aouada, A. Stojanovic, and B. Ottersten, Feature engineering strategies for credit card fraud detection, Expert Systems with Applications 51, 134-142, 2016. https://doi.org/10.1016/j.eswa.2015.12.030",
    "[8] J. Jurgovsky et al., Sequence classification for credit-card fraud detection, Expert Systems with Applications 100, 234-245, 2018. https://doi.org/10.1016/j.eswa.2018.01.037",
    "[9] Y. Lucas et al., Dataset shift quantification for credit card fraud detection, arXiv:1906.06977, 2019. https://arxiv.org/abs/1906.06977",
    "[10] R. Deng and N. Ruan, FraudJudger: Real-World Data Oriented Fraud Detection on Digital Payment Platforms, arXiv:1909.02398, 2019. https://arxiv.org/abs/1909.02398",
    "[11] J. Jiang et al., Spade: A Real-Time Fraud Detection Framework on Evolving Graphs, Proceedings of the VLDB Endowment, 2022. https://arxiv.org/abs/2211.06977",
    "[12] H. Khaleghpour and B. McKinney, Leakage Safe Graph Features for Interpretable Fraud Detection in Temporal Transaction Networks, arXiv:2603.06632, 2026. https://arxiv.org/abs/2603.06632",
    "[13] Z. Zhang, L. Song, E. Bao, X. Lv, and X. Wang, ATM-GAD: Adaptive Temporal Motif Graph Anomaly Detection for Financial Transaction Networks, arXiv:2508.20829, 2025. https://arxiv.org/abs/2508.20829",
    "[14] J. V. Alves et al., FiFAR: A Fraud Detection Dataset for Learning to Defer, arXiv:2312.13218, 2023. https://arxiv.org/abs/2312.13218",
    "[15] T. Saito and M. Rehmsmeier, The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets, PLOS ONE 10(3), e0118432, 2015. https://doi.org/10.1371/journal.pone.0118432",
    "[16] J. Davis and M. Goadrich, The Relationship Between Precision-Recall and ROC Curves, ICML, 233-240, 2006. https://doi.org/10.1145/1143844.1143874",
    "[17] Y. Lucas and J. Jurgovsky, Credit card fraud detection using machine learning: A survey, arXiv:2010.06479, 2020. https://arxiv.org/abs/2010.06479",
    "[18] C. Bockel-Rickermann, T. Verdonck, and W. Verbeke, Fraud Analytics: A Decade of Research - Organizing Challenges and Solutions in the Field, arXiv:2212.04329, 2022. https://arxiv.org/abs/2212.04329",
    "[19] P. Grover et al., Fraud Dataset Benchmark and Applications, arXiv:2208.14417, 2022. https://arxiv.org/abs/2208.14417",
    "[20] E. A. Lopez-Rojas, A. Elmir, and S. Axelsson, PaySim: A Financial Mobile Money Simulator for Fraud Detection, EMSS, 2016. https://www.msc-les.org/proceedings/emss/2016/EMSS2016_249.pdf",
    "[21] F. den Hengst, E. Acar, and S. Visbeek, Explainable Fraud Detection with Deep Symbolic Classification, arXiv:2312.00586, 2023. https://arxiv.org/abs/2312.00586",
    "[22] H. Mozannar and D. Sontag, Consistent Estimators for Learning to Defer to an Expert, ICML, PMLR 119, 7076-7087, 2020. https://proceedings.mlr.press/v119/mozannar20b.html",
    "[23] N. V. Chawla, K. W. Bowyer, L. O. Hall, and W. P. Kegelmeyer, SMOTE: Synthetic Minority Over-sampling Technique, Journal of Artificial Intelligence Research 16, 321-357, 2002. https://doi.org/10.1613/jair.953",
    "[24] L. Breiman, Random Forests, Machine Learning 45, 5-32, 2001. https://doi.org/10.1023/A:1010933404324",
    "[25] T. Chen and C. Guestrin, XGBoost: A Scalable Tree Boosting System, KDD, 785-794, 2016. https://doi.org/10.1145/2939672.2939785",
    "[26] H. He and E. A. Garcia, Learning from Imbalanced Data, IEEE Transactions on Knowledge and Data Engineering 21(9), 1263-1284, 2009. https://doi.org/10.1109/TKDE.2008.239",
    "[27] J. Gama, I. Zliobaite, A. Bifet, M. Pechenizkiy, and A. Bouchachia, A Survey on Concept Drift Adaptation, ACM Computing Surveys 46(4), 2014. https://doi.org/10.1145/2523813",
]
for ref in refs:
    x = p(ref)
    x.paragraph_format.left_indent = Inches(.24)
    x.paragraph_format.first_line_indent = Inches(-.24)
    x.paragraph_format.space_after = Pt(3)
    for run in x.runs: run.font.size = Pt(12)

h("Appendix A  Annotated literature matrix")
p("The following 25-paper matrix records each study's method and its main conclusion or implication in two concise sentences. It extends the thematic review in Section 2; references [1] and [2] are contextual data sources rather than research papers.")
matrix = [
("[3] Hajek et al. (2023)", "Method: tested an XGBoost-based mobile-payment fraud framework with imbalance and cost considerations. Conclusion: model assessment should consider financial impact alongside classification quality."),
("[4] Dal Pozzolo et al. (2015)", "Method: compared sliding-window and ensemble fraud systems using investigator feedback and delayed labels. Conclusion: separating these feedback streams improved alert precision on real card data."),
("[5] Carcillo et al. (2021)", "Method: combined supervised card-fraud models with unsupervised outlier scores at different granularities. Conclusion: selected outlier scores improved precision-recall performance, but adding many scores could hurt."),
("[6] Whitrow et al. (2009)", "Method: aggregated cardholders' prior transactions and evaluated fraud classifiers with a cost measure. Conclusion: historical aggregation can outperform isolated transaction features."),
("[7] Bahnsen et al. (2016)", "Method: added periodic and aggregated features and evaluated cost-sensitive card fraud detection. Conclusion: feature engineering and financial costs matter when comparing models."),
("[8] Jurgovsky et al. (2018)", "Method: framed card fraud as sequence classification with LSTM transaction histories. Conclusion: sequential context can add information beyond transaction-level features."),
("[9] Lucas et al. (2019)", "Method: quantified day-to-day dataset shift in real card transactions and used shift as a feature. Conclusion: calendar-linked shift was observable and modestly improved detection."),
("[10] Deng and Ruan (2019)", "Method: used adversarial autoencoding and clustering with limited labels on digital-payment users. Conclusion: FraudJudger reported improved detection with only 10% labeled training data."),
("[11] Jiang et al. (2022)", "Method: maintained dense subgraph statistics incrementally in evolving transaction graphs. Conclusion: Spade reduced graph-update time enough for near-real-time fraud-community analysis."),
("[12] Khaleghpour and McKinney (2026)", "Method: computed graph descriptors using only edges available at each historical timestep. Conclusion: causal graph features supported interpretable ranking without look-ahead leakage."),
("[13] Zhang et al. (2025)", "Method: learned temporal motifs and adaptive windows in a graph anomaly detector. Conclusion: temporal network context improved detection against selected graph baselines."),
("[14] Alves et al. (2023)", "Method: released FiFAR with synthetic analyst predictions and capacity constraints for learning to defer. Conclusion: fraud triage methods need explicit human workload limits."),
("[15] Saito and Rehmsmeier (2015)", "Method: compared ROC and precision-recall plots on imbalanced classification cases. Conclusion: precision-recall plots expose rare-positive performance more directly."),
("[16] Davis and Goadrich (2006)", "Method: derived relationships between ROC and precision-recall spaces. Conclusion: curve dominance transfers between spaces, while class skew changes the practical interpretation of precision."),
("[17] Lucas and Jurgovsky (2020)", "Method: surveyed card-fraud data, metrics, drift, and sequential modeling. Conclusion: realistic evaluation must account for imbalance and changing transaction behavior."),
("[18] Bockel-Rickermann et al. (2022)", "Method: systematically organized nearly 300 fraud-analytics studies from 2011-2020. Conclusion: limited public data and inconsistent evaluation remain major research obstacles."),
("[19] Grover et al. (2022)", "Method: assembled Fraud Dataset Benchmark with standardized loading and splits across fraud tasks. Conclusion: consistent benchmark protocols improve comparison but do not remove domain-specific limitations."),
("[20] Lopez-Rojas et al. (2016)", "Method: developed PaySim to generate mobile-money transactions from simulated financial behavior. Conclusion: simulation supports fraud-control experiments when real data cannot be shared."),
("[21] den Hengst et al. (2023)", "Method: applied deep symbolic classification to fraud detection on PaySim. Conclusion: interpretable expressions can be competitive on that benchmark, with synthetic transfer limitations."),
("[22] Mozannar and Sontag (2020)", "Method: studied predictors that either decide or defer to an expert with side information. Conclusion: jointly learning deferral can improve human-AI decisions under appropriate assumptions."),
("[23] Chawla et al. (2002)", "Method: created synthetic minority examples and combined them with majority undersampling. Conclusion: SMOTE improved selected imbalanced-classification ROC results, but resampling must stay within training data."),
("[24] Breiman (2001)", "Method: combined randomized decision trees into a forest. Conclusion: tree diversity can reduce prediction error, providing a strong tabular baseline."),
("[25] Chen and Guestrin (2016)", "Method: built a scalable regularized tree-boosting system. Conclusion: XGBoost offers efficient nonlinear tabular modeling, subject to the quality of its labels and features."),
("[26] He and Garcia (2009)", "Method: reviewed data-level, algorithm-level, and evaluation approaches for class imbalance. Conclusion: rare-class learning requires methods and metrics aligned with the task."),
("[27] Gama et al. (2014)", "Method: surveyed adaptive learning under changes in the feature-target relationship. Conclusion: temporal drift requires explicit monitoring and evaluation rather than a one-time random split."),
]
for lead, text in matrix:
    x = p(lead + "  " + text, boldlead=lead)
    x.paragraph_format.space_after = Pt(3.2)
    for run in x.runs: run.font.size = Pt(12)

doc.core_properties.title = "Testing What a Synthetic UPI Fraud Detector Learns from Transaction and Behavioral Signals"
doc.core_properties.author = "Abhishek A; Channaveer S; Roshan Kumar C"
doc.core_properties.subject = "Chronological evaluation of a synthetic UPI fraud dataset"
path = OUT / "UPI_Fraud_Research_Paper_Final.docx"
doc.save(path)
print(path)
