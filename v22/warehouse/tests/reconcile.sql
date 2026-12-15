select count(*) as observed from {{ ref('fct_process') }}
having count(*)<>(select count(*) from {{ ref('stg_traces') }})
or count(*) filter(where interview_days<0)>0
