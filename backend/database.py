import os
import logging
import anyio
from typing import Dict, Any, List, Optional
from sqlalchemy import create_engine, Column, String, Integer, Text, JSON, ForeignKey, DateTime, func, Boolean
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.future import select

# Log configurations
logger = logging.getLogger(__name__)

# Database credentials resolved via environment variables
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_NAME = os.getenv("DB_NAME", "ai_image_gen")

# Connection strings
DATABASE_SYNC_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}/{DB_NAME}"
DATABASE_ASYNC_URL = f"mysql+aiomysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}/{DB_NAME}"

# SQLAlchemy Sync Engine (always available for Celery / thread workers and fallback)
sync_engine = create_engine(DATABASE_SYNC_URL, pool_pre_ping=True)
sync_session = sessionmaker(bind=sync_engine, expire_on_commit=False)

# Check if aiomysql is available for async mode
try:
    import aiomysql
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
    async_engine = create_async_engine(DATABASE_ASYNC_URL, echo=False, pool_pre_ping=True)
    async_session = sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)
    ASYNC_MODE = True
    logger.info("Database: Running in ASYNC mode using aiomysql driver.")
except ImportError:
    async_engine = None
    async_session = None
    ASYNC_MODE = False
    logger.warning("Database: aiomysql driver not found. Running in HYBRID mode with pymysql driver in background threads.")

Base = declarative_base()

# ----------------------------------------------------
# DATABASE MODELS
# ----------------------------------------------------

class CalendarEvent(Base):
    """SQLAlchemy model representing database-driven content calendar events."""
    __tablename__ = 'calendar_events'
    id = Column(Integer, primary_key=True, autoincrement=True)
    event_name = Column(String(255), nullable=False)
    slug = Column(String(100), nullable=False, unique=True)
    event_date = Column(DateTime, nullable=True)
    month = Column(String(20), nullable=False)
    year = Column(Integer, nullable=False)
    event_category = Column(String(50), nullable=False, default='festival')
    priority = Column(String(20), nullable=False, default='medium')
    status = Column(String(50), nullable=False, default='active')
    prompt_concepts = Column(JSON, nullable=True)
    background_style = Column(String(255), nullable=True)
    cta_text = Column(String(255), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class ContentType(Base):
    """SQLAlchemy model representing content types like Sales Poster, Wishes, etc."""
    __tablename__ = 'content_types'
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)

class CalendarEventContent(Base):
    """SQLAlchemy model representing the counts of content types per calendar event."""
    __tablename__ = 'calendar_event_contents'
    id = Column(Integer, primary_key=True, autoincrement=True)
    event_id = Column(Integer, ForeignKey('calendar_events.id', ondelete='CASCADE'), nullable=False)
    content_type_id = Column(Integer, ForeignKey('content_types.id', ondelete='CASCADE'), nullable=False)
    image_count = Column(Integer, nullable=False, default=1)
    status = Column(String(50), nullable=False, default='active')
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class Festival(Base):
    """SQLAlchemy model representing regional or national holidays calendar."""
    __tablename__ = 'festivals'
    id = Column(String(100), primary_key=True)
    name = Column(String(255), nullable=False)
    month = Column(String(20), nullable=False)
    day = Column(Integer, nullable=False)
    applicable_regions = Column(JSON, nullable=False)  # e.g., ["National"] or ["South"]
    scale = Column(String(20), nullable=False)  # e.g., minor_2_pack or major_5_pack
    prompt_concepts = Column(JSON, nullable=False)  # JSON list of 5 string prompt templates
    status = Column(String(50), nullable=False, default='active')
    event_category = Column(String(50), nullable=False, default='festival')
    allow_commercial_offers = Column(Boolean, nullable=False, default=True)

class Vehicle(Base):
    """SQLAlchemy model representing vehicles (minimal mapping to satisfy FK reference)."""
    __tablename__ = 'vehicles'
    id = Column(Integer, primary_key=True)

class Task(Base):
    """SQLAlchemy model representing ControlNet image tasks generation log."""
    __tablename__ = 'tasks'
    task_id = Column(String(50), primary_key=True)
    campaign_id = Column(String(50), nullable=False)
    client_id = Column(String(50), nullable=False)
    month = Column(String(50), nullable=False)
    festival_name = Column(String(255), nullable=False)
    final_prompt = Column(Text, nullable=False)
    negative_prompt = Column(Text, nullable=True)
    model = Column(String(100), nullable=False, default="Vehicle")
    status = Column(String(50), default="Pending")  # Pending, Processing, Completed, Failed
    result_url = Column(Text, default="")
    seed = Column(Integer, nullable=True)
    brand_id = Column(Integer, ForeignKey('brands.id'), nullable=True)
    dealer_id = Column(Integer, ForeignKey('dealerships.id'), nullable=True)
    vehicle_id = Column(Integer, ForeignKey('vehicles.id'), nullable=True)
    template_id = Column(Integer, ForeignKey('templates.id'), nullable=True)
    event_id = Column(Integer, ForeignKey('calendar_events.id'), nullable=True)
    content_type_id = Column(Integer, ForeignKey('content_types.id'), nullable=True)
    aspect_ratio = Column(String(20), nullable=True)

class Brand(Base):
    """SQLAlchemy model representing brands."""
    __tablename__ = 'brands'
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    code_prefix = Column(String(10), nullable=False, unique=True)
    logo_url = Column(String(255), nullable=True)
    logo_config = Column(JSON, nullable=True)

