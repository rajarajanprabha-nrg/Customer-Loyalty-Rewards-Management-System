"""Build the Excel-specific internship report from verified run artifacts."""
import json, os, math
from pathlib import Path
import pandas as pd
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, PageBreak, Table, TableStyle, KeepTogether
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER,TA_LEFT,TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon
from xml.sax.saxutils import escape
from PIL import Image as PILImage
BASE=Path(__file__).resolve().parent; O=BASE/'output'; W,H=A4; CW=W-144; CH=H-144
M=json.loads((O/'metrics.json').read_text());K=M['kpis'];C=M['classification'][-1]; META=json.loads((O/'excel_run_metadata.json').read_text())
assert K['members']==META['member_count']==1000 and META['total_rows']==57705
import hashlib
assert hashlib.sha256((BASE/'Customer_Loyalty_Dataset.xlsx').read_bytes()).hexdigest()==META['sha256']
STUDENT=os.getenv('STUDENT_ID','DAS018394')
NAME=os.getenv('STUDENT_NAME','Rajarajan Prabhakaran')
INTERNSHIP=os.getenv('INTERNSHIP_ID','8576')
REPO=os.getenv('DATASET_URL','https://github.com/rajarajanprabha-nrg/Customer-Loyalty-Rewards-Management-System/blob/main/Customer_Loyalty_Dataset.xlsx')
GITHUB=os.getenv('GITHUB_URL','https://github.com/rajarajanprabha-nrg/Customer-Loyalty-Rewards-Management-System')
DEST=Path(os.getenv('REPORT_PATH',str(BASE/'reports/AgentAI-060_Excel_Project_Report.pdf')))
DEST.parent.mkdir(exist_ok=True)
fontdir=Path('/usr/share/fonts/truetype/liberation2')
if not fontdir.exists():fontdir=Path('/usr/share/fonts/truetype/liberation')
for name,f in [('Serif','LiberationSerif-Regular.ttf'),('Serif-Bold','LiberationSerif-Bold.ttf'),('Serif-Italic','LiberationSerif-Italic.ttf')]:
    pdfmetrics.registerFont(TTFont(name,str(fontdir/f)))
pdfmetrics.registerFontFamily('Serif',normal='Serif',bold='Serif-Bold',italic='Serif-Italic',boldItalic='Serif-Bold')
INK=colors.HexColor('#223349');BLUE=colors.HexColor('#194a61');GRAY=colors.HexColor('#586574');LIGHT=colors.HexColor('#edf3f5')
style={
'body':ParagraphStyle('body',fontName='Serif',fontSize=12,leading=18,spaceAfter=8,alignment=TA_LEFT,textColor=INK),
'h1':ParagraphStyle('h1',fontName='Serif-Bold',fontSize=16,leading=21,spaceAfter=13,alignment=TA_CENTER,textColor=BLUE,keepWithNext=True),
'h2':ParagraphStyle('h2',fontName='Serif-Bold',fontSize=13,leading=18,spaceBefore=6,spaceAfter=6,alignment=TA_CENTER,textColor=BLUE,keepWithNext=True),
'cap':ParagraphStyle('caption',fontName='Serif-Italic',fontSize=10.5,leading=13,spaceBefore=5,spaceAfter=10,alignment=TA_CENTER,textColor=GRAY),
'table':ParagraphStyle('table',fontName='Serif',fontSize=11,leading=14,textColor=INK),
'th':ParagraphStyle('th',fontName='Serif-Bold',fontSize=11,leading=14,textColor=colors.white),
'center':ParagraphStyle('center',fontName='Serif',fontSize=12,leading=18,alignment=TA_CENTER,spaceAfter=8,textColor=INK),
'cover':ParagraphStyle('cover',fontName='Serif-Bold',fontSize=23,leading=30,alignment=TA_CENTER,spaceAfter=14,textColor=BLUE),
}
story=[]; page=0
def para(t,typ='body'):story.append(Paragraph(t,style[typ]))
def p(t):para(t)
def h(t):para(t,'h2')
def start(title=None):
    global page
    if page:story.append(PageBreak())
    page+=1
    if title:para(title,'h1')
def table(title,headers,rows,widths=None,pad=7):
    h(title)
    data=[[Paragraph(escape(str(v)),style['th']) for v in headers]]+[[Paragraph(escape(str(v)),style['table']) for v in row] for row in rows]
    t=Table(data,colWidths=widths or [CW/len(headers)]*len(headers),repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),BLUE),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#c9d4d8')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,LIGHT]),('LEFTPADDING',(0,0),(-1,-1),pad),('RIGHTPADDING',(0,0),(-1,-1),pad),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
    story.append(t);story.append(Spacer(1,11))
def fig(name,caption,maxh=230):
    path=O/name
    if not path.exists():raise FileNotFoundError(f'Required report evidence missing: {path}')
    im=PILImage.open(path);ratio=im.width/im.height;w=min(CW,maxh*ratio);ht=w/ratio
    story.append(Image(str(path),width=w,height=ht,hAlign='CENTER'));para(caption,'cap')
