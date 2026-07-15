-- PostgreSQL Schema for Energy Grid Load Balancing Analysis

-- 1. Energy Consumption Table (Hourly by region)
CREATE TABLE IF NOT EXISTS energy_consumption (
    timestamp TIMESTAMPTZ NOT NULL,
    region VARCHAR(50) NOT NULL,
    consumption_mw NUMERIC(12, 2) NOT NULL CHECK (consumption_mw >= 0),
    PRIMARY KEY (timestamp, region)
);

-- Index for region queries
CREATE INDEX IF NOT EXISTS idx_consumption_region ON energy_consumption(region);
-- Index for timestamp queries
CREATE INDEX IF NOT EXISTS idx_consumption_timestamp ON energy_consumption(timestamp);

-- 2. Weather Data Table (Hourly temperature by region)
CREATE TABLE IF NOT EXISTS weather_data (
    timestamp TIMESTAMPTZ NOT NULL,
    region VARCHAR(50) NOT NULL,
    temperature_c NUMERIC(5, 2) NOT NULL,
    PRIMARY KEY (timestamp, region)
);

CREATE INDEX IF NOT EXISTS idx_weather_region ON weather_data(region);
CREATE INDEX IF NOT EXISTS idx_weather_timestamp ON weather_data(timestamp);

-- 3. Energy Source Mix Table (Renewable vs Non-Renewable %)
CREATE TABLE IF NOT EXISTS energy_source_mix (
    timestamp TIMESTAMPTZ NOT NULL,
    region VARCHAR(50) NOT NULL,
    renewable_pct NUMERIC(5, 2) NOT NULL CHECK (renewable_pct >= 0 AND renewable_pct <= 100),
    non_renewable_pct NUMERIC(5, 2) NOT NULL CHECK (non_renewable_pct >= 0 AND non_renewable_pct <= 100),
    PRIMARY KEY (timestamp, region),
    -- Ensure percentages sum up to exactly or approximately 100%
    CONSTRAINT chk_total_pct CHECK (ABS(renewable_pct + non_renewable_pct - 100.0) < 0.1)
);

CREATE INDEX IF NOT EXISTS idx_source_mix_region ON energy_source_mix(region);
CREATE INDEX IF NOT EXISTS idx_source_mix_timestamp ON energy_source_mix(timestamp);