class Dealership(Base):
    """SQLAlchemy model representing dealerships (which serve as client profiles)."""
    __tablename__ = 'dealerships'
    id = Column(Integer, primary_key=True, autoincrement=True)
    brand_id = Column(Integer, ForeignKey('brands.id', ondelete='CASCADE'), nullable=False)
    name = Column(String(255), nullable=False)
    code = Column(String(50), nullable=False, unique=True)
    contact_email = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    address = Column(Text, nullable=True)
    website = Column(String(255), nullable=True)
    location = Column(String(100), nullable=True)
    region = Column(String(50), nullable=False)
    powertrains = Column(JSON, nullable=False)
    active_models = Column(JSON, nullable=False)
    model_colors = Column(JSON, nullable=False)
    status = Column(String(50), default="active")
    footer_url = Column(String(255), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class Template(Base):
    """SQLAlchemy model representing dealership templates."""
    __tablename__ = 'templates'
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    dealership_code = Column(String(255), nullable=False)
    template_url_light = Column(String(255), nullable=True)
    template_url_dark = Column(String(255), nullable=True)
    status = Column(String(20), default="active")
    layout_metadata = Column(JSON, nullable=True)  # JSON defining safe_zones and negative space limits
    safe_zone_bbox = Column(JSON, nullable=True)  # JSON defining transparent window box for AI image
    aspect_ratio = Column(String(20), nullable=False, default="4:5")  # e.g., "1:1", "4:5", "16:9"
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

# ----------------------------------------------------
# DATABASE UTILITIES & FETCH ACTIONS (HYBRID RESILIENT)
# ----------------------------------------------------

async def init_db() -> None:
    """Creates database tables asynchronously if driver exists, else falls back to sync connection. Drops tables on schema mismatch."""
    logger.info("Initializing MySQL database tables...")
    from sqlalchemy import text
    
    # 1. Run safe schema migrations prior to mapping
    if ASYNC_MODE:
        async with async_engine.begin() as conn:
            # Check and migrate festivals table
            try:
                await conn.execute(text("SELECT event_category FROM festivals LIMIT 1"))
            except Exception:
                logger.info("Migrating festivals table: adding columns...")
                try:
                    await conn.execute(text("ALTER TABLE festivals ADD COLUMN event_category VARCHAR(50) NOT NULL DEFAULT 'festival'"))
                    await conn.execute(text("ALTER TABLE festivals ADD COLUMN allow_commercial_offers BOOLEAN NOT NULL DEFAULT TRUE"))
                    await conn.execute(text(
                        "UPDATE festivals SET event_category = 'observance_day', allow_commercial_offers = FALSE "
                        "WHERE id IN ('fathers-day', 'world-cancer-day', 'national-pizza-day', 'pizza-day', 'yoga-day')"
                    ))
                    logger.info("Festivals table migrated successfully.")
                except Exception as ex:
                    logger.error(f"Migration for festivals table failed: {ex}")
            
            # Check and migrate tasks table
            try:
                await conn.execute(text("SELECT negative_prompt FROM tasks LIMIT 1"))
            except Exception:
                logger.info("Migrating tasks table: adding negative_prompt...")
                try:
                    await conn.execute(text("ALTER TABLE tasks ADD COLUMN negative_prompt TEXT NULL"))
                    logger.info("Tasks table migrated successfully.")
                except Exception as ex:
                    logger.error(f"Migration for tasks table failed: {ex}")

            # Check and migrate tasks table for seed column
            try:
                await conn.execute(text("SELECT seed FROM tasks LIMIT 1"))
            except Exception:
                logger.info("Migrating tasks table: adding seed...")
                try:
                    await conn.execute(text("ALTER TABLE tasks ADD COLUMN seed INT NULL"))
                    logger.info("Tasks table seed column migrated successfully.")
                except Exception as ex:
                    logger.error(f"Migration for tasks table seed column failed: {ex}")

            # Check and migrate tasks table for campaign integration columns
            try:
                await conn.execute(text("SELECT brand_id FROM tasks LIMIT 1"))
            except Exception:
                logger.info("Migrating tasks table: adding campaign integration columns...")
                for col, col_type in [
                    ("brand_id", "INT NULL"),
                    ("dealer_id", "INT NULL"),
                    ("vehicle_id", "INT NULL"),
                    ("template_id", "INT NULL"),
                    ("event_id", "INT NULL"),
                    ("content_type_id", "INT NULL"),
                    ("aspect_ratio", "VARCHAR(20) NULL")
                ]:
                    try:
                        await conn.execute(text(f"ALTER TABLE tasks ADD COLUMN {col} {col_type}"))
                        logger.info(f"Added column {col} to tasks table.")
                    except Exception as ex:
                        logger.error(f"Failed to add column {col} to tasks table: {ex}")

            # Split combined Father's Day & Yoga Day festival if present
            try:
                await conn.execute(text(
                    "UPDATE festivals SET "
                    "  name = 'Father\\'s Day', "
                    "  prompt_concepts = '[\"A glossy {color_name} {brand_name} {model_name} parked inside a premium modern dealership showroom decorated for Father\\'s Day showcasing a family father-son bonding photo, warm inviting lights, realistic reflections.\", \"A happy family celebrating Father\\'s Day standing proudly next to their new {color_name} {brand_name} {model_name} in a beautiful driveway, warm festive atmosphere.\", \"Macro detail close-up shot of the pristine body lines and headlight of a {color_name} {brand_name} {model_name}, reflecting elements of Father\\'s Day gifts and cards in the high-gloss paint, shallow depth of field.\", \"Dynamic action shot of a {color_name} {brand_name} {model_name} driving on a scenic highway on Father\\'s Day, motion blur.\", \"An abstract artistic advertising poster layout celebrating Father\\'s Day featuring a {color_name} {brand_name} {model_name} silhouette with elegant light streaks.\"]' "
                    "WHERE id = 'fathers-day' AND name LIKE '%Yoga%'"
                ))
                await conn.execute(text(
                    "INSERT IGNORE INTO festivals (id, name, month, day, applicable_regions, scale, prompt_concepts, status, event_category, allow_commercial_offers) "
                    "VALUES ("
                    "  'yoga-day', "
                    "  'International Yoga Day', "
                    "  'June', "
                    "  21, "
                    "  '[\"National\"]', "
                    "  'minor_2_pack', "
                    "  '[\"A glossy {color_name} {brand_name} {model_name} parked inside a premium modern dealership showroom decorated for International Yoga Day showcasing serene yoga studio elements, warm inviting lights, realistic reflections.\", \"A happy family celebrating International Yoga Day standing proudly next to their new {color_name} {brand_name} {model_name} in a beautiful driveway decorated with serene lotus elements, warm festive atmosphere.\", \"Macro detail close-up shot of the pristine body lines and headlight of a {color_name} {brand_name} {model_name}, reflecting elements of a person meditating in lotus pose at sunrise, serene mountain backdrop in the high-gloss paint, shallow depth of field.\", \"Dynamic action shot of a {color_name} {brand_name} {model_name} driving on a scenic highway during International Yoga Day, motion blur.\", \"An abstract artistic advertising poster layout featuring a {color_name} {brand_name} {model_name} silhouette with elegant light streaks, floating petals, and elements of a person meditating in a minimalist design.\"]', "
                    "  'active', "
                    "  'observance_day', "
                    "  0"
                    ")"
                ))
                logger.info("Successfully updated combined Father's Day & Yoga Day database rows.")
            except Exception as ex:
                logger.error(f"Failed to split Father's Day / Yoga Day rows in MySQL: {ex}")

            # Check and migrate templates table
            try:
                await conn.execute(text("SELECT layout_metadata FROM templates LIMIT 1"))
            except Exception:
                logger.info("Migrating templates table: adding layout_metadata JSON column...")
                try:
                    await conn.execute(text("ALTER TABLE templates ADD COLUMN layout_metadata JSON NULL"))
                    logger.info("Templates table migrated successfully.")
                except Exception as ex:
                    logger.error(f"Migration for templates table failed: {ex}")

            # Check and migrate templates table for light/dark variant columns (Async)
            try:
                await conn.execute(text("SELECT template_url_light FROM templates LIMIT 1"))
            except Exception:
                logger.info("Migrating templates table: replacing image_file_path with template_url_light and template_url_dark...")
                try:
                    await conn.execute(text("ALTER TABLE templates ADD COLUMN template_url_light VARCHAR(255) NULL"))
                    await conn.execute(text("ALTER TABLE templates ADD COLUMN template_url_dark VARCHAR(255) NULL"))
                    # Copy data
                    try:
                        await conn.execute(text("UPDATE templates SET template_url_light = image_file_path, template_url_dark = image_file_path"))
                    except Exception as copy_err:
                        logger.warning(f"Could not copy image_file_path values in async migration: {copy_err}")
                    # Drop old column
                    try:
                        await conn.execute(text("ALTER TABLE templates DROP COLUMN image_file_path"))
                    except Exception as drop_err:
                        logger.warning(f"Could not drop image_file_path column in async migration: {drop_err}")
                    logger.info("Templates table light/dark columns async migration completed successfully.")
                except Exception as ex:
                    logger.error(f"Migration for templates table light/dark columns failed: {ex}")

            # Check and migrate templates table for safe_zone_bbox column (Async)
            try:
                await conn.execute(text("SELECT safe_zone_bbox FROM templates LIMIT 1"))
            except Exception:
                logger.info("Migrating templates table: adding safe_zone_bbox column...")
                try:
                    await conn.execute(text("ALTER TABLE templates ADD COLUMN safe_zone_bbox JSON NULL"))
                    logger.info("Templates table safe_zone_bbox async migration completed successfully.")
                except Exception as ex:
                    logger.error(f"Migration for templates table safe_zone_bbox failed: {ex}")

            # Check and migrate templates table for aspect_ratio column (Async)
            try:
                await conn.execute(text("SELECT aspect_ratio FROM templates LIMIT 1"))
            except Exception:
                logger.info("Migrating templates table: adding aspect_ratio column...")
                try:
                    await conn.execute(text("ALTER TABLE templates ADD COLUMN aspect_ratio VARCHAR(20) NOT NULL DEFAULT '4:5'"))
                    logger.info("Templates table aspect_ratio async migration completed successfully.")
                except Exception as ex:
                    logger.error(f"Migration for templates table aspect_ratio failed: {ex}")

            # Check and migrate brands table for logo_config column (Async)
            try:
                await conn.execute(text("SELECT logo_config FROM brands LIMIT 1"))
            except Exception:
                logger.info("Migrating brands table: adding logo_config column...")
                try:
                    await conn.execute(text("ALTER TABLE brands ADD COLUMN logo_config JSON NULL"))
                    logger.info("Brands table logo_config async migration completed successfully.")
                except Exception as ex:
                    logger.error(f"Migration for brands table logo_config failed: {ex}")

            # Check and migrate dealerships table for footer_url column (Async)
            try:
                await conn.execute(text("SELECT footer_url FROM dealerships LIMIT 1"))
            except Exception:
                logger.info("Migrating dealerships table: adding footer_url column...")
                try:
                    await conn.execute(text("ALTER TABLE dealerships ADD COLUMN footer_url VARCHAR(255) NULL"))
                    logger.info("Dealerships table footer_url async migration completed successfully.")
                except Exception as ex:
                    logger.error(f"Migration for dealerships table footer_url failed: {ex}")
    else:
        def sync_migrate():
            with sync_session() as session:
                try:
                    session.execute(text("SELECT event_category FROM festivals LIMIT 1"))
                except Exception:
                    logger.info("Sync Migrating festivals table: adding columns...")
                    try:
                        session.execute(text("ALTER TABLE festivals ADD COLUMN event_category VARCHAR(50) NOT NULL DEFAULT 'festival'"))
                        session.execute(text("ALTER TABLE festivals ADD COLUMN allow_commercial_offers BOOLEAN NOT NULL DEFAULT TRUE"))
                        session.execute(text(
                            "UPDATE festivals SET event_category = 'observance_day', allow_commercial_offers = FALSE "
                            "WHERE id IN ('fathers-day', 'world-cancer-day', 'national-pizza-day', 'pizza-day', 'yoga-day')"
                        ))
                        session.commit()
                        logger.info("Festivals table migrated successfully.")
                    except Exception as ex:
                        logger.error(f"Migration for festivals table failed: {ex}")
                
                try:
                    session.execute(text("SELECT negative_prompt FROM tasks LIMIT 1"))
                except Exception:
                    logger.info("Sync Migrating tasks table: adding negative_prompt...")
                    try:
                        session.execute(text("ALTER TABLE tasks ADD COLUMN negative_prompt TEXT NULL"))
                        session.commit()
                        logger.info("Tasks table migrated successfully.")
                    except Exception as ex:
                        logger.error(f"Migration for tasks table failed: {ex}")

                try:
                    session.execute(text("SELECT seed FROM tasks LIMIT 1"))
                except Exception:
                    session.rollback()
                    logger.info("Sync Migrating tasks table: adding seed...")
                    try:
                        session.execute(text("ALTER TABLE tasks ADD COLUMN seed INT NULL"))
                        session.commit()
                        logger.info("Tasks table seed column sync migration completed successfully.")
                    except Exception as ex:
                        logger.error(f"Sync migration for tasks table seed column failed: {ex}")

                try:
                    session.execute(text("SELECT brand_id FROM tasks LIMIT 1"))
                except Exception:
                    session.rollback()
                    logger.info("Sync Migrating tasks table: adding campaign integration columns...")
                    for col, col_type in [
                        ("brand_id", "INT NULL"),
                        ("dealer_id", "INT NULL"),
                        ("vehicle_id", "INT NULL"),
                        ("template_id", "INT NULL"),
                        ("event_id", "INT NULL"),
                        ("content_type_id", "INT NULL"),
                        ("aspect_ratio", "VARCHAR(20) NULL")
                    ]:
                        try:
                            session.execute(text(f"ALTER TABLE tasks ADD COLUMN {col} {col_type}"))
                            session.commit()
                            logger.info(f"Sync: Added column {col} to tasks table.")
                        except Exception as ex:
                            session.rollback()
                            logger.error(f"Sync: Failed to add column {col} to tasks table: {ex}")

                try:
                    session.execute(text(
                        "UPDATE festivals SET "
                        "  name = 'Father\\'s Day', "
                        "  prompt_concepts = '[\"A glossy {color_name} {brand_name} {model_name} parked inside a premium modern dealership showroom decorated for Father\\'s Day showcasing a family father-son bonding photo, warm inviting lights, realistic reflections.\", \"A happy family celebrating Father\\'s Day standing proudly next to their new {color_name} {brand_name} {model_name} in a beautiful driveway, warm festive atmosphere.\", \"Macro detail close-up shot of the pristine body lines and headlight of a {color_name} {brand_name} {model_name}, reflecting elements of Father\\'s Day gifts and cards in the high-gloss paint, shallow depth of field.\", \"Dynamic action shot of a {color_name} {brand_name} {model_name} driving on a scenic highway on Father\\'s Day, motion blur.\", \"An abstract artistic advertising poster layout celebrating Father\\'s Day featuring a {color_name} {brand_name} {model_name} silhouette with elegant light streaks.\"]' "
                        "WHERE id = 'fathers-day' AND name LIKE '%Yoga%'"
                    ))
                    session.execute(text(
                        "INSERT IGNORE INTO festivals (id, name, month, day, applicable_regions, scale, prompt_concepts, status, event_category, allow_commercial_offers) "
                        "VALUES ("
                        "  'yoga-day', "
                        "  'International Yoga Day', "
                        "  'June', "
                        "  21, "
                        "  '[\"National\"]', "
                        "  'minor_2_pack', "
                        "  '[\"A glossy {color_name} {brand_name} {model_name} parked inside a premium modern dealership showroom decorated for International Yoga Day showcasing serene yoga studio elements, warm inviting lights, realistic reflections.\", \"A happy family celebrating International Yoga Day standing proudly next to their new {color_name} {brand_name} {model_name} in a beautiful driveway decorated with serene lotus elements, warm festive atmosphere.\", \"Macro detail close-up shot of the pristine body lines and headlight of a {color_name} {brand_name} {model_name}, reflecting elements of a person meditating in lotus pose at sunrise, serene mountain backdrop in the high-gloss paint, shallow depth of field.\", \"Dynamic action shot of a {color_name} {brand_name} {model_name} driving on a scenic highway during International Yoga Day, motion blur.\", \"An abstract artistic advertising poster layout featuring a {color_name} {brand_name} {model_name} silhouette with elegant light streaks, floating petals, and elements of a person meditating in a minimalist design.\"]', "
                        "  'active', "
                        "  'observance_day', "
                        "  0"
                        ")"
                    ))
                    session.commit()
                    logger.info("Sync: Successfully split combined Father's Day & Yoga Day database rows.")
                except Exception as ex:
                    session.rollback()
                    logger.error(f"Sync: Failed to split Father's Day / Yoga Day rows in MySQL: {ex}")

                try:
                    session.execute(text("SELECT layout_metadata FROM templates LIMIT 1"))
                except Exception:
                    logger.info("Sync Migrating templates table: adding layout_metadata JSON column...")
                    try:
                        session.execute(text("ALTER TABLE templates ADD COLUMN layout_metadata JSON NULL"))
                        session.commit()
                        logger.info("Templates table migrated successfully.")
                    except Exception as ex:
                        logger.error(f"Migration for templates table failed: {ex}")

                try:
                    session.execute(text("SELECT template_url_light FROM templates LIMIT 1"))
                except Exception:
                    session.rollback()
                    logger.info("Sync Migrating templates table: replacing image_file_path with template_url_light and template_url_dark...")
                    try:
                        session.execute(text("ALTER TABLE templates ADD COLUMN template_url_light VARCHAR(255) NULL"))
                        session.execute(text("ALTER TABLE templates ADD COLUMN template_url_dark VARCHAR(255) NULL"))
                        session.commit()
                        
                        # Copy data
                        try:
                            session.execute(text("UPDATE templates SET template_url_light = image_file_path, template_url_dark = image_file_path"))
                            session.commit()
                        except Exception as copy_err:
                            logger.warning(f"Could not copy image_file_path values in sync migration: {copy_err}")
                            
                        # Drop old column
                        try:
                            session.execute(text("ALTER TABLE templates DROP COLUMN image_file_path"))
                            session.commit()
                        except Exception as drop_err:
                            logger.warning(f"Could not drop image_file_path column in sync migration: {drop_err}")
                        logger.info("Templates table light/dark columns sync migration completed successfully.")
                    except Exception as ex:
                        logger.error(f"Sync migration for templates table light/dark columns failed: {ex}")

                try:
                    session.execute(text("SELECT safe_zone_bbox FROM templates LIMIT 1"))
                except Exception:
                    session.rollback()
                    logger.info("Sync Migrating templates table: adding safe_zone_bbox column...")
                    try:
                        session.execute(text("ALTER TABLE templates ADD COLUMN safe_zone_bbox JSON NULL"))
                        session.commit()
                        logger.info("Templates table safe_zone_bbox sync migration completed successfully.")
                    except Exception as ex:
                        logger.error(f"Sync migration for templates table safe_zone_bbox failed: {ex}")

                try:
                    session.execute(text("SELECT aspect_ratio FROM templates LIMIT 1"))
                except Exception:
                    session.rollback()
                    logger.info("Sync Migrating templates table: adding aspect_ratio column...")
                    try:
                        session.execute(text("ALTER TABLE templates ADD COLUMN aspect_ratio VARCHAR(20) NOT NULL DEFAULT '4:5'"))
                        session.commit()
                        logger.info("Templates table aspect_ratio sync migration completed successfully.")
                    except Exception as ex:
                        logger.error(f"Sync migration for templates table aspect_ratio failed: {ex}")

                try:
                    session.execute(text("SELECT logo_config FROM brands LIMIT 1"))
                except Exception:
                    session.rollback()
                    logger.info("Sync Migrating brands table: adding logo_config column...")
                    try:
                        session.execute(text("ALTER TABLE brands ADD COLUMN logo_config JSON NULL"))
                        session.commit()
                        logger.info("Brands table logo_config sync migration completed successfully.")
                    except Exception as ex:
                        logger.error(f"Sync migration for brands table logo_config failed: {ex}")

                try:
                    session.execute(text("SELECT footer_url FROM dealerships LIMIT 1"))
                except Exception:
                    session.rollback()
                    logger.info("Sync Migrating dealerships table: adding footer_url column...")
                    try:
                        session.execute(text("ALTER TABLE dealerships ADD COLUMN footer_url VARCHAR(255) NULL"))
                        session.commit()
                        logger.info("Dealerships table footer_url sync migration completed successfully.")
                    except Exception as ex:
                        logger.error(f"Sync migration for dealerships table footer_url failed: {ex}")
        await anyio.to_thread.run_sync(sync_migrate)

    # 2. Re-verify mappings using ORM models
    if ASYNC_MODE:
        async with async_engine.begin() as conn:
            should_drop = False
            try:
                await conn.execute(select(Dealership).limit(1))
            except Exception as e:
                logger.warning(f"Database Dealership query check failed: {e}. Requiring drop...")
                should_drop = True
            
            try:
                await conn.execute(select(Brand).limit(1))
            except Exception as e:
                logger.warning(f"Database Brand query check failed: {e}. Requiring drop...")
                should_drop = True

            try:
                await conn.execute(select(Festival).limit(1))
            except Exception as e:
                logger.warning(f"Database Festival query check failed: {e}. Requiring drop...")
                should_drop = True
 
            if should_drop:
                logger.warning("Database schema mismatch detected. Dropping old tables to perform clean migration...")
                await conn.run_sync(Base.metadata.drop_all)
            
            # Create tables
            await conn.run_sync(Base.metadata.create_all)

            # Seed database calendar tables asynchronously
            content_types_to_seed = [
                "Sales Poster",
                "Innovative Wish",
                "Generic Wish",
                "Delivery Poster",
                "Hiring Poster",
                "Price Hike Poster",
                "Model Range Poster"
            ]
            for ct_name in content_types_to_seed:
                res = await conn.execute(text("SELECT id FROM content_types WHERE name = :name"), {"name": ct_name})
                if not res.fetchone():
                    await conn.execute(text("INSERT INTO content_types (name) VALUES (:name)"), {"name": ct_name})
            
            prompt_concepts_json = (
                '["A premium {color_name} {brand_name} {model_name} parked outside a modern hospital, '
                'with stethoscope and medical theme decorations, elegant lighting.", '
                '"Honoring doctors and healthcare heroes celebrating National Doctor\'s Day, '
                'with warm ambient lighting, highly detailed reflection."]'
            )
            res_ev = await conn.execute(text("SELECT id FROM calendar_events WHERE slug = 'national-doctors-day'"))
            event_row = res_ev.fetchone()
            if not event_row:
                await conn.execute(text(
                    "INSERT INTO calendar_events (event_name, slug, event_date, month, year, event_category, priority, status, prompt_concepts, background_style, cta_text) "
                    "VALUES ('National Doctor\\'s Day', 'national-doctors-day', '2026-07-01 00:00:00', 'July', 2026, 'awareness', 'high', 'active', :concepts, :bg, :cta)"
                ), {
                    "concepts": prompt_concepts_json,
                    "bg": "modern clinic lobby, soft warm lighting, clinical details",
                    "cta": "Book Your Safe Ride Today"
                })
                res_ev = await conn.execute(text("SELECT id FROM calendar_events WHERE slug = 'national-doctors-day'"))
                event_row = res_ev.fetchone()
            
            event_id = event_row[0]
            
            content_counts = [
                ("Sales Poster", 2),
                ("Innovative Wish", 1),
                ("Generic Wish", 3)
            ]
            for ct_name, count in content_counts:
                res_ct = await conn.execute(text("SELECT id FROM content_types WHERE name = :name"), {"name": ct_name})
                ct_row = res_ct.fetchone()
                if ct_row:
                    ct_id = ct_row[0]
                    res_ec = await conn.execute(text(
                        "SELECT id FROM calendar_event_contents WHERE event_id = :event_id AND content_type_id = :ct_id"
                    ), {"event_id": event_id, "ct_id": ct_id})
                    if not res_ec.fetchone():
                        await conn.execute(text(
                            "INSERT INTO calendar_event_contents (event_id, content_type_id, image_count, status) "
                            "VALUES (:event_id, :ct_id, :count, 'active')"
                        ), {"event_id": event_id, "ct_id": ct_id, "count": count})

            # Migrate old festivals to calendar_events asynchronously
            try:
                fest_res = await conn.execute(text("SELECT id, name, month, day, scale, prompt_concepts, status, event_category, allow_commercial_offers FROM festivals"))
                festivals_rows = list(fest_res.fetchall())
                for f_row in festivals_rows:
                    f_id, f_name, f_month, f_day, f_scale, f_concepts, f_status, f_category, f_allow_comm = f_row
                    # Check if already exists in calendar_events
                    check_ev = await conn.execute(text("SELECT id FROM calendar_events WHERE slug = :slug"), {"slug": f_id})
                    if not check_ev.fetchone():
                        # Determine event date
                        month_map = {
                            "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
                            "July": 7, "August": 8, "September": 9, "October": 10, "November": 11, "December": 12
                        }
                        m_num = month_map.get(f_month, 1)
                        try:
                            evt_date = f"2026-{m_num:02d}-{int(f_day):02d} 00:00:00"
                        except Exception:
                            evt_date = f"2026-{m_num:02d}-01 00:00:00"
                            
                        # Insert calendar_events
                        await conn.execute(text(
                            "INSERT INTO calendar_events (event_name, slug, event_date, month, year, event_category, priority, status, prompt_concepts, background_style, cta_text) "
                            "VALUES (:name, :slug, :evt_date, :month, 2026, :category, 'medium', :status, :concepts, 'studio showroom', 'Book Now')"
                        ), {
                            "name": f_name,
                            "slug": f_id,
                            "evt_date": evt_date,
                            "month": f_month,
                            "category": f_category,
                            "status": f_status,
                            "concepts": f_concepts
                        })
                        
                        # Get inserted id
                        res_inserted = await conn.execute(text("SELECT id FROM calendar_events WHERE slug = :slug"), {"slug": f_id})
                        inserted_id = res_inserted.fetchone()[0]
                        
                        # Determine content counts based on scale
                        if f_scale == "minor_2_pack":
                            counts = [("Sales Poster", 1), ("Generic Wish", 1)]
                        elif f_scale == "major_5_pack":
                            counts = [("Sales Poster", 2), ("Innovative Wish", 1), ("Generic Wish", 2)]
                        else:
                            counts = [("Sales Poster", 1)]
                            
                        for ct_name, cnt in counts:
                            res_ct = await conn.execute(text("SELECT id FROM content_types WHERE name = :name"), {"name": ct_name})
                            ct_row = res_ct.fetchone()
                            if ct_row:
                                await conn.execute(text(
                                    "INSERT INTO calendar_event_contents (event_id, content_type_id, image_count, status) "
                                    "VALUES (:event_id, :ct_id, :count, 'active')"
                                ), {"event_id": inserted_id, "ct_id": ct_row[0], "count": cnt})
                logger.info("Successfully migrated existing festivals to content calendar events.")
            except Exception as migrate_err:
                logger.error(f"Failed to migrate festivals to calendar_events: {migrate_err}")
    else:
        def sync_init():
            should_drop = False
            try:
                with sync_session() as session:
                    session.query(Dealership).limit(1).first()
            except Exception as e:
                logger.warning(f"Database Dealership sync query check failed: {e}. Requiring drop...")
                should_drop = True
            
            try:
                with sync_session() as session:
                    session.query(Brand).limit(1).first()
            except Exception as e:
                logger.warning(f"Database Brand sync query check failed: {e}. Requiring drop...")
                should_drop = True

            try:
                with sync_session() as session:
                    session.query(Festival).limit(1).first()
            except Exception as e:
                logger.warning(f"Database Festival sync query check failed: {e}. Requiring drop...")
                should_drop = True
                
            if should_drop:
                logger.warning("Database schema mismatch detected. Dropping old tables synchronously to perform clean migration...")
                Base.metadata.drop_all(bind=sync_engine)
            Base.metadata.create_all(bind=sync_engine)

            # Seed database calendar tables synchronously
            with sync_session() as session:
                content_types_to_seed = [
                    "Sales Poster",
                    "Innovative Wish",
                    "Generic Wish",
                    "Delivery Poster",
                    "Hiring Poster",
                    "Price Hike Poster",
                    "Model Range Poster"
                ]
                for ct_name in content_types_to_seed:
                    res = session.execute(text("SELECT id FROM content_types WHERE name = :name"), {"name": ct_name})
                    if not res.fetchone():
                        session.execute(text("INSERT INTO content_types (name) VALUES (:name)"), {"name": ct_name})
                session.commit()

                prompt_concepts_json = (
                    '["A premium {color_name} {brand_name} {model_name} parked outside a modern hospital, '
                    'with stethoscope and medical theme decorations, elegant lighting.", '
                    '"Honoring doctors and healthcare heroes celebrating National Doctor\'s Day, '
                    'with warm ambient lighting, highly detailed reflection."]'
                )
                res_ev = session.execute(text("SELECT id FROM calendar_events WHERE slug = 'national-doctors-day'"))
                event_row = res_ev.fetchone()
                if not event_row:
                    session.execute(text(
                        "INSERT INTO calendar_events (event_name, slug, event_date, month, year, event_category, priority, status, prompt_concepts, background_style, cta_text) "
                        "VALUES ('National Doctor\\'s Day', 'national-doctors-day', '2026-07-01 00:00:00', 'July', 2026, 'awareness', 'high', 'active', :concepts, :bg, :cta)"
                    ), {
                        "concepts": prompt_concepts_json,
                        "bg": "modern clinic lobby, soft warm lighting, clinical details",
                        "cta": "Book Your Safe Ride Today"
                    })
                    session.commit()
                    res_ev = session.execute(text("SELECT id FROM calendar_events WHERE slug = 'national-doctors-day'"))
                    event_row = res_ev.fetchone()
                
                event_id = event_row[0]
                
                content_counts = [
                    ("Sales Poster", 2),
                    ("Innovative Wish", 1),
                    ("Generic Wish", 3)
                ]
                for ct_name, count in content_counts:
                    res_ct = session.execute(text("SELECT id FROM content_types WHERE name = :name"), {"name": ct_name})
                    ct_row = res_ct.fetchone()
                    if ct_row:
                        ct_id = ct_row[0]
                        res_ec = session.execute(text(
                            "SELECT id FROM calendar_event_contents WHERE event_id = :event_id AND content_type_id = :ct_id"
                        ), {"event_id": event_id, "ct_id": ct_id})
                        if not res_ec.fetchone():
                            session.execute(text(
                                "INSERT INTO calendar_event_contents (event_id, content_type_id, image_count, status) "
                                "VALUES (:event_id, :ct_id, :count, 'active')"
                            ), {"event_id": event_id, "ct_id": ct_id, "count": count})
                session.commit()

                # Migrate old festivals to calendar_events synchronously
                try:
                    fest_res = session.execute(text("SELECT id, name, month, day, scale, prompt_concepts, status, event_category, allow_commercial_offers FROM festivals"))
                    festivals_rows = list(fest_res.fetchall())
                    for f_row in festivals_rows:
                        f_id, f_name, f_month, f_day, f_scale, f_concepts, f_status, f_category, f_allow_comm = f_row
                        check_ev = session.execute(text("SELECT id FROM calendar_events WHERE slug = :slug"), {"slug": f_id})
                        if not check_ev.fetchone():
                            month_map = {
                                "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
                                "July": 7, "August": 8, "September": 9, "October": 10, "November": 11, "December": 12
                            }
                            m_num = month_map.get(f_month, 1)
                            try:
                                evt_date = f"2026-{m_num:02d}-{int(f_day):02d} 00:00:00"
                            except Exception:
                                evt_date = f"2026-{m_num:02d}-01 00:00:00"
                                
                            session.execute(text(
                                "INSERT INTO calendar_events (event_name, slug, event_date, month, year, event_category, priority, status, prompt_concepts, background_style, cta_text) "
                                "VALUES (:name, :slug, :evt_date, :month, 2026, :category, 'medium', :status, :concepts, 'studio showroom', 'Book Now')"
                            ), {
                                "name": f_name,
                                "slug": f_id,
                                "evt_date": evt_date,
                                "month": f_month,
                                "category": f_category,
                                "status": f_status,
                                "concepts": f_concepts
                            })
                            session.commit()
                            
                            res_inserted = session.execute(text("SELECT id FROM calendar_events WHERE slug = :slug"), {"slug": f_id})
                            inserted_id = res_inserted.fetchone()[0]
                            
                            if f_scale == "minor_2_pack":
                                counts = [("Sales Poster", 1), ("Generic Wish", 1)]
                            elif f_scale == "major_5_pack":
                                counts = [("Sales Poster", 2), ("Innovative Wish", 1), ("Generic Wish", 2)]
                            else:
                                counts = [("Sales Poster", 1)]
                                
                            for ct_name, cnt in counts:
                                res_ct = session.execute(text("SELECT id FROM content_types WHERE name = :name"), {"name": ct_name})
                                ct_row = res_ct.fetchone()
                                if ct_row:
                                    session.execute(text(
                                        "INSERT INTO calendar_event_contents (event_id, content_type_id, image_count, status) "
                                        "VALUES (:event_id, :ct_id, :count, 'active')"
                                    ), {"event_id": inserted_id, "ct_id": ct_row[0], "count": cnt})
                            session.commit()
                    logger.info("Sync: Successfully migrated existing festivals to content calendar events.")
                except Exception as migrate_err:
                    logger.error(f"Sync: Failed to migrate festivals to calendar_events: {migrate_err}")
        await anyio.to_thread.run_sync(sync_init)

async def get_client_profile(client_id: str) -> Optional[Dealership]:
    """Retrieve Dealership details matching ID or Code to act as client profile."""
    if ASYNC_MODE:
        async with async_session() as session:
            try:
                db_id = int(client_id)
                cond = Dealership.id == db_id
            except ValueError:
                cond = Dealership.code.ilike(client_id)
            result = await session.execute(select(Dealership).where(cond))
            return result.scalars().first()
    else:
        def sync_query():
            with sync_session() as session:
                try:
                    db_id = int(client_id)
                    return session.query(Dealership).filter(Dealership.id == db_id).first()
                except ValueError:
                    return session.query(Dealership).filter(Dealership.code.ilike(client_id)).first()
        return await anyio.to_thread.run_sync(sync_query)

async def get_all_festivals() -> List[Festival]:
    """Retrieve all calendar events sorted chronologically by Month and Day."""
    if ASYNC_MODE:
        async with async_session() as session:
            result = await session.execute(select(Festival))
            festivals = result.scalars().all()
    else:
        def sync_query():
            with sync_session() as session:
                return session.query(Festival).all()
        festivals = await anyio.to_thread.run_sync(sync_query)

    expanded_festivals = []
    for festival in festivals:
        if "/" in festival.name and festival.id == "fathers-day":
            parts = [p.strip() for p in festival.name.split("/")]
            
            # Father's Day
            f1 = Festival(
                id="fathers-day",
                name=parts[0],
                month=festival.month,
                day=festival.day,
                applicable_regions=festival.applicable_regions,
                scale=festival.scale,
                prompt_concepts=[
                    "A glossy {color_name} {brand_name} {model_name} parked inside a premium modern dealership showroom decorated for Father's Day showcasing a family father-son bonding photo, warm inviting lights, realistic reflections.",
                    "A happy family celebrating Father's Day standing proudly next to their new {color_name} {brand_name} {model_name} in a beautiful driveway, warm festive atmosphere.",
                    "Macro detail close-up shot of the pristine body lines and headlight of a {color_name} {brand_name} {model_name}, reflecting elements of Father's Day gifts and cards in the high-gloss paint, shallow depth of field.",
                    "Dynamic action shot of a {color_name} {brand_name} {model_name} driving on a scenic highway on Father's Day, motion blur.",
                    "An abstract artistic advertising poster layout celebrating Father's Day featuring a {color_name} {brand_name} {model_name} silhouette with elegant light streaks."
                ],
                status=festival.status,
                event_category=festival.event_category,
                allow_commercial_offers=festival.allow_commercial_offers
            )
            expanded_festivals.append(f1)
            
            # International Yoga Day
            f2 = Festival(
                id="yoga-day",
                name=parts[1],
                month=festival.month,
                day=festival.day,
                applicable_regions=festival.applicable_regions,
                scale=festival.scale,
                prompt_concepts=[
                    "A glossy {color_name} {brand_name} {model_name} parked inside a premium modern dealership showroom decorated for International Yoga Day showcasing serene yoga studio elements, warm inviting lights, realistic reflections.",
                    "A happy family celebrating International Yoga Day standing proudly next to their new {color_name} {brand_name} {model_name} in a beautiful driveway decorated with serene lotus elements, warm festive atmosphere.",
                    "Macro detail close-up shot of the pristine body lines and headlight of a {color_name} {brand_name} {model_name}, reflecting elements of a person meditating in lotus pose at sunrise, serene mountain backdrop in the high-gloss paint, shallow depth of field.",
                    "Dynamic action shot of a {color_name} {brand_name} {model_name} driving on a scenic highway during International Yoga Day, motion blur.",
                    "An abstract artistic advertising poster layout featuring a {color_name} {brand_name} {model_name} silhouette with elegant light streaks, floating petals, and elements of a person meditating in a minimalist design."
                ],
                status=festival.status,
                event_category=festival.event_category,
                allow_commercial_offers=festival.allow_commercial_offers
            )
            expanded_festivals.append(f2)
        else:
            expanded_festivals.append(festival)
        
    # Sort chronologically in python
    month_order = {
        "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
        "July": 7, "August": 8, "September": 9, "October": 10, "November": 11, "December": 12
    }
    return sorted(expanded_festivals, key=lambda f: (month_order.get(f.month, 13), f.day))

async def get_all_clients() -> List[Dealership]:
    """Retrieve all dealerships representing client profiles."""
    if ASYNC_MODE:
        async with async_session() as session:
            result = await session.execute(select(Dealership))
            return list(result.scalars().all())
    else:
        def sync_query():
            with sync_session() as session:
                return session.query(Dealership).all()
        return await anyio.to_thread.run_sync(sync_query)

async def get_campaign_tasks(campaign_id: str) -> List[Task]:
    """Retrieve all image generation tasks grouped under a campaign."""
    if ASYNC_MODE:
        async with async_session() as session:
            result = await session.execute(select(Task).where(Task.campaign_id == campaign_id))
            return list(result.scalars().all())
    else:
        def sync_query():
            with sync_session() as session:
                return session.query(Task).filter(Task.campaign_id == campaign_id).all()
        return await anyio.to_thread.run_sync(sync_query)

async def save_tasks_to_db(tasks: List[Task]) -> None:
    """Register generated tasks in the MySQL database."""
    if ASYNC_MODE:
        async with async_session() as session:
            session.add_all(tasks)
            await session.commit()
    else:
        def sync_save():
            with sync_session() as session:
                session.add_all(tasks)
                session.commit()
        await anyio.to_thread.run_sync(sync_save)

# ----------------------------------------------------
# SEED DATA DEFINITIONS
# ----------------------------------------------------

# FESTIVAL_CALENDAR removed to preserve user database content

def make_prompt_concepts(f: dict) -> list:
    """Generates 5 distinct creative prompt templates for a festival based on its parameters."""
    fest_name = f["name"]
    base = f.get("base_theme", "Festive decorations, ambient lighting")
    
    # Custom concepts for Diwali
    if f["id"] == "diwali":
        return [
            "A glossy {color_name} {brand_name} {model_name} parked inside a premium showroom decorated with traditional Diwali clay diyas, hanging lanterns, and colorful marigold flower garlands, warm golden interior lighting, realistic glass reflections.",
            "A happy family dressed in traditional festive clothing standing next to their brand new {color_name} {brand_name} {model_name} in the driveway of their home, illuminated with sparklers, string lights, and small oil lamps, warm night atmosphere.",
            "Macro detail shot of the elegant headlight and front grille of a pristine {color_name} {brand_name} {model_name}, with reflecting warm golden light from nearby Diwali clay diyas sparkling in the glossy paint, shallow depth of field.",
            "Action shot of a {color_name} {brand_name} {model_name} driving smoothly down a wide city street lit by festive Diwali light arches and colorful fireworks exploding in the night sky, high-speed motion blur.",
            "An abstract artistic advertising composition featuring a {color_name} {brand_name} {model_name} silhouette surrounded by elegant golden swirls of light, floating marigold flower petals, traditional rangoli patterns, and a clean studio floor."
        ]
        
    # Standard fallback concepts dynamically generated from base theme
    return [
        f"A glossy {{color_name}} {{brand_name}} {{model_name}} parked inside a premium modern dealership showroom decorated for {fest_name} showcasing {base}, warm inviting lights, realistic reflections.",
        f"A happy family celebrating {fest_name} standing proudly next to their new {{color_name}} {{brand_name}} {{model_name}} in a beautiful driveway decorated with {base}, warm festive atmosphere.",
        f"Macro detail close-up shot of the pristine body lines and headlight of a {{color_name}} {{brand_name}} {{model_name}}, reflecting elements of {base} in the high-gloss paint, shallow depth of field.",
        f"Dynamic action shot of a {{color_name}} {{brand_name}} {{model_name}} driving on a scenic highway during {fest_name} with {base} mood lighting, motion blur.",
        f"An abstract artistic advertising poster layout featuring a {{color_name}} {{brand_name}} {{model_name}} silhouette with elegant light streaks, floating petals, and elements of {base} in a minimalist design."
    ]

def create_dummy_car_assets() -> None:
    """Create local directories and dummy transparent PNGs for catalog reference matching."""
    import base64
    base_dir = os.path.join(os.path.dirname(__file__), "assets", "cars")
    
    # 1x1 transparent pixel PNG base64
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
                    logger.info(f"Created transparent dummy PNG: {filepath}")
                except Exception as e:
                    logger.error(f"Failed to seed asset {filepath}: {e}")

async def seed_database() -> None:
    """Ensure local transparent asset directories exist without seeding any database table values."""
    create_dummy_car_assets()
    logger.info("Database seeding bypassed: strictly using existing MySQL data.")
