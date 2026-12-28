"""Retail loyalty management demo. Role selector illustrates access scope; not production authentication."""
import json, uuid, os
from pathlib import Path
import pandas as pd, numpy as np, streamlit as st, plotly.express as px
from generate_data import BASE,ASOF,TIERS
from loyalty import RBAC,initialize,connect,earn,redeem,member_state,statement,scenario,ab_test,bandit,create_reward,create_offer
from messaging import draft
st.set_page_config(page_title='Loyalty Intelligence | AgentAI-060',page_icon='◆',layout='wide')
st.markdown("""<style>
[data-testid="stAppViewContainer"]{background:#f5f8fb}
[data-testid="stSidebar"]{background:#eaf1f5}
[data-testid="stMetric"]{background:white;border:1px solid #dce6e9;padding:14px;border-radius:12px}
h1,h2,h3{color:#16374a}
div[data-testid="stDataFrame"]{border:1px solid #dce6e9;border-radius:8px}
</style>""",unsafe_allow_html=True)
@st.cache_data(show_spinner=False)
def load(name,where='data'):
    return pd.read_csv(BASE/where/(name+'.csv'))
@st.cache_data(show_spinner=False)
def metrics():return json.loads((BASE/'output/metrics.json').read_text())
if not (BASE/'data/members.csv').exists() or not (BASE/'output/metrics.json').exists():
    st.error('Dataset or models missing. Run python generate_data.py then python train.py.');st.stop()
initialize()
m=load('members');pred=load('member_predictions','output');catalog=load('rewards_catalog');tiers=load('tiers');k=metrics()['kpis']
role=st.sidebar.selectbox('Demo role',list(RBAC),index=1)
# Member's own fixed synthetic identity; selecting role is a demonstration, not authentication.
mid=1 if role=='Member' else st.sidebar.number_input('Focus member ID',min_value=1,max_value=len(m),value=1,step=1)
mid=int(mid);page=st.sidebar.radio('Workspace',RBAC[role]);st.sidebar.caption('AgentAI-060 • Synthetic retail data • 01 Dec 2026')
st.sidebar.caption('Demo role switch only. No real customer information.')
row=m.loc[m.member_id==mid].iloc[0];p=pred.loc[pred.member_id==mid].iloc[0]
def header(title,desc):st.title(title);st.caption(desc)
def grid(df,cols=10):st.dataframe(df.head(100),hide_index=True,use_container_width=True,height=310)
def recs(mid):
    # Rerank saved candidates against live stock and balance, including new redemption exclusions.
    rr=load('reward_recommendations','output').query('member_id==@mid').merge(catalog,on='reward_id')
    state=member_state(mid)
    with connect() as db:
        live=pd.read_sql_query('select id as reward_id,stock as live_stock,active from reward',db);seen={r[0] for r in db.execute('select reward_id from redemption where member_id=?',(mid,))}
    rr=rr.merge(live,on='reward_id');rr=rr[(rr.points_cost<=state['balance'])&(rr.live_stock>0)&(rr.active==1)&(~rr.reward_id.isin(seen))]
    return rr.sort_values('rank').head(5)
def context():
    rr=recs(mid);r=rr.iloc[0] if len(rr) else None;state=member_state(mid)
    return dict(member_id=mid,name=row['name'],tier=state['tier'],segment=p.segment,days=int(p.recency),reward=r['name'] if r is not None else 'available catalog rewards',points_cost=int(r.points_cost) if r is not None else 0,deadline='31 December 2026',milestone='membership anniversary')
def show_message(d):
    st.info('Generation mode: '+d['mode']);st.subheader(d['subject']);st.write(d['body']);st.markdown('**CTA:** '+d['cta'])
def member_only():
    state=member_state(mid);a,b,c=st.columns(3);a.metric('Points balance',f"{state['balance']:,}");b.metric('Tier',state['tier']);c.metric('Membership',row['join_date']);st.write(f"Preferred category: **{row.preferred_category}**")
