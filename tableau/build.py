from pathlib import Path
import xml.etree.ElementTree as ET
from copy import deepcopy
import json,zipfile,re,csv
import pandas as pd
root=Path(__file__).resolve().parent
d=pd.read_csv(root/'data/payments.csv')
meta=json.loads((root/'refresh.json').read_text())
def el(p,tag,**kw):
    return ET.SubElement(p,tag,{k.replace('_','-'):str(v) for k,v in kw.items()})
w=ET.Element('workbook',{'version':'18.1','original-version':'18.1','source-platform':'win','source-build':'2025.2.0 (20252.25.0514.2217)','xmlns:user':'http://www.tableausoftware.com/xml/user'})
el(w,'preferences')
sources=el(w,'datasources')
params=el(sources,'datasource',hasconnection='false',inline='true',name='Parameters',version='18.1')
el(params,'aliases',enabled='yes')
filters={'Channel':'payment_channel','Merchant':'merchant_category','Country':'customer_country','Status':'transaction_status','Band':None,'Period':None,'Day':None}
param={}
for field,key in list(filters.items())+[('Threshold',None)]:
    risk=field=='Threshold'
    choices=sorted(d[key].unique()) if key else {'Day':sorted(d.transaction_date.str[5:].unique()),'Band':['00-19','20-39','40-59','60-79','80-100'],'Period':sorted(d.transaction_date.str[:7].unique()),'Threshold':list(range(30,91,5))}[field]
    val='60' if risk else '"All"'
    p=el(params,'column',caption={'Day':'Day (MM-DD)','Period':'Month','Band':'Risk band','Threshold':'Simulated score'}.get(field,field),datatype='integer' if risk else 'string',name=f'[Pick {field}]',param_domain_type='list',role='measure',type='quantitative' if risk else 'nominal',value=val)
    el(p,'calculation',formula=val,**{'class':'tableau'})
    members=el(p,'members')
    for x in choices if risk else ['All']+choices:el(members,'member',value=str(x) if risk else f'"{x}"')
    param[field]=p
ds=el(sources,'datasource',caption='Payments | MySQL',inline='true',name='pay',version='18.1')
c=el(ds,'connection',dbname='Data/Payments.hyper',schema='Extract',tablename='Extract',username='tableau_internal_user',**{'class':'hyper','access_mode':'readonly'})
el(c,'relation',name='Extract',table='[Extract].[Extract]',type='table')
el(ds,'aliases',enabled='yes')
fields={}
def col(name,dt='string',formula=None,fmt=None,measure=False):
    a=el(ds,'column',name='['+name+']',datatype=dt,role='measure' if measure else 'dimension',type='quantitative' if measure else 'ordinal' if dt=='date' else 'nominal')
    if fmt:a.set('default-format',fmt)
    if formula:el(a,'calculation',formula=formula,**{'class':'tableau'})
    fields[name]=a
for k in ['Payment ID','Channel','Merchant','Country','Status','Reason','Band','Period','Day','Month name']:col(k)
for k in ['Date','Month']:col(k,'date')
for k in ['Amount','Fee','Duration','Score','Fraud','Alert','Failure limit','Time limit','Incident','source_row','missing_customer_flag','missing_reason_flag']:
    col(k,'real' if k in ['Amount','Fee','Failure limit','Time limit'] else 'integer',measure=True)
col('Include','boolean',' AND '.join(f'([Parameters].[Pick {k}]="All" OR [{k}]=[Parameters].[Pick {k}])' for k in filters))
N='n#,##0';P='p0.0%';G='c"£"#,##0';F='n#,##0.0'
def metric(n,s,fmt=N):col(n,'real',s,fmt,True)
def div(x,y):return f'IF ({y})>0 THEN ({x})/({y}) END'
metric('Transactions','COUNT([Payment ID])')
metric('Decided','SUM(INT([Status]<>"Pending"))')
for st,rate in zip(['Completed','Declined','Failed','Reversed'],['Success','Decline','Failure','Reversal']):
    metric(st,f'SUM(INT([Status]="{st}"))')
    metric(rate,div('['+st+']','[Decided]'),P)
