-- One row per customer with the features used for analysis, modeling and targeting.

with customers as (

    select
        *,
        -- add-ons that help or protect the customer, as opposed to entertainment
        has_online_security::int
            + has_online_backup::int
            + has_device_protection::int
            + has_tech_support::int as support_service_count,
        has_streaming_tv::int + has_streaming_movies::int as streaming_service_count
    from {{ ref('stg_customers') }}

)

select
    customer_id,

    -- demographics
    gender,
    is_senior_citizen,
    has_partner,
    has_dependents,

    -- tenure
    tenure_months,
    case
        when tenure_months <= 12 then '0-12 months'
        when tenure_months <= 24 then '13-24 months'
        when tenure_months <= 48 then '25-48 months'
        else '49+ months'
    end as tenure_bucket,

    -- services
    has_phone_service,
    has_multiple_lines,
    internet_service,
    has_online_security,
    has_online_backup,
    has_device_protection,
    has_tech_support,
    has_streaming_tv,
    has_streaming_movies,
    support_service_count + streaming_service_count as add_on_count,
    support_service_count > 0 as has_support_services,
    streaming_service_count > 0 as has_streaming,

    -- contract and billing
    contract,
    contract = 'Month-to-month' as is_month_to_month,
    payment_method,
    payment_method like '%(automatic)' as is_auto_pay,
    has_paperless_billing,
    monthly_charges,
    total_charges,

    -- PROJECTED profit from keeping this customer, using the assumptions in config.yaml.
    -- For targeting only. It is monthly_charges times a constant, so it adds nothing
    -- as a model feature.
    cast(
        monthly_charges * {{ var('months_of_value') }} * {{ var('gross_margin') }}
        as decimal(10, 2)
    ) as estimated_customer_value,

    -- outcome
    churned

from customers
