# Energy Grid Load Balancing & Weather Time-Series Analysis

This project designs a database schema and implements analytical queries to study electrical grid consumption, weather changes (temperature), and the transition of the energy source mix (renewable vs. non-renewable) over time.

---

## 1. Suggested Public Datasets

### A. Grid Consumption & Energy Source Mix
*   **Source:** [U.S. Energy Information Administration (EIA) Hourly Electric Grid Monitor](https://www.eia.gov/electricity/gridmonitor/)
*   **Dataset Info:** Contains hourly electricity demand, net generation, and generation by fuel source (solar, wind, hydro, coal, natural gas, nuclear, etc.) for balancing authorities in the contiguous US.
*   **CSV Download Procedure:**
    1. Visit the [EIA Grid Monitor Dashboard](https://www.eia.gov/beta/electricity/gridmonitor/dashboard/electric_overview/US48/US48).
    2. Click the **Download Data** icon (top right).
    3. Choose **"Six-Month Files"** or select a specific **Balancing Authority / Region**.
    4. Download the CSV files containing the hourly demand and generation by fuel source.
*   **Alternate API Access:** Register for a free API key at [EIA Open Data](https://www.eia.gov/opendata/) and fetch endpoints under `electricity/rto/fuel-type-data` using Python.

### B. Historical Hourly Weather (Temperature)
*   **Source:** [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api)
*   **Dataset Info:** Free historical weather data (ERA5/ERA5-Land reanalysis models) with global coverage from 1940 to present.
*   **CSV Download Procedure:**
    Download using a simple HTTP request with coordinates representing your target energy region (e.g., Los Angeles for `US-CA`, Houston for `US-TX`, Boston for `US-NE`).
    *   **Example URL (Los Angeles, CA - Jan 2025):**
        ```url
        https://archive-api.open-meteo.com/v1/archive?latitude=34.05&longitude=-118.24&start_date=2025-01-01&end_date=2025-12-31&hourly=temperature_2m&temperature_unit=celsius&format=csv
        ```
    *   Save the response directly as a `.csv` file.

---

## 2. Importing Datasets into PostgreSQL

Once you have downloaded the CSV files, you can load them using the PostgreSQL interactive terminal (`psql`) via the `\copy` command.

### Step 1: Initialize Database and Schema
Connect to your PostgreSQL server and run the schema initialization script:
```bash
psql -h localhost -U postgres -d energy_db -f database/schema.sql
```

### Step 2: Prepare CSV Formats
Ensure your CSV files contain header columns that map to the table structures. For example:

*   **`energy_consumption.csv`**:
    ```csv
    timestamp,region,consumption_mw
    2025-01-01 00:00:00+00,US-CA,24500.50
    2025-01-01 01:00:00+00,US-CA,23800.20
    ```
*   **`weather_data.csv`**:
    ```csv
    timestamp,region,temperature_c
    2025-01-01 00:00:00+00,US-CA,14.5
    2025-01-01 01:00:00+00,US-CA,13.8
    ```
*   **`energy_source_mix.csv`**:
    ```csv
    timestamp,region,renewable_pct,non_renewable_pct
    2025-01-01 00:00:00+00,US-CA,35.40,64.60
    2025-01-01 01:00:00+00,US-CA,38.10,61.90
    ```

### Step 3: Run the PostgreSQL `\copy` Command
Use `\copy` in `psql` to load the data quickly from your local disk:

```sql
-- Load Energy Consumption
\copy energy_consumption(timestamp, region, consumption_mw) FROM 'path/to/energy_consumption.csv' DELIMITER ',' CSV HEADER;

-- Load Weather Data
\copy weather_data(timestamp, region, temperature_c) FROM 'path/to/weather_data.csv' DELIMITER ',' CSV HEADER;

-- Load Energy Source Mix
\copy energy_source_mix(timestamp, region, renewable_pct, non_renewable_pct) FROM 'path/to/energy_source_mix.csv' DELIMITER ',' CSV HEADER;
```

*Note: The `\copy` meta-command runs client-side, meaning it does not require superuser permissions or local server file path permissions, unlike the server-side `COPY` SQL command.*

---

## 3. Automated Setup and Synthetic Data Generation
To make the project immediately runnable, a Python script (`scripts/import_and_generate.py`) is provided. This script:
1. Generates one year of hourly time-series data for regions: `US-CA`, `US-TX`, `US-NE`.
2. Connects weather (summer hot spikes, winter cold spikes) with consumption peaks.
3. Automatically sets up the tables and bulk-inserts all records.

To run it, configure your database credentials and execute:
```bash
python scripts/import_and_generate.py
```
Then run the SQL query scripts to analyze the database:
```bash
python scripts/run_queries.py
```
See the query results in `reports/query_results.txt`.
