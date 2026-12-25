"""Create the full submission PDF from generated anonymized summaries.
Usage: python analysis/make_report.py src/data /path/to/zippto_report.pdf
Requires reportlab. All input numbers come from build_analysis.py outputs.
"""
from pathlib import Path
import sys,json,subprocess,html
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,KeepTogether
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

DATA=Path(sys.argv[1]);OUT=Path(sys.argv[2]);OUT.parent.mkdir(parents=True,exist_ok=True)
e=json.loads((DATA/'experiment.json').read_text());d=json.loads((DATA/'dashboard.json').read_text());answers=json.loads((DATA/'answers.json').read_text())
for name,query in [('Regular','DejaVu Sans'),('Bold','DejaVu Sans:style=Bold'),('Mono','DejaVu Sans Mono')]:
 path=subprocess.check_output(['fc-match','-f','%{file}',query],text=True).strip();pdfmetrics.registerFont(TTFont(name,path))
INK=colors.HexColor('#263e36');GREEN=colors.HexColor('#246956');MUTED=colors.HexColor('#64776f');PALE=colors.HexColor('#eff6f1');LINE=colors.HexColor('#dce7df');CORAL=colors.HexColor('#bc553a')
styles={'eyebrow':ParagraphStyle('eyebrow',fontName='Bold',fontSize=7.5,leading=10.5,textColor=GREEN,spaceAfter=14),'title':ParagraphStyle('title',fontName='Bold',fontSize=26,leading=34,textColor=INK,spaceAfter=14),'sub':ParagraphStyle('sub',fontName='Regular',fontSize=10,leading=16,textColor=MUTED,spaceAfter=18),'h2':ParagraphStyle('h2',fontName='Bold',fontSize=12,leading=18,textColor=INK,spaceBefore=11,spaceAfter=6),'body':ParagraphStyle('body',fontName='Regular',fontSize=8.5,leading=13,textColor=INK,spaceAfter=7),'small':ParagraphStyle('small',fontName='Regular',fontSize=7.7,leading=12,textColor=MUTED,spaceAfter=7),'code':ParagraphStyle('code',fontName='Mono',fontSize=7,leading=11,textColor=INK,spaceAfter=8),'cell':ParagraphStyle('cell',fontName='Regular',fontSize=7.5,leading=10.5,textColor=INK),'head':ParagraphStyle('head',fontName='Bold',fontSize=7.5,leading=10.5,textColor=GREEN)}
story=[]
def p(text,style='body'): return Paragraph(text,styles[style])
def add(text,style='body'): story.append(p(text,style))
def heading(tag,title,subtitle):add(tag,'eyebrow');add(title,'title');add(subtitle,'sub')
def table(rows,widths):
 data=[[p(html.escape(str(v)),'head' if i==0 else 'cell') for v in row] for i,row in enumerate(rows)]
 t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT');t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),PALE),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,-1),.4,LINE)]));story.append(t)
