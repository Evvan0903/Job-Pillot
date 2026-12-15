select * from {{ ref('mart_funnel') }} where reached>prior_n or reached>recorded
