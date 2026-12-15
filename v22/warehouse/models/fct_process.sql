{{ config(materialized='incremental', unique_key='trace', incremental_strategy='delete+insert', indexes=[{'columns':['trace'],'unique':True}]) }}
-- Immutable pinned history. Anti-join catches late-arriving IDs at any date.
select p.* from {{ ref('int_path') }} p
{% if is_incremental() %}
where not exists (select 1 from {{ this }} old where old.trace=p.trace)
{% endif %}
