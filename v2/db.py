"""Single-writer Greenhouse import. Use a dedicated database or schema."""
import hashlib,json,os,re
from pathlib import Path
import pandas as pd
import psycopg
from psycopg import sql
from v2.prepare import classify, geography

ROOT=Path(__file__).parent
def connect():
    return psycopg.connect(os.getenv('JOBPILOT_DSN',f'host=/tmp/jobpilot-{os.getuid()}-v2 port=55437 dbname=postgres user=jobpilot'))
def setup(c,schema='jobpilot'):
    c.execute(sql.SQL('CREATE SCHEMA IF NOT EXISTS {}').format(sql.Identifier(schema)))
    c.execute(sql.SQL('SET search_path TO {}').format(sql.Identifier(schema)))
    c.execute((ROOT/'schema.sql').read_text())

def load(c,df,snapshot):
    if snapshot not in ['current','archive']: raise ValueError(snapshot)
    records={}
    rejected=0
    for r in df.astype(object).where(df.notna(),None).to_dict('records'):
        board=r.get('company_token') or ''
        match=re.fullmatch('greenhouse-'+re.escape(board)+r'-([1-9]\d*)',str(r.get('job_id')))
        if not (match and board and r.get('company') and r.get('title') and str(r.get('apply_url')).startswith(('https://','http://'))):
            rejected+=1
            continue
        r['upstream_id']=int(match[1])
        r["location"]=r.get("location") or "Unknown"
        if r["location"]=="Unknown": r["geo"]="Remote/unspecified"
        r.setdefault('category',classify(r['title']))
        r.setdefault('geo',geography(r['location']))
        r.setdefault('bay_area',r['geo']=='Bay Area')
        business={k:v for k,v in r.items() if k not in ('ingested_at','job_hash','link_status','salary_min','salary_max')}
        r['digest']=hashlib.sha256(json.dumps(business,sort_keys=True).encode()).hexdigest()
        old=records.get(r['job_id'])
        if old is None or r['ingested_at']>=old['ingested_at']:records[r['job_id']]=r
    if not records:raise ValueError('No usable source records')
    with c.transaction():
        c.execute('LOCK TABLE jobs IN SHARE ROW EXCLUSIVE MODE')
        c.execute('CREATE TEMP TABLE stage (r jsonb) ON COMMIT DROP')
        with c.cursor().copy('COPY stage FROM STDIN') as cp:
            for r in records.values():cp.write_row((json.dumps(r),))
        c.execute("""INSERT INTO companies SELECT DISTINCT ON (r->>'company_token')
            r->>'company_token',r->>'company' FROM stage ORDER BY 1,2
            ON CONFLICT(board) DO NOTHING""")
        c.execute("""CREATE TEMP TABLE delta ON COMMIT DROP AS
          SELECT s.r, j.job_id IS NULL AS fresh FROM stage s
          LEFT JOIN jobs j ON j.job_id=s.r->>'job_id'
          WHERE j.job_id IS NULL OR (j.content_hash<>s.r->>'digest'
          AND j.observed_at<=(s.r->>'ingested_at')::timestamptz)""")
        new,updated=c.execute('SELECT count(*) FILTER(WHERE fresh),count(*) FILTER(WHERE NOT fresh) FROM delta').fetchone()
        c.execute("""INSERT INTO jobs SELECT r->>'job_id',r->>'company_token',(r->>'upstream_id')::bigint,
          r->>'title',r->>'location',r->>'category',r->>'seniority',r->>'geo',(r->>'bay_area')::boolean,
          r->>'apply_url',(r->>'ingested_at')::timestamptz,r->>'updated_at',
          (r->>'pay_low')::numeric::int,(r->>'pay_high')::numeric::int,r->>'pay_currency',
          r->>'pay_period',r->>'pay_type',r->>'digest',r FROM delta
          ON CONFLICT(job_id) DO UPDATE SET
          (title,location,category,seniority,geo,bay_area,apply_url,observed_at,source_updated,pay_low,pay_high,
          pay_currency,pay_period,pay_type,content_hash,details)=
          (excluded.title,excluded.location,excluded.category,excluded.seniority,excluded.geo,excluded.bay_area,
          excluded.apply_url,excluded.observed_at,excluded.source_updated,excluded.pay_low,excluded.pay_high,
          excluded.pay_currency,excluded.pay_period,excluded.pay_type,excluded.content_hash,excluded.details)""")
        c.execute("""DELETE FROM job_skills j USING delta WHERE j.job_id=r->>'job_id'""")
        c.execute("""INSERT INTO skills SELECT DISTINCT unnest(string_to_array(r->>'skills','|'))
                     FROM delta ON CONFLICT DO NOTHING""")
        c.execute("""INSERT INTO job_skills SELECT r->>'job_id',unnest(string_to_array(r->>'skills','|'))
                     FROM delta ON CONFLICT DO NOTHING""")
        counts=dict(received=len(df),rejected=rejected,duplicates=len(df)-rejected-len(records),
                    inserted=new,updated=updated,unchanged=len(records)-new-updated)
        run=c.execute("""INSERT INTO ingestion_runs(snapshot,received,rejected,duplicates,inserted,updated,unchanged)
          VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING run_id""",(snapshot,*counts.values())).fetchone()[0]
        c.execute("INSERT INTO observations SELECT %s,r->>'job_id' FROM stage",(run,))
        c.execute("DROP TABLE pg_temp.delta, pg_temp.stage")
    return counts

if __name__=='__main__':
    with connect() as c:
        setup(c)
        c.commit()
        for mode,path in [('archive','data/greenhouse_jobs.csv'),('current','out/prepared.csv')]:
            print(mode,load(c,pd.read_csv(path),mode),flush=True)
        results=[r[0] for r in c.execute('SELECT details FROM market ORDER BY job_id')]
        frame=pd.DataFrame(results)
        frame.to_csv('out/current.db.csv',index=False)
        os.replace('out/current.db.csv','out/current.csv')
        print('Catalog',c.execute('SELECT count(*),count(distinct board) FROM jobs').fetchone())
