-- Staging turns "No internet service" and "No phone service" into false. That loses
-- nothing only if the labels always agree with the main service column, so check it.
select "customerID"
from {{ source('raw', 'telco_customers') }}
where ("PhoneService" = 'No') <> ("MultipleLines" = 'No phone service')
{% for column in ['OnlineSecurity', 'OnlineBackup', 'DeviceProtection',
                  'TechSupport', 'StreamingTV', 'StreamingMovies'] %}
    or ("InternetService" = 'No') <> ("{{ column }}" = 'No internet service')
{% endfor %}
