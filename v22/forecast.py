"""Monthly, one-step-ahead BLS JOLTS national forecasts from a fixed data vintage."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.seasonal import STL

SERIES='JTU000000000000000JOL'
OUT=Path('out/v22')
MODELS=['Naive','Seasonal naive','ARIMA','SARIMA']


def series():
    rows=[]
    for label,start,end in [('initial',2014,2023),('latest',2024,2026)]:
        path=OUT/f'forecast_{label}.json'
        if not path.exists():
            r=requests.get(f'https://api.bls.gov/publicAPI/v2/timeseries/data/{SERIES}',
                           params={'startyear':start,'endyear':end},timeout=40)
            r.raise_for_status()
            path.write_text(r.text)
        response=json.loads(path.read_text())
        if response['status']!='REQUEST_SUCCEEDED':
            raise ValueError(response.get('message'))
        s=response['Results']['series'][0]
        if s['seriesID']!=SERIES:
            raise ValueError('Wrong series')
        for row in s['data']:
            if row['period'] in [f'M{i:02}' for i in range(1,13)]:
                date=pd.Timestamp(f"{row['year']}-{row['period'][1:]}-01")
                if date<=pd.Timestamp('2026-10-01'):
                    rows.append((date,float(row['value'])))
    df=pd.DataFrame(rows,columns=['month','actual']).set_index('month').sort_index()
    if not df.index.equals(pd.date_range('2014-01-01','2026-10-01',freq='MS')) or df.actual.isna().any():
        raise ValueError('Monthly dates incomplete or duplicated')
    return df.actual.asfreq('MS')


def predict(history):
    y=np.asarray(history,dtype=float)/1000
    values=[y[-1],y[-12]]
    for seasonal in [(0,0,0,0),(0,1,1,12)]:
        model=ARIMA(y,order=(0,1,1),seasonal_order=seasonal).fit(method_kwargs={'maxiter':200})
        if not model.mle_retvals['converged']:
            raise RuntimeError('Nonconverged fit')
        values.append(model.forecast(1)[0])
    return np.array(values)*1000


def backtest(y):
    # Fixed specifications. Always fit with observations strictly before the target.
    rows=[]
    for i in range(len(y)-24,len(y)):
        rows.append((y.index[i], 'validation' if i<len(y)-12 else 'test',y.iloc[i],*predict(y.iloc[:i])))
    return pd.DataFrame(rows,columns=['month','split','actual',*MODELS])


def metrics(df):
    output=[]
    for split,g in df.groupby('split',sort=False):
        for m in MODELS:
            err=g[m]-g.actual
            output.append([split,m,len(err),float(err.abs().mean()),float(np.sqrt((err**2).mean()))])
    return pd.DataFrame(output,columns=['split','model','months','mae','rmse'])


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    y=series()
    df=backtest(y)
    scores=metrics(df)
    winner=scores.query("split=='validation'").sort_values('mae').iloc[0].model
    next_month=dict(zip(MODELS,predict(y)))
    stl=STL(y,period=12,robust=True).fit()
    comp=pd.DataFrame(dict(actual=y,trend=stl.trend,seasonal=stl.seasonal,residual=stl.resid))
    comp.to_csv(OUT/'forecast_components.csv')
    df.to_csv(OUT/'forecast.csv',index=False)
    scores.to_csv(OUT/'forecast_metrics.csv',index=False)
    summary=dict(series=SERIES,units='thousands',months=len(y),validation_winner=winner,
                 forecast_month='2026-11',next_month=next_month,scores=scores.to_dict('records'))
    (OUT/'forecast.json').write_text(json.dumps(summary,indent=2))
    fig=make_subplots(rows=3,cols=1,vertical_spacing=.1,
         subplot_titles=['US nonfarm openings · unadjusted and trend','Seasonal component · retrospective STL',
                         'Expanding-window forecasts · shaded region is test'])
    for col,row,color in [('actual',1,'#148177'),('trend',1,'#123a50'),('seasonal',2,'#4261ae')]:
        fig.add_trace(go.Scatter(x=y.index,y=comp[col],name=col.title(),line_color=color),row=row,col=1)
    for col,color in zip(['actual',*MODELS],['#122e42','#d19543','#98a1ab','#8272b6','#008578']):
        fig.add_trace(go.Scatter(x=df.month,y=df[col],name=col,line_color=color,mode='lines+markers'),row=3,col=1)
    fig.add_vrect(x0='2025-11-01',x1='2026-10-01',fillcolor='#168978',opacity=.09,line_width=0,row=3,col=1)
    fig.update_layout(height=950,title='BLS JOLTS | Last business day of month · thousands of openings',template='plotly_white')
    fig.write_html(OUT/'forecast.html',include_plotlyjs=True)
    print(summary)


if __name__=='__main__':
    run()
