-- Fails if staging does not have the same number of rows as the raw table.
select raw_rows, staging_rows
from
    (select count(*) as raw_rows from {{ source('raw', 'telco_customers') }}) as r,
    (select count(*) as staging_rows from {{ ref('stg_customers') }}) as s
where raw_rows <> staging_rows