metric('Value','SUM([Amount])',G)
metric('Completed value','SUM(IF [Status]="Completed" THEN [Amount] ELSE 0 END)',G)
metric('Fee income','SUM([Fee])',G)
metric('Fee yield bps',div('[Fee income]*10000','SUM(IF [Fee]>0 THEN [Amount] ELSE 0 END)'),F)
metric('SLA',div('SUM(INT([Duration]<=2000))','[Transactions]'),P)
metric('P95 ms','PERCENTILE([Duration],0.95)')
metric('Alerts','SUM([Alert])')
metric('Alert rate',div('[Alerts]','[Transactions]'),P)
metric('Confirmed fraud','SUM([Fraud])')
metric('Detected','SUM([Alert]*[Fraud])')
metric('Precision',div('[Detected]','[Alerts]'),P)
metric('Detection',div('[Detected]','[Confirmed fraud]'),P)
metric('Missed','[Confirmed fraud]-[Detected]')
for k,cond in [('Loss','[Status]="Completed"'),('Prevented','([Status]="Failed" OR [Status]="Declined")'),('Recovered','[Status]="Reversed"')]:
    metric(k,f'SUM(IF [Fraud]=1 AND {cond} THEN [Amount] ELSE 0 END)',G)
metric('Sim alerts','SUM(INT([Score]>=[Parameters].[Pick Threshold]))')
metric('Sim hits','SUM(IF [Score]>=[Parameters].[Pick Threshold] THEN [Fraud] ELSE 0 END)')
metric('Sim precision',div('[Sim hits]','[Sim alerts]'),P)
metric('Sim detection',div('[Sim hits]','[Confirmed fraud]'),P)
metric('Daily limit','MIN([Failure limit])',P)
metric('Unknown customers',div('SUM([missing_customer_flag])','[Transactions]'),P)
metric('Unknown reasons',div('SUM([missing_reason_flag])','[Failed]+[Declined]'),P)
metric('Cases','SUM(INT([Status]="Failed" OR [Status]="Declined"))')
metric('SLA misses','SUM(INT([Duration]>2000))')
metric('Fraud share',div('[Confirmed fraud]','[Transactions]'),P)
metric('Daily gap','[Failure]-[Daily limit]',P)
metric('Incident count','COUNTD(IF [Incident]=1 THEN [Date] END)')
col('Problems','boolean','[Include] AND ([Status]="Failed" OR [Status]="Declined")')
col('Segment','boolean',' AND '.join(f'([Parameters].[Pick {k}]="All" OR [{k}]=[Parameters].[Pick {k}])' for k in filters if k!='Period'))
col('Risk','string','STR([Score])')
col('Time ms','string','STR([Duration])')
col('Record','string','STR([Date])+"   |   "+[Payment ID]+"   |   "+[Channel]+"   |   "+[Merchant]+"   |   "+[Country]+"   |   "+[Status]+"   |   "+[Reason]+"   |   £"+STR([Amount])+"   |   "+STR([Duration])+" ms   |   risk "+STR([Score])')
months=sorted(d.transaction_date.str[:7].unique())
latest=months[-1]
col('Selected month','string',f'IF [Parameters].[Pick Period]="All" THEN "{latest}" ELSE [Parameters].[Pick Period] END')
col('Previous month','string','CASE [Selected month] '+' '.join(f'WHEN "{m}" THEN "{p}"' for m,p in zip(months[1:],months))+' ELSE "Unavailable" END')
for suffix,period in [('current','Selected month'),('previous','Previous month')]:
    def total(expr):return f'SUM(IF [Period]=[{period}] THEN {expr} ELSE 0 END)'
    for k,x in [('Transactions',total('1')),('Value',total('[Amount]')),('Fee income',total('[Fee]')),
                ('Success',div(total('INT([Status]="Completed")'),total('INT([Status]<>"Pending")'))),
                ('SLA',div(total('INT([Duration]<=2000)'),total('1'))),
                ('Precision',div(total('[Alert]*[Fraud]'),total('[Alert]')))]:
        metric(k+' '+suffix,x)
