import html, json, re, sys
from pathlib import Path
import pandas as pd
from src.ingest_greenhouse import html_to_text
from src.clean_jobs import clean_jobs

def classify(title):
    t=title.lower()
    if re.search(r'\b(data scien(tist|ce)|applied scientist|decision scientist)',t):return 'Data Science'
    if re.search(r'\b(analytics engineer|data engineer|mlops|ml platform)',t):return 'Data/ML Engineering'
    if re.search(r'\b(machine learning|ml|ai|artificial intelligence|deep learning|nlp|computer vision)\b',t):return 'ML/AI'
    if re.search(r'\b(analytics|business intelligence|bi|data analyst|product analyst|insights analyst|risk analyst)',t):return 'Analytics/BI'
    return 'Other'

def geography(loc):
    if re.search(r'\b(san francisco|bay area|san jose|oakland|sunnyvale|palo alto|redwood city|mountain view|san mateo|menlo park|santa clara|fremont|berkeley|burlingame|cupertino|san bruno|south san francisco)\b',loc,re.I):return 'Bay Area'
    if re.search(r'\b(USA|United States|US|U.S.|New York|Seattle|Austin|Chicago|Boston|Los Angeles)\b|, (CA|TX|NY|WA|MA|IL)\b',loc):return 'Other US'
    if re.search('remote|unknown',loc,re.I):return 'Remote/unspecified'
    return 'Other'

def pay(text):
    # Require a single explicit annual USD base range. Exclude multiple zones.
    ranges=list(re.finditer(r'\$([0-9]{2,3},\d{3})\s*(?:[-–—]|to)\s*\$([0-9]{2,3},\d{3})\s*USD\b',text,re.I))
    if len(ranges)==1 and text.count('$')==2:
        m=ranges[0]
        ctx=text[max(0,m.start()-100):m.start()].lower()
        if re.search(r'(annual(ized)?|yearly) (us )?base (salary|pay)|base (salary|pay) (per year|annual)',ctx):
            a,b=[int(x.replace(',','')) for x in m.groups()]
            if 0<a<=b:return a,b,'USD','annual','base'
    return (None,)*5

def prepare(folder):
    rows=[]
    for f in sorted(folder.glob('*.json')):
        if f.stem=='manifest':continue
        board=json.loads(f.read_text())
        for x in board['jobs']:
            if not (x.get('id') and x.get('absolute_url','').startswith(('https://','http://')) and x.get('title')):continue
            desc=' '.join(html.unescape(html_to_text(html.unescape(x.get('content') or ''))).replace('\x00','').split())
            rows.append(dict(job_id=f"greenhouse-{f.stem}-{x['id']}",source='greenhouse_live',company_token=f.stem,
                company=x.get('company_name') or f.stem,title=x['title'],description=desc,
                location=(x.get('location') or {}).get('name') or 'Unknown',apply_url=x['absolute_url'],
                updated_at=x.get('updated_at'),ingested_at=board['at'],department=', '.join(y['name'] for y in x.get('departments',[])),
                skills='',employment_type='',seniority='',link_status='live_apply_url'))
    if not rows:raise ValueError('Empty capture')
    j=clean_jobs(pd.DataFrame(rows)).drop_duplicates('job_id').copy()
    j["location"]=j.location.replace("", "Unknown")
    j['category']=j.title.map(classify)
    j['geo']=j.location.map(geography)
    j['bay_area']=j.geo.eq('Bay Area')
    j[['pay_low','pay_high','pay_currency','pay_period','pay_type']]=pd.DataFrame(j.description.map(pay).tolist(),index=j.index)
    j[['salary_min','salary_max']]=j[['pay_low','pay_high']]
    j.to_csv('out/prepared.csv',index=False)
    print(len(rows),len(j),j.company.nunique(),j.category.value_counts(),j.pay_low.count())
if __name__=='__main__':prepare(Path(sys.argv[1]))
