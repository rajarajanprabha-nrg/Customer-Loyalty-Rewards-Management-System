"""Fit time-split prediction models, RFM segments and hybrid recommender; export evidence."""
from pathlib import Path
import json, warnings
import numpy as np,pandas as pd, joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.sparse import csr_matrix
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.decomposition import TruncatedSVD
from sklearn.metrics import (roc_auc_score,average_precision_score,accuracy_score,precision_score,recall_score,f1_score,confusion_matrix,roc_curve,precision_recall_curve,mean_absolute_error,silhouette_score)
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier,XGBRegressor
from generate_data import ASOF,TIERS,CATS,CHANNELS,BASE
warnings.filterwarnings('ignore',category=FutureWarning)
D=BASE/'data';O=BASE/'output';M=BASE/'models'
FEATURES=['days_since_last_purchase','purchase_frequency_90d','purchase_frequency_trend','points_earned_90d','points_redeemed_90d','engagement_score','tier_code','tenure_months','preferred_channel_code','category_diversity','avg_basket_90d','days_since_last_engagement','NPS_score','historical_spend','recency','frequency','monetary']
def read(n,**kwargs):return pd.read_csv(D/(n+'.csv'),**kwargs)
def output(n,d):d.to_csv(O/(n+'.csv'),index=False)
def chart(n,draw):
    plt.close('all');fig,ax=plt.subplots(figsize=(8,4.5));draw(ax);ax.grid(alpha=.18,axis='y');fig.tight_layout();fig.savefig(O/(n+'.png'),dpi=175);plt.close(fig)
def grouped(df,key,col,func='sum'):return df.groupby(key)[col].agg(func)
def current_features(m,t,l,e):
    t=t.copy();t['timestamp']=pd.to_datetime(t.timestamp);t['age']=(ASOF-t.timestamp).dt.days
    e=e.copy();e['timestamp']=pd.to_datetime(e.timestamp);e['age']=(ASOF-e.timestamp).dt.days
    l=l.copy();l['timestamp']=pd.to_datetime(l.timestamp);l['age']=(ASOF-l.timestamp).dt.days
    ix=m.member_id; t90=t[t.age<=90];tprev=t[(t.age>90)&(t.age<=180)];t12=t[t.age<=365]
    def align(s,default=0):return s.reindex(ix,fill_value=default).to_numpy()
    rec=align(t.groupby('member_id').age.min(),365);freq90=align(t90.groupby('member_id').size())
    eng=align(e[e.age<=90].groupby('member_id').size())
    bal=align(t12.groupby('member_id').amount.sum())
    return pd.DataFrame(dict(member_id=ix,days_since_last_purchase=rec,purchase_frequency_90d=freq90,purchase_frequency_trend=freq90-align(tprev.groupby('member_id').size()),points_earned_90d=align(l[(l.age<=90)&(l.points>0)].groupby('member_id').points.sum()),points_redeemed_90d=-align(l[(l.age<=90)&(l.points<0)].groupby('member_id').points.sum()),engagement_score=eng,tier_code=pd.Categorical(m.tier,categories=TIERS).codes,tenure_months=(ASOF-pd.to_datetime(m.join_date)).dt.days/30,preferred_channel_code=pd.Categorical(m.preferred_channel,categories=CHANNELS).codes,category_diversity=align(t12.groupby('member_id').category.nunique()),avg_basket_90d=align(t90.groupby('member_id').amount.mean()),days_since_last_engagement=align(e.groupby('member_id').age.min(),365),NPS_score=m.nps_score,historical_spend=bal,recency=rec,frequency=align(t12.groupby('member_id').size()),monetary=bal))
