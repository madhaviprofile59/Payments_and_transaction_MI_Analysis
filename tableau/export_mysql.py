"""Read-only Tableau handoff from the last successful MySQL promotion."""
from pathlib import Path
import sys,json,datetime
import pandas as pd
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from load_mysql import connection

def query(sql):
    cur.execute(sql)
    return pd.DataFrame(cur.fetchall())

with connection() as db, db.cursor() as cur:
    cur.execute("USE payments_analysis")
    cur.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
    audit=query("SELECT * FROM load_audit WHERE status='passed' ORDER BY ended_at DESC LIMIT 1").iloc[0]
    assert audit.python_run_id==json.loads((ROOT/'audit/phase1_run.json').read_text())['run_id']
    df=query("SELECT * FROM transactions ORDER BY source_row")
    assert df.transaction_id.is_unique and df.run_id.eq(audit.run_id).all() and len(df)==audit.final_count
    df.transaction_date=pd.to_datetime(df.transaction_date)
    for col in ['transaction_amount_gbp','fee_gbp']:df[col]=df[col].astype(float)
    daily=query("SELECT * FROM vw_daily_payments_sla_quality ORDER BY transaction_date")
    daily.transaction_date=pd.to_datetime(daily.transaction_date)
    daily=daily.set_index('transaction_date')
    ref=pd.read_csv(ROOT/'reports/statistical_analysis/daily_control_limits.csv',parse_dates=['day']).set_index('day')
    assert daily.index.equals(ref.index)
    for k in ['transactions','failed','failure_rate','p95_processing_time_ms','failure_rate_limit','p95_processing_time_ms_limit','failed_value_gbp']:
        np.testing.assert_allclose(daily[k].astype(float),ref[k],atol=1e-7)
    assert (daily.abnormal_day.to_numpy()==ref.incident.to_numpy()).all()
    checks=[]
    for _,r in query("SELECT * FROM vw_executive_payments_mi").iterrows():
        x=df[(df.transaction_date.dt.strftime('%Y-%m')==r.payment_month)&(df.payment_channel==r.payment_channel)]
        s=x.transaction_status
        base=(s!='Pending').sum()
        amounts=x.transaction_amount_gbp
        measures=dict(transactions=len(x),decided_transactions=base,transaction_value_gbp=amounts.sum(),fee_income_gbp=x.fee_gbp.sum(),
                      fee_yield_bps=x.fee_gbp.sum()*10000/amounts[x.fee_gbp>0].sum(),sla_compliance=(x.processing_time_ms<=2000).mean(),
                      alerts=x.alert_flag.sum(),confirmed_fraud=x.confirmed_fraud.sum())
        for a,b in zip(['success','failure','decline','reversal'],['Completed','Failed','Declined','Reversed']):
            measures[a+'_rate']=(s==b).sum()/base
        for k,v in measures.items():
            np.testing.assert_allclose(v,float(r[k]),atol=1e-7)
            checks.append([r.payment_month,r.payment_channel,k,v,r[k],'PASS'])
    ctl=ref[['failure_rate_limit','p95_processing_time_ms_limit','incident']].copy()
    ctl['incident']=ctl.incident.astype(int)
    ctl['month_start']=ctl.index.to_period('M').to_timestamp()
    assert len(ctl)==(ctl.index.max()-ctl.index.min()).days+1
    df=df.join(ctl,on='transaction_date',validate='many_to_one')
    assert len(df)==audit.final_count
    out=HERE/'data'
    out.mkdir(exist_ok=True)
    df.drop(columns=['customer_id','run_id']).to_csv(out/'payments.csv',index=False)
    ctl.to_csv(out/'calendar.csv')
    pd.DataFrame(checks,columns=['month','channel','measure','extract','mysql','result']).to_csv(HERE/'reconciliation.csv',index=False)
    meta={k:str(audit[k]) for k in ['run_id','python_run_id','ended_at','input_count','accepted_count','rejected_count','review_count','status']}
    meta.update(exported=datetime.datetime.now(datetime.timezone.utc).isoformat(),daily_checks=len(ref),segment_checks=len(checks))
    (HERE/'refresh.json').write_text(json.dumps(meta,indent=2))
    print(meta)