targets={'Success':.92,'SLA':.90,'Precision':.35}
for k in ['Transactions','Value','Fee income',*targets]:
    diff=f'([{k} current]-[{k} previous])'
    metric(k+' MoM',diff+'*100' if k in targets else div(diff,'['+k+' previous]'),'c+0.0" pp";-0.0" pp";0.0" pp"' if k in targets else 'c+0.0%;-0.0%;0.0%')
for k,target in targets.items():
    col(k+' target','string',f'IF ISNULL([{k}]) THEN "No base" ELSEIF [{k}]>={target} THEN "Met" ELSE "Below" END')
col('Matrix label','string','STR(INT([Confirmed fraud]))+" / "+STR(INT([Transactions]))')
stats=root.parent/'reports/statistical_analysis'
ci=pd.read_csv(stats/'monitoring_effectiveness.csv').iloc[0]
incidents=pd.read_csv(stats/'incident_analysis.csv')
assert len(incidents)==1, 'Review incident commentary before building a different reporting period'
inc=incidents.iloc[0]
assert inc.day=='2026-02-17' and len(d)==49180 and int(meta['review_count'])==260 and int(meta['rejected_count'])==560
def dependencies(names):
    out=set()
    def visit(name):
        if name in out or name not in fields:return
        out.add(name)
        for dep in fields[name].iter('calculation'):
            for f in re.findall(r'\[([^\]]+)\]',dep.get('formula')):visit(f)
    for n in names:visit(n)
    return sorted(out)
sheets=el(w,'worksheets')
boards=el(w,'dashboards')
windows=el(w,'windows',source_height='30')
def instance(n):
    if n.endswith((' target','Matrix label')):return '[usr:'+n+':nk]'
    return ('[usr:'+n+':qk]') if fields[n].get('role')=='measure' else '[none:'+n+':nk]'
def ref(n):return '[pay].'+instance(n)
def fmt(parent,k,value):el(parent,'format',attr=k,value=value)
def sheet(name,rows='',cols='',label='',mark='Text',color='',tip='',size=11,hue='#087F82',extra=(),filtered='Include'):
    ws=el(sheets,'worksheet',name=name)
    table=el(ws,'table')
    v=el(table,'view')
    sources=el(v,'datasources')
    el(sources,'datasource',caption='Payments | MySQL',name='pay')
    el(sources,'datasource',name='Parameters')
    pdp=el(v,'datasource-dependencies',datasource='Parameters')
    for p in param.values():pdp.append(deepcopy(p))
    deps=el(v,'datasource-dependencies',datasource='pay')
    names=list(dict.fromkeys(x for x in [rows,cols,label,color,*extra,filtered or ''] if x))
    for k in dependencies(names):deps.append(deepcopy(fields[k]))
    for k in names:
        m=fields[k].get('role')=='measure'
        el(deps,'column-instance',column=f'[{k}]',derivation='User' if m or k.endswith((' target','Matrix label')) else 'None',name=instance(k),pivot='key',type='quantitative' if m else 'nominal')
    if filtered:
        fl=el(v,'filter',column=ref(filtered),**{'class':'categorical'})
        el(fl,'groupfilter',function='member',level=instance(filtered),member='true')
    el(v,'aggregation',value='true')
    style=el(table,'style')
    for element,attrs in [('cell',{'font-size':size,'text-align':'center'}),('header',{'font-size':9}),('gridline',{'line-visibility':'off'})]:
        rule=el(style,'style-rule',element=element)
        for k,x in attrs.items():fmt(rule,k,x)
    if color=='Status':
        palette=el(el(style,'style-rule',element='mark'),'encoding',attr='color',field=ref(color),type='palette')
        for value,hexcode in [('Completed','#517DA5'),('Failed','#D85850'),('Declined','#F38E2C'),('Pending','#64B5B1'),('Reversed','#5F9E54')]:
            el(el(palette,'map',to=hexcode),'bucket').text='"'+value+'"'
    pane=el(el(table,'panes'),'pane',selection_relaxation_option='selection-relaxation-allow')
    el(el(pane,'view'),'breakdown',value='auto')
    el(pane,'mark',**{'class':mark})
    enc=el(pane,'encodings')
    if color:el(enc,'color',column=ref(color))
    if label:el(enc,'text',column=ref(label))
    for k in extra:
        if name!='Payment detail' and k!=color:el(enc,'lod',column=ref(k))
    if color.endswith(' target'):el(enc,'text',column=ref(color))
    if label:
        tx=el(el(pane,'customized-label'),'formatted-text')
        el(tx,'run',fontsize=size,bold='true',fontalignment='2' if mark=='Bar' and cols==label else '1').text='<'+ref(label)+'>'
        if color.endswith(' target'):
            el(tx,'run',fontsize=9).text='   <'+ref(color)+'>'
    if tip:
        tx=el(el(pane,'customized-tooltip'),'formatted-text')
        el(tx,'run').text=tip+'\n'+'  ·  '.join(k+'  <'+ref(k)+'>' for k in dict.fromkeys([rows,cols,label,*extra]) if k)
    if label and tip:pane.insert(3,pane[-1]);del pane[-1]
    rule=el(el(pane,'style'),'style-rule',element='mark')
    if color.endswith(' target'):
        palette=el(rule,'encoding',attr='color',field=ref(color),type='palette')
        for value,hexcode in [('Met','#007F78'),('Below','#AE511D'),('No base','#566978')]:
            el(el(palette,'map',to=hexcode),'bucket').text='"'+value+'"'
    if not color:fmt(rule,'mark-color',hue)
    if label:fmt(rule,'mark-labels-show','true')
    for axis,key in [('rows',rows),('cols',cols)]:
        a=el(table,axis)
        if key:a.text='('+ref(key)+')'
    if name=='Payment detail':
        table.find('rows').text='('+' / '.join(ref(k) for k in [rows,*extra])+')'

    return name
