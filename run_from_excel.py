"""Run the AgentAI-060 prototype from the Excel workbook, not from pre-existing CSVs."""
from pathlib import Path
import argparse, hashlib, json, time
import pandas as pd
import numpy as np
from generate_data import BASE
import train
SHEETS = ('members','tiers','transactions','points_ledger','rewards_catalog','redemptions',
          'offers','offer_assignments','engagement','referrals','churn_events','training_snapshots','feedback')
DATE_FIELDS={'join_date','birthday','timestamp','redeemed_at','valid_from','valid_to','sent_at',
             'opened_at','clicked_at','converted_at','churned_at','snapshot_date'}
def load_workbook(path):
    with pd.ExcelFile(path,engine='openpyxl') as source:
        missing=set(SHEETS)-set(source.sheet_names)
        if missing: raise ValueError(f'Missing worksheets: {sorted(missing)}')
        frames={s:source.parse(s) for s in SHEETS}
    for name,df in frames.items():
        for col in set(df.columns)&DATE_FIELDS:
            d=pd.to_datetime(df[col],errors='raise')
            df[col]=d.dt.strftime('%Y-%m-%d')
    return frames
def validate(frames):
    m=frames['members']; mids=set(m.member_id)
    if list(m.member_id)!=list(range(1,len(m)+1)):
        raise ValueError('Member IDs must be consecutive integers starting at 1, in member order.')
    for n,k in [('transactions','txn_id'),('points_ledger','entry_id'),('rewards_catalog','reward_id'),('redemptions','redemption_id'),('offers','offer_id'),('offer_assignments','assignment_id'),('engagement','event_id')]:
        if frames[n][k].duplicated().any(): raise ValueError(f'Duplicate {n}.{k}')
    for name,df in frames.items():
        if 'member_id' in df and not set(df.member_id)<=mids:raise ValueError(f'Orphan member in {name}')
    for col in ['referrer_id','referred_id']:
        if not set(frames['referrals'][col])<=mids:raise ValueError(f'Orphan {col}')
    r=frames['redemptions'];catalog=frames['rewards_catalog']
    if not set(r.reward_id)<=set(catalog.reward_id):raise ValueError('Invalid reward reference')
    if list(catalog.reward_id)!=list(range(1,len(catalog)+1)):raise ValueError('Reward IDs must be consecutive and ordered.')
    if not set(frames['offer_assignments'].offer_id)<=set(frames['offers'].offer_id):raise ValueError('Invalid offer reference')
    if frames['points_ledger'].balance_after.min()<0:raise ValueError('Negative points balance')
    led=frames['points_ledger'].groupby('member_id').points.sum().reindex(m.member_id,fill_value=0)
    if not np.array_equal(led.to_numpy(),m.points_balance.to_numpy()):raise ValueError('Ledger/member points balances do not reconcile.')
    if not set(train.FEATURES)<=set(frames['training_snapshots'].columns):raise ValueError('Missing model features')
    if frames['training_snapshots'].snapshot_date.nunique()!=12:raise ValueError('Expected twelve monthly training snapshots.')
    print('VALIDATION PASS: sheet presence, IDs, foreign keys, loyalty ledger totals and monthly snapshots.')
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--excel',type=Path,default=BASE/'Customer_Loyalty_Dataset.xlsx')
    args=parser.parse_args(); path=args.excel.resolve(); start=time.time()
    frames=load_workbook(path);validate(frames)
    data=BASE/'data';data.mkdir(exist_ok=True)
    out=BASE/'output';out.mkdir(exist_ok=True)
    # Refresh CSVs only for operational app and optional GenAI demo compatibility.
    for name,df in frames.items():
        df.to_csv(data/(name+'.csv'),index=False)
        print(f'EXCEL READ {name}: {len(df):,} rows, {len(df.columns)} columns')
    pd.DataFrame([{'dataset':n,'rows':len(d),'columns':len(d.columns)} for n,d in frames.items()]).to_csv(out/'dataset_manifest.csv',index=False)
    # The complete machine-learning pipeline reads the frames loaded directly from .xlsx.
    train.read=lambda name,**kwargs:frames[name].copy(deep=True)
    train.train()
    meta={'input_workbook':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
          'member_count':len(frames['members']),'total_rows':sum(map(len,frames.values())),
          'engine':'pandas.read_excel(openpyxl)','sheet_names':list(frames),
          'model_input':'in-memory Excel-imported DataFrames','validation':'PASS',
          'elapsed_seconds':round(time.time()-start,2)}
    (out/'excel_run_metadata.json').write_text(json.dumps(meta,indent=2))
    print('EXCEL RUN COMPLETE:',json.dumps(meta,indent=2))
if __name__=='__main__':main()