def diagram(kind):
    d=Drawing(CW,350);vs=colors.HexColor('#e4eef0')
    def box(x,y,w,h,lines):
        d.add(Rect(x,y,w,h,rx=9,ry=9,strokeColor=BLUE,fillColor=vs,strokeWidth=1.1))
        for i,line in enumerate(lines):d.add(String(x+w/2,y+h/2+(len(lines)-1)*6-i*12,line,fontName='Serif-Bold',fontSize=10.5,fillColor=INK,textAnchor='middle'))
    def arrow(x1,y1,x2,y2):
        d.add(Line(x1,y1,x2,y2,strokeColor=BLUE,strokeWidth=1.2));ang=math.atan2(y2-y1,x2-x1);a=6
        d.add(Polygon([x2,y2,x2-a*math.cos(ang-.5),y2-a*math.sin(ang-.5),x2-a*math.cos(ang+.5),y2-a*math.sin(ang+.5)],fillColor=BLUE,strokeColor=BLUE))
    if kind=='architecture':
        box(115,296,220,43,['Streamlit workspace','Excel-derived analytics and operations'])
        box(20,214,193,52,['Operational services','SQLite / FIFO / tier / audit'])
        box(238,214,193,52,['Analytics and model services','XGBoost / KMeans / SVD'])
        arrow(190,296,118,266);arrow(258,296,333,266)
        box(20,127,193,50,['Live SQLite state','Member / lots / vouchers'])
        box(238,127,193,50,['Excel workbook + DataFrames','Validated features / fitted models'])
        arrow(118,214,118,177);arrow(333,214,333,177)
        box(20,34,193,50,['Audit logs + exports','CSV and points PDF'])
        box(238,34,193,50,['Optional GenAI drafts','OpenAI or offline template'])
        arrow(118,127,118,84);arrow(333,127,333,84)
    else:
        steps=[['Member purchase / earn request'],['Validate positive amount and member'],['Expire aged lots; post earn event'],['Update live balance and tier eligibility'],['Filter and rank available rewards'],['Draft message and export audit record']]
        for i,l in enumerate(steps):
            y=310-i*55;box(70,y,312,37,l)
            if i<5:arrow(226,y,226,y-18)
        d.add(String(226,12,'Redemption branch: stock + balance + unique request -> FIFO deduction -> voucher',fontName='Serif',fontSize=9,fillColor=GRAY,textAnchor='middle'))
    story.append(d)
def foot(canvas,doc):
    canvas.saveState()
    inset=26
    canvas.setStrokeColor(BLUE)
    canvas.setLineWidth(0.85)
    canvas.rect(inset,inset,W-2*inset,H-2*inset,stroke=1,fill=0)
    canvas.setFont('Serif',10)
    canvas.setFillColor(GRAY)
    canvas.drawCentredString(W/2,40,str(doc.page))
    canvas.restoreState()
