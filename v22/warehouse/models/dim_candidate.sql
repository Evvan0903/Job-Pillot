{{ config(materialized='table') }}
select candidate,min(started) as first_seen,count(*) as traces,count(distinct vacancy) as openings
from {{ ref('stg_traces') }} group by 1
