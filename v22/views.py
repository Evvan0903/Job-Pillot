"""Aggregate-only research views for the existing Streamlit app and offline export."""
from pathlib import Path
import json
import pandas as pd
import plotly.express as px
from plotly.offline import get_plotlyjs

OUT=Path(__file__).resolve().parents[1]/'out'/'v22'
PALETTE=['#04786d','#4655ab','#cd652d','#914780','#4e768d']
SECTIONS=['Recruiting funnel','Candidate activity','Model evaluation','Ad experiment','Callback audit','Retail retention','Labor forecast']

def read(name):
    return pd.read_csv(OUT/(name+'.csv'))

def charts(section):
    if section==SECTIONS[0]:
        f=read('funnel')
        d=read('cohort')
        a=px.bar(f,x='label',y=['reached','recorded'],barmode='group',labels={'label':'Stage','value':'Processes'})
        b=px.line(d,x='month_start',y='interview30_pct',labels={'month_start':'First observed month','interview30_pct':'Interview within 30 days (%)'})
        return ('JTH • 42,288 trajectories','The largest count gap is qualification to forwarding. Audit missing handoffs before interpreting losses as rejections.',
                [('Strict path vs. recorded events',a),('83 monthly cohorts',b)])
    if section==SECTIONS[1]:
        d=read('pca')
        d['segment']='Group '+d.segment.astype(str)
        a=px.scatter(d,x='pc1',y='pc2',size='n',color='segment',size_max=36)
        b=px.line(read('elbow'),x='k',y='inertia',markers=True)
        return ('JTH • 3,381 recurring candidates','Four activity patterns describe recruiter workload. Two components explain 92.7% of scaled variation. Bins below five records are hidden.',
                [('90-day activity in PCA space',a),('K-means elbow',b)])
    if section==SECTIONS[2]:
        m=read('ml_metrics')
        a=px.bar(m,x='model',y=['pr_auc','roc_auc','f1'],barmode='group')
        b=px.line(read('ml_calibration'),x='predicted',y='observed',color='model',markers=True,hover_data=['n'])
        b.add_shape(type='line',x0=0,y0=0,x1=1,y1=1,line_dash='dot')
        return ('JTH • 1,688 held-out pairs','Skill coverage leads on average precision. Weak calibration and 1,315 XGBoost false positives argue against deployment.',
                [('90-day advancement • PR shown as AP',a),('Probability calibration',b)])
    if section==SECTIONS[3]:
        d=read('ab_uplift')
        s=json.loads((OUT/'ab_summary.json').read_text())
        a=px.bar(x=['Control','Assigned'],y=[100*s['control_rate'],100*s['treatment_rate']],labels={'x':'Group','y':'Conversion (%)'})
        b=px.scatter(d,x='quintile',y='ate_pp',error_y=d.high_pp-d.ate_pp,error_y_minus=d.ate_pp-d.low_pp,
                     labels={'quintile':'Predicted uplift (1 = highest)','ate_pp':'Difference (pp)'})
        return ('Criteo • 13,979,592 records','Released sample only. Nonuniform sampling prevents recovering original campaign lift. The middle quintiles show little separation.',
                [('Assigned-arm conversion',a),('Held-out uplift with 95% intervals',b)])
    if section==SECTIONS[4]:
        d=read('callback_effects').iloc[:3]
        a=px.bar(d,x='scope',y=['white_signal','black_signal'],barmode='group')
        a.update_yaxes(tickformat='.1%')
        b=px.scatter(d,x='scope',y='effect_pp',error_y=d.high_pp-d.effect_pp,labels={'effect_pp':'Callback gap (pp)'})
        return ('OpenIntro • 1,323 job ads','Historical randomized résumé audit. The assigned name signals differed in callback rate. The city interaction was inconclusive.',
                [('Callback rates by assigned signal',a),('Within-ad contrasts with 95% intervals',b)])
    if section==SECTIONS[5]:
        d=read('retention')
        a=px.imshow(d[d.month_offset>0].pivot(index='cohort',columns='month_offset',values='rate'),aspect='auto',color_continuous_scale='Teal',labels={'color':'Rate'})
        z=d[d.month_offset>0].groupby('month_offset')[['active','customers']].sum()
        b=px.line(x=z.index,y=100*z.active/z.customers,markers=True,labels={'x':'Month since first purchase','y':'Purchased (%)'})
        return ('UCI Online Retail • 4,297 identified customers','Month-one repurchase was 23.65% among observable cohorts. Later offsets have fewer eligible cohorts. Blank cells are censored.',
                [('Repeat purchase by first observed cohort',a),('Customer-weighted repurchase',b)])
    d=read('forecast')
    m=read('forecast_metrics')
    a=px.line(d[d.split=='test'],x='month',y=['actual','SARIMA','Seasonal naive'],labels={'value':'Openings (thousands)'})
    b=px.bar(m,x='model',y='mae',color='split',barmode='group',labels={'mae':'MAE (thousands)'})
    return ('BLS JOLTS • US nonfarm, unadjusted','SARIMA had 14.73% lower test MAE than the same-month-last-year benchmark. Twelve forecast errors from one data vintage limit generalization.',
            [('Monthly US vacancies • rolling holdout',a),('Error by split',b)])