# 1
start();story.append(Spacer(1,85));para('DATA ALCOTT SYSTEMS','center');para('GenAI &amp; Agentic AI Internship','center');story.append(Spacer(1,22));para('CUSTOMER LOYALTY &amp;<br/>REWARDS MANAGEMENT SYSTEM','cover');para('Project Report  |  AgentAI-060','center');para('Excel-based implementation and evaluation','center');story.append(Spacer(1,30));para('Submitted by','center');para(f'<b>{escape(NAME)}</b>','center');para(f'Student ID: {escape(STUDENT)}','center');para(f'Internship ID: {escape(INTERNSHIP)}','center');para('Vellore Institute of Technology (VIT)','center')
# 2
start('Declaration')
story.append(Spacer(1,0))
p('I, '+escape(NAME)+', submit this project report titled <b>Customer Loyalty &amp; Rewards Management System</b> for internship task AgentAI-060. The report documents a synthetic-data prototype, the implemented software components, evaluation results obtained from its execution, and the limitations identified during validation. The data are generated for educational and demonstration purposes and do not represent actual retail customers.')
p('I understand that I must review the program, reproduce the outputs, follow the internship provider’s academic and disclosure requirements, and sign only if the declaration accurately represents my contribution. No claim is made that this project has been deployed in a commercial environment or that its projected business benefits have been realized.')
story.append(Spacer(1,24));para('Signature: ______________________________','body');para('Date: ______________________________','body')
start('Acknowledgement')
story.append(Spacer(1,0))
p('I would like to acknowledge Data Alcott Systems and the Free Internships Online platform for presenting a practical project that connects machine learning, customer analytics, and loyalty program management. I also acknowledge the developers and research communities behind Python, XGBoost, scikit-learn, SHAP, Streamlit, and other open-source libraries used in the implementation.')
p('The project provided an opportunity to understand how data processing, predictive modeling, business rules, controlled experimentation, and responsible use of generative AI can be combined within a single demonstrable retail solution.')
# 3
start('Abstract')
p('Customer loyalty programs generate large quantities of transactional, reward, and engagement data. However, points-based systems alone cannot identify customer risk, estimate future value, or determine which members are likely to respond incrementally to offers. This project develops an integrated Customer Loyalty &amp; Rewards Management System for retail and e-commerce as a reproducible prototype.')
p('The executed system imports 13 tables directly from an Excel workbook containing 57,705 records, including 1,000 members, 10,000 transactions, 20,000 points ledger events, 500 rewards and related loyalty data. The dataset is a reduced-scale synthetic demonstration. A transactional SQLite layer supports a member registry, tier progression, points expiry, finite stock, redemption validation and audit trails. The analytics pipeline combines XGBoost churn and lifetime value models, RFM-based KMeans segmentation, T-learner uplift estimation and a hybrid content/collaborative reward recommender. A Streamlit workspace provides role-scoped views, a what-if simulator, a live purchase demonstration, and optional LangChain/OpenAI message generation with an offline fallback.')
p(f'On chronological synthetic test snapshots, the churn classifier obtained ROC-AUC {C["roc_auc"]:.3f} and average precision {C["pr_auc"]:.3f}. The normalized LTV MAE was {M["ltv_normalized_mae"]:.2%}. The clustering silhouette was {M["silhouette"]:.3f}; the normalized Qini coefficient was {M["qini_coefficient"]:.3f} and reward Precision@5 was {M["recommendation_precision_at_5"]:.3f}. The uplift and recommendation quality targets were not achieved. Ten core automated tests passed. The results support the feasibility of the prototype but are not empirical evidence of business impact.')
p('<b>Keywords:</b> Loyalty, customer churn, customer lifetime value, RFM, XGBoost, uplift modeling, recommendation systems, generative AI, Streamlit.')
# 4
start('Table of Contents')
toc=[('Title Page', '1'), ('Declaration and Acknowledgement', '2–3'), ('Abstract', '4'), ('Table of Contents', '5'), ('List of Abbreviations, Figures and Tables', '6'), ('Introduction', '7'), ('Problem Statement', '8'), ('Existing System', '9'), ('Proposed System (Architecture and Flowchart)', '10–11'), ('Objectives', '12'), ('Scope of Work', '13'), ('Literature Survey', '14'), ('Methodology', '15–20'), ('Results and Discussion', '21–36'), ('Conclusion', '37'), ('Future Scope', '38'), ('References', '39'), ('Dataset Link', '40')]
table('Report sections',['Section','Page'],toc,[CW-65,65])
# 5
start('List of Abbreviations, Figures and Tables')
table('Abbreviations',['Term','Meaning'],[('AUC','Area under the curve'),('CLV / LTV','Customer lifetime value'),('CTA','Call to action'),('FIFO','First in, first out'),('KPI / NPS','Key performance indicator / Net Promoter Score'),('LLM','Large language model'),('MAE','Mean absolute error'),('RFM','Recency, frequency, monetary value'),('RBAC / ROI','Role-based access control / return on investment'),('SHAP / SVD','SHapley Additive exPlanations / singular value decomposition')],[110,CW-110])
h('Figures')
p('Figures 1–2: system architecture and flowchart (pp. 10–11). Figures 3–15: accuracy, precision/recall/F1, confusion matrix, ROC, loss, importance, LTV, SHAP, segments, Qini, tier distribution, ROI and uplift groups (pp. 22–28). Figures 16–28: application views and live simulation (pp. 29–35).')
h('Tables')
p('Tables within the report include the contents list, abbreviations, existing/proposed comparison, dataset inventory, feature/validation design, acceptance metrics, scenario and experiment results, and verification checklist.')
# 6
start('Introduction')
p('Retail loyalty programs create a structured relationship between a business and its customers. Members receive incentives for purchases, referrals or other engagement and can exchange accumulated points for benefits. A program can also use membership tiers to recognize long-term engagement. The operational challenge is to maintain accurate balances while providing meaningful rewards rather than sending indiscriminate offers.')
p('Customer analytics introduces the ability to separate members by behavior. Recency, frequency and monetary value describe purchasing patterns, while engagement history indicates how customers interact with communication channels. Predicting churn helps prioritize retention attention, and forward LTV provides a basis for differentiating investment decisions. These predictions must be used with care: high churn risk does not by itself establish that a specific message will cause a customer to return.')
p('Uplift modeling addresses the decision of whether an intervention changes the probability of conversion. Recommendation systems address which reward is relevant and affordable. Generative AI provides a natural-language interface for explaining offers and milestones, but its output must be grounded in approved facts and logged for review.')
h('Project motivation')
p('The prototype brings operational and analytical functions together in one workspace: the member can earn and redeem points; the loyalty manager can monitor tiers and audit records; marketing can investigate segments and offers; the CMO can examine performance; and an administrator can simulate program changes. The software is designed to demonstrate these relationships on synthetic data before any real-world implementation.')
# 7
start('Problem Statement')
p('A conventional rules-only loyalty program may issue points and basic discounts without evaluating how different members behave. Manual member segmentation can be inconsistent, and static reward lists can recommend items that customers cannot afford or do not want. When a program does not account for points liabilities, redemption costs and incremental purchasing, it can increase activity without improving the business outcome.')
h('Core problem')
p('Design and implement a reproducible system capable of managing membership, points and reward transactions while using machine learning to estimate churn, forward customer value and incremental offer response. The system must support personalized recommendations, useful analytics and a controlled message-generation workflow.')
h('Key constraints')
p('Operational integrity requires a nonnegative point balance, no duplicate fulfillment, stock validation, expiry handling and recorded tier changes. Analytical integrity requires time-ordered model evaluation, an appropriate distinction between predictive and causal measures, and transparent reporting of unsuccessful targets. Generated content must not invent personal information.')
h('Success definition')
p('Success consists of working code, reproducible synthetic datasets, measurable model performance, application evidence, validated edge cases, a role-scoped interface and documentation. The provider specifies ROC-AUC, PR-AUC, LTV MAE, uplift and recommender thresholds as well as business improvement targets. Achieved values and gaps are separated in Results and Discussion.')
# 8
start('Existing System')
p('The baseline considered here is a generic rule-based retail loyalty workflow, not a verified assessment of a particular commercial platform. It typically records purchases and rewards using fixed earning rates, broad marketing campaigns and manually prepared reports. This approach is simple to explain, but it offers limited support for prioritizing or measuring personalized interventions.')
table('Comparison of baseline and proposed solution',['Dimension','Rules-only baseline','Proposed prototype'],[('Membership','Static records','Member registry and tier checks'),('Points','Simple balance','Append-only events, FIFO lots, expiry'),('Offers','Broad eligibility','T-learner uplift and ranking'),('Rewards','Static catalog','Hybrid recommendation and filters'),('Analytics','Periodic totals','RFM, churn, LTV, ROI and scenario views'),('Messaging','Manual template','Optional grounded LLM and offline fallback'),('Verification','Manual review','Automated tests and audit logs')],[92,165,CW-257])
p('The proposed solution preserves the transparency of explicit program rules while providing models as additional decision support. A prediction is not allowed to override stock, balance, or transaction controls.')
# 9
start('Proposed System: System Architecture')
p('The system separates business state from machine learning. Streamlit accesses data and model outputs through Python services. SQLite manages transactional changes, while CSVs imported from the Excel workbook retain a stable historical snapshot for the dashboard. The Excel runner directly supplies the validated in-memory frames to the analytics engine.')
diagram('architecture');para('Figure 1. Logical architecture of the implemented prototype.','cap')
p('The AI message module consumes selected member facts or aggregated metrics. It produces a draft rather than sending a campaign autonomously. The local fallback remains available when the API key is absent or a model call fails.')
# 10
start('Proposed System: Process Flowchart')
p('The live purchase flow demonstrates how operational rules and personalized recommendations interact. Each event is validated before balance updates and audit export.')
diagram('flow');para('Figure 2. Live earn and recommendation sequence, with redemption validation branch.','cap')
p('Redemption uses an independent transaction: verify stock and duplicate request reference, consume unexpired lots in FIFO order, reduce stock, issue a unique voucher and log the event. The recommendation is advisory and must be checked again at redemption.')
# 11
start('Objectives')
for title,detail in [
('Operational management','Create the registry, tier engine, immutable point ledger, expiry rules and reward fulfillment workflow.'),
('Predictive modeling','Train an XGBoost 90-day churn classifier and forward 12-month LTV regressor; compare classification baselines and explain significant features.'),
('Behavioral segmentation','Apply quantile RFM scores and KMeans clustering to create eight interpretable business segments.'),
('Incremental personalization','Estimate heterogeneous offer uplift with two treatment/control models and rank offers using expected value.'),
('Reward recommendations','Combine content affinity with collaborative factorization while enforcing affordability, prior redemption, stock and uplift eligibility.'),
('Generative and operational analytics','Provide structured reward, milestone, win-back, feedback and monthly narrative drafts, quantify program KPIs, and support what-if and experiment analysis.'),
('Delivery and verification','Provide the Streamlit interface, synthetic data generator, source archive, models, plots, audit evidence, screenshots and a reproducible report.')]:
    h(title);p(detail)