if page=='Dashboard':
    header('Loyalty overview','Program health, member engagement and financial performance.')
    if role=='Member':member_only();st.subheader('Your eligible rewards');grid(recs(mid)[['name','points_cost','score']])
    else:
        a,b,c,d=st.columns(4);a.metric('Members',f"{k['members']:,}");b.metric('Active (90 days)',f"{k['active_rate']:.1%}");c.metric('Redemption rate',f"{k['redemption_rate']:.1%}");d.metric('Benefit / cost',f"{k['benefit_cost_ratio']:.2f}x")
        col1,col2=st.columns(2)
        tier=m.tier.value_counts().reindex(TIERS).reset_index();tier.columns=['tier','members'];col1.plotly_chart(px.bar(tier,x='tier',y='members',title='Membership by tier',color_discrete_sequence=['#217f88']),use_container_width=True)
        seg=load('segments','output');col2.plotly_chart(px.bar(seg,x='members',y='segment',orientation='h',title='Customer segments',color_discrete_sequence=['#437393']),use_container_width=True)
        a,b,c=st.columns(3);a.metric('Repeat buyers',f"{k['repeat_rate']:.1%}");b.metric('NPS',f"{k['nps']:.1f}");c.metric('Modeled churn',f"{k['modeled_churn_rate']:.1%}")
elif page=='Members':
    header('Member registry','Search member profiles and review behavioral indicators.')
    member_only()
    if role!='Member':
        a,b,c=st.columns(3);a.metric('Predicted churn',f'{p.churn_probability:.1%}');b.metric('Estimated 12m value',f'{p.predicted_ltv:,.0f}');c.metric('Segment',p.segment)
        selected=st.selectbox('Tier filter',['All']+TIERS); search=st.text_input('Search by member name or ID')
        view=m if selected=='All' else m[m.tier==selected]
        if search:view=view[view.name.str.contains(search,case=False,regex=False)|view.member_id.astype(str).eq(search)]
        grid(view[['member_id','name','tier','points_balance','city','preferred_category','preferred_channel']])
        st.subheader('Top churn drivers (available for scored members)');shap=load('shap_local','output').query('member_id==@mid');grid(shap)
    tx=load('transactions').query('member_id==@mid');st.subheader('Purchase history');grid(tx)
elif page=='Tiers':
    header('Tier management','Rolling 12-month rules; immediate one-level upgrades and 30-day downgrade grace.')
    grid(tiers);st.plotly_chart(px.bar(m.tier.value_counts().reindex(TIERS).rename_axis('tier').reset_index(name='members'),x='tier',y='members',color_discrete_sequence=['#217f88']),use_container_width=True)
    with connect() as db:changes=pd.read_sql_query('select * from tier_change order by id desc',db)
    st.subheader('Live tier movement');grid(changes)
    st.caption('Eligibility: points earned OR spend OR visits. Historical tier distribution is a snapshot.')
elif page=='Points Ledger':
    header('Points ledger','Immutable earn, redeem, expiry and adjustment history.')
    state=member_state(mid);st.metric('Unexpired live balance',f"{state['balance']:,}")
    with connect() as db:ledger=pd.read_sql_query('select event_at,kind,points,balance_after,reference,source from ledger where member_id=? order by id desc',db,params=[mid])
    kind=st.selectbox('Event type',['All','Earn','Redeem','Expire','Adjust']);grid(ledger if kind=='All' else ledger[ledger.kind==kind]);st.download_button('Download points statement PDF',statement(mid),'points_statement.pdf')
    st.caption('Earn lots expire 24 months after issuance; earliest eligible lots are redeemed first.')
