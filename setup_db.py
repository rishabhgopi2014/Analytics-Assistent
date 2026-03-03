import os
import psycopg
import logging
from pathlib import Path
from dotenv import load_dotenv

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("db_setup")

def setup_database():
    # Load .env
    env_path = Path(__file__).resolve().parent / ".env"
    load_dotenv(env_path)

    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5432")
    db_name = os.getenv("POSTGRES_DB", "banking_analytics")
    user = os.getenv("POSTGRES_USER", "postgres")
    password = os.getenv("POSTGRES_PASSWORD", "postgres")

    # Try to connect to 'postgres' database first to create the target DB
    logger.info(f"Attempting to connect to PostgreSQL at {host}:{port} as user '{user}'...")
    
    conn = None
    try:
        # Try with password from .env first
        passwords_to_try = [password, "postgres", "admin", "root", "password", "Admin@123", "admin123", "postgres123"]
        users_to_try = [user, "postgres", "admin"]
        
        for u in users_to_try:
            for p in passwords_to_try:
                try:
                    logger.info(f"Trying user='{u}' password='{p}'...")
                    conn = psycopg.connect(
                        host=host, port=port, user=u, password=p, dbname="postgres",
                        autocommit=True
                    )
                    user, password = u, p
                    logger.info(f"Success! Found credentials: user='{u}' password='{p}'")
                    break
                except Exception:
                    continue
            if conn: break

        # If still no connection, try no password
        if not conn:
            try:
                logger.info("Trying connection with no password...")
                conn = psycopg.connect(
                    host=host, port=port, user="postgres", dbname="postgres",
                    autocommit=True
                )
                user, password = "postgres", ""
            except Exception as e:
                logger.error(f"Failed to connect to PostgreSQL with all common defaults.")
                logger.info("Please ensure PostgreSQL is running and you have updated .env with correct credentials.")
                return False

        logger.info(f"Connected to PostgreSQL as '{user}'.")

        # Create database if it doesn't exist
        with conn.cursor() as cur:
            cur.execute(f"SELECT 1 FROM pg_database WHERE datname = '{db_name}'")
            if not cur.fetchone():
                logger.info(f"Creating database '{db_name}'...")
                cur.execute(f"CREATE DATABASE {db_name}")
            else:
                logger.info(f"Database '{db_name}' already exists.")

        conn.close()

        # Connect to the target database and run schema
        logger.info(f"Connecting to '{db_name}' to initialize schema...")
        conn = psycopg.connect(
            host=host, port=port, user=user, password=password, dbname=db_name,
            autocommit=True
        )

        schema_path = Path(__file__).resolve().parent / "database" / "schema.sql"
        if schema_path.exists():
            logger.info(f"Running schema from {schema_path}...")
            schema_sql = schema_path.read_text()
            with conn.cursor() as cur:
                cur.execute(schema_sql)
            logger.info("Database schema initialized successfully with seed data.")
        else:
            logger.warning("schema.sql not found at database/schema.sql")

        # Update .env accordingly
        _update_env(user, password, db_name)
        
        logger.info("Database setup complete!")
        return True

    except Exception as e:
        logger.error(f"Error during database setup: {e}")
        return False
    finally:
        if conn:
            conn.close()

def _update_env(user, password, dbname):
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return
        
    lines = env_path.read_text().splitlines()
    new_lines = []
    
    updates = {
        "POSTGRES_USER": user,
        "POSTGRES_PASSWORD": password,
        "POSTGRES_DB": dbname
    }
    
    for line in lines:
        updated = False
        for key, val in updates.items():
            if line.startswith(f"{key}="):
                new_lines.append(f"{key}={val}")
                updated = True
                break
        if not updated:
            new_lines.append(line)
            
    env_path.write_text("\n".join(new_lines))
    logger.info("Updated .env with working credentials.")

if __name__ == "__main__":
    setup_database()
