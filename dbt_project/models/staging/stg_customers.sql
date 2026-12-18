-- One row per customer: snake_case names, real types, no business logic.

select
    "customerID" as customer_id,

    -- demographics
    gender,
    "SeniorCitizen" = '1' as is_senior_citizen,
    {{ yes_no_to_boolean('"Partner"') }} as has_partner,
    {{ yes_no_to_boolean('"Dependents"') }} as has_dependents,

    -- services
    {{ yes_no_to_boolean('"PhoneService"') }} as has_phone_service,
    {{ yes_no_to_boolean('"MultipleLines"') }} as has_multiple_lines,
    "InternetService" as internet_service,
    {{ yes_no_to_boolean('"OnlineSecurity"') }} as has_online_security,
    {{ yes_no_to_boolean('"OnlineBackup"') }} as has_online_backup,
    {{ yes_no_to_boolean('"DeviceProtection"') }} as has_device_protection,
    {{ yes_no_to_boolean('"TechSupport"') }} as has_tech_support,
    {{ yes_no_to_boolean('"StreamingTV"') }} as has_streaming_tv,
    {{ yes_no_to_boolean('"StreamingMovies"') }} as has_streaming_movies,

    -- account and billing
    cast(tenure as integer) as tenure_months,
    "Contract" as contract,
    {{ yes_no_to_boolean('"PaperlessBilling"') }} as has_paperless_billing,
    "PaymentMethod" as payment_method,
    cast("MonthlyCharges" as decimal(10, 2)) as monthly_charges,

    -- TotalCharges is blank only for customers with tenure 0, who have not been
    -- billed yet, so their total is 0. A blank at any other tenure would be a real
    -- data problem, so it is left to fail the cast instead of being hidden.
    case
        when cast(tenure as integer) = 0 and trim(coalesce("TotalCharges", '')) = '' then 0
        else cast(coalesce("TotalCharges", '') as decimal(10, 2))
    end as total_charges,

    -- outcome
    {{ yes_no_to_boolean('"Churn"') }} as churned

from {{ source('raw', 'telco_customers') }}