def style(fig):
    fig.update_layout(template='plotly_white',height=355,margin=dict(t=15,l=18,r=20,b=15),font_color='#15334b',
                      legend=dict(orientation='h',y=-.32,title_text=''),xaxis_title=None if fig.layout.xaxis.title.text in ('model','label','scope') else fig.layout.xaxis.title.text)
    for i,t in enumerate(fig.data):
        if t.type in ('bar','scatter'):
            t.marker.color=PALETTE[i%len(PALETTE)]
            if t.type=='scatter':t.line.color=PALETTE[i%len(PALETTE)]
    return fig

def render(section):
    import streamlit as st
    title,note,panels=charts(section)
    st.caption(title)
    st.info(note)
    for col,(heading,fig) in zip(st.columns(2),panels):
        with col.container(border=True):
            st.subheader(heading)
            st.plotly_chart(style(fig),theme=None,config={'displayModeBar':False})
    table=dict(zip(SECTIONS,['funnel','segments','ml_metrics','ab_uplift','callback_effects','retention','forecast_metrics']))
    st.dataframe(read(table[section]),hide_index=True)
    if section==SECTIONS[2]:
        st.caption("XGBoost • mean absolute TreeSHAP values, raw margin")
        st.dataframe(read('ml_shap'),hide_index=True)

def export():
    menu=''.join(f'<a href="#p{i}">{s}</a>' for i,s in enumerate(SECTIONS))
    page=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>JobPilot | Research results</title><style>
body{margin:auto;max-width:1190px;background:#eef4f4;color:#15334b;font:16px/1.5 system-ui;padding:3vw}header,article{padding:26px;border-radius:16px;background:white;margin-bottom:18px}header{background:#12334a;color:white}h1,h2,h3{margin:6px 0}summary{cursor:pointer}small{font-weight:650;letter-spacing:1px;color:#07756a}nav{display:flex;flex-wrap:wrap;gap:12px}a{color:#93efe1}section{display:grid;grid-template-columns:1fr 1fr;gap:18px}aside{min-width:0}p{max-width:860px}table{border-collapse:collapse;font-size:13px}td,th{padding:6px;border-bottom:1px solid #e2eeee;text-align:right}details{overflow:auto} @media(max-width:800px){section{grid-template-columns:1fr}}</style><script>'''+get_plotlyjs()+'''</script><body><header>JOBPILOT &nbsp; / &nbsp; RESEARCH &nbsp; 2.2<h1>Recruitment intelligence and predictive analytics</h1><p>Independent studies with separate populations. No JobPilot customer outcomes are inferred.</p><nav>'''+menu+'</nav></header>']
    for i,s in enumerate(SECTIONS):
        title,note,panels=charts(s)
        page.append(f'<article id="p{i}"><small>{title}</small><h2>{s}</h2><p>{note}</p><section>')
        for j,(heading,fig) in enumerate(panels):
            html=style(fig).to_html(include_plotlyjs=False,full_html=False,div_id=f'chart{i}_{j}',config={'displayModeBar':False,'responsive':True})
            page.append(f'<aside><h3>{heading}</h3>{html}</aside>')
        file=['funnel','segments','ml_metrics','ab_uplift','callback_effects','retention','forecast_metrics'][i]
        page.append('</section><details><summary>Inspect values</summary>'+read(file).round(6).to_html(index=False,border=0)+'</details></article>')
    page.append('<footer>External noncommercial analysis • JTH (Julien Romero, CC BY-NC 4.0), Criteo uplift v2.1 (Diemert et al., CC BY-NC-SA 4.0), Bertrand and Mullainathan via OpenIntro, UCI Online Retail (Daqing Chen, CC BY 4.0), BLS JOLTS. See accompanying reports for attribution, methods and limitations.</footer></body></html>')
    (OUT/'Research.html').write_text(''.join(page))
if __name__=='__main__':export()