elif page=='Rewards Catalog':
    header('Rewards catalog','Browse rewards by category, point cost and stock availability.')
    category=st.selectbox('Category',['All']+sorted(catalog.category.unique().tolist()))
    view=catalog if category=='All' else catalog[catalog.category==category];grid(view[['reward_id','name','category','points_cost','cash_value','stock','partner']])
    if role in ['Admin','Loyalty Manager']:
        with st.expander('Create reward'):
            name=st.text_input('Reward name');cost=st.number_input('Points cost',1,100000,500);stock=st.number_input('Stock',0,100000,100)
            if st.button('Save reward'):
                try:create_reward(name,cost,stock);st.success('Reward saved to operational catalog.')
                except Exception as exc:st.error(str(exc))
    st.subheader('Eligible personalized rewards');grid(recs(mid)[['name','points_cost','score','live_stock']])
elif page=='Redemptions':
    header('Redemptions','Validate stock and points, then generate unique voucher codes.')
    r=load('redemptions');view=r.query('member_id==@mid') if role=='Member' else r
    grid(view[['redemption_id','member_id','reward_id','points_used','redeemed_at','status']])
    rr=recs(mid)
    if len(rr):
        rid=st.selectbox('Eligible reward',rr.reward_id.tolist(),format_func=lambda i:catalog.loc[catalog.reward_id==i,'name'].iloc[0]);req=st.text_input('Idempotency / request reference',value='demo-'+str(mid))
        if st.button('Redeem reward',type='primary'):
            try:st.success(redeem(mid,int(rid),req))
            except Exception as exc:st.error(str(exc))
    with connect() as db:live=pd.read_sql_query('select * from redemption where member_id=?' if role=='Member' else 'select * from redemption',db,params=[mid] if role=='Member' else [])
    st.subheader('Live fulfillment');grid(live)
elif page=='Offers':
    header('Offer personalization','Rank opportunities by estimated incremental purchase probability and reward value.')
    o=load('offers');rank=load('offer_rankings','output').query('member_id==@mid').merge(o,on='offer_id')
    if role!='Member':
        a,b=st.columns(2);a.metric('Target uplift',f'{p.uplift:.1%}');b.metric('Decision group',p.uplift_group);grid(o[['offer_id','name','type','value','target_segment','valid_to']])
    st.subheader('Ranked offers for focus member');grid(rank[['offer_id','name','type','score','value']])
    if role in ['Admin','Marketing','Loyalty Manager']:
        with st.expander('Create offer'):
            name=st.text_input('Offer name');value=st.number_input('Offer value',1.,100000.,100.);segment=st.selectbox('Segment',load('segments','output').segment.tolist())
            if st.button('Save offer'):
                try:create_offer(name,value,segment);st.success('Operational offer created.')
                except Exception as exc:st.error(str(exc))
        st.subheader('A/B test (illustrative trial)')
        a,b,c,d=st.columns(4);na=a.number_input('A audience',1,1000000,1000);ca=b.number_input('A conversions',0,1000000,110);nb=c.number_input('B audience',1,1000000,1000);cb=d.number_input('B conversions',0,1000000,155)
        if st.button('Evaluate A/B trial'):
            try:
                result=ab_test(na,ca,nb,cb);st.json(result);pd.DataFrame([result]).to_csv(BASE/'output/offer_tests.csv',index=False)
            except Exception as exc:st.error(str(exc))
elif page=='Segments':
    header('RFM customer segments','Eight KMeans clusters with business-friendly labels and recommended actions.')
    seg=load('segments','output');st.plotly_chart(px.bar(seg,x='segment',y='members',color='avg_churn',color_continuous_scale='Teal',title='Segment size and modeled churn risk'),use_container_width=True)
    grid(seg);st.metric('Silhouette score',f"{metrics()['silhouette']:.3f}")
elif page=='Recommendations':
    header('Personalized recommendations','Hybrid 60% content affinity and 40% collaborative factorization, with eligibility filters.')
    st.subheader(f'Rewards for {row["name"]}');grid(recs(mid)[['rank','name','interest','points_cost','score','live_stock']]);st.caption('Already-redeemed, unaffordable, unavailable or negative-uplift items are excluded.')
    st.subheader('Offer ranking');rank=load('offer_rankings','output').query('member_id==@mid').merge(load('offers'),on='offer_id');grid(rank[['offer_id','name','score','value']])
