{# Turns Yes/No text into a boolean. "No internet service" and "No phone service"
   count as false. Anything unexpected becomes null, which the not_null tests catch. #}
{% macro yes_no_to_boolean(column) %}
    case
        when {{ column }} = 'Yes' then true
        when {{ column }} in ('No', 'No internet service', 'No phone service') then false
    end
{% endmacro %}