W,H=1240,810
navy='#102E46'; teal='#087F82'; steel='#38628D'; grey='#49647C'; orange='#C36032'
def zone(x,y,width,height,bg='#FFFFFF',**attrs):
    global zid
    zid+=1
    return el(zones,'zone',id=zid,x=round(x/W*100000),y=round(y/H*100000),w=round(width/W*100000),h=round(height/H*100000),**attrs)
def paint(z,bg,margin=0):
    s=el(z,'zone-style')
    for k,v in [('background-color',bg),('border-style','none'),('margin',margin)]:fmt(s,k,v)
def text(x,y,width,height,string,sz=10,bg='#FFFFFF',fg=navy,bold=True):
    z=zone(x,y,width,height,type_v2='text')
    el(el(z,'formatted-text'),'run',fontsize=sz,fontcolor=fg,bold=str(bold).lower()).text=string
    paint(z,bg)
def place(x,y,width,height,n):
    z=zone(x,y,width,height,name=n,show_title='false')
    paint(z,'#FFFFFF')
    el(el(vps,'viewpoint',name=n),'zoom',type='entire-view')
def parameter(k,x,y,w,h):
    z=zone(x,y,w,h,type_v2='paramctrl',param='[Parameters].[Pick '+k+']',mode='compact')
    paint(z,'#FFFFFF')
def page(n,name,sub):
    global zones,vps,zid
    title=f'0{n}  {name}'
    board=el(boards,'dashboard',name=title)
    el(board,'style')
    el(board,'size',sizing_mode='fixed',minwidth=1180,maxwidth=1180,minheight=685,maxheight=685)
    zones=el(board,'zones')
    zid=0
    base=zone(0,0,W,H,type_v2='layout-basic')
    paint(base,'#EFF4F7')
    win=el(windows,'window',name=title,maximized='true' if n==1 else 'false',**{'class':'dashboard'})
    vps=el(win,'viewpoints');el(win,'active',id=1)
    text(0,0,W,60,'   0'+str(n)+'   /   '+name+'     ·     '+sub,15,navy,'#FFFFFF')
    for i,k in enumerate(filters):parameter(k,20+i*172,67,166,57)
    text(0,766,W,44,'    CHECKS PASSED     |     49,180 accepted    ·    560 rejected    ·    260 review     |     SQL refresh  '+meta['ended_at'][:10]+' UTC     |     GBP    ·    Descriptive unless marked',9,navy,'#FFFFFF')
def card(x,y,width,title,k,tip,sz=16):
    text(x,y,width,29,'  '+title,10,'#E1EFF1',navy)
    place(x,y+29,width,57,sheet('KPI '+title+str(len(sheets)),label=k,tip=tip,size=sz,color=k+' target' if k in targets else ''))