# 12
start('Scope of Work')
h('Included in the prototype')
p('The Excel workbook contains thirteen data tables and a dataset guide, including the eleven required loyalty tables and additional model snapshots and feedback. The workbook is a reduced-scale demonstration: 1,000 members rather than the brief’s 50,000. The source includes a scalable synthetic generator, but this report uses only the provided workbook. The model pipeline produces churn predictions, LTV forecasts, RFM clusters, uplift groups, reward rankings, offer rankings, feature explanations and program metrics. The Streamlit application exposes twelve functional views and an administrative scenario/purchase demonstration.')
p('SQLite stores operational point lots, ledger entries, reward stock, vouchers, purchases, tier changes, operational offers and audit records. A member’s selected historical ledger is replayed into the live database on demand. The CSV snapshots are never changed by a live demonstration.')
h('Boundaries')
p('The role selector is a demonstration of view scope, not secure authentication. Operational catalog/offer creation is local; batch scoring and historical reports remain snapshot-based. The content score uses category one-hot cosine affinity rather than external embeddings. Offline message templates are supplied and clearly identified; live LLM quality and full word-count rubrics require an API-enabled test and human reviewers.')
p('The work excludes real customer data, actual payment processing, third-party retail integrations, automated marketing dispatch, production security guarantees and causal evidence of realized revenue improvement.')
# 13
start('Literature Survey')
p('<b>Customer analytics:</b> Fader, Hardie and Lee [1] connect RFM and future customer value. Their work motivates the use of observed recency, frequency and spending to support member prioritization rather than treating all customers equally.')
p('<b>Predictive learning:</b> Chen and Guestrin [2] describe scalable gradient-boosted trees. This motivates XGBoost for structured loyalty features, nonlinear patterns and distinct classification and regression tasks. Lundberg and Lee [3] present SHAP as an attribution framework; the project uses global and per-member explanation outputs.')
p('<b>Segmentation:</b> Rousseeuw [4] describes silhouette analysis for assessing compactness and separation. The prototype reports a sampled silhouette alongside cluster profiles instead of relying on labels alone.')
p('<b>Uplift:</b> Künzel et al. [5] discuss meta-learners for heterogeneous treatment effects. The implemented T-learner estimates conversion probabilities in separate treated and control data subsets. Randomized synthetic assignment is used to demonstrate the approach, not to claim real causal effects.')
p('<b>Recommendation:</b> Koren, Bell and Volinsky [6] describe matrix factorization for recommender systems. The hybrid design adds category affinity and eligibility filtering to latent redemption patterns.')
h('Research gap addressed by the project')
p('These techniques have different purposes. The contribution of the prototype is their integration with explicit loyalty operations, experimental evaluation, explainability, a user-facing workspace and auditable content generation, with limitations reported openly.')
# 14
start('Methodology: Dataset Design')
p('The workbook was generated with seed 60 and an account snapshot date of 1 December 2026. All identities are fictional. The thirteen data sheets were loaded using pandas and openpyxl; the actual imported data-frame row counts are listed below.')
manifest=pd.read_csv(O/'dataset_manifest.csv')
table('Dataset inventory',['Table','Rows'],[(r.dataset,f'{r.rows:,}') for r in manifest.itertuples()]+[('TOTAL',f'{manifest.rows.sum():,}')],[CW-112,112])
p('The input workbook is included in Source_Code. The runner checked keys, references, monthly snapshot coverage and reconciliation of signed points to member balances before training. CSV files are derived from Excel for the dashboard; the models read those same in-memory frames. The workbook hash and validation status are recorded in excel_run_metadata.json.')
# 15
start('Methodology: Features and Validation')
p('Purchase recency and frequency are derived from timestamps relative to the snapshot. Ninety-day purchase frequency, prior-period frequency trend, 90-day earned/redeemed points, engagement, tier code, tenure, channel, category diversity, average basket, days since engagement and NPS form the prediction input. Historical spend and RFM are included for LTV.')
table('Chronological synthetic snapshot partition',['Partition','Period','Rows'],[('Training','Jan–Aug 2024',f'{M["train_rows"]:,}'),('Validation','Sep–Oct 2024',f'{M["validation_rows"]:,}'),('Test','Nov–Dec 2024',f'{M["test_rows"]:,}')],[110,195,CW-305])
p('Forward churn, LTV, treatment and conversion labels are generated separately for the training snapshots, rather than copying future transaction outcomes into the features. Test metrics are obtained from later generated snapshots. The chronological split demonstrates validation mechanics; it is not a mature real-customer cohort study, and the model snapshot distribution differs from the operational data generator.')
p('The target classes and modeled treatment response are synthetic by construction. This makes the problem easier than an unstructured retail dataset and can overstate expected discrimination. Current member predictions should be treated as demonstration scores.')
# 16
start('Methodology: Churn, LTV and Explainability')
h('Churn classification')
p('The positive class indicates simulated churn within 90 days. XGBoost uses 120 estimators, depth 4, learning rate 0.08, histogram tree construction and imbalance weighting. Logistic regression and random forest offer comparison benchmarks. The threshold is 0.5 for class decisions; ROC-AUC and average precision assess score ranking independently of this threshold.')
p('Accuracy = (TP + TN) / (TP + TN + FP + FN). Precision = TP / (TP + FP). Recall = TP / (TP + FN). F1 is the harmonic mean of precision and recall. ROC-AUC captures positive-negative ranking, while average precision summarizes precision-recall tradeoffs.')
h('LTV regression')
p('XGBoost regression estimates the generated forward twelve-month value. MAE = mean absolute difference between observed and predicted value. Normalized MAE = MAE divided by the mean actual held-out target; this is the project’s operational definition of the requested percent MAE.')
h('Interpretability')
p('Gain-based importance describes the aggregate model contribution. SHAP TreeExplainer calculates mean absolute attributions and five local drivers for all 1,000 scored operational members. These are prediction explanations, not causal explanations. Feature importance and SHAP plots are presented together with test metrics.')
# 17
start('Methodology: RFM, Uplift and Recommender')
h('RFM and KMeans')
p('Quantile ranks yield 1–5 scores for recency, frequency and monetary value. Log-transformed and standardized RFM, engagement and tier inputs are clustered using KMeans with k=8. Profile-based heuristic rules assign eight unique business labels. A sampled silhouette assesses separation; the profiles provide practical context.')
h('Treatment effect and offer scoring')
p('Two XGBoost classifiers fit conversion in the randomized treated and control groups. Uplift = P(conversion | treatment, x) – P(conversion | control, x). Estimated uplift at least 0.1 assigns Persuadable status; negative uplift assigns Do Not Disturb; high untreated probability assigns Sure Thing; remaining cases are labeled Lost Cause. Offers are ranked by positive uplift × value × synthetic channel relevance.')
h('Hybrid recommendation')
p('Member category and reward interest are represented as one-hot vectors; their cosine affinity receives weight 0.6. A 16-component truncated SVD on earlier member/reward interactions contributes 0.4 after score normalization. Eligibility filters exclude prior redemptions, negative estimated reward uplift, unavailable stock and insufficient points. The holdout evaluation uses one later reward per member and separately reports hit rate.')
# 18
start('Methodology: Operational Rules')
table('Tier engine parameters',['Tier','Points or spend','Visits','Multiplier'],[(x.name,f'{x.min_points_12m:,}',x.min_visits_12m,x.earn_multiplier) for x in pd.read_csv(BASE/'data/tiers.csv').itertuples()],[100,133,80,CW-313])
p('Eligibility uses a rolling twelve-month window and any one of the three thresholds. An upgrade advances at most one tier per check. A downgrade starts a 30-day grace period and applies one level only after the period completes. Changes include a reason.')
p('Purchase earning is floor(amount × tier multiplier). Referral earns 500 points; review earns 50 and birthday earns 100. Promotional or adjustment events are separately labeled. Points expire after 24 months and are deducted from lots in FIFO order when redeemed.')
p('A live redemption validates member, reward stock, positive cost, balance and request uniqueness. SQLite transaction boundaries protect stock and lots against partial updates. The immutable ledger is guarded by update/delete triggers. The service provides a downloadable points statement and CSV audit export.')
# 19
start('Methodology: GenAI, Experiments and KPIs')
p('The message generator defines tasks for reward offer, milestone, win-back, feedback, monthly narrative, segment and scenario explanation. It supplies approved member or aggregate facts to ChatOpenAI through LangChain. Output must include subject, body and CTA. API failure activates a deterministic fallback and logs the mode and exception class. The submitted examples use fallback mode because no API key was supplied.')
p('The A/B test module compares conversion counts using chi-square significance and beta posterior draws for the probability that variant B is superior. A Thompson sampling function chooses an arm from beta posteriors for demonstration. Actual randomized deployment, repeated monitoring and experimentation require production integration.')
p('The KPI layer calculates active member rate (purchase within 90 days), repeat purchase rate (at least two purchases in the past year), redeemed/earned points, mean modeled churn, NPS and predicted value. Program cost is redeemed-point value plus an outstanding balance allowance and operating cost. Benefit includes assumed uplift-related revenue and retention value. Benefit divided by cost is reported as a ratio, not net ROI.')
p('The what-if simulator changes earn multiplier, tier threshold factor, redemption discount, catalog mix and offer frequency. Built-in response assumptions are transparent and illustrative; no causal calibration or real-business outcomes are claimed.')
# 20
start('Results and Discussion: Model Evaluation')
table('Classification results (500 synthetic test snapshots)',['Model','Accuracy','Precision','Recall','F1','ROC-AUC','PR-AUC'],[(x['model'],*(f'{x[v]:.3f}' for v in ['accuracy','precision','recall','f1','roc_auc','pr_auc'])) for x in M['classification']],[105,64,65,50,36,69,CW-389],pad=4)
table('Provider targets and actual results',['Criterion','Target','Actual','Status'],[('Churn ROC-AUC','>= 0.85',f'{C["roc_auc"]:.3f}','Met (synthetic)'),('Churn PR-AUC','>= 0.70',f'{C["pr_auc"]:.3f}','Met (synthetic)'),('LTV normalized MAE','< 20%',f'{M["ltv_normalized_mae"]:.2%}','Met (synthetic)'),('RFM silhouette','Validate',f'{M["silhouette"]:.3f}','Moderate/weak'),('Normalized Qini (uplift)','>= 0.75',f'{M["qini_coefficient"]:.3f}','Not met'),('Reward Precision@5','>= 0.75',f'{M["recommendation_precision_at_5"]:.3f}','Not met'),('GenAI human rubric','>= 4/5','Not measured','Pending API + review')],[135,76,75,CW-286])
p('High churn discrimination and low normalized LTV error reflect the structured synthetic target-generation process. Random forest slightly outperforms XGBoost on accuracy. No claim is made that XGBoost is empirically superior in real retail data.')
# 21
start('Results: Classifier Comparison')
fig('accuracy_comparison.png','Figure 3. Test accuracy for three classifiers.',215)
fig('precision_recall_f1.png','Figure 4. Precision, recall and F1 at the 0.5 decision threshold.',215)
p('Random forest leads accuracy at 97.0%, followed by XGBoost at 96.4% and logistic regression at 95.6%. XGBoost remains the primary classifier specified by the task. A production threshold should be selected against the financial costs of false-positive retention offers and missed churn.')
# 22
start('Results: Confusion Matrix and ROC')
fig('confusion_matrix.png','Figure 5. XGBoost test confusion matrix.',215)
fig('roc_curve.png','Figure 6. ROC curves for the three fitted classifiers.',215)
p('The matrix contains 396 true negatives, 86 true positives, 11 false positives and 7 false negatives across 500 observations. XGBoost correctly classifies 482/500 cases (96.4%); calibration and external validation remain necessary.')
# 23
start('Results: Learning Curve and Importance')
fig('training_validation_loss.png','Figure 7. Training vs validation log loss across boosting iterations.',215)
fig('feature_importance.png','Figure 8. XGBoost gain-based feature importance.',215)
p('The loss curve is calculated directly from the fitted XGBoost evaluation sets. Gain-based importance summarizes model structure, rather than estimating the causal effect of purchase inactivity.')
# 24
start('Results: LTV and SHAP')
fig('ltv_predictions.png',f'Figure 9. Predicted versus generated forward LTV (MAE {M["ltv_mae"]:.2f} currency units).',215)
fig('shap_global.png','Figure 10. Mean absolute SHAP attribution on all 1,000 members.',215)
p(f'Normalized LTV MAE is {M["ltv_normalized_mae"]:.2%}. SHAP supports investigation of individual drivers for the sampled members; interpretation should be checked against real-world signals.')
# 25
start('Results: Segments and Uplift')
fig('segments.png','Figure 11. Eight RFM/engagement clusters by membership size.',215)
fig('qini_curve.png','Figure 12. Qini gain curve on randomized synthetic test outcomes.',215)
p(f'The silhouette ({M["silhouette"]:.3f}) suggests overlapping segments. Qini ({M["qini_coefficient"]:.3f}) does not reach 0.75. Uplift scores should be used only for further controlled experiments.')
# 26
start('Results: Tier Distribution and ROI')
fig('tier_distribution.png','Figure 13. Distribution of members across historical tiers.',215)
fig('roi_by_tier.png','Figure 14. Synthetic benefit-cost ratio by tier.',215)
p(f'The overall synthetic benefit-cost ratio is {K["benefit_cost_ratio"]:.2f}x. A value above 1 indicates estimated benefit exceeds modeled cost, not a verified operating profit. Outstanding points are included in the cost assumption. The 1,000-member snapshot has 61.6% active members, 96.5% repeat customers, 11.4% points redemption, and NPS 42.3.')
# Excel run provenance and uplift chart
start('Results: Offer Uplift and Excel Run Evidence')
fig('uplift_groups.png','Figure 15. Estimated uplift-group membership (1,000 operational members).',245)
u=pd.read_csv(O/'uplift_predictions.csv')
table('Estimated uplift groups',['Group','Members'],[(str(n),f'{v:,}') for n,v in u.uplift_group.value_counts().items()],[CW-95,95])
p('All 13 Excel data sheets were read and validated. The workbook SHA-256 matched the archived input file, and 15 Excel output sheets were reconciled with the regenerated CSV tables. The uplift groups are model-predicted categories; they do not establish a treatment effect for any actual customer.')
# Screenshots
screens=[
('Dashboard and member registry','dashboard','Figure 16. Dashboard displaying aggregate loyalty KPIs.','members','Figure 17. Member registry, live member balance and model indicators.'),
('Tier and ledger management','tiers','Figure 18. Five tiers and the rolling eligibility rules.','points_ledger','Figure 19. Member points ledger and statement download.'),
('Rewards and redemption','rewards_catalog','Figure 20. Rewards catalog and available personalized rewards.','redemptions','Figure 21. Redemption screen with reward and idempotency reference.'),
('Offers and segmentation','offers','Figure 22. Offer catalog and uplift group display.','segments','Figure 23. RFM segment view and business recommendations.'),
('Recommendations and analytics','recommendations','Figure 24. Ranked reward suggestions with eligibility constraints.','analytics','Figure 25. Model validation and tier/segment/channel ROI analytics.'),
('GenAI and administration','reports','Figure 26. Message studio showing explicitly labeled offline draft.','admin','Figure 27. Admin scenario configuration and live purchase input.')
]
for title,a,ca,b,cb in screens:
    start('Application Screenshots: '+title)
    fig('screenshots/'+a+'.png',ca,285)
    fig('screenshots/'+b+'.png',cb,285)
