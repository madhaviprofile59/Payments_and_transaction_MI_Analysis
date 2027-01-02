from pathlib import Path
import pandas as pd
import sys, tempfile,os
from decimal import Decimal
from tableauhyperapi import HyperProcess,Telemetry,Connection,TableDefinition,TableName,SqlType,CreateMode,Inserter
here=Path(__file__).resolve().parent
df=pd.read_csv(here/'data/payments.csv',keep_default_na=False)
df=df.rename(columns=dict(transaction_date='Date',month_start='Month',payment_channel='Channel',merchant_category='Merchant',customer_country='Country',transaction_status='Status',failure_reason='Reason',transaction_amount_gbp='Amount',fee_gbp='Fee',transaction_id='Payment ID',alert_flag='Alert',confirmed_fraud='Fraud',processing_time_ms='Duration',risk_score='Score',failure_rate_limit='Failure limit',p95_processing_time_ms_limit='Time limit',incident='Incident'))
df['Band']=pd.cut(df.Score,[-1,19,39,59,79,100],labels=['00-19','20-39','40-59','60-79','80-100']).astype(str)
df['Period']=df.Month.str[:7]
df['Day']=df.Date.str[5:]
df['Month name']=pd.to_datetime(df.Month).dt.strftime('%b')
df['Reason']=df.Reason.replace('','No reason')
cols=[]
for key in df:
    dtype=df[key].dtype.kind
    if key in ['Date','Month']:
        t=SqlType.date()
        df[key]=pd.to_datetime(df[key]).dt.date
    elif key in ['Amount','Fee']:
        t=SqlType.numeric(18,2)
        df[key]=df[key].map(lambda a:Decimal(str(a)))
    else:t={'i':SqlType.big_int(),'f':SqlType.double()}.get(dtype,SqlType.text())
    cols.append(TableDefinition.Column(key,t))
with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU,parameters={'log_dir':tempfile.gettempdir()}) as hp:
    with Connection(hp.endpoint,str(here/'data/Payments.hyper'),CreateMode.CREATE_AND_REPLACE) as c:
        c.catalog.create_schema('Extract')
        table=TableDefinition(TableName('Extract','Extract'),cols)
        c.catalog.create_table(table)
        with Inserter(c,table) as i:
            i.add_rows(df.itertuples(index=False,name=None))
            i.execute()
        print(c.execute_list_query('SELECT count(*), count(distinct "Payment ID"), sum("Amount"),sum("Alert"),sum("Fraud") FROM "Extract"."Extract"'))
