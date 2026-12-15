select *,date_trunc('month',started)::date as month_start,
       interview - started as interview_days,
       case when shortlisted is null then 0
            when qualified is null then 1
            when sent is null then 2
            when interview is null then 3
            when offered is null then 4
            when accepted is null then 5
            else 6 end as contiguous_stage
from {{ ref('stg_traces') }}
