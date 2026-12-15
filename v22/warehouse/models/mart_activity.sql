with activity as (
select f.candidate,f.vacancy,f.started,c.first_seen,
       v.candidates as vacancy_reach
from {{ ref('fct_process') }} f
join {{ ref('dim_candidate') }} c using(candidate)
join {{ ref('dim_vacancy') }} v using(vacancy)
where c.first_seen < date '2025-01-01' and f.started<c.first_seen+90
)
select candidate,count(distinct vacancy) as openings,max(started)-min(started) as span_days,
       count(distinct started) as active_days,count(*) as processes,
       count(*) filter(where started>=first_seen+30) as later_processes
from activity group by 1
