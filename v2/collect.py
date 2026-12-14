"""Read public employer feeds once, saving per-board provenance outside Git."""
import concurrent.futures as cf
import json
from pathlib import Path
import requests
from src.ingest_greenhouse import GREENHOUSE_URL
from src.utils import now_iso

BOARDS = """discord figma scaleai airbnb anthropic stripe databricks reddit instacart samsara
chime highnote planetlabs descript coinbase robinhood affirm sofi upstart mercury billcom
gusto brex plaid marqeta block cashapp klarna creditkarma remitly lendingclub
pinterest lyft dropbox asana okta cloudflare twilio mongodb gitlab squarespace
duolingo coursera udemy dataiku amplitude mixpanel dbtlabs datadog elastic tripadvisor
coreweave arizeai gleanwork openai airtable braze gusto flexport etsy zillow
toast postman intercom benchling relativityspace waymo roblox applovin""".split()
def fetch(token):
    url=GREENHOUSE_URL.format(board_token=token)
    start=now_iso()
    try:
        r=requests.get(url,timeout=(6,35),headers={'User-Agent':'JobPilot/2.0 research snapshot'})
        r.raise_for_status()
        jobs=r.json()['jobs']
        result=dict(board=token,at=start,url=url,jobs=jobs)
        (folder/f'{token}.json').write_text(json.dumps(result))
        return [token,start,len(jobs),'ok']
    except Exception as exc:
        return [token,start,0,str(exc)[:140]]
if __name__=='__main__':
    folder=Path('out/raw')/now_iso().replace(':','')
    folder.mkdir(parents=True)
    with cf.ThreadPoolExecutor(5) as pool:
        rows=list(pool.map(fetch,dict.fromkeys(BOARDS)))
    (folder/'manifest.json').write_text(json.dumps(rows,indent=2))
    print(folder,sum(x[2] for x in rows),sum(x[2]>0 for x in rows))