def new():story.append(PageBreak())
fmt=lambda n:f'₹{n:,.2f}'
pv=lambda n:'<0.0001' if n<.0001 else f'{n:.4f}'
get=lambda band:d['filters'][f'all|{band}|all|all']
night=get('night');day=get('day')
heading('01 / CFO DECISION MEMO','Keep the night.<br/>Fix the model.','Zippto Night Owl · 28 September–22 November 2026 · INR')
add('Decision: do not scale universal free night delivery.','h2')
add('Retain a tightly measured night-service pilot, restore the delivery fee, and prioritize utilization and operating-cost improvements before expansion. Start with Bengaluru and Mumbai, which are closest to break-even — neither is margin-positive yet.')
for h,text in [('Evidence 1 — Demand exists, but repeat is not incrementality.','29,343 night orders represent 16.89% of launch-period delivered volume. 85.72% of customers with a night order placed at least two. This is a selected-buyer repeat measure, not an experimental retention effect.'),('Evidence 2 — Every city loses money at night.',f'Night contribution is {fmt(night["cm"]/night["orders"])} per order versus {fmt(day["cm"]/day["orders"])} for day. The full 896-store-night calendar costs ₹2,060,800. Hyderabad is weakest at −₹54.67/order.'),('Evidence 3 — Free delivery buys expensive, fading frequency.','Free delivery increases night orders per assigned user by 14.85% (95% CI 9.99%–19.72%), but reduces contribution by ₹19.43 per assigned user. Conversion and AOV differences are inconclusive. Weekly frequency lift falls from 36.57% in W9 to −0.03% in W16.')]:add(h,'h2');add(text)
add('Risks and next decision gates','h2');add('Eight weeks do not establish lifetime value. Allocation of store-night costs is not the same as avoidable cash cost; scaling demand changes cost per order. The novelty contrast is exploratory. A small signup-tenure imbalance exists. No taxes, daytime fixed-store costs or corporate overhead were supplied.')
add('Run a fee-restoration follow-up with a retained control group. Require positive city-night contribution and stable late-period incremental demand before expansion; monitor on-time delivery and refund rates. No forecast or long-run profitability has been assumed.')
new();heading('02 / FOUNDATION & UNIT ECONOMICS','Every cost. Every row.','Cleaning decisions and accounting are explicit and reproducible.')
table([['Cleaning step','Rows','Treatment'],['Raw input','340,249','All statuses and tests'],['Order-ID duplicates','3,702 removed','Normalize first; 336,547 unique IDs remain'],['Unique tests','900 removed','870 delivered + 30 cancelled'],['Non-test cancellations','8,661','Exclude from delivered analysis'],['Unique refunds','10,005','Keep separate; every refund links to a delivered order'],['Clean delivered','316,981','All 16 weeks; 173,726 since launch']], [150,90,275])
add('UTC and city corrections','h2');add('102,224 raw legacy_pos rows end in Z and are converted to Asia/Kolkata. App timestamps are already IST. 102,359 raw city strings require alias/case/whitespace normalization; all resulting cities agree with stores. Normalize before deduplicating: exact raw-row matching alone removes only 1,133 rows, missing 2,569 reformatted duplicates. There are no conflicting normalized duplicate business fields. Counts overlap and should not be added.')
add('Contribution bridge, since launch','h2')
table([['INR','Night','Day'],['Net GMV',fmt(night['netGmv']),fmt(day['netGmv'])],['Net revenue after discounts',fmt(night['revenue']),fmt(day['revenue'])],['Rider cost',fmt(night['rider']),fmt(day['rider'])],['Packaging cost',fmt(night['packaging']),fmt(day['packaging'])],['Store-night overhead',fmt(night['store']),fmt(day['store'])],['Contribution / order',fmt(night['cm']/night['orders']),fmt(day['cm']/day['orders'])]], [205,155,155])
add('Revenue = 22% × (GMV − refunded GMV − discount) + delivery fee. Refunds are attributed to original order placement/city/hour band, not refund date, and do not create extra orders or fulfillment costs. All 16 enabled stores are charged ₹2,300 for all 56 nights, including zero-order nights; zero such empty nights occur in this input. Refund-only dates after 22 November do not extend store costs.','small')
add('Refund assumption: the cost sheet does not specify refund recovery. We apply its 22% formula to net GMV, retain delivery fees and charge fulfillment once. Ignoring refunds gives −₹21.52/night order versus −₹24.36; the loss-making decision is unchanged.','small')
new();heading('03 / RANDOMIZED EXPERIMENT','Frequency is not profitability.','Intent-to-treat: all 42,000 assignments, including customers with zero orders.')
rows=[['Metric','Control','Free delivery','Difference [95% CI]','p-value']]
for m in e['metrics']:
 conv=m['name']=='Night conversion';cash='margin' in m['name'] or 'AOV' in m['name']
 f=(lambda v:f'{v*100:.3f}%') if conv else fmt if cash else (lambda v:f'{v:.4f}')
 delta=f"{m['difference']*100:.3f} pp [{m['low']*100:.3f}, {m['high']*100:.3f}]" if conv else f"{f(m['difference'])} [{f(m['low'])}, {f(m['high'])}]"
 rows.append([m['name'],f(m['control']),f(m['free']),delta,pv(m['p'])])
