"""Create reproducible evidence for tests, message generation and scenario analysis."""
import json
import pandas as pd
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from xml.sax.saxutils import escape
from generate_data import BASE
from loyalty import ab_test,scenario,bandit
from messaging import draft
O=BASE/'output'; M=json.loads((O/'metrics.json').read_text());k=M['kpis']
ctx=dict(member_id=1,name='Member 00001',tier='Gold',segment='Loyal',reward='Grocery reward 001',points_cost=300,days=115,deadline='31 December 2026',milestone='membership anniversary')
# Use actual member and eligible reward for a consistent evidence sample.
m=pd.read_csv(BASE/'data/members.csv').iloc[0];p=pd.read_csv(O/'member_predictions.csv').iloc[0]
rec=pd.read_csv(O/'reward_recommendations.csv').query('member_id==1').merge(pd.read_csv(BASE/'data/rewards_catalog.csv'),on='reward_id').iloc[0]
ctx.update(name=m['name'],tier=m.tier,segment=p.segment,reward=rec['name'],points_cost=int(rec.points_cost),days=int(p.recency))
results={}
for kind in ['reward','milestone','winback']:results[kind]=draft(kind,ctx,use_api=False)
fb=pd.read_csv(BASE/'data/feedback.csv');results['feedback']=draft('feedback',{'nps':k['nps'],'themes':fb.feedback.value_counts().to_dict()},use_api=False)
results['monthly']=draft('monthly',{key:round(val,4) for key,val in k.items()},use_api=False)
results['segment']=draft('segment',{'label':p.segment,'avg_churn':round(float(p.churn_probability),3),'recency':int(p.recency)},use_api=False)
sc=scenario(k,2,.7,.2,1.5,1.5);results['scenario']=draft('scenario',{'baseline_roi':k['benefit_cost_ratio'],**sc},use_api=False)
(O/'message_examples.json').write_text(json.dumps(results,indent=2))
pd.DataFrame([{'case':'baseline',**scenario(k)},{'case':'illustrative higher engagement',**sc}]).to_csv(O/'what_if.csv',index=False)
pd.DataFrame([ab_test()]).assign(bandit_arm=bandit([110,155],[890,845])).to_csv(O/'offer_tests.csv',index=False)
style=getSampleStyleSheet(); doc=SimpleDocTemplate(str(BASE/'reports/monthly_loyalty_narrative.pdf'));d=results['monthly']
doc.build([Paragraph(escape(d['subject']),style['Title']),Paragraph('Mode: '+escape(d['mode']),style['Normal']),Spacer(1,10)]+[Paragraph(escape(s),style['BodyText']) for s in d['body'].split('\n') if s]+[Paragraph('CTA: '+escape(d['cta']),style['Normal'])])
print('Examples generated; all are offline templates, not measured LLM outputs.')
