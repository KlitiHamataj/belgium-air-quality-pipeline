{#
    BelAQI sub-index (1-10) for one pollutant's concentration: the lowest level whose
    upper bound the value does not exceed. Null when the value is null (not measured).
#}
{% macro belaqi_subindex(value, pollutant) %}
    case
        when {{ value }} is null then null
        else (
            select min(scale.belaqi)
            from {{ ref('int_belaqi_scale') }} as scale
            where scale.pollutant = '{{ pollutant }}'
                and (scale.upper_bound is null or {{ value }} <= scale.upper_bound)
        )
    end
{% endmacro %}
