import os
import sys
from datetime import datetime

# Configuration for Database
DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASS = os.environ.get("DB_PASS", "postgres")
DB_NAME = os.environ.get("DB_NAME", "postgres")

def format_table(headers, rows):
    if not rows:
        return "No rows returned."
    
    # Convert all cells to strings
    string_rows = [[str(cell) if cell is not None else "NULL" for cell in row] for row in rows]
    
    # Calculate column widths
    widths = [len(h) for h in headers]
    for row in string_rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
            
    # Format line separator
    separator = "+" + "+".join(["-" * (w + 2) for w in widths]) + "+"
    
    # Build table lines
    lines = [separator]
    
    # Header line
    header_line = "|" + "|".join([f" {h:<{widths[i]}} " for i, h in enumerate(headers)]) + "|"
    lines.append(header_line)
    lines.append(separator)
    
    # Row lines
    for row in string_rows:
        row_line = "|" + "|".join([f" {cell:<{widths[i]}} " for i, cell in enumerate(row)]) + "|"
        lines.append(row_line)
        
    lines.append(separator)
    return "\n".join(lines)

def run_analytics():
    try:
        import psycopg2
    except ImportError:
        print("[ERROR]: 'psycopg2' not installed. Cannot run queries directly.")
        print("Please install it using: pip install psycopg2-binary")
        sys.exit(1)

    print("Connecting to PostgreSQL database to run analysis...")
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASS,
            dbname=DB_NAME
        )
        cur = conn.cursor()
    except Exception as e:
        print(f"[ERROR] Database connection failed: {e}")
        sys.exit(1)

    # Read queries.sql
    try:
        with open("database/queries.sql", "r", encoding="utf-8") as f:
            full_sql = f.read()
    except Exception as e:
        print(f"[ERROR] Could not read queries.sql: {e}")
        sys.exit(1)

    # We split queries by headers and clean them up
    query_blocks = []
    
    parts = full_sql.split("-- ============================================================================")
    
    # parts[0] is the file description header
    # parts[1] is Query 1 Header, parts[2] is Query 1 SQL, and so on...
    for idx in range(1, len(parts), 2):
        if idx + 1 < len(parts):
            header = parts[idx].strip()
            sql = parts[idx + 1].strip()
            
            # Extract the first line of the header as the title
            header_lines = [line.strip().replace("--", "").strip() for line in header.splitlines() if line.strip()]
            title = header_lines[0] if header_lines else f"Query {(idx + 1) // 2}"
            
            # Clean up SQL statement
            if sql.endswith(";"):
                sql = sql[:-1].strip()
                
            if sql:
                query_blocks.append((title, sql))

    # Create reports folder
    os.makedirs("reports", exist_ok=True)
    report_path = "reports/query_results.txt"
    
    with open(report_path, "w", encoding="utf-8") as rep:
        rep.write("========================================================================\n")
        rep.write("                ENERGY GRID TIME-SERIES ANALYSIS REPORT                 \n")
        rep.write(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        rep.write("========================================================================\n\n")
        
        for idx, (title, sql) in enumerate(query_blocks, 1):
            print(f"Executing: {title}...")
            rep.write(f"--- Query {idx}: {title} ---\n")
            rep.write(f"SQL Source:\n{sql}\n\n")
            rep.write("Results:\n")
            
            try:
                cur.execute(sql)
                # Fetch headers
                headers = [desc[0] for desc in cur.description]
                rows = cur.fetchall()
                
                table_str = format_table(headers, rows)
                rep.write(table_str)
                rep.write("\n\n")
                print(f"Query {idx} completed. Rows fetched: {len(rows)}")
            except Exception as e:
                rep.write(f"ERROR executing query: {e}\n\n")
                print(f"[ERROR] Query {idx} failed: {e}")
                # Reset transaction state
                conn.rollback()
                
    cur.close()
    conn.close()
    print(f"\nAll queries run successfully. Report saved to: {report_path}")

if __name__ == "__main__":
    run_analytics()