table(rows,[114,78,78,175,70])
add('Primary interpretation','h2');add('Free delivery produces 0.746706 night orders/assigned user versus 0.650129 in control: +14.8550%. A delta-method 95% lift CI is +9.9865% to +19.7235%. Absolute frequency effect: +0.0966 [0.0670, 0.1262] orders/user. Conversion changes only +0.353 percentage points and is not statistically conclusive. AOV is also inconclusive. Margin/assigned user and margin/order both worsen.')
add('Randomization checks','h2');add(f'Control: {e["controlUsers"]:,} assignments; free delivery: {e["freeUsers"]:,}. Sample-ratio mismatch versus 50/50: chi-square p={e["srmP"]:.4f}. City assignment balance: chi-square p={e["cityBalanceP"]:.4f}. Pre-launch delivered orders/user: SMD −0.0021, p=0.8257. Signup tenure is 2.95 days lower in treatment (SMD −0.0255, p=0.0088): small standardized imbalance, not “perfect randomization.”')
table([['City','Control assigned','Free-delivery assigned']]+[[r['city'],r['control'],r['free']] for r in e['cityAssignments']],[185,165,165])
add('Methods and limitations','h2');add(e['method']);add('Tests are descriptive secondary readouts without multiplicity correction. Confidence intervals for AOV and margin/order use customer-level ratio influence functions, not independent-order standard errors. Group store cost is allocated by its order share within each store-night. That accounting allocation is partly driven by treatment-induced demand; report both per-user and per-order outcomes.','small')
new();heading('04 / NOVELTY, VALIDATION & AI JUDGMENT','The early lift does not last.','A weekly readout and an honest account of uncertainty and AI assistance.')
table([['Week','Control freq.','Free freq.','Lift','Abs. effect [95% CI]']]+[[f'W{w["week"]}',f'{w["control"]:.4f}',f'{w["free"]:.4f}',f'{w["lift"]:.2f}%',f'{w["difference"]:.4f} [{w["low"]:.4f}, {w["high"]:.4f}]'] for w in e['weekly']],[55,95,95,70,200])
add('Exploratory novelty contrast','h2');add(f'Compare each user’s total frequency in W15–16 with W9–10, then compare that paired change across randomized arms. Change in absolute treatment effect = {e["novelty"]["difference"]:.4f} orders/assigned user; 95% CI [{e["novelty"]["low"]:.4f}, {e["novelty"]["high"]:.4f}], p={pv(e["novelty"]["p"])}. The contrast was selected after inspecting the weekly pattern; it is exploratory, not a preregistered primary endpoint.')
add('Where AI helped','h2');add('AI drafted the cleaning/answer SQL, surfaced timezone and refund edge cases, generated the interactive dashboard and report, and calculated experimental readouts. The CFO recommendation is a proposed evidence-backed decision, not a statement of an already approved business policy.')
add('How the output was checked','h2');add('All 12 answers were independently recomputed in pandas and matched against DuckDB. Checks cover normalized duplicate fields, launch-midnight conversion, the exclusive 04:00 boundary, refund linkage, assignment uniqueness, night-enabled store eligibility, and full calendar-cost reconciliation. Browser checks exercise the dashboard filters, page navigation and downloads.')
add('One misleading AI-assisted result, corrected','h2');add('The raw SELECT DISTINCT counter-check returns only 1,133 duplicate removals. Treating that as Q10’s answer would be wrong: 2,569 additional duplicate order IDs use city or timestamp formatting differences. Normalization plus order-ID deduplication yields the verified 3,702 removals. The failed raw-row approach is retained as an explanation of why normalization matters, not as the final answer.')
add('Submission and privacy','h2');add('The dashboard ships only anonymized aggregate summaries — no raw order/customer identifiers. Run the included SQL and Python scripts from the supplied extracted dataset. The app is ready for publication; public dashboard and GitHub links must be supplied after publishing/creating the repository. Raw uploaded data has not been published. Optional forecast and ask-the-data features were not included.','small')
# Exact answer plus query, three questions per appendix page.
for offset in range(0,12,3):
 new();heading(f'0{5+offset//3} / ANSWERS & EXACT QUERIES',f'Questions {offset+1}–{offset+3}.','Shared cleaned tables are defined in zippto_answers.sql. Monetary fields are INR.')
 for a in answers[offset:offset+3]:
  add(f'{a["number"]:02d}. {html.escape(a["question"])}','h2')
  result=[]
  for row in a['rows']:
   values=[]
   for k,v in row.items():
    if isinstance(v,float):v=f'{v:,.6f}'.rstrip('0').rstrip('.')
    values.append(f'{k.replace("_"," ")}: {v}')
   result.append('; '.join(values))
  add(html.escape(' | '.join(result)))
  add('Producing DuckDB query','small');add(html.escape(a['query']),'code')
 if offset==9:add('Q10 counts excess duplicate rows across all statuses; 3,477 delivered, 102 cancelled and 123 refunded. Q11 counts raw rows before any cleaning. Q12 uses every assigned user; zero-order users remain in the denominator.','small')
def footer(canvas,doc):
 canvas.setStrokeColor(LINE);canvas.line(40,42,555,42);canvas.setFont('Regular',7);canvas.setFillColor(MUTED);canvas.drawString(40,28,'ZIP PTO / NIGHT OWL     •     Verified dataset v1.1     •     All timestamps IST');canvas.drawRightString(555,28,f'{doc.page:02d}');canvas.setFont('Bold',7);canvas.setFillColor(GREEN);canvas.drawRightString(555,805,'ZIP PTO NIGHT OWL / BUSINESS ANALYSIS')
SimpleDocTemplate(str(OUT),pagesize=A4,rightMargin=40,leftMargin=40,topMargin=56,bottomMargin=58,title='Zippto Night Owl — Full Submission',author='Zippto Night Owl Analysis').build(story,onFirstPage=footer,onLaterPages=footer)
print(OUT,OUT.stat().st_size)