def chart(x,y,width,h,title,*args,**kwargs):
    text(x,y,width,32,'  '+title,11,'#DCE9EF')
    place(x,y+32,width,h-32,sheet(title,*args,**kwargs))
page(1,'Executive payments','January to March 2026')
tips={'Transactions':'All accepted payments, including pending','Value':'Total accepted GBP, including pending','Success':'Completed / decided. Pending excluded. Guide 92%.','Fee income':'Total fees on accepted payments','SLA':'Processing time at most 2,000 ms / all. Guide 90%.','Precision':'Confirmed fraud with alert / all alerts. Guide 35%.'}
for i,k in enumerate(tips):
    x=20+i*201
    title={'Success':'Success   ·   92%','SLA':'SLA   ·   90%','Precision':'Precision   ·   35%','Value':'Payment value'}.get(k,k)
    card(x,137,193,title,k,tips[k])
    place(x,224,193,32,sheet('Change in '+k,label=k+' MoM',size=10,filtered='Segment',tip='Selected month vs previous month. All uses March vs February. Percentage points for rates.'))
text(20,262,1200,33,'  Change vs prior month   ·   All compares Mar to Feb. Blank = no comparison.     Targets are illustrative. Met or Below compares the selected rate.',10,'#EFF4F7',grey,False)
chart(20,297,589,237,'Monthly volume','Transactions','Period','Transactions','Bar',tip=tips['Transactions'])
chart(620,297,600,237,'Monthly value','Value','Period','Value','Bar',hue=steel,tip=tips['Value'])
chart(20,546,790,206,'Status mix','Status','Transactions','Transactions','Bar',tip='Count by outcome, including pending',size=9)
text(823,546,397,32,'  Reading the figures',11,'#DCE9EF')
text(823,578,397,174,'  Success excludes pending payments.\n  SLA measures payments within two seconds.\n  Precision measures confirmed fraud among alerts.\n\n  Payment detail shows all accepted payments.\n  Use the filters above to narrow the list.',10,'#FFFFFF',grey,False)
page(2,'Payment operations','Failures, declines and processing time')
for i,(k,title,tip) in enumerate([('Transactions','Payments','All accepted'),('Failed','Failed','Failed status'),('Declined','Declined','Declined status'),('Failure','Failure rate','Failed / decided'),('SLA misses','Over 2 seconds','Processing time above 2,000 ms'),('P95 ms','P95  ·  ms','95th percentile of processing time')]):
    card(20+i*201,136,193,title,k,tip)
chart(20,236,592,213,'Outcomes by channel','Channel','Transactions','','Bar','Status',tip='Status and volume by channel',extra=('Status',))
chart(626,236,594,213,'Failed and declined by reason','Reason','Cases','','Bar','Status',tip='Failures and declines only. Choose a channel above.',extra=('Status',),filtered='Problems')
chart(20,459,590,199,'Within 2 seconds by channel','Channel','SLA','SLA','Bar',tip=tips['SLA'],size=9)
chart(626,459,594,199,'P95 processing time in ms','Channel','P95 ms','P95 ms','Bar',tip='95% of payment times fall at or below this value',size=9,hue=steel)
text(20,670,1200,42,f'  17 FEBRUARY    /    Full portfolio incident     •     {inc.failed} failures affecting £{inc.failed_value_gbp:,.2f}     •     {inc.failure_rate:.2%} failure rate     •     P95  {inc.p95_processing_time_ms:,.1f} ms',11,'#FCEADB','#8E431D')
text(20,713,1200,40,'  Blue = completed    •    Orange = declined    •    Red = failed    •    Teal = pending    •    Green = reversed. Failure rate excludes pending. Hover for counts.',10,'#FFFFFF',grey,False)
page(3,'Fraud monitoring','Recorded outcomes and simulated alerts')
for i,(k,t) in enumerate([('Transactions','Payments'),('Alerts','Recorded alerts'),('Precision','Precision  ·  35%'),('Detection','Detection rate'),('Missed','Missed fraud'),('Confirmed fraud','Confirmed fraud')]):
    card(20+i*201,136,193,t,k,{'Precision':tips['Precision'],'Detection':'Detected / confirmed fraud','Missed':'Confirmed fraud without an alert','Alerts':'Recorded alerts across all statuses'}.get(k,'Count in selected payments'))
