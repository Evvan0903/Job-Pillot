select m.month_start,count(*) as processes,count(distinct f.candidate) as candidates,
       count(*) filter(where interview_days between 0 and 30) as early_interviews,
       round(100.0*count(*) filter(where interview_days between 0 and 30)/count(*),2) as interview30_pct,
       percentile_cont(0.5) within group(order by interview_days) as median_days_interviewed
from {{ ref('fct_process') }} f join {{ ref('dim_month') }} m using(month_start)
where m.month_start>=date '2018-04-01' and m.month_start<date '2025-03-01'
group by 1
