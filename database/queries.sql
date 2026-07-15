-- Analytical Queries for Energy Grid Load Balancing

-- ============================================================================
-- 1. Identify Peak Demand Windows by Region and Season
-- Calculates the top 3 hours of highest average consumption for each region and season.
-- ============================================================================
WITH regional_hourly_avg AS (
    SELECT
        region,
        CASE 
            WHEN EXTRACT(MONTH FROM timestamp) IN (12, 1, 2) THEN 'Winter'
            WHEN EXTRACT(MONTH FROM timestamp) IN (3, 4, 5) THEN 'Spring'
            WHEN EXTRACT(MONTH FROM timestamp) IN (6, 7, 8) THEN 'Summer'
            ELSE 'Fall'
        END AS season,
        EXTRACT(HOUR FROM timestamp) AS hour_of_day,
        AVG(consumption_mw) AS avg_consumption_mw,
        MAX(consumption_mw) AS max_consumption_mw
    FROM energy_consumption
    GROUP BY region, season, hour_of_day
),
ranked_hours AS (
    SELECT
        region,
        season,
        hour_of_day,
        avg_consumption_mw,
        max_consumption_mw,
        ROW_NUMBER() OVER (
            PARTITION BY region, season 
            ORDER BY avg_consumption_mw DESC
        ) as demand_rank
    FROM regional_hourly_avg
)
SELECT
    region,
    season,
    hour_of_day,
    ROUND(avg_consumption_mw, 2) AS avg_consumption_mw,
    ROUND(max_consumption_mw, 2) AS max_consumption_mw,
    demand_rank
FROM ranked_hours
WHERE demand_rank <= 3
ORDER BY region, 
         CASE season 
             WHEN 'Winter' THEN 1 
             WHEN 'Spring' THEN 2 
             WHEN 'Summer' THEN 3 
             ELSE 4 
         END, 
         demand_rank;


-- ============================================================================
-- 2. Correlate Temperature Spikes with Grid Strain
-- Joins consumption and weather tables, computes Pearson correlation coefficients,
-- and reports the number of grid strain hours (extreme temperatures paired with top 10% demand).
-- ============================================================================
WITH regional_percentiles AS (
    SELECT
        region,
        percentile_cont(0.90) WITHIN GROUP (ORDER BY consumption_mw) AS p90_consumption
    FROM energy_consumption
    GROUP BY region
),
joined_data AS (
    SELECT
        c.timestamp,
        c.region,
        c.consumption_mw,
        w.temperature_c,
        rp.p90_consumption
    FROM energy_consumption c
    JOIN weather_data w ON c.timestamp = w.timestamp AND c.region = w.region
    JOIN regional_percentiles rp ON c.region = rp.region
)
SELECT
    region,
    -- Pearson correlation coefficient between temperature and load
    ROUND(corr(consumption_mw::float, temperature_c::float)::numeric, 4) AS temp_load_correlation,
    
    -- Count of extreme hot/cold hours
    COUNT(CASE WHEN temperature_c > 30 THEN 1 END) AS hours_above_30c,
    COUNT(CASE WHEN temperature_c < 5 THEN 1 END) AS hours_below_5c,
    
    -- Grid strain: temperature is extreme and demand exceeds the region's 90th percentile
    COUNT(CASE WHEN (temperature_c > 30 OR temperature_c < 5) AND consumption_mw >= p90_consumption THEN 1 END) AS grid_strain_hours,
    
    -- Max values
    ROUND(MAX(temperature_c), 2) AS max_temp_c,
    ROUND(MAX(consumption_mw), 2) AS max_consumption_mw
FROM joined_data
GROUP BY region, p90_consumption
ORDER BY region;


-- ============================================================================
-- 3. Calculate 7-Day and 30-Day Moving Averages of Energy Demand
-- Uses analytical window functions to calculate 168-hour (7d) and 720-hour (30d) 
-- moving averages. Results are sampled to prevent output bloat.
-- ============================================================================
WITH rolling_averages AS (
    SELECT
        timestamp,
        region,
        consumption_mw,
        AVG(consumption_mw) OVER (
            PARTITION BY region
            ORDER BY timestamp
            ROWS BETWEEN 167 PRECEDING AND CURRENT ROW
        ) AS moving_avg_7d,
        AVG(consumption_mw) OVER (
            PARTITION BY region
            ORDER BY timestamp
            ROWS BETWEEN 719 PRECEDING AND CURRENT ROW
        ) AS moving_avg_30d
    FROM energy_consumption
)
SELECT
    timestamp,
    region,
    ROUND(consumption_mw, 2) AS consumption_mw,
    ROUND(moving_avg_7d, 2) AS moving_avg_7d,
    ROUND(moving_avg_30d, 2) AS moving_avg_30d
FROM rolling_averages
WHERE EXTRACT(HOUR FROM timestamp) = 12 
  AND EXTRACT(DAY FROM timestamp) IN (1, 15) -- Sample 1st and 15th of each month for report readability
ORDER BY region, timestamp
LIMIT 60;


-- ============================================================================
-- 4. Compute Renewable vs Non-Renewable Mix Trends Over Time
-- Computes the monthly average source mix and Month-over-Month changes.
-- ============================================================================
SELECT
    region,
    date_trunc('month', timestamp) AS month_start,
    ROUND(AVG(renewable_pct), 2) AS avg_renewable_pct,
    ROUND(AVG(non_renewable_pct), 2) AS avg_non_renewable_pct,
    -- Month-over-Month change in renewable percentage
    ROUND(
        AVG(renewable_pct) - LAG(AVG(renewable_pct)) OVER (
            PARTITION BY region 
            ORDER BY date_trunc('month', timestamp)
        ), 2
    ) AS renewable_pct_mom_change
FROM energy_source_mix
GROUP BY region, date_trunc('month', timestamp)
ORDER BY region, month_start;


-- ============================================================================
-- 5. Detect Anomalous Consumption Spikes (Statistical Outliers)
-- Identifies records where consumption exceeds a 6-day centered moving average 
-- by more than 3 standard deviations (Z-score > 3).
-- ============================================================================
WITH rolling_stats AS (
    SELECT
        timestamp,
        region,
        consumption_mw,
        AVG(consumption_mw) OVER (
            PARTITION BY region
            ORDER BY timestamp
            ROWS BETWEEN 72 PRECEDING AND 72 FOLLOWING -- Centered 6-day window (145 hours)
        ) as rolling_mean,
        STDDEV(consumption_mw) OVER (
            PARTITION BY region
            ORDER BY timestamp
            ROWS BETWEEN 72 PRECEDING AND 72 FOLLOWING
        ) as rolling_stddev
    FROM energy_consumption
),
anomalies AS (
    SELECT
        timestamp,
        region,
        consumption_mw,
        ROUND(rolling_mean, 2) AS rolling_mean,
        ROUND(rolling_stddev, 2) AS rolling_stddev,
        ROUND((consumption_mw - rolling_mean) / NULLIF(rolling_stddev, 0), 2) AS z_score
    FROM rolling_stats
)
SELECT
    timestamp,
    region,
    ROUND(consumption_mw, 2) AS consumption_mw,
    rolling_mean,
    rolling_stddev,
    z_score
FROM anomalies
WHERE z_score > 3.0
ORDER BY z_score DESC, region, timestamp;