def train():
    O.mkdir(exist_ok=True);M.mkdir(exist_ok=True)
    s=read('training_snapshots');dates=sorted(s.snapshot_date.unique())
    tr=s[s.snapshot_date.isin(dates[:8])];va=s[s.snapshot_date.isin(dates[8:10])];te=s[s.snapshot_date.isin(dates[10:])]
    X,y=tr[FEATURES],tr.churn_90d; Xv,yv=va[FEATURES],va.churn_90d; Xt,yt=te[FEATURES],te.churn_90d
    kw=dict(n_estimators=120,max_depth=4,learning_rate=.08,n_jobs=4,random_state=60,tree_method='hist')
    xgb=XGBClassifier(**kw,scale_pos_weight=(y==0).sum()/max(1,(y==1).sum()),eval_metric='logloss')
    xgb.fit(X,y,eval_set=[(X,y),(Xv,yv)],verbose=False)
    logistic=LogisticRegression(max_iter=500,class_weight='balanced'); scale=StandardScaler();logistic.fit(scale.fit_transform(X),y)
    rf=RandomForestClassifier(n_estimators=80,max_depth=10,class_weight='balanced',n_jobs=4,random_state=60).fit(X,y)
    metrics=[];probs={}
    for name,prob in [('Logistic Regression',logistic.predict_proba(scale.transform(Xt))[:,1]),('Random Forest',rf.predict_proba(Xt)[:,1]),('XGBoost',xgb.predict_proba(Xt)[:,1])]:
        pred=prob>=.5;probs[name]=prob;metrics.append(dict(model=name,accuracy=accuracy_score(yt,pred),precision=precision_score(yt,pred),recall=recall_score(yt,pred),f1=f1_score(yt,pred),roc_auc=roc_auc_score(yt,prob),pr_auc=average_precision_score(yt,prob)))
    comp=pd.DataFrame(metrics);output('classification_metrics',comp)
    prob=probs['XGBoost']; cm=confusion_matrix(yt,prob>=.5); output('confusion_matrix',pd.DataFrame(cm,index=['Actual 0','Actual 1'],columns=['Predicted 0','Predicted 1']).reset_index())
    reg=XGBRegressor(**kw,objective='reg:squarederror').fit(X,tr.ltv_12m)
    lp=reg.predict(Xt); mae=mean_absolute_error(te.ltv_12m,lp); nmae=mae/te.ltv_12m.mean()
    upl=[]
    for treatment in [0,1]:
        sub=tr[tr.treatment==treatment];upl.append(XGBClassifier(**kw,eval_metric='logloss').fit(sub[FEATURES],sub.converted))
    up=upl[1].predict_proba(Xt)[:,1]-upl[0].predict_proba(Xt)[:,1]
    # Qini curve on randomized test outcomes; normalized by theoretical oracle ordering.
    def qini(order):
        q=te.iloc[order]; t=q.treatment.to_numpy(); y=q.converted.to_numpy(); ratio=t.mean()/(1-t.mean());gain=np.cumsum(y*t-y*(1-t)*ratio);return np.r_[0,gain]
    order=np.argsort(-up); curve=qini(order); oracle=qini(np.argsort(-(te.converted.to_numpy()*np.where(te.treatment.to_numpy()==1,1.,-te.treatment.mean()/(1-te.treatment.mean())))))
    random=np.linspace(0,curve[-1],len(curve)); area=np.trapezoid(curve-random); denom=np.trapezoid(oracle-random); qcoef=area/denom if denom else 0
    joblib.dump(xgb,M/'churn.joblib');joblib.dump(reg,M/'ltv.joblib');joblib.dump(upl,M/'uplift.joblib')
    chart('accuracy_comparison',lambda a:(a.bar(comp.model,comp.accuracy,color=['#6799b9','#477093','#153d5b']),a.set(ylim=(0,1),ylabel='Accuracy',title='Chronological test accuracy')))
    def prf(a):
        x=np.arange(3)
        for j,k in enumerate(['precision','recall','f1']):a.bar(x+(j-1)*.23,comp[k],.23,label=k)
        a.set_xticks(x,comp.model);a.set_ylim(0,1);a.set_title('Precision, recall and F1');a.legend()
    chart('precision_recall_f1',prf)
    def conf(a):
        a.imshow(cm,cmap='Blues');a.grid(False)
        for i in range(2):
            for j in range(2):a.text(j,i,f'{cm[i,j]:,}',ha='center',va='center',color='white' if cm[i,j]>cm.max()/2 else '#142c43',fontsize=15)
        a.set(xticks=[0,1],yticks=[0,1],xlabel='Predicted churn',ylabel='Actual churn',title='XGBoost confusion matrix')
    chart('confusion_matrix',conf)
    history=xgb.evals_result(); chart('training_validation_loss',lambda a:(a.plot(history['validation_0']['logloss'],label='Train'),a.plot(history['validation_1']['logloss'],label='Validation'),a.legend(),a.set(xlabel='Boosting iteration',ylabel='Log loss',title='Training and validation loss')))
    def roc(a):
        for k,v in probs.items():
            f,t,_=roc_curve(yt,v);a.plot(f,t,label=f'{k}: {roc_auc_score(yt,v):.3f}')
        a.plot([0,1],[0,1],'--',color='grey');a.set(xlabel='False positive rate',ylabel='True positive rate',title='ROC curves');a.legend()
    chart('roc_curve',roc)
    importance=pd.DataFrame({'feature':FEATURES,'importance':xgb.feature_importances_}).sort_values('importance',ascending=False);output('feature_importance',importance)
    chart('feature_importance',lambda a:(a.barh(importance.feature.head(10)[::-1],importance.importance.head(10)[::-1],color='#287e85'),a.set(title='XGBoost gain-based feature importance',xlabel='Relative importance')))
    chart('ltv_predictions',lambda a:(a.scatter(te.ltv_12m.iloc[:1500],lp[:1500],s=8,alpha=.25),a.plot([0,max(lp)],[0,max(lp)],'--',color='grey'),a.set(xlabel='Actual synthetic LTV',ylabel='Predicted LTV',title='Forward 12-month LTV')))
    chart('qini_curve',lambda a:(a.plot(np.linspace(0,100,len(curve)),curve,label='Predicted uplift'),a.plot(np.linspace(0,100,len(curve)),random,'--',label='Random targeting'),a.set(xlabel='Targeted population (%)',ylabel='Incremental conversions proxy',title=f'Qini curve (normalized coefficient {qcoef:.3f})'),a.legend()))
    m=read('members');t=read('transactions');l=read('points_ledger');e=read('engagement');r=read('redemptions');catalog=read('rewards_catalog');offers=read('offers')
    f=current_features(m,t,l,e);f['churn_probability']=xgb.predict_proba(f[FEATURES])[:,1];f['predicted_ltv']=reg.predict(f[FEATURES]).clip(0);f['p_control']=upl[0].predict_proba(f[FEATURES])[:,1];f['p_treatment']=upl[1].predict_proba(f[FEATURES])[:,1];f['uplift']=f.p_treatment-f.p_control
    f['uplift_group']=np.select([f.uplift<0,f.uplift>=.1,f.p_control>=.5],['Do Not Disturb','Persuadables','Sure Things'],default='Lost Causes')
    # RFM quantile ranks; KMeans normalized values; unique business labels via ranked profiles.
    for col in ['recency','frequency','monetary']:f[col+'_score']=pd.qcut(f[col].rank(method='first'),5,labels=[5,4,3,2,1] if col=='recency' else [1,2,3,4,5]).astype(int)
    f['rfm_score']=f.recency_score.astype(str)+f.frequency_score.astype(str)+f.monetary_score.astype(str)
    z=StandardScaler().fit_transform(np.log1p(f[['recency','frequency','monetary','engagement_score','tier_code']]))
    km=KMeans(n_clusters=8,n_init=10,random_state=60).fit(z);f['cluster']=km.labels_
    prof=f.groupby('cluster')[['recency','frequency','monetary','engagement_score','tenure_months','churn_probability']].mean()
    remaining=list(prof.index); labels={}
    for name,score in [('Champions',prof.monetary+prof.frequency*300-prof.recency*50),('Hibernating',prof.recency-prof.frequency*12),('New',-prof.tenure_months),('Cannot Lose Them',prof.monetary*prof.churn_probability),('Loyal',prof.frequency-prof.recency/30),('At-Risk',prof.churn_probability),('Potential Loyalist',prof.engagement_score),('Price Sensitive',-prof.monetary)]:
        c=score.loc[remaining].idxmax();labels[c]=name;remaining.remove(c)
    f['segment']=f.cluster.map(labels); silhouette=silhouette_score(z,f.cluster,sample_size=min(3000,len(f)),random_state=60)
    actions={'Champions':'Exclusive previews','Loyal':'Tier upgrade progress','Hibernating':'Limited win-back test','New':'Onboarding rewards','Cannot Lose Them':'Priority service recovery','At-Risk':'Target positive uplift only','Potential Loyalist':'Personalized category rewards','Price Sensitive':'Affordable point rewards'}
    seg=f.groupby('segment').agg(members=('member_id','size'),avg_spend=('monetary','mean'),avg_churn=('churn_probability','mean'),engagement=('engagement_score','mean')).reset_index();seg['recommended_action']=seg.segment.map(actions);output('segments',seg)
    output('member_predictions',f);output('uplift_predictions',f[['member_id','p_control','p_treatment','uplift','uplift_group']])
    chart('segments',lambda a:(a.barh(seg.segment,seg.members,color='#287e85'),a.set(xlabel='Members',title='RFM and engagement clusters')))
    chart('uplift_groups',lambda a:(f.uplift_group.value_counts().plot.bar(ax=a,color='#287e85',rot=15),a.set(ylabel='Members',title='Uplift decision groups')))
    # Train matrix factorization on earlier 3 redemptions, hold out latest event per member.
    r=r.sort_values(['member_id','redeemed_at','redemption_id']);hold=r.groupby('member_id').tail(1);hist=r.drop(hold.index)
    mat=csr_matrix((np.ones(len(hist)),(hist.member_id-1,hist.reward_id-1)),shape=(len(m),len(catalog)))
    svd=TruncatedSVD(n_components=16,random_state=60);latent=svd.fit_transform(mat)
    joblib.dump({'member_factors':latent,'reward_factors':svd.components_,'history':mat},M/'recommender.joblib',compress=3)
    reward_vectors=pd.get_dummies(catalog.interest).reindex(columns=CATS,fill_value=0).to_numpy(dtype=float)
    member_vectors=pd.get_dummies(m.preferred_category).reindex(columns=CATS,fill_value=0).to_numpy(dtype=float)
    recs=[]; eval_count=0; hits=0; test_ids=set(m.member_id.sample(min(100,len(m)),random_state=60))
    actual=hold.set_index('member_id').reward_id.to_dict()
    for i in range(0,len(m),500):
        j=min(i+500,len(m)); content=member_vectors[i:j]@reward_vectors.T; coll=latent[i:j]@svd.components_
        coll=(coll-coll.min(axis=1,keepdims=True))/(np.ptp(coll,axis=1,keepdims=True)+1e-8); score=.6*content+.4*coll
        eligible=(catalog.stock.to_numpy()>0)&catalog.is_active.to_numpy()&(catalog.estimated_uplift.to_numpy()>=0)
        score[:,~eligible]=-np.inf;score[catalog.points_cost.to_numpy()[None,:]>m.points_balance.to_numpy()[i:j,None]]=-np.inf
        hx,hy=mat[i:j].nonzero();score[hx,hy]=-np.inf
        top=np.argsort(-score,axis=1)[:,:6]
        for a in range(j-i):
            mid=int(m.member_id.iloc[i+a]); ids=[]
            for k,idx in enumerate(top[a]):
                if not np.isfinite(score[a,idx]):continue
                rid=int(catalog.reward_id.iloc[idx]);
                if k<5:ids.append(rid)
                if rid!=actual[mid] and sum(1 for z in top[a][:k] if int(catalog.reward_id.iloc[z])!=actual[mid] and np.isfinite(score[a,z]))<5:recs.append((mid,k+1,rid,round(float(score[a,idx]),5)))
            if mid in test_ids:eval_count+=len(ids);hits+=int(actual[mid] in ids)
    recommendation=pd.DataFrame(recs,columns=['member_id','rank','reward_id','score'])
    # Production recommendations must also exclude latest historical redemptions.
    recommendation['rank']=recommendation.groupby('member_id').cumcount()+1
    output('reward_recommendations',recommendation)
    # Rank by uplift * value * channel relevance, only positive uplift.
    rank_rows=[]
    for segment,g in f[f.uplift>=.1].groupby('segment'):
        offer=offers[(offers.target_segment==segment)&offers.is_active].nlargest(5,'value')
        for v in offer.itertuples():
            tmp=g[['member_id','uplift','preferred_channel_code']].copy();tmp['offer_id']=v.offer_id;tmp['channel_relevance']=np.where(tmp.preferred_channel_code==v.offer_id%len(CHANNELS),1.0,.7);tmp['score']=tmp.uplift*v.value*tmp.channel_relevance;rank_rows.append(tmp.drop(columns='preferred_channel_code'))
    output('offer_rankings',pd.concat(rank_rows,ignore_index=True).sort_values(['member_id','score'],ascending=[True,False]) if rank_rows else pd.DataFrame(columns=['member_id','uplift','offer_id','score']))
    try:
        import shap
        explainer=shap.TreeExplainer(xgb); sv=explainer.shap_values(f[FEATURES].iloc[:2000])
        shap_global=pd.DataFrame({'feature':FEATURES,'mean_abs_shap':np.abs(sv).mean(0)}).sort_values('mean_abs_shap',ascending=False);output('shap_global',shap_global)
        local=[]
        for row,arr in zip(f.member_id.iloc[:2000],sv):
            for ind in np.argsort(-np.abs(arr))[:5]:local.append((row,FEATURES[ind],arr[ind]))
        output('shap_local',pd.DataFrame(local,columns=['member_id','feature','shap_value']))
        chart('shap_global',lambda a:(a.barh(shap_global.feature.head(8)[::-1],shap_global.mean_abs_shap.head(8)[::-1],color='#287e85'),a.set(title=f'SHAP global drivers ({min(2000,len(f)):,} members)',xlabel='Mean absolute SHAP')))
        shap_status=f'TreeExplainer: {min(2000,len(f)):,} scored members'
    except Exception as exc:shap_status=f'Not available: {type(exc).__name__}: {exc}'
    earned=l.loc[l.points>0,'points'].sum();redeemed=-l.loc[l.event_type=='Redeem','points'].sum()
    active=(f.recency<=90).mean();repeat=(f.frequency>=2).mean();red_rate=redeemed/earned;nps=((m.nps_score>=9).mean()-(m.nps_score<=6).mean())*100
    agg=f.merge(m[['member_id','tier','preferred_channel','points_balance']],on='member_id')
    redm=r.groupby('member_id').points_used.sum(); agg['redeemed_points']=agg.member_id.map(redm).fillna(0)
    agg['program_cost']=agg.redeemed_points*.1+agg.points_balance*.02+50;agg['program_benefit']=agg.uplift.clip(lower=0)*agg.monetary*.15+agg.predicted_ltv*(1-agg.churn_probability)*.025
    roirows=[]
    for key in ['tier','segment','preferred_channel']:
        for label,g in agg.groupby(key):roirows.append((key,label,g.program_cost.sum(),g.program_benefit.sum(),g.program_benefit.sum()/g.program_cost.sum()))
    roi=pd.DataFrame(roirows,columns=['dimension','group','cost','benefit','benefit_cost_ratio']);output('loyalty_roi',roi)
    ratio=agg.program_benefit.sum()/agg.program_cost.sum()
    kpis={'members':len(m),'active_rate':active,'repeat_rate':repeat,'redemption_rate':red_rate,'breakage_rate':0.0,'modeled_churn_rate':f.churn_probability.mean(),'mean_predicted_ltv':f.predicted_ltv.mean(),'nps':nps,'benefit_cost_ratio':ratio,'points_earned':int(earned),'points_redeemed':int(redeemed)};output('program_kpis',pd.DataFrame(kpis.items(),columns=['kpi','value']))
    chart('tier_distribution',lambda a:(m.tier.value_counts().reindex(TIERS).plot.bar(ax=a,color='#287e85',rot=0),a.set(ylabel='Members',title='Tier distribution')))
    chart('roi_by_tier',lambda a:(roi.query("dimension=='tier'").set_index('group').benefit_cost_ratio.plot.bar(ax=a,color='#287e85',rot=0),a.axhline(1,ls='--',color='grey'),a.set(ylabel='Benefit / cost',title='Synthetic program ROI by tier')))
    result=dict(train_rows=len(tr),validation_rows=len(va),test_rows=len(te),train_dates=[dates[0],dates[7]],test_dates=[dates[10],dates[11]],classification=metrics,ltv_mae=mae,ltv_normalized_mae=nmae,silhouette=silhouette,qini_coefficient=qcoef,recommendation_precision_at_5=hits/max(1,eval_count),recommendation_hit_rate=hits/max(1,len(test_ids)),recommendation_test_members=len(test_ids),recommendation_hits=hits,shap_status=shap_status,kpis=kpis)
    (O/'metrics.json').write_text(json.dumps(result,indent=2,default=float)); print(json.dumps(result,indent=2,default=float))
if __name__=='__main__':train()