#33
start('Results: Live Simulation and Scenario')
fig('screenshots/live_simulator.png','Figure 28. Live purchase simulation; updated points and drafted offer.',260)
wf=pd.read_csv(O/'what_if.csv');r=wf.iloc[1];base=wf.iloc[0]
table('Illustrative scenario (not actual improvement)',['KPI','Baseline','Scenario'],[('Repeat rate',f'{base.repeat_rate:.2%}',f'{r.repeat_rate:.2%}'),('Redemption rate',f'{base.redemption_rate:.2%}',f'{r.redemption_rate:.2%}'),('Benefit / cost',f'{base.benefit_cost_ratio:.2f}x',f'{r.benefit_cost_ratio:.2f}x')],[CW-170,85,85])
p(f'The simulated repeat increase is {r.repeat_relative_change:.2%} relative (target 30%; not met), redemption increases {r.redemption_relative_change:.2%} relative (target 25%; met in scenario only), and modeled ROI falls. The baseline repeat rate is high, leaving limited headroom. No program intervention was deployed.')
#34
start('Results: Verification and Limitations')
ab=pd.read_csv(O/'offer_tests.csv').iloc[0]
smoke=O/'ui_smoke.json'
if smoke.exists():
    v=json.loads(smoke.read_text());ui_status=f'{sum(t["passed"] for t in v)}/{len(v)} views rendered without exceptions; role selector is a demonstration.'
