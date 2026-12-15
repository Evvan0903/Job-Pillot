"""Separate UCI retail study. Count identified customers with observed purchases."""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import pandas as pd
import plotly.express as px
import requests

OUT = Path('out/v22')
URL = 'https://archive.ics.uci.edu/static/public/352/online+retail.zip'
SHA = 'f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b'


def load():
    path = OUT / 'retention.zip'
    if not path.exists():
        r = requests.get(URL, timeout=120)
        r.raise_for_status()
        path.write_bytes(r.content)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError('Changed UCI snapshot. Inspect before using.')
    with ZipFile(path) as z, z.open('Online Retail.xlsx') as f:
        return pd.read_excel(f, usecols=['InvoiceNo','InvoiceDate','CustomerID','UnitPrice','Quantity'])


def analyze(lines):
    # Right censoring: December 2011 ends on the ninth.
    paid = lines[lines.CustomerID.notna() & lines.Quantity.gt(0) & lines.UnitPrice.gt(0)
                 & ~lines.InvoiceNo.astype(str).str.upper().str.startswith('C')
                 & lines.InvoiceDate.between('2010-12-01','2011-12-01',inclusive='left')]
    months = paid.InvoiceDate.dt.to_period('M')
    activity = pd.DataFrame(dict(id=paid.CustomerID, month=months)).drop_duplicates()
    activity['first'] = activity.groupby('id').month.transform('min')
    activity['age'] = activity.month.astype(int) - activity['first'].astype(int)
    rows = []
    for first, g in activity.groupby('first'):
        n = g.id.nunique()
        for age in range(pd.Period('2011-11','M').ordinal-first.ordinal+1):
            active = int(g.age.eq(age).sum())
            rows.append([str(first), age, n, active, active/n])
    cohort = pd.DataFrame(rows,columns=['cohort','month_offset','customers','active','rate'])
    all_ages = cohort.groupby('month_offset')[['customers','active']].sum()
    all_ages['rate'] = all_ages.active/all_ages.customers
    summary = dict(raw_lines=len(lines), eligible_lines=len(paid), invoices=paid.InvoiceNo.nunique(),
                   customers=paid.CustomerID.nunique(), cohorts=cohort.cohort.nunique(),
                   by_age=all_ages.to_dict('index'))
    return cohort, summary


if __name__ == '__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    df, result = analyze(load())
    df.to_csv(OUT/'retention.csv',index=False)
    (OUT/'retention.json').write_text(json.dumps(result,indent=2))
    fig=px.imshow(df.pivot(index='cohort',columns='month_offset',values='rate').iloc[:,1:],
                  color_continuous_scale='Teal',text_auto='.1%',aspect='auto',
                  labels=dict(x='Months after first observed purchase',y='First observed month',color='Active share'),
                  title='UCI Online Retail | Repeat purchase by month · blank cells are unobserved')
    fig.update_layout(template='plotly_white')
    fig.write_html(OUT/'retention.html',include_plotlyjs=True)
    print(result)
