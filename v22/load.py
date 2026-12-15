"""Local noncommercial JTH stage. Keep only opaque keys and dates."""
import hashlib,json
from pathlib import Path
import pandas as pd
from v2.db import connect

def load():
    root=Path('out/jth')
    f=root/'history.csv'
    entry=next(i for i in json.loads((root/'meta.json').read_text())['files'] if i['key']==f.name)
    if 'md5:'+hashlib.md5(f.read_bytes()).hexdigest()!=entry['checksum']:
        raise ValueError('Unexpected history version')
    h=pd.read_csv(f)
    dates=h.iloc[:,3:13].apply(pd.to_datetime)
    if not h.application_id.is_unique or dates.isna().all(axis=1).any():
        raise ValueError('Invalid grain or missing event')
    if dates.ffill(axis=1).diff(axis=1).lt(pd.Timedelta(0)).any().any():
        raise ValueError('Out of order dates')
    frame=h.iloc[:,:3].copy()
    frame['started']=dates.min(axis=1).dt.date
    frame['applied']=dates.iloc[:,0].dt.date
    frame['shortlisted']=dates.iloc[:,1].dt.date
    frame['qualified']=dates.iloc[:,2].dt.date
    frame['sent']=dates.iloc[:,3].dt.date
    frame['interview']=dates.iloc[:,4].dt.date
    frame['offered']=dates.iloc[:,8].dt.date
    frame['accepted']=dates.iloc[:,9].dt.date
    with connect() as c:
        c.execute('create schema if not exists jp22_input')
        c.execute("""create table if not exists jp22_input.traces(
          trace text primary key, candidate text not null, vacancy text not null,started date not null,
          applied date,shortlisted date,qualified date,sent date,interview date,offered date,accepted date)""")
        c.execute('create temp table incoming (like jp22_input.traces) on commit drop')
        with c.cursor().copy("COPY incoming FROM STDIN") as cp:
            for row in frame.astype(object).where(frame.notna(),None).itertuples(index=False,name=None):
                cp.write_row(row)
        n=c.execute('insert into jp22_input.traces select * from incoming on conflict do nothing').rowcount
        if c.execute('select count(*) from (select * from incoming except select * from jp22_input.traces) t').fetchone()[0]:
            raise ValueError('Unexpected change to pinned external history')
        print('Traces:',len(frame),'new:',n,'events:',int(dates.count().sum()))
if __name__=='__main__':load()
