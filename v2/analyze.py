from pathlib import Path
import pandas as pd
from v2.db import ROOT, connect

def analyze(c):
    c.execute('CREATE TEMP TABLE candidates(profile text,job_id text, excluded text, PRIMARY KEY(profile,job_id))')
    features=pd.read_csv('out/ml_features.csv',keep_default_na=False)
    with c.cursor().copy('COPY candidates FROM STDIN') as cp:
        for row in features[['profile','job_id','excluded']].itertuples(index=False,name=None):cp.write_row(row)
    out=Path('out/sql')
    out.mkdir(exist_ok=True)
    for part in (ROOT/'analysis.sql').read_text().split('-- ')[1:]:
        name,q=part.split('\n',1)
        cur=c.execute(q)
        frame=pd.DataFrame(cur.fetchall(),columns=[d.name for d in cur.description])
        frame.to_csv(out/(name+'.csv'),index=False)
        print(name,len(frame),frame.head(3).to_dict('records'))
if __name__=='__main__':
    with connect() as c:
        c.execute('SET search_path TO jobpilot')
        analyze(c)
