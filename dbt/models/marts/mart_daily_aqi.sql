/*
    Mart: Daily Air Quality Index per station.

    Calculates Belgium's BelAQI index (1-10 scale), revised November 2022, from the
    daily mean of PM2.5, PM10 and NO2 and the daily maximum 8-hour mean of O3.
    The overall index is the worst (highest) of the individual pollutant indices.
    Thresholds and labels live in int_belaqi_scale.
*/

with hourly_data as (
    select * from {{ ref('int_air_quality_weather') }}
),

-- O3 is rated on its daily maximum 8-hour running mean, as in the official index.
-- Each mean covers the 8 hours ending at that hour; it needs at least 6 of them.
o3_rolling as (
    select
        station_id,
        measured_at,
        avg(measurement_value) over last_8_hours as o3_8h_mean,
        count(measurement_value) over last_8_hours as hours_in_window
    from hourly_data
    where pollutant = 'O3'
    window last_8_hours as (
        partition by station_id
        order by measured_at
        range between interval 7 hours preceding and current row
    )
),

o3_daily as (
    select
        station_id,
        cast(measured_at as date) as measurement_date,
        max(o3_8h_mean) filter (where hours_in_window >= 6) as max8h_o3
    from o3_rolling
    group by 1, 2
),

-- Pivot: one row per station per day, with avg for each pollutant
daily_station as (
    select
        station_id,
        station_label,
        station_lat,
        station_lon,
        data_source,
        cast(measured_at as date) as measurement_date,

        -- Daily averages per pollutant
        avg(case when pollutant = 'PM2.5' then measurement_value end) as avg_pm25,
        avg(case when pollutant = 'PM10' then measurement_value end) as avg_pm10,
        avg(case when pollutant = 'NO2' then measurement_value end) as avg_no2,
        -- O3 daily average, for context; the index uses max8h_o3 below
        avg(case when pollutant = 'O3' then measurement_value end) as avg_o3,

        -- Weather context (daily averages)
        avg(temperature_2m) as avg_temperature,
        avg(relative_humidity_2m) as avg_humidity,
        avg(wind_speed_10m) as avg_wind_speed,
        avg(boundary_layer_height) as avg_boundary_layer,
        sum(precipitation) as total_precipitation,

        count(*) as measurement_count

    from hourly_data
    group by 1, 2, 3, 4, 5, 6
),

-- Calculate BelAQI sub-indices for each pollutant
with_indices as (
    select
        daily_station.*,
        o3_daily.max8h_o3,
        {{ belaqi_subindex('daily_station.avg_pm25', 'PM2.5') }} as belaqi_pm25,
        {{ belaqi_subindex('daily_station.avg_pm10', 'PM10') }} as belaqi_pm10,
        {{ belaqi_subindex('daily_station.avg_no2', 'NO2') }} as belaqi_no2,
        {{ belaqi_subindex('o3_daily.max8h_o3', 'O3') }} as belaqi_o3
    from daily_station
    left join o3_daily
        on daily_station.station_id = o3_daily.station_id
        and daily_station.measurement_date = o3_daily.measurement_date
),

with_overall as (
    select
        *,
        -- Overall BelAQI = worst sub-index
        greatest(
            coalesce(belaqi_pm25, 0),
            coalesce(belaqi_pm10, 0),
            coalesce(belaqi_no2, 0),
            coalesce(belaqi_o3, 0)
        ) as belaqi_overall
    from with_indices
)

select
    station_id,
    station_label,
    station_lat,
    station_lon,
    data_source,
    measurement_date,
    avg_pm25,
    avg_pm10,
    avg_no2,
    avg_o3,
    max8h_o3,
    belaqi_pm25,
    belaqi_pm10,
    belaqi_no2,
    belaqi_o3,

    belaqi_overall,
    coalesce(
        (
            select any_value(scale.label)
            from {{ ref('int_belaqi_scale') }} as scale
            where scale.belaqi = with_overall.belaqi_overall
        ),
        'Unknown'
    ) as belaqi_label,

    -- Weather context
    avg_temperature,
    avg_humidity,
    avg_wind_speed,
    avg_boundary_layer,
    total_precipitation,
    measurement_count

from with_overall
