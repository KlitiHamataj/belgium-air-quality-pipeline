/*
    BelAQI scale: the official daily index of IRCEL-CELINE, revised November 2022.

    Source: https://www.irceline.be/en/air-quality/measurements/belaqi-2022/info_nov2022
    (Table 1, daily index). One row per pollutant and index level; upper_bound is the
    highest concentration (µg/m³) in that level, and null for level 10 (no upper limit).

    Averaging periods: PM10, PM2.5 and NO2 daily mean; O3 daily maximum 8-hour mean.
*/

select pollutant, belaqi, label, upper_bound
from (values
    ('PM10', 1, 'Excellent', 5.0), ('PM10', 2, 'Very good', 15.0),
    ('PM10', 3, 'Good', 25.0), ('PM10', 4, 'Fairly good', 35.0),
    ('PM10', 5, 'Moderate', 45.0), ('PM10', 6, 'Poor', 60.0),
    ('PM10', 7, 'Very poor', 70.0), ('PM10', 8, 'Bad', 80.0),
    ('PM10', 9, 'Very bad', 100.0), ('PM10', 10, 'Horrible', null),

    ('PM2.5', 1, 'Excellent', 2.5), ('PM2.5', 2, 'Very good', 5.0),
    ('PM2.5', 3, 'Good', 7.5), ('PM2.5', 4, 'Fairly good', 10.0),
    ('PM2.5', 5, 'Moderate', 15.0), ('PM2.5', 6, 'Poor', 25.0),
    ('PM2.5', 7, 'Very poor', 35.0), ('PM2.5', 8, 'Bad', 40.0),
    ('PM2.5', 9, 'Very bad', 50.0), ('PM2.5', 10, 'Horrible', null),

    ('O3', 1, 'Excellent', 30.0), ('O3', 2, 'Very good', 60.0),
    ('O3', 3, 'Good', 70.0), ('O3', 4, 'Fairly good', 80.0),
    ('O3', 5, 'Moderate', 100.0), ('O3', 6, 'Poor', 130.0),
    ('O3', 7, 'Very poor', 160.0), ('O3', 8, 'Bad', 190.0),
    ('O3', 9, 'Very bad', 220.0), ('O3', 10, 'Horrible', null),

    ('NO2', 1, 'Excellent', 5.0), ('NO2', 2, 'Very good', 10.0),
    ('NO2', 3, 'Good', 15.0), ('NO2', 4, 'Fairly good', 20.0),
    ('NO2', 5, 'Moderate', 25.0), ('NO2', 6, 'Poor', 30.0),
    ('NO2', 7, 'Very poor', 35.0), ('NO2', 8, 'Bad', 40.0),
    ('NO2', 9, 'Very bad', 50.0), ('NO2', 10, 'Horrible', null)
) as scale (pollutant, belaqi, label, upper_bound)
