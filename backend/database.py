import os
import re
import logging
from typing import Dict, Any, List, Optional
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import MongoClient
from bson import ObjectId

# Log configurations
logger = logging.getLogger(__name__)

# MongoDB Connection Configurations
MONGO_URI = os.getenv("MONGO_URI", "mongodb+srv://ipopistorage_db_user:X%40j%409zxZ5EPUVb2@cluster0.bnjesw6.mongodb.net/?appName=Cluster0")
MONGO_DB_NAME = os.getenv("MONGO_DB", "ai_image_gen")

# Connection Pools
async_mongo_client = AsyncIOMotorClient(MONGO_URI, serverSelectionTimeoutMS=5000)
db = async_mongo_client[MONGO_DB_NAME]

sync_mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
sync_db = sync_mongo_client[MONGO_DB_NAME]

ASYNC_MODE = True

# ----------------------------------------------------
# PURE PYTHON DATA MODELS
# ----------------------------------------------------

class Brand:
    def __init__(self, **kwargs):
        self._id = None
        self.id = None
        self.name = ""
        self.code_prefix = ""
        self.logo_url = None
        self.logo_config = None
        for k, v in kwargs.items():
            setattr(self, k, v)

class Dealership:
    def __init__(self, **kwargs):
        self._id = None
        self.id = None
        self.brand_id = None
        self.name = ""
        self.code = ""
        self.contact_email = None
        self.phone = None
        self.address = None
        self.website = None
        self.location = None
        self.region = ""
        self.powertrains = []
        self.active_models = []
        self.model_colors = {}
        self.status = "active"
        self.footer_url = None
        for k, v in kwargs.items():
            setattr(self, k, v)

class Template:
    def __init__(self, **kwargs):
        self._id = None
        self.id = None
        self.name = ""
        self.dealership_code = ""
        self.template_url_light = None
        self.template_url_dark = None
        self.status = "active"
        self.layout_metadata = None
        self.safe_zone_bbox = None
        self.aspect_ratio = "4:5"
        self.canvas_width = None
        self.canvas_height = None
        self.hero_x = None
        self.hero_y = None
        self.hero_width = None
        self.hero_height = None
        self.headline_x = None
        self.headline_y = None
        self.headline_width = None
        self.headline_height = None
        self.subheadline_x = None
        self.subheadline_y = None
        self.logo_x = None
        self.logo_y = None
        self.logo_width = None
        self.logo_height = None
        self.offer_x = None
        self.offer_y = None
        self.offer_width = None
        self.offer_height = None
        self.footer_x = None
        self.footer_y = None
        self.footer_width = None
        self.footer_height = None
        self.overlay_png = None
        for k, v in kwargs.items():
            setattr(self, k, v)

class Task:
    def __init__(self, **kwargs):
        self._id = None
        self.id = None
        self.task_id = None
        self.campaign_id = ""
        self.client_id = ""
        self.month = ""
        self.festival_name = ""
        self.final_prompt = ""
        self.negative_prompt = None
        self.model = "Vehicle"
        self.status = "Pending"
        self.result_url = ""
        self.seed = None
        self.brand_id = None
        self.dealer_id = None
        self.vehicle_id = None
        self.template_id = None
        self.event_id = None
        self.content_type_id = None
        self.aspect_ratio = None
        self.headline = None
        self.subheadline = None
        self.offer_text = None
        for k, v in kwargs.items():
            setattr(self, k, v)
        # Backwards compatibility mappings
        if self._id and not self.task_id:
            self.task_id = str(self._id)
        elif self.task_id and not self._id:
            self._id = self.task_id
            self.id = self.task_id

class Festival:
    def __init__(self, **kwargs):
        self._id = None
        self.id = None
        self.name = ""
        self.month = ""
        self.day = 0
        self.applicable_regions = []
        self.scale = ""
        self.prompt_concepts = {}
        self.status = "active"
        self.event_category = "festival"
        self.allow_commercial_offers = True
        self.event_name = ""
        self.slug = ""
        self.year = 2026
        for k, v in kwargs.items():
            setattr(self, k, v)
        if self.name and not self.event_name:
            self.event_name = self.name
        elif self.event_name and not self.name:
            self.name = self.event_name

class Vehicle:
    def __init__(self, **kwargs):
        self._id = None
        self.id = None
        self.make = ""
        self.model = ""
        for k, v in kwargs.items():
            setattr(self, k, v)

# ----------------------------------------------------
# MONGODB SERIALIZATION HELPERS
# ----------------------------------------------------

def serialize_doc(doc: Any) -> Any:
    if doc is None:
        return None
    if isinstance(doc, list):
        return [serialize_doc(d) for d in doc]
    if isinstance(doc, dict):
        serialized = {}
        for k, v in doc.items():
            if k == "_id":
                serialized["_id"] = str(v)
                serialized["id"] = str(v)
            elif isinstance(v, ObjectId):
                serialized[k] = str(v)
            else:
                serialized[k] = serialize_doc(v)
        return serialized
    if isinstance(doc, ObjectId):
        return str(doc)
    return doc