text(20,230,1200,40,f'  Full portfolio   •   95% Wilson intervals      Precision  {ci.precision_lower_95:.2%}–{ci.precision_upper_95:.2%}      Detection  {ci.detection_rate_lower_95:.2%}–{ci.detection_rate_upper_95:.2%}      |      Selected segments are descriptive.',10,'#DCE9EF')
text(20,281,828,35,'  Confirmed fraud / payments    ·    Small samples can distort comparisons',11,'#DCE9EF')
place(20,316,828,310,sheet('Fraud matrix','Merchant','Channel','Matrix label','Square','Confirmed fraud',tip='Confirmed fraud / payments in each cell',extra=('Transactions',),size=9))
for i,k in enumerate(['Loss','Prevented','Recovered']):
    card(863,281+i*104,357,'Fraud '+k.lower(),k,'Confirmed fraud value in GBP for '+['Completed','Failed or Declined','Reversed'][i])
text(20,637,1200,32,'  SIMULATION    /    Score at or above the cutoff triggers an alert. Recorded outcomes above stay unchanged.',10,navy,'#FFFFFF')
parameter('Threshold',20,676,270,74)
for i,k in enumerate(['Sim alerts','Sim precision','Sim detection']):
    card(305+i*307,671,300,k.replace('Sim ','Simulated '),k,['Count above or at threshold','Simulated hits / alerts','Simulated hits / confirmed fraud'][i],14)
page(4,'Daily performance','Incident control and reporting quality')
for i,(k,t,tip) in enumerate([('Transactions','Payments','Accepted rows'),('Failure','Failure rate','Failed / decided'),('Unknown customers','Missing customer','Missing customer / transactions'),('Unknown reasons','Missing reason','Missing reason / Failed or Declined')]):
    card(20+i*202,136,194,t,k,tip)
text(830,136,390,87,'  FULL LOAD    /    50,000 rows reconciled\n  560 rejected     •     260 for review\n  49,180 included in reporting',11,'#E1EFF1',teal)
chart(20,236,1200,210,'Daily transactions','Transactions','Day','','Line',tip='Daily accepted volume, dates shown as MM-DD')
chart(20,459,1200,208,'Daily failure rate    •    Full portfolio upper limit 8.97%','Failure','Day','','Line',tip='Failed / decided. Full portfolio limit = daily mean + 3 sample SD.',hue=orange,extra=('Daily limit','Failed'))
text(20,679,1200,72,f'  ABNORMAL DAY    /    17 February 2026     •     {inc.failure_rate:.2%} failed vs {inc.failure_rate_limit:.2%} upper limit     •     P95 {inc.p95_processing_time_ms:,.1f} ms vs {inc.p95_processing_time_ms_limit:,.0f} ms limit\n  Limits use all 90 days, fixed across selections. Only the unfiltered portfolio was tested. Missing reason uses failures and declines as the denominator.',10,'#FCEADB','#8E431D')
detail=sheet('Payment detail','Day','','Value','Text',tip='One accepted payment. Value in GBP. Duration in milliseconds.',extra=('Payment ID','Channel','Merchant','Country','Status','Reason','Risk','Time ms'),filtered='Include',size=10)
el(el(windows,'window',name=detail,**{'class':'worksheet'}),'cards')

with (root/'calculations.csv').open('w',encoding='utf-8-sig',newline='') as file:
    writer=csv.writer(file)
    writer.writerow(['Tableau field','Calculation'])
    for name,field in fields.items():
        if field.find('calculation') is not None:
            writer.writerow([name,field.find('calculation').get('formula')])
ET.indent(w)
xml=ET.tostring(w,encoding='utf-8',xml_declaration=True)
with zipfile.ZipFile(root/'Payments.twbx','w',zipfile.ZIP_DEFLATED) as z:
    z.writestr('Payments.twb',xml)
    z.write(root/'data/Payments.hyper','Data/Payments.hyper')

