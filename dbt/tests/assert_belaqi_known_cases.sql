/*
    Known BelAQI cases, checked against IRCEL-CELINE's daily index (revised Nov 2022):
    https://www.irceline.be/en/air-quality/measurements/belaqi-2022/info_nov2022

    The first case is the reading that exposed the old scale: Bruxelles (Sainte-Catherine),
    station 1110, on 2026-12-09 had a daily NO2 mean of 27.75 µg/m³. The official index
    is 6 (Poor); the old scale gave 3 (Good). It is written as a fixed value, not read
    from the warehouse, so the test holds even when the raw history starts over.

    The other cases sit on level boundaries, where an off-by-one threshold would show.
    The test fails on every row returned.
*/

with cases (description, pollutant, concentration, expected) as (
    values
        ('Sainte-Catherine 2026-12-09, NO2 daily mean', 'NO2', 27.75, 6),
        ('NO2 at the top of level 1', 'NO2', 5.0, 1),
        ('NO2 just above level 9', 'NO2', 50.1, 10),
        ('PM2.5 at the top of level 3', 'PM2.5', 7.5, 3),
        ('PM2.5 in the gap between levels 4 and 5', 'PM2.5', 10.4, 5),
        ('PM10 at the top of level 9', 'PM10', 100.0, 9),
        ('PM10 above every bound', 'PM10', 250.0, 10),
        ('O3 max 8-hour mean at the top of level 6', 'O3', 130.0, 6),
        ('O3 max 8-hour mean just above level 6', 'O3', 130.5, 7)
),

computed as (
    select
        cases.*,
        case cases.pollutant
            when 'NO2' then {{ belaqi_subindex('cases.concentration', 'NO2') }}
            when 'PM2.5' then {{ belaqi_subindex('cases.concentration', 'PM2.5') }}
            when 'PM10' then {{ belaqi_subindex('cases.concentration', 'PM10') }}
            when 'O3' then {{ belaqi_subindex('cases.concentration', 'O3') }}
        end as actual
    from cases
)

select *
from computed
where actual is distinct from expected