def doc_to_model(doc: dict, cls) -> Optional[Any]:
    if not doc:
        return None
    d = doc.copy()
    if "_id" in d:
        d["id"] = str(d["_id"])
        d["_id"] = str(d["_id"])
    return cls(**d)

def model_to_doc(obj: Any) -> dict:
    if not obj:
        return {}
    doc = {}
    for k, v in obj.__dict__.items():
        if k in ("id", "task_id"):
            continue
        doc[k] = v
    if "_id" in doc and doc["_id"] is not None:
        try:
            doc["_id"] = ObjectId(doc["_id"])
        except Exception:
            pass
    return doc

def get_id_filter(id_val: Any) -> Any:
    if id_val is None:
        return None
    if isinstance(id_val, (int, float)):
        return id_val
    if isinstance(id_val, str):
        if id_val.isdigit():
            return int(id_val)
        try:
            return ObjectId(id_val)
        except Exception:
            return id_val
    return id_val

# ----------------------------------------------------
# DATABASE NATIVE UTILITIES
# ----------------------------------------------------

async def init_db() -> None:
    """Configures database collections and indices in MongoDB."""
    logger.info("Initializing MongoDB indexes...")
    try:
        await db.dealerships.create_index("code", unique=True)
        await db.brands.create_index("code_prefix", unique=True)
        await db.tasks.create_index("campaign_id")
        await db.calendar_events.create_index("slug", unique=True)
        logger.info("MongoDB indexes configured successfully.")
    except Exception as idx_err:
        logger.error(f"Failed to configure MongoDB indexes: {idx_err}")

async def get_client_profile(client_id: str) -> Optional[Dealership]:
    """Retrieve Dealership profile matching ID or Code prefix."""
    try:
        doc = await db.dealerships.find_one({"_id": get_id_filter(client_id)})
    except Exception:
        doc = None
    if not doc:
        try:
            # Query case-insensitive code prefix
            doc = await db.dealerships.find_one({"code": {"$regex": f"^{re.escape(client_id)}$", "$options": "i"}})
        except Exception:
            doc = None
    return doc_to_model(doc, Dealership) if doc else None

async def get_all_festivals() -> List[Festival]:
    """Retrieve list of festivals sorted chronologically by Month/Day."""
    cursor = db.festivals.find({})
    docs = await cursor.to_list(length=1000)
    festivals = [doc_to_model(d, Festival) for d in docs]
    month_order = {
        "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
        "July": 7, "August": 8, "September": 9, "October": 10, "November": 11, "December": 12
    }
    return sorted(festivals, key=lambda f: (month_order.get(getattr(f, "month", "January"), 13), getattr(f, "day", 1)))

async def get_all_clients() -> List[Dealership]:
    """Retrieve all dealerships from database."""
    cursor = db.dealerships.find({})
    docs = await cursor.to_list(length=1000)
    return [doc_to_model(d, Dealership) for d in docs]

async def get_campaign_tasks(campaign_id: str) -> List[Task]:
    """Retrieve campaign generation tasks by campaign ID."""
    cursor = db.tasks.find({"campaign_id": campaign_id})
    docs = await cursor.to_list(length=1000)
    return [doc_to_model(d, Task) for d in docs]

async def save_tasks_to_db(tasks: List[Task]) -> None:
    """Upsert generation tasks inside Tasks collection."""
    for t in tasks:
        doc = model_to_doc(t)
        if "_id" in doc and doc["_id"] is not None:
            await db.tasks.replace_one({"_id": doc["_id"]}, doc, upsert=True)
        else:
            res = await db.tasks.insert_one(doc)
            t._id = str(res.inserted_id)
            t.id = str(res.inserted_id)
            t.task_id = str(res.inserted_id)

def create_dummy_car_assets() -> None:
    import base64
    base_dir = os.path.join(os.path.dirname(__file__), "assets", "cars")
    dummy_png_b64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
    dummy_png_data = base64.b64decode(dummy_png_b64)
    assets_to_create = [
        ("tata", "nexon", ["red.png", "white.png"]),
        ("tata", "curvv", ["blue.png", "white.png"]),
        ("tata", "altroz", ["white.png"]),
        ("toyota", "fortuner", ["black.png"]),
        ("toyota", "innova", ["bronze.png"]),
        ("toyota", "hyryder", ["blue.png"]),
        ("ford", "endeavour", ["silver.png"]),
        ("ford", "mustang", ["red.png"])
    ]
    for brand, model, files in assets_to_create:
        model_dir = os.path.join(base_dir, brand, model)
        os.makedirs(model_dir, exist_ok=True)
        for filename in files:
            filepath = os.path.join(model_dir, filename)
            if not os.path.exists(filepath):
                try:
                    with open(filepath, "wb") as f:
                        f.write(dummy_png_data)
                except Exception:
                    pass

async def seed_database() -> None:
    create_dummy_car_assets()
