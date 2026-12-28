"""Transactional SQLite service. Live changes are isolated from the historical CSV snapshot."""
from pathlib import Path
import sqlite3, json, uuid, csv, datetime as dt, os
import numpy as np, pandas as pd
from scipy.stats import chi2_contingency
from generate_data import BASE,ASOF,TIERS
D=BASE/'data';O=BASE/'output';L=BASE/'logs'; DB=D/'loyalty.db'
RBAC={'Member':['Dashboard','Members','Points Ledger','Rewards Catalog','Redemptions','Offers','Recommendations','Reports'],'Loyalty Manager':['Dashboard','Members','Tiers','Points Ledger','Rewards Catalog','Redemptions','Offers','Segments','Recommendations','Analytics','Reports'],'Marketing':['Dashboard','Offers','Segments','Recommendations','Reports'],'CMO':['Dashboard','Members','Tiers','Points Ledger','Rewards Catalog','Redemptions','Offers','Segments','Recommendations','Analytics','Reports'],'Admin':['Dashboard','Members','Tiers','Points Ledger','Rewards Catalog','Redemptions','Offers','Segments','Recommendations','Analytics','Reports','Admin']}
def csvlog(name,fields,row):
    L.mkdir(exist_ok=True);p=L/name
    with p.open('a',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields)
        if f.tell()==0:w.writeheader()
        w.writerow(row)
def connect(db=DB):
    c=sqlite3.connect(db,timeout=10);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA journal_mode=WAL');return c
