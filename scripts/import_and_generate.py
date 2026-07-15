import os
import csv
import math
import random
from datetime import datetime, timedelta, timezone

# Configuration for Database
DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASS = os.environ.get("DB_PASS", "postgres")
DB_NAME = os.environ.get("DB_NAME", "postgres")

# Define Data generation parameters
REGIONS = ["US-CA", "US-TX", "US-NE"]
START_DATE = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
END_DATE = datetime(2025, 12, 31, 23, 0, 0, tzinfo=timezone.utc)

def get_season(month):
    if month in [12, 1, 2]:
        return "Winter"
    elif month in [3, 4, 5]:
        return "Spring"
    elif month in [6, 7, 8]:
        return "Summer"
    else:
        return "Fall"

def generate_weather(region, dt):
    month = dt.month
    hour = dt.hour
    
    # Base temp depending on region and season
    if region == "US-CA":
        # Mild climate
        base_temps = {1: 12, 2: 13, 3: 15, 4: 17, 5: 19, 6: 22, 7: 25, 8: 26, 9: 24, 10: 20, 11: 15, 12: 12}
        amplitude = 6
    elif region == "US-TX":
        # Hot summers, mild winters
        base_temps = {1: 10, 2: 12, 3: 17, 4: 22, 5: 26, 6: 30, 7: 33, 8: 34, 9: 30, 10: 24, 11: 17, 12: 11}
        amplitude = 8
    else: # US-NE
        # Cold winters, warm summers
        base_temps = {1: -2, 2: -1, 3: 4, 4: 10, 5: 16, 6: 22, 7: 25, 8: 24, 9: 20, 10: 13, 11: 7, 12: 1}
        amplitude = 7

    # Calculate diurnal temp cycle (min in morning, max in afternoon)
    # Peak temp around 15:00, min around 05:00
    diurnal_effect = -math.cos(2 * math.pi * (hour - 5) / 24.0) * amplitude
    
    base_temp = base_temps[month] + diurnal_effect
    
    # Add random noise and extreme weather spells
    noise = random.normalvariate(0, 1.5)
    
    # Heatwaves in Summer (July/August)
    heatwave = 0
    if month in [7, 8] and random.random() < 0.05: # 5% chance of heatwave spell
        heatwave = random.uniform(5, 10)
        
    # Cold snaps in Winter (Jan/Feb)
    cold_snap = 0
    if month in [1, 2] and random.random() < 0.05:
        cold_snap = random.uniform(-6, -12)
        
    temp = base_temp + noise + heatwave + cold_snap
    return round(temp, 2)

def generate_consumption(region, dt, temp):
    hour = dt.hour
    weekday = dt.weekday() # 0-6, 5 & 6 are weekend
    month = dt.month
    
    # Base load per region (MW)
    if region == "US-CA":
        base_load = 22000
    elif region == "US-TX":
        base_load = 38000
    else: # US-NE
        base_load = 14000
        
    # Diurnal multiplier (typical residential/commercial daily demand curve)
    # Peaks around 17:00 to 20:00 (cooking, lighting, A/C at home)
    # Dips around 03:00 to 05:00
    diurnal_profile = [
        0.82, 0.78, 0.76, 0.75, 0.77, 0.81, 0.88, 0.93, 0.96, 0.98,
        0.99, 1.00, 1.01, 1.03, 1.06, 1.10, 1.15, 1.20, 1.22, 1.21,
        1.18, 1.12, 1.00, 0.88
    ]
    diurnal_mult = diurnal_profile[hour]
    
    # Weekly multiplier (Weekends have lower commercial load)
    weekly_mult = 0.88 if weekday >= 5 else 1.0
    
    # Weather-related load (grid strain)
    # A/C cooling load triggers above 24C
    cooling_load = 0
    if temp > 24:
        # Exponential growth of load with high temperatures
        cooling_load = base_load * 0.03 * ((temp - 24) ** 1.3)
        
    # Heating load triggers below 8C
    heating_load = 0
    if temp < 8:
        heating_load = base_load * 0.015 * ((8 - temp) ** 1.1)
        
    # Combine components
    load = (base_load * diurnal_mult * weekly_mult) + cooling_load + heating_load
    
    # Add random short-term volatility
    volatility = random.normalvariate(0, base_load * 0.015)
    load += volatility
    
    # Introduce explicit anomalies/outliers for testing outlier detection SQL queries
    # Occasional grid spikes (e.g. 5 occurrences in the year per region)
    if random.random() < 0.0006:
        # A massive, sudden 50% jump in consumption
        load *= 1.50
        
    return round(load, 2)