elif page=='Analytics':
    header('Loyalty analytics','Model validation, program KPIs and synthetic benefit-cost ratios.')
    c=metrics()['classification'];a,b,d=st.columns(3);a.metric('Churn ROC-AUC',f"{c[-1]['roc_auc']:.3f}");b.metric('LTV normalized MAE',f"{metrics()['ltv_normalized_mae']:.2%}");d.metric('Qini coefficient',f"{metrics()['qini_coefficient']:.3f}")
    roi=load('loyalty_roi','output');dim=st.selectbox('ROI dimension',roi.dimension.unique());st.plotly_chart(px.bar(roi.query('dimension==@dim'),x='group',y='benefit_cost_ratio',color_discrete_sequence=['#217f88']),use_container_width=True)
    grid(roi.query('dimension==@dim'));st.caption('Synthetic benefit/cost assumptions; not realized financial returns.')
elif page=='Reports':
    header('Message and report studio','Generate member-specific content or program summaries. Offline templates are explicitly labeled.')
    kind=st.selectbox('Draft type',['reward','milestone','winback'] if role=='Member' else ['reward','milestone','winback','feedback','monthly','segment'])
    if st.button('Generate draft',type='primary'):
        ctx=context()
        if kind=='monthly':
            ctx={**k,'tier_counts':m.tier.value_counts().to_dict(),'segments':load('segments','output').to_dict('records')}
        elif kind=='feedback':
            fb=load('feedback');ctx={'nps':round(k['nps'],2),'themes':fb.feedback.value_counts().to_dict()}
        elif kind=='segment':ctx={'segment':p.segment,'cluster_stats':load('segments','output').query('segment==@p.segment').to_dict('records')}
        st.session_state['message']=draft(kind,ctx);st.session_state['message_key']=(role,mid,kind)
    if st.session_state.get('message_key')==(role,mid,kind):
        d=st.session_state['message'];show_message(d);st.download_button('Download message',d['subject']+'\n\n'+d['body']+'\n\n'+d['cta'],'message.md')
    if role!='Member':st.download_button('Export KPI CSV',(BASE/'output/program_kpis.csv').read_bytes(),'program_kpis.csv')
elif page=='Admin':
    header('Program configuration & live simulator','Adjust assumptions, test purchases and monitor financial effects.')
    st.subheader('What-if scenario');a,b,c,d,e=st.columns(5);er=a.slider('Earn multiplier',.5,2.,1.,.1);tt=b.slider('Tier threshold factor',.5,1.5,1.,.1);disc=c.slider('Reward discount',0.,.5,0.,.05);mix=d.slider('Catalog mix',.5,2.,1.,.1);of=e.slider('Offer frequency',.5,2.,1.,.1)
    s=scenario(k,er,tt,disc,mix,of);a,b,c=st.columns(3);a.metric('Repeat rate',f"{s['repeat_rate']:.1%}",f"{s['repeat_relative_change']:.1%} relative");b.metric('Redemption',f"{s['redemption_rate']:.1%}",f"{s['redemption_relative_change']:.1%} relative");c.metric('Benefit / cost',f"{s['benefit_cost_ratio']:.2f}x");st.caption('Illustrative assumptions, not measured program performance.')
    st.subheader('Live purchase → points → tier → recommendation → draft')
    amount=st.number_input('Purchase amount (INR)',min_value=1.,value=750.,step=50.)
    if st.button('Simulate purchase',type='primary'):
        try:
            status=earn(mid,amount);st.success(status);rr=recs(mid);grid(rr[['rank','name','points_cost']]);show_message(draft('reward',context()))
        except Exception as exc:st.error(f'Unable to complete simulation: {exc}')
    st.subheader('Role permissions');grid(pd.DataFrame([(r,', '.join(v)) for r,v in RBAC.items()],columns=['role','allowed views']))
    st.caption('To retrain: run python train.py from the project directory. Only trusted local administrators should change model artifacts.')
