{{ config(materialized='table') }}
select vacancy,min(started) as first_seen,max(started) as last_seen,count(distinct candidate) as candidates
from {{ ref('stg_traces') }} group by 1