else:ui_status='Application screenshot evidence only; independent smoke-test log not available.'
table('Verification results',['Check','Observed status'],[('Workbook validation','PASS: 13 worksheets; SHA-256 verified; member ledger balances reconcile'),('Unit tests','10 passed: earn, expiry, balance, duplicate, stock, append-only, tier grace, fallback, experiment, scenario'),('Streamlit smoke tests',ui_status),('A/B illustrative test',f'A = {ab.a_rate:.1%}, B = {ab.b_rate:.1%}, p = {ab.p_value:.4f}; posterior P(B > A) = {ab.posterior_b_better:.1%}'),('Reward holdout',f'{M["recommendation_hits"]}/100 hit; P@5 {M["recommendation_precision_at_5"]:.3f}; one relevant item gives ceiling 0.20'),('GenAI quality','Offline templates verified; live API and human rubric not evaluated'),('Business targets','Actual uplift, repeat and redemption improvements not established')],[145,CW-145])
p('The reward Precision@5 protocol has only one relevant held-out item per customer; it cannot satisfy the requested 0.75 target mathematically. A proper future evaluation needs at least five independently relevant held-out labels per member and an eligible candidate set. The system deliberately reports the actual result rather than substituting hit rate.')
p('Qini is substantially below target. Simulated business benefits depend on explicit assumptions. The feedback summary and monthly report are shorter offline templates; full requested LLM word counts and rubric require a live API evaluation. Source code supports optional OpenAI generation but no key is included.')
#35
start('Conclusion')
p('The project demonstrates a functioning AI-assisted loyalty management prototype that connects Excel data ingestion, operational rules, predictive analytics, reward recommendations and role-scoped Streamlit views. The smaller Excel workbook contains 1,000 members and 57,705 data records. It does not meet the provider’s requested 50,000-member scale, but the model artifacts, outputs and test results for this workbook reproduce from the included source. The supplied generator can create the larger CSV dataset if the provider requires it.')
p(f'Churn performance on generated chronological test snapshots reaches ROC-AUC {C["roc_auc"]:.3f} and PR-AUC {C["pr_auc"]:.3f}; normalized LTV MAE is {M["ltv_normalized_mae"]:.2%}. The system also provides RFM segment profiles, uplift decisions, filtered reward recommendations and benefit-cost analytics. Operational tests support the correctness of major edge-case rules.')
p('The prototype does not meet all evaluation targets. Qini and reward Precision@5 remain below the requirements. The evaluation setup and generated target assumptions limit real-world generalization. The GenAI path has an explicit offline alternative but live output quality has not been independently assessed. Similarly, scenario estimates do not constitute evidence of realized business improvements.')
p('The principal value of the project is an extensible learning platform for combining customer analytics and program operations with clear validation boundaries. A real deployment would require authentic, authorized data, controlled experiments, calibration, robust identity and access management, and independent review.')
#36
start('Future Scope')
h('Analytics and experimentation')
p('Collect authorized, time-stamped real customer cohorts; engineer features strictly prior to each outcome horizon; add probability calibration, drift monitoring and confidence intervals. Use randomized holdouts and more capable uplift learners. Evaluate recommendation ranking with multiple held-out relevant rewards per member, category diversity and coverage.')
h('Production loyalty services')
p('Add authentication and enforced server-side permissions, identity verification, consent handling, robust transaction locking and event streaming. Connect the operational catalog and changes directly to live ranking features, support partner reward fulfillment, and implement stronger point-liability reconciliation.')
h('Generative AI quality')
p('Run the OpenAI path with an authorized API key, verify structured outputs, word counts, factual grounding, tone, relevance and CTA with independent reviewers. Add human approval before dispatch and robust safeguards against prompt injection, unauthorized personal data and unsupported offers.')
h('Business expansion')
p('Introduce mobile wallet passes, partner networks, gamification, incremental experiment dashboards and program-cost sensitivity. Integrate a commercial loyalty platform only after security, legal and data-governance review.')
#37
start('References')
refs=[
'[1] Fader, P. S., Hardie, B. G. S., &amp; Lee, K. L. (2005). RFM and CLV: Using Iso-Value Curves for Customer Base Analysis. Journal of Marketing Research, 42(4), 415–430. <link href="https://doi.org/10.1509/jmkr.2005.42.4.415" color="#194a61">doi:10.1509/jmkr.2005.42.4.415</link>.',
'[2] Chen, T., &amp; Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. Proceedings of KDD, 785–794. <link href="https://doi.org/10.1145/2939672.2939785" color="#194a61">doi:10.1145/2939672.2939785</link>.',
'[3] Lundberg, S. M., &amp; Lee, S.-I. (2017). A Unified Approach to Interpreting Model Predictions. Advances in Neural Information Processing Systems, 30. <link href="https://arxiv.org/abs/1705.07874" color="#194a61">arXiv:1705.07874</link>.',
'[4] Rousseeuw, P. J. (1987). Silhouettes: A graphical aid to the interpretation and validation of cluster analysis. Journal of Computational and Applied Mathematics, 20, 53–65. <link href="https://doi.org/10.1016/0377-0427(87)90125-7" color="#194a61">doi:10.1016/0377-0427(87)90125-7</link>.',
'[5] Künzel, S. R., Sekhon, J. S., Bickel, P. J., &amp; Yu, B. (2019). Metalearners for estimating heterogeneous treatment effects using machine learning. PNAS, 116(10), 4156–4165. <link href="https://doi.org/10.1073/pnas.1804597116" color="#194a61">doi:10.1073/pnas.1804597116</link>.',
'[6] Koren, Y., Bell, R., &amp; Volinsky, C. (2009). Matrix Factorization Techniques for Recommender Systems. Computer, 42(8), 30–37. <link href="https://doi.org/10.1109/MC.2009.263" color="#194a61">doi:10.1109/MC.2009.263</link>.',
'[7] Data Alcott Systems. (2026). AgentAI-060 Customer Loyalty &amp; Rewards Management System. Internship task brief, supplied PDF, retrieved 28 December 2026.'
]
for ref in refs:p(ref)
#38
start('Dataset Link')
p('The exact Excel dataset used in this project is included in the source package. It is entirely synthetic and does not originate from a public customer database or contain authentic customer personally identifiable information.')
h('Input workbook and reproduction')
p('<b>Dataset link (relative archive):</b> <link href="Source_Code/Customer_Loyalty_Dataset.xlsx" color="#194a61">Source_Code/Customer_Loyalty_Dataset.xlsx</link>')
p('<b>Data records:</b> 57,705 across 13 data sheets. <b>Member count:</b> 1,000. The workbook includes a separate dataset guide.')
p('<b>Excel run:</b> From the extracted Source_Code directory, install the requirements and run <b>python run_from_excel.py --excel Customer_Loyalty_Dataset.xlsx</b>. This loads the workbook, validates it and recreates model, CSV, JSON and PNG outputs.')
p('<b>Output workbook:</b> <link href="Source_Code/Customer_Loyalty_Excel_Results.xlsx" color="#194a61">Source_Code/Customer_Loyalty_Excel_Results.xlsx</link>. It is a snapshot of the verified run and is not automatically rewritten by Python.')
h('Dataset integrity')
p('SHA-256: <font size="10">'+META['sha256'][:32]+'<br/>'+META['sha256'][32:]+'</font>')
p('The included generator supports the larger dataset requested in the brief, but its results are not used here. The archive contains the exact workbook; the SHA-256 value above permits verification against any downloaded copy.')
if REPO:
    p('<b>GitHub repository:</b> <link href="'+escape(GITHUB)+'" color="#194a61">Customer-Loyalty-Rewards-Management-System</link>')
    p('<b>Published results:</b> <link href="'+escape(GITHUB)+'/blob/main/Customer_Loyalty_Excel_Results.xlsx" color="#194a61">Customer_Loyalty_Excel_Results.xlsx (open on GitHub)</link>')
    p('<b>Dataset link (GitHub):</b> <link href="'+escape(REPO)+'" color="#194a61">Customer_Loyalty_Dataset.xlsx (open on GitHub)</link>')
else:p('<b>Public GitHub dataset URL:</b> Pending publication by the student. The archive contains the complete Excel workbook.')
doc=SimpleDocTemplate(str(DEST),pagesize=A4,rightMargin=72,leftMargin=72,topMargin=72,bottomMargin=72,title='Customer Loyalty & Rewards Management System - AgentAI-060',author=NAME,allowSplitting=True)
doc.build(story,onFirstPage=foot,onLaterPages=foot)
print('Built',DEST,'planned pages',page)
