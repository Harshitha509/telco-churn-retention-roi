-- Fails if the mart does not have the same number of rows as staging.
select staging_rows, mart_rows
from
    (select count(*) as staging_rows from {{ ref('stg_customers') }}) as s,
    (select count(*) as mart_rows from {{ ref('mart_churn_features') }}) as m
where staging_rows <> mart_rows
