"""Reproducible, entirely synthetic retail dataset; no actual customer PII."""
from pathlib import Path
import argparse
import numpy as np, pandas as pd
BASE=Path(__file__).resolve().parent
ASOF=pd.Timestamp("2026-12-01")
TIERS=["Bronze","Silver","Gold","Platinum","Diamond"]
CATS=np.array(["Grocery","Fashion","Electronics","Beauty","Home","Travel","Sports","Books"])
CHANNELS=np.array(["Email","SMS","Push","App"])
SEGMENTS=["Champions","Loyal","At-Risk","Hibernating","New","Potential Loyalist","Cannot Lose Them","Price Sensitive"]
def generate(n=50000, seed=60):
    p=BASE/'data'; p.mkdir(exist_ok=True)
    rng=np.random.default_rng(seed)
    def save(name, df):
        df.to_csv(p/(name+'.csv'),index=False)
        df.head(100).to_csv(BASE/'sample_data'/(name+'.csv'),index=False)
        return df
    def dates(days): return pd.to_datetime(ASOF-pd.to_timedelta(days,unit='D')).strftime('%Y-%m-%d')
    mid=np.arange(1,n+1); persona=rng.integers(0,8,n)
    category=rng.choice(CATS,n); channel=rng.choice(CHANNELS,n)
    intensity=np.array([2.5,1.8,.6,.15,.9,1.2,.5,.7])[persona]
    basket=np.array([1150,750,450,260,450,600,1500,300])[persona]*rng.lognormal(0,.3,n)
    rec=np.maximum(1,(rng.exponential(np.array([8,15,100,180,25,30,105,40])[persona])).astype(int)).clip(1,330)
    tenure=np.where(persona==4,rng.integers(45,180,n),rng.integers(365,1500,n))
    tenure=np.maximum(tenure,rec+1)
    tiers=save('tiers',pd.DataFrame(dict(tier_id=range(1,6),name=TIERS,min_points_12m=[0,3000,8000,18000,35000],min_spend_12m=[0,3000,8000,18000,35000],min_visits_12m=[0,5,12,25,45],benefits=['Standard rewards','Early access','Bonus rewards','Priority support','Exclusive offers'],earn_multiplier=[1,1.1,1.25,1.5,2])))
    # Each member has at least one observed purchase. Weighted allocation totals 10*n.
    extra=rng.choice(mid,9*n,p=intensity/intensity.sum()); tm=np.concatenate([mid,extra]); rng.shuffle(tm)
    age=rec[tm-1]+(rng.random(len(tm))*np.maximum(1,np.minimum(365,tenure[tm-1])-rec[tm-1])).astype(int)
    age[:0]=[] 
    amt=np.round(basket[tm-1]*rng.lognormal(0,.45,len(tm)),2)
    tcat=np.where(rng.random(len(tm))<.72,category[tm-1],rng.choice(CATS,len(tm)))
    txn=save('transactions',pd.DataFrame(dict(txn_id=np.arange(1,len(tm)+1),member_id=tm,timestamp=dates(age),amount=amt,category=tcat,channel=rng.choice(['Store','Online','App'],len(tm)),store_id=rng.integers(1,51,len(tm)))))
    stats=txn.groupby('member_id').amount.agg(['sum','count']).reindex(mid,fill_value=0)
    tier=np.searchsorted([3000,8000,18000,35000],stats['sum'].to_numpy(),side='right')
    reward_id=np.arange(1,501); rc=np.resize(CATS,500)
    reward=save('rewards_catalog',pd.DataFrame(dict(reward_id=reward_id,name=[f'{c} reward {i:03}' for i,c in zip(reward_id,rc)],category=np.resize(['Discount','Product','Experience','Cashback','Charity'],500),interest=rc,description=[f'{c} shopping reward and member benefit' for c in rc],points_cost=rng.integers(100,701,500),cash_value=rng.integers(20,141,500),partner=np.resize(['Retail Partner A','Retail Partner B','Retail Partner C'],500),is_active=True,stock=10000,estimated_uplift=rng.uniform(-.05,.25,500).round(4))))
    # Four historical redemptions per member; affinities deliberately structured.
    rm=np.repeat(mid,4); choices=np.array([np.flatnonzero(rc==c)+1 for c in CATS],dtype=object) if False else {c:reward_id[rc==c] for c in CATS}
    # Fixed preferred popular rewards are easier to recommend, but holdout remains unseen.
    rr=np.array([rng.choice(choices[c][:12],4,replace=False) for c in category]).ravel()
    ra=np.tile([160,120,80,20],n)
    red=save('redemptions',pd.DataFrame(dict(redemption_id=np.arange(1,4*n+1),member_id=rm,reward_id=rr,points_used=reward.points_cost.to_numpy()[rr-1],redeemed_at=dates(ra),channel=channel[rm-1],status='Fulfilled')))
    # Historical bonus lots precede redemptions, then purchases, redemption and additional earns.
    bonus=pd.DataFrame(dict(member_id=mid,timestamp=dates(np.minimum(tenure,300)),event_type='Earn',points=4000,reference_id=['JOIN-'+str(i) for i in mid],source='Promo'))
    # Reward activity is restricted to dates after join.
    red['redeemed_at']=dates(np.minimum(ra,tenure[rm-1]-1)); red=save('redemptions',red)
    # Ensure opening lot predates all redemptions.
    bonus['timestamp']=dates(np.minimum(tenure,365))
    purch=pd.DataFrame(dict(member_id=tm,timestamp=txn.timestamp,event_type='Earn',points=np.floor(amt).astype(int),reference_id='TX-'+txn.txn_id.astype(str),source='Purchase'))
    redeem=pd.DataFrame(dict(member_id=rm,timestamp=red.redeemed_at,event_type='Redeem',points=-red.points_used,reference_id='R-'+red.redemption_id.astype(str),source='Catalog'))
    xm=rng.choice(mid,5*n); source=rng.choice(['Referral','Review','Birthday','Promo'],5*n)
    xp=np.select([source=='Referral',source=='Review',source=='Birthday'],[500,50,100],default=200)
    add=pd.DataFrame(dict(member_id=xm,timestamp=dates(rng.integers(1,np.minimum(365,tenure[xm-1])+1)),event_type='Earn',points=xp,reference_id=['EX-'+str(i) for i in range(len(xm))],source=source))
    ledger=pd.concat([bonus,purch,redeem,add],ignore_index=True).sort_values(['timestamp','event_type'],kind='stable')
    ledger['entry_id']=np.arange(1,len(ledger)+1);ledger['balance_after']=ledger.groupby('member_id').points.cumsum()
    assert ledger.balance_after.min()>=0
    save('points_ledger',ledger[['entry_id','member_id','timestamp','event_type','points','reference_id','balance_after','source']])
    balance=ledger.groupby('member_id').points.sum().reindex(mid)
    # Snapshot member attributes (identifiers, contact addresses all fictional).
    nps=np.clip(np.round(10-0.025*rec+rng.normal(0,1.4,n)),0,10).astype(int)
    save('members',pd.DataFrame(dict(member_id=mid,name=[f'Member {i:05}' for i in mid],email=[f'member{i}@example.invalid' for i in mid],phone='',join_date=dates(tenure),tier=np.array(TIERS)[tier],points_balance=balance.to_numpy(),lifetime_value=stats['sum'].round(2).to_numpy(),birthday=dates(rng.integers(7000,23000,n)),preferred_channel=channel,preferred_category=category,city=rng.choice(['Chennai','Bengaluru','Salem','Coimbatore','Vellore','Kochi'],n),age=rng.integers(18,76,n),is_active=rec<=90,nps_score=nps)))
    of=save('offers',pd.DataFrame(dict(offer_id=np.arange(1,1001),name=[f'Offer {i:04}' for i in range(1,1001)],type=rng.choice(['Discount','BOGO','Cashback','Bonus Points'],1000),value=rng.integers(20,500,1000),valid_from='2026-11-01',valid_to='2027-01-31',target_segment=rng.choice(SEGMENTS,1000),is_active=True)))
    am=rng.choice(mid,10*n); sent=dates(rng.integers(2,np.minimum(90,tenure[am-1])+1))
    opened=rng.random(len(am))<np.clip(.45-rec[am-1]/700,.05,.8); clicked=opened&(rng.random(len(am))<.4); converted=clicked&(rng.random(len(am))<.4)
    save('offer_assignments',pd.DataFrame(dict(assignment_id=np.arange(1,len(am)+1),offer_id=rng.integers(1,1001,len(am)),member_id=am,sent_at=sent,opened_at=np.where(opened,sent,''),clicked_at=np.where(clicked,sent,''),converted_at=np.where(converted,sent,''),channel=channel[am-1])))
    em=rng.choice(mid,6*n); save('engagement',pd.DataFrame(dict(event_id=np.arange(1,len(em)+1),member_id=em,timestamp=dates(rng.integers(1,np.minimum(365,tenure[em-1])+1)),event_type=rng.choice(['email_open','email_click','push','sms','app_visit'],len(em)))))
    ref=rng.choice(mid,n); referred=rng.choice(mid,n); referred=np.where(ref==referred,referred%n+1,referred); status=rng.choice(['Invited','SignedUp','FirstPurchase'],n)
    save('referrals',pd.DataFrame(dict(referrer_id=ref,referred_id=referred,status=status,points_awarded=np.where(status=='FirstPurchase',500,0))))
    churn_ids=mid[np.argsort(rec)[-max(1,n//5):]]
    save('churn_events',pd.DataFrame(dict(member_id=churn_ids,churned_at='2026-12-01',reason=rng.choice(['Inactive','Low engagement','Price sensitivity'],len(churn_ids)))))
    # Create independent, time-ordered ML snapshots. Targets are synthetic forward outcomes,
    # generated from latent behavior and random treatment, NOT post-outcome feature columns.
    rows=[]
    for snap in pd.date_range('2024-01-01',periods=12,freq='MS'):
        k=max(200,n//4); ix=rng.choice(n,k,replace=k>n)
        days=np.clip(rec[ix]+rng.normal(0,15,k),1,365); freq=rng.poisson(2.5*intensity[ix]); trend=rng.normal(intensity[ix]-.9,.45,k); spend=basket[ix]*(freq+1)*rng.uniform(1,3,k); engagement=np.clip(7-days/28+rng.normal(0,1.8,k),0,12); score=np.clip(10-days/28+rng.normal(0,1.3,k),0,10)
        logit=(days-80)/16-0.45*freq-0.6*trend-0.18*engagement
        prob=1/(1+np.exp(-logit)); y=rng.binomial(1,prob)
        ltv=np.maximum(0,spend*2.1+freq*400+engagement*90+rng.normal(0,350,k))
        # randomized treatment; strong heterogeneity based on behavior profiles
        base=np.clip(.12+.065*freq+.018*engagement,.04,.8)
        effect=np.select([days>105,(days>30)&(days<=105),freq>=6],[-.08,.42,.01],default=.08)
        tr=rng.integers(0,2,k); conv=rng.binomial(1,np.clip(base+tr*effect,.01,.99))
        rows.append(pd.DataFrame(dict(snapshot_date=snap.date(),member_id=mid[ix],days_since_last_purchase=days,purchase_frequency_90d=freq,purchase_frequency_trend=trend,points_earned_90d=spend*.37,points_redeemed_90d=np.minimum(spend*.2,rng.uniform(0,900,k)),engagement_score=engagement,tier_code=tier[ix],tenure_months=tenure[ix]/30,preferred_channel_code=pd.Categorical(channel[ix],categories=CHANNELS).codes,category_diversity=np.minimum(8,freq+1),avg_basket_90d=basket[ix],days_since_last_engagement=np.maximum(1,days*.6+rng.normal(0,8,k)),NPS_score=score,historical_spend=spend,recency=days,frequency=freq*4,monetary=spend,churn_90d=y,ltv_12m=ltv,treatment=tr,converted=conv,true_uplift=effect)))
    save('training_snapshots',pd.concat(rows,ignore_index=True).round(4))
    save('feedback',pd.DataFrame(dict(member_id=mid,nps_score=nps,feedback=np.where(nps>=9,'Useful rewards and easy redemption',np.where(nps>=7,'More category choices would help','Points expiry and redemption thresholds are confusing')))))
    print('Generated:', {f.stem:sum(1 for _ in open(f))-1 for f in p.glob('*.csv')})
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--members',type=int,default=50000); ap.add_argument('--seed',type=int,default=60);a=ap.parse_args();generate(a.members,a.seed)