def initialize(db=DB):
    with connect(db) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS member(id INTEGER PRIMARY KEY,tier INTEGER NOT NULL,grace_since TEXT);
        CREATE TABLE IF NOT EXISTS reward(id INTEGER PRIMARY KEY,name TEXT,cost INTEGER CHECK(cost>0),stock INTEGER CHECK(stock>=0),active INTEGER);
        CREATE TABLE IF NOT EXISTS lot(id INTEGER PRIMARY KEY,member_id INTEGER REFERENCES member(id),earned_at TEXT,remaining INTEGER CHECK(remaining>=0),source TEXT);
        CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY,member_id INTEGER REFERENCES member(id),event_at TEXT,kind TEXT,points INTEGER,balance_after INTEGER CHECK(balance_after>=0),reference TEXT UNIQUE,source TEXT);
        CREATE TABLE IF NOT EXISTS redemption(code TEXT PRIMARY KEY,member_id INTEGER REFERENCES member(id),reward_id INTEGER REFERENCES reward(id),points INTEGER,redeemed_at TEXT,request_id TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS tier_change(id INTEGER PRIMARY KEY,member_id INTEGER REFERENCES member(id),event_at TEXT,old_tier INTEGER,new_tier INTEGER,reason TEXT);
        CREATE TABLE IF NOT EXISTS purchase(id TEXT PRIMARY KEY,member_id INTEGER REFERENCES member(id),event_at TEXT,amount REAL CHECK(amount>0));
        CREATE TABLE IF NOT EXISTS offer(id INTEGER PRIMARY KEY,name TEXT,value REAL,segment TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,at TEXT,member_id INTEGER,action TEXT,detail TEXT);
        CREATE TRIGGER IF NOT EXISTS ledger_no_update BEFORE UPDATE ON ledger BEGIN SELECT RAISE(ABORT,'append-only ledger'); END;
        CREATE TRIGGER IF NOT EXISTS ledger_no_delete BEFORE DELETE ON ledger BEGIN SELECT RAISE(ABORT,'append-only ledger'); END;
        """)
        if c.execute('select count(*) from reward').fetchone()[0]==0:
            r=pd.read_csv(D/'rewards_catalog.csv');c.executemany('insert into reward values(?,?,?,?,?)',[(int(x.reward_id),x.name,int(x.points_cost),int(x.stock),int(x.is_active)) for x in r.itertuples()])
def balance(c,mid):return c.execute('select coalesce(sum(remaining),0) from lot where member_id=?',(mid,)).fetchone()[0]
def timestamp(now):return pd.Timestamp(now).isoformat()
def audit(c,mid,action,detail,now):
    row=dict(at=timestamp(now),member_id=mid,action=action,detail=detail);c.execute('insert into audit(at,member_id,action,detail) values(:at,:member_id,:action,:detail)',row);return row
def export_audit(db=DB):
    with connect(db) as c:pd.read_sql_query('select at,member_id,action,detail from audit order by id',c).to_csv(L/'audit_log.csv',index=False)
def add_entry(c,mid,now,kind,points,ref,source):
    c.execute('insert into ledger(member_id,event_at,kind,points,balance_after,reference,source) values(?,?,?,?,?,?,?)',(mid,timestamp(now),kind,points,balance(c,mid),ref,source))
def consume(c,mid,points):
    if points>balance(c,mid):raise ValueError('Insufficient unexpired points')
    for lot in c.execute('select id,remaining from lot where member_id=? and remaining>0 order by earned_at,id',(mid,)).fetchall():
        used=min(points,lot['remaining']);c.execute('update lot set remaining=remaining-? where id=?',(used,lot['id']));points-=used
        if points==0:return
def seed_member(mid,db=DB):
    initialize(db)
    with connect(db) as c:
        if c.execute('select 1 from member where id=?',(mid,)).fetchone():return
        m=pd.read_csv(D/'members.csv',usecols=['member_id','tier']);tier=m.loc[m.member_id==mid,'tier']
        if tier.empty:raise ValueError('Unknown member')
        c.execute('insert into member(id,tier) values(?,?)',(mid,TIERS.index(tier.iloc[0])))
        # Rebuild lots by replaying historical ledger rather than inventing balances.
        l=pd.read_csv(D/'points_ledger.csv',usecols=['member_id','timestamp','event_type','points','reference_id','source'])
        for row in l[l.member_id==mid].sort_values('timestamp',kind='stable').itertuples():
            if row.points>0:c.execute('insert into lot(member_id,earned_at,remaining,source) values(?,?,?,?)',(mid,row.timestamp,int(row.points),row.source))
            elif row.points<0:consume(c,mid,-int(row.points))
            add_entry(c,mid,row.timestamp,row.event_type,int(row.points),'historical-'+str(row.reference_id),row.source)
def expire(c,mid,now):
    cutoff=(pd.Timestamp(now)-pd.DateOffset(months=24)).isoformat()
    expired=c.execute('select id,remaining from lot where member_id=? and remaining>0 and earned_at<=?',(mid,cutoff)).fetchall()
    for lot in expired:
        c.execute('update lot set remaining=0 where id=?',(lot['id'],));add_entry(c,mid,now,'Expire',-lot['remaining'],f'expire-{lot["id"]}','FIFO expiry');audit(c,mid,'Expire',str(lot['remaining']),now)
def tier_check(c,mid,now):
    row=c.execute('select tier,grace_since from member where id=?',(mid,)).fetchone();old=row['tier'];cutoff=pd.Timestamp(now)-pd.DateOffset(months=12)
    hist=pd.read_csv(D/'transactions.csv',usecols=['member_id','timestamp','amount']);hist=hist[(hist.member_id==mid)&(pd.to_datetime(hist.timestamp)>=cutoff)&(pd.to_datetime(hist.timestamp)<=pd.Timestamp(now))]
    live=c.execute('select coalesce(sum(amount),0),count(*) from purchase where member_id=? and event_at>=? and event_at<=?',(mid,cutoff.isoformat(),timestamp(now))).fetchone()
    spend=hist.amount.sum()+live[0];visits=len(hist)+live[1]
    # Earns from the ledger, not the unspent balance.
    pts=c.execute("select coalesce(sum(points),0) from ledger where member_id=? and kind='Earn' and event_at>=? and event_at<=?",(mid,cutoff.isoformat(),timestamp(now))).fetchone()[0]
    rules=pd.read_csv(D/'tiers.csv');target=max(i for i,x in enumerate(rules.itertuples()) if pts>=x.min_points_12m or spend>=x.min_spend_12m or visits>=x.min_visits_12m)
    new=old;grace=row['grace_since'];reason=''
    if target>old:new=old+1;grace=None;reason='Rolling threshold earned; one-level upgrade'
    elif target<old:
        if not grace:grace=timestamp(now)
        elif pd.Timestamp(now)-pd.Timestamp(grace)>=pd.Timedelta(days=30):new=old-1;grace=None;reason='30-day downgrade grace completed'
    else:grace=None
    c.execute('update member set tier=?,grace_since=? where id=?',(new,grace,mid))
    if old!=new:c.execute('insert into tier_change(member_id,event_at,old_tier,new_tier,reason) values(?,?,?,?,?)',(mid,timestamp(now),old,new,reason));audit(c,mid,'Tier change',reason,now)
    return TIERS[new]
def earn(mid,amount,source='Purchase',now=ASOF,db=DB,reference=None):
    if amount<=0:raise ValueError('Amount must be positive')
    seed_member(mid,db);ref=reference or uuid.uuid4().hex
    with connect(db) as c:
        c.execute('BEGIN IMMEDIATE');expire(c,mid,now)
        old=c.execute('select tier from member where id=?',(mid,)).fetchone()[0];mult=[1,1.1,1.25,1.5,2][old]
        points=int(amount*mult) if source=='Purchase' else {'Referral':500,'Review':50,'Birthday':100}.get(source,int(amount))
        if points<=0:raise ValueError('No points to earn')
        if source=='Purchase':c.execute('insert into purchase values(?,?,?,?)',(ref,mid,timestamp(now),amount))
        c.execute('insert into lot(member_id,earned_at,remaining,source) values(?,?,?,?)',(mid,timestamp(now),points,source));add_entry(c,mid,now,'Earn',points,ref,source);audit(c,mid,'Earn',f'{points} points; {source}',now);tier=tier_check(c,mid,now);bal=balance(c,mid)
    export_audit(db);return {'member_id':mid,'earned':points,'balance':bal,'tier':tier}
def redeem(mid,rid,request_id,now=ASOF,db=DB):
    seed_member(mid,db)
    with connect(db) as c:
        c.execute('BEGIN IMMEDIATE');expire(c,mid,now)
        if c.execute('select 1 from redemption where request_id=?',(request_id,)).fetchone():raise ValueError('Duplicate redemption request')
        reward=c.execute('select * from reward where id=?',(rid,)).fetchone()
        if not reward or not reward['active'] or reward['stock']<=0:raise ValueError('Reward unavailable / out of stock')
        consume(c,mid,reward['cost']);code=uuid.uuid4().hex[:12].upper()
        c.execute('update reward set stock=stock-1 where id=?',(rid,));c.execute('insert into redemption values(?,?,?,?,?,?)',(code,mid,rid,reward['cost'],timestamp(now),request_id));add_entry(c,mid,now,'Redeem',-reward['cost'],code,'Catalog');audit(c,mid,'Redeem',code,now);bal=balance(c,mid)
    export_audit(db);return {'voucher':code,'balance':bal}
def member_state(mid,db=DB):
    seed_member(mid,db)
    with connect(db) as c:
        c.execute('BEGIN IMMEDIATE')
        expire(c,mid,ASOF);row=c.execute('select tier,grace_since from member where id=?',(mid,)).fetchone()
        result={'balance':balance(c,mid),'tier':TIERS[row['tier']],'grace_since':row['grace_since']}
    return result
def statement(mid):
    from reportlab.pdfgen import canvas
    from io import BytesIO
    seed_member(mid);buf=BytesIO();c=canvas.Canvas(buf);c.setFont('Helvetica-Bold',16);c.drawString(50,800,f'Points statement: member {mid}')
    with connect() as db:rows=db.execute('select event_at,kind,points,balance_after from ledger where member_id=? order by id desc limit 30',(mid,)).fetchall()
    c.setFont('Helvetica',10);y=770
    for x in rows:c.drawString(50,y,f'{x[0][:10]}   {x[1]:10}  {x[2]:>7} pts   Balance: {x[3]}');y-=19
    c.save();return buf.getvalue()
def scenario(k,earn_rate=1.,tier_threshold=1.,discount=0.,catalog_mix=1.,offer_frequency=1.):
    # Explicit illustrative response assumptions, not measured causal uplift.
    repeat=min(1,k['repeat_rate']*(1+.15*(earn_rate-1)+.10*(1-tier_threshold)+.12*(offer_frequency-1)))
    redemption=min(1,k['redemption_rate']*(1+.25*(earn_rate-1)+.5*discount+.2*(catalog_mix-1)))
    cost=1+.35*(earn_rate-1)+.20*discount+.12*(catalog_mix-1)+.15*(offer_frequency-1)
    benefit=1+.20*(repeat/k['repeat_rate']-1)+.35*(redemption/k['redemption_rate']-1)+.12*(offer_frequency-1)
    return dict(repeat_rate=repeat,redemption_rate=redemption,benefit_cost_ratio=k['benefit_cost_ratio']*benefit/cost,point_issuance=k['points_earned']*earn_rate,repeat_relative_change=repeat/k['repeat_rate']-1,redemption_relative_change=redemption/k['redemption_rate']-1)
def ab_test(n_a=1000,c_a=110,n_b=1000,c_b=155,seed=60):
    if not (0<=c_a<=n_a and 0<=c_b<=n_b and min(n_a,n_b)>0):raise ValueError('Invalid trial counts')
    _,p,_,_=chi2_contingency([[c_a,n_a-c_a],[c_b,n_b-c_b]],correction=False)
    r=np.random.default_rng(seed);pa=r.beta(c_a+1,n_a-c_a+1,20000);pb=r.beta(c_b+1,n_b-c_b+1,20000)
    return {'a_rate':c_a/n_a,'b_rate':c_b/n_b,'p_value':p,'posterior_b_better':float((pb>pa).mean()),'decision':'B' if p<.05 and (pb>pa).mean()>.95 else 'Continue experiment'}
def bandit(successes,failures,seed=60):
    r=np.random.default_rng(seed);return int(np.argmax(r.beta(np.asarray(successes)+1,np.asarray(failures)+1)))
def create_reward(name,cost,stock):
    if not name or cost<=0 or stock<0:raise ValueError('Invalid reward')
    initialize()
    with connect() as c:c.execute('insert into reward(name,cost,stock,active) values(?,?,?,1)',(name,cost,stock))
def create_offer(name,value,segment):
    if not name or value<=0:raise ValueError('Invalid offer')
    initialize()
    with connect() as c:c.execute('insert into offer(name,value,segment) values(?,?,?)',(name,value,segment));audit(c,0,'Offer created',name,ASOF)
    export_audit()
def adjust(mid,points,reason,now=ASOF,db=DB):
    """Authorized administrative correction; requires a reason, cannot create negative balance."""
    if not isinstance(points,int) or points==0 or not reason.strip():raise ValueError('Nonzero integer and reason required')
    seed_member(mid,db)
    with connect(db) as c:
        c.execute('BEGIN IMMEDIATE');expire(c,mid,now)
        if points>0:c.execute('insert into lot(member_id,earned_at,remaining,source) values(?,?,?,?)',(mid,timestamp(now),points,'Adjustment'))
        else:consume(c,mid,-points)
        add_entry(c,mid,now,'Adjust',points,uuid.uuid4().hex,reason);audit(c,mid,'Adjust',f'{points}: {reason}',now);bal=balance(c,mid)
    export_audit(db);return bal
