with totals as (
select step,label,count(*) filter(where contiguous_stage>=step) as reached,
       count(event_day) as recorded
from {{ ref('fct_process') }}
cross join lateral (values (0,'Process',started),(1,'Shortlist',shortlisted),
(2,'Qualification',qualified),(3,'Resume sent',sent),(4,'First interview',interview),
(5,'Offer',offered),(6,'Accepted',accepted)) s(step,label,event_day)
group by 1,2
), lagged as (
select *,lag(reached) over(order by step) as prior_n from totals
)
select *,prior_n-reached as apparent_loss,
       round(100.0*reached/nullif(prior_n,0),2) as conversion_pct,
       round(100.0*(prior_n-reached)/nullif(prior_n,0),2) as drop_pct
from lagged