def generate_source_mix(region, dt, temp, load):
    hour = dt.hour
    month = dt.month
    
    # Solar potential (highest mid-day)
    solar_factor = 0
    if 6 <= hour <= 18:
        # Sine wave peaking at 12:00
        solar_factor = math.sin(math.pi * (hour - 6) / 12)
        
    # Wind potential (often higher at night and in spring/winter)
    wind_factor = 0.4 + 0.3 * math.sin(2 * math.pi * (hour - 18) / 24) + random.uniform(-0.1, 0.1)
    wind_factor = max(0, min(1, wind_factor))
    
    if region == "US-CA":
        # Highly renewable, heavy solar
        solar_pct = solar_factor * 45.0 + random.uniform(-5, 5)
        wind_pct = wind_factor * 25.0 + random.uniform(-5, 5)
        hydro_pct = 10.0 + random.uniform(-2, 2)
        
        renewable_pct = max(5.0, solar_pct + wind_pct + hydro_pct)
        # Cap renewable pct so we don't exceed 95%
        renewable_pct = min(95.0, renewable_pct)
        
    elif region == "US-TX":
        # Moderate renewable, heavy wind
        solar_pct = solar_factor * 12.0 + random.uniform(-2, 2)
        wind_pct = wind_factor * 35.0 + random.uniform(-5, 5)
        
        renewable_pct = max(3.0, solar_pct + wind_pct)
        renewable_pct = min(85.0, renewable_pct)
        
    else: # US-NE
        # Low renewable, steady hydro/nuclear
        solar_pct = solar_factor * 8.0 + random.uniform(-1, 1)
        wind_pct = wind_factor * 10.0 + random.uniform(-2, 2)
        hydro_pct = 6.0 + random.uniform(-1, 1)
        
        renewable_pct = max(2.0, solar_pct + wind_pct + hydro_pct)
        renewable_pct = min(50.0, renewable_pct)

    # Make percentages sound and ensure they sum to exactly 100%
    renewable_pct = round(renewable_pct, 2)
    non_renewable_pct = round(100.0 - renewable_pct, 2)
    
    return renewable_pct, non_renewable_pct

def generate_datasets():
    print("Generating synthetic datasets...")
    os.makedirs("data", exist_ok=True)
    
    # Initialize writers
    f_cons = open("data/energy_consumption.csv", "w", newline="", encoding="utf-8")
    f_weath = open("data/weather_data.csv", "w", newline="", encoding="utf-8")
    f_mix = open("data/energy_source_mix.csv", "w", newline="", encoding="utf-8")
    
    w_cons = csv.writer(f_cons)
    w_weath = csv.writer(f_weath)
    w_mix = csv.writer(f_mix)
    
    # Write headers
    w_cons.writerow(["timestamp", "region", "consumption_mw"])
    w_weath.writerow(["timestamp", "region", "temperature_c"])
    w_mix.writerow(["timestamp", "region", "renewable_pct", "non_renewable_pct"])
    
    current_time = START_DATE
    total_hours = int((END_DATE - START_DATE).total_seconds() / 3600) + 1
    
    print(f"Total time steps to generate: {total_hours} hours per region.")
    
    random.seed(42) # Seed for reproducibility
    
    count = 0
    while current_time <= END_DATE:
        ts_str = current_time.isoformat()
        
        for region in REGIONS:
            temp = generate_weather(region, current_time)
            load = generate_consumption(region, current_time, temp)
            ren, non_ren = generate_source_mix(region, current_time, temp, load)
            
            w_cons.writerow([ts_str, region, load])
            w_weath.writerow([ts_str, region, temp])
            w_mix.writerow([ts_str, region, ren, non_ren])
            
        current_time += timedelta(hours=1)
        count += 1
        if count % 1000 == 0:
            print(f"Generated {count}/{total_hours} timesteps...")
            
    f_cons.close()
    f_weath.close()
    f_mix.close()
    print("Generation complete. CSV files saved in 'data/' directory.")

def import_to_postgres():
    try:
        import psycopg2
    except ImportError:
        print("\n[WARNING]: 'psycopg2' not installed. Skipping direct database upload.")
        print("You can manually run schema.sql and copy the CSVs from 'data/' using:")
        print("  \\copy energy_consumption FROM 'data/energy_consumption.csv' DELIMITER ',' CSV HEADER;")
        print("  \\copy weather_data FROM 'data/weather_data.csv' DELIMITER ',' CSV HEADER;")
        print("  \\copy energy_source_mix FROM 'data/energy_source_mix.csv' DELIMITER ',' CSV HEADER;")
        return

    print("\nAttempting to connect to PostgreSQL database...")
    try:
        # Connect to DB
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASS,
            dbname=DB_NAME
        )
        conn.autocommit = True
        cur = conn.cursor()
        
        # Load and execute schema
        print("Executing schema.sql...")
        with open("database/schema.sql", "r", encoding="utf-8") as schema_file:
            cur.execute(schema_file.read())
            
        # Copy tables
        print("Bulk uploading data using COPY command...")
        tables = [
            ("energy_consumption", "data/energy_consumption.csv", "(timestamp, region, consumption_mw)"),
            ("weather_data", "data/weather_data.csv", "(timestamp, region, temperature_c)"),
            ("energy_source_mix", "data/energy_source_mix.csv", "(timestamp, region, renewable_pct, non_renewable_pct)")
        ]
        
        for table_name, csv_path, columns in tables:
            print(f"Truncating and loading table: {table_name}...")
            cur.execute(f"TRUNCATE TABLE {table_name} CASCADE;")
            
            with open(csv_path, "r", encoding="utf-8") as f:
                # Use copy_expert for highly efficient bulk loading
                sql = f"COPY {table_name} {columns} FROM STDIN WITH CSV HEADER"
                cur.copy_expert(sql, f)
                
        # Count records to verify
        for table_name, _, _ in tables:
            cur.execute(f"SELECT COUNT(*) FROM {table_name};")
            count = cur.fetchone()[0]
            print(f"Table '{table_name}' loaded successfully with {count} records.")
            
        cur.close()
        conn.close()
        print("PostgreSQL import completed successfully!")
    except Exception as e:
        print(f"[ERROR] Database import failed: {e}")
        print("Please check your PostgreSQL credentials and make sure the target database exists.")

if __name__ == "__main__":
    generate_datasets()
    import_to_postgres()
