{{ config(materialized='table') }}
select distinct month_start,extract(year from month_start)::int as year_num,
       extract(quarter from month_start)::int as quarter_num from {{ ref('int_path') }}
