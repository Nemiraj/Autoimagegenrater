import os
import sys
import logging
from sqlalchemy import create_engine, text
import pymongo
from dotenv import load_dotenv

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Load env variables from backend/.env
script_dir = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(script_dir, ".env"))

# MySQL Connection Details
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "ai_image_gen")
MYSQL_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# MongoDB Connection Details
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB_NAME = os.getenv("MONGO_DB", "ai_image_gen")

TABLES_TO_MIGRATE = [
    {"table": "brands", "pk": "id"},
    {"table": "dealerships", "pk": "id"},
    {"table": "festivals", "pk": "id"},
    {"table": "calendar_events", "pk": "id"},
    {"table": "content_types", "pk": "id"},
    {"table": "calendar_event_contents", "pk": "id"},
    {"table": "tasks", "pk": "task_id"},
    {"table": "vehicles", "pk": "id"},
    {"table": "templates", "pk": "id"}
]

def migrate():
    logger.info("Starting MySQL to MongoDB data migration...")
    
    # 1. Connect to MySQL
    try:
        mysql_engine = create_engine(MYSQL_URL)
        mysql_conn = mysql_engine.connect()
        logger.info("Successfully connected to MySQL.")
    except Exception as e:
        logger.error(f"Failed to connect to MySQL database: {e}")
        return False

    # 2. Connect to MongoDB
    try:
        mongo_client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        # Ping check
        mongo_client.admin.command('ping')
        mongo_db = mongo_client[MONGO_DB_NAME]
        logger.info(f"Successfully connected to MongoDB database: {MONGO_DB_NAME}")
    except Exception as e:
        logger.error(f"Failed to connect to MongoDB server: {e}")
        logger.warning("Please ensure MongoDB is running and MONGO_URI is set correctly in your .env file.")
        mysql_conn.close()
        return False

    # 3. Perform Migration table-by-table
    try:
        for t_info in TABLES_TO_MIGRATE:
            table_name = t_info["table"]
            pk = t_info["pk"]
            logger.info(f"Migrating table '{table_name}'...")
            
            # Fetch all rows from MySQL
            try:
                res = mysql_conn.execute(text(f"SELECT * FROM `{table_name}`"))
                columns = res.keys()
                rows = res.fetchall()
            except Exception as select_err:
                logger.warning(f"Could not read table '{table_name}' from MySQL: {select_err}. Skipping.")
                continue
                
            logger.info(f"Found {len(rows)} rows to migrate in '{table_name}'.")
            
            if not rows:
                continue
                
            # Clear target MongoDB collection
            collection = mongo_db[table_name]
            collection.delete_many({})
            
            # Convert row tuples to dicts and map PK to _id
            documents = []
            for r in rows:
                doc = dict(zip(columns, r))
                
                # Check for columns that are stored as strings but represent JSON in MySQL
                # E.g. prompt_concepts, model_colors, active_models, powertrains
                for col in ["prompt_concepts", "model_colors", "active_models", "powertrains", "layout_metadata", "safe_zone_bbox", "logo_config"]:
                    if col in doc and doc[col] is not None:
                        # If it is a string representing JSON, parse it so it is stored natively in Mongo
                        if isinstance(doc[col], str):
                            import json
                            try:
                                doc[col] = json.loads(doc[col])
                            except Exception:
                                pass
                                
                # Map primary key to _id
                if pk in doc and doc[pk] is not None:
                    doc["_id"] = doc.pop(pk)
                    
                documents.append(doc)
                
            # Bulk insert into MongoDB
            if documents:
                collection.insert_many(documents)
                logger.info(f"Successfully migrated {len(documents)} documents to MongoDB collection '{table_name}'.")
                
        logger.info("Migration completed successfully!")
        return True
    except Exception as e:
        logger.error(f"An error occurred during migration: {e}")
        return False
    finally:
        mysql_conn.close()

if __name__ == "__main__":
    # If run directly, execute migration
    success = migrate()
    sys.exit(0 if success else 1)
