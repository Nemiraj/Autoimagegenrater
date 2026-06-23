# Reload trigger: model selection changed to GPT Image 2
import os
from dotenv import load_dotenv
load_dotenv()
import uuid
import io
import zipfile
import logging
from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def resolve_best_branding_template(templates: list) -> Optional[object]:
    if not templates:
        return None
    # 1. Exact match for 'Template'
    for t in templates:
        if t.name.strip() == "Template":
            return t
    # 2. Case-insensitive starts with 'template'
    for t in templates:
        if t.name.strip().lower().startswith("template"):
            return t
    # 3. Contains 'template' (case-insensitive)
    for t in templates:
        if "template" in t.name.lower():
            return t
    # 4. First one that is not a logo if possible
    for t in templates:
        if "logo" not in t.name.lower():
            return t
    # 5. First template
    return templates[0]


def resolve_local_asset_path(url_path: str) -> Optional[str]:
    if not url_path:
        return None
    import urllib.parse
    parsed = urllib.parse.urlparse(url_path)
    clean_path = parsed.path
    
    # Resolve brand logos
    if "/assets/logos/" in clean_path:
        filename = clean_path.split("/assets/logos/")[-1]
        local_path = os.path.join(LOGOS_DIR, filename)
        if os.path.exists(local_path):
            return local_path
            
    # Resolve general assets
    if "/assets/" in clean_path:
        suffix = clean_path.split("/assets/")[-1]
        local_path = os.path.join(ASSETS_DIR, suffix)
        if os.path.exists(local_path):
            return local_path
            
    return None



app = FastAPI(
    title="Automated Event-Driven Image Generation Pipeline",
    description="Production-ready FastAPI backend using a resilient MySQL database connector layer.",
    version="2.4.0"
)

# Enable CORS for the React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure outputs static directory exists and mount it
OUTPUTS_DIR = os.path.join(os.path.dirname(__file__), "outputs")
os.makedirs(OUTPUTS_DIR, exist_ok=True)
app.mount("/static/outputs", StaticFiles(directory=OUTPUTS_DIR), name="outputs")

# Ensure logos static directory exists and mount it
LOGOS_DIR = os.path.join(os.path.dirname(__file__), "logos")
os.makedirs(LOGOS_DIR, exist_ok=True)
app.mount("/assets/logos", StaticFiles(directory=LOGOS_DIR), name="logos")

# Ensure general assets directory is mounted to serve dealership templates
# Check if root assets directory exists, otherwise fallback to local backend/assets
parent_assets_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets"))
if os.path.exists(parent_assets_dir) and os.path.isdir(parent_assets_dir):
    ASSETS_DIR = parent_assets_dir
else:
    ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")
app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")

class CustomTaskPayload(BaseModel):
    festival_name: str
    model: str
    month: str
    final_prompt: str
    negative_prompt: Optional[str] = ""

class CampaignRequest(BaseModel):
    client_id: str
    year: int = 2026
    month: Optional[str] = None
    offer_details: Optional[str] = None
    custom_tasks: Optional[List[CustomTaskPayload]] = None

class GenerateMonthRequest(BaseModel):
    dealership_id: str
    month: str

class BrandConfigPayload(BaseModel):
    logo_config: dict
    logo_url: Optional[str] = None

@app.on_event("startup")
async def startup_event():
    """Initializes and seeds the live MySQL database on backend startup."""
    try:
        from database import init_db, seed_database
        logger.info("Startup Event: Initializing database tables...")
        await init_db()
        logger.info("Startup Event: Seeding database defaults...")
        await seed_database()
        logger.info("Startup Event: Database tables ready.")
        
        # Copy generated logos to logos directory if they exist in artifacts
        import shutil
        logos_src_dest = {
            r"C:\Users\IPOPI\.gemini\antigravity-ide\brain\d2e2e406-a6ee-448b-9e81-2b5695919150\toyota_logo_1781871499229.png": os.path.join(LOGOS_DIR, "toyota.png"),
            r"C:\Users\IPOPI\.gemini\antigravity-ide\brain\d2e2e406-a6ee-448b-9e81-2b5695919150\ford_logo_1781871511859.png": os.path.join(LOGOS_DIR, "ford.png")
        }
        for src, dest in logos_src_dest.items():
            if os.path.exists(src):
                if not os.path.exists(dest):
                    shutil.copy(src, dest)
                    logger.info(f"Startup Event: Successfully copied logo {src} -> {dest}")
                else:
                    logger.info(f"Startup Event: Logo {dest} already exists, skipping copy to prevent reload loops.")
            else:
                logger.warning(f"Startup Event: Logo source {src} not found.")

        pass
    except Exception as e:
        logger.error(f"Startup Event: Database or logo setup failed: {e}")

@app.get("/")
def read_root():
    return {
        "status": "online",
        "service": "Automated Event-Driven ControlNet Stable Diffusion Pipeline API v2.4 (MySQL)"
    }

@app.get("/clients")
async def get_clients():
    """Fetch all available client profiles dynamically from MySQL."""
    from database import get_all_clients, ASYNC_MODE, async_session, sync_session, Brand, Template
    from sqlalchemy.future import select
    import anyio

    try:
        # Fetch brands and active templates to resolve nested configs
        if ASYNC_MODE:
            async with async_session() as session:
                brand_res = await session.execute(select(Brand))
                brands = brand_res.scalars().all()
                tpl_res = await session.execute(select(Template).where(Template.status == "active"))
                templates = tpl_res.scalars().all()
        else:
            def sync_query():
                with sync_session() as session:
                    brands = session.query(Brand).all()
                    templates = session.query(Template).filter(Template.status == "active").all()
                    return brands, templates
            brands, templates = await anyio.to_thread.run_sync(sync_query)

        brand_map = {b.id: b.name for b in brands}
        brand_map_objs = {b.id: b for b in brands}

        # Group templates by code
        from collections import defaultdict
        templates_by_code = defaultdict(list)
        for t in templates:
            if t.dealership_code:
                templates_by_code[t.dealership_code.strip().upper()].append(t)
                
        template_map = {}
        for code, t_list in templates_by_code.items():
            best_tpl = resolve_best_branding_template(t_list)
            if best_tpl:
                template_map[code] = best_tpl

        clients = await get_all_clients()
        
        def resolve_brand_name(client):
            if client.code:
                c_upper = client.code.strip().upper()
                if c_upper.startswith("TATA"):
                    return "Tata"
                elif c_upper.startswith("TOY") or "TOYATA" in c_upper:
                    return "Toyota"
                elif c_upper.startswith("FORD"):
                    return "Ford"
            return brand_map.get(client.brand_id, "Unknown")

        def format_url(path: Optional[str]) -> Optional[str]:
            if not path:
                return None
            return f"/{path}" if not path.startswith("/") else path

        result_clients = []
        for client in clients:
            brand_obj = brand_map_objs.get(client.brand_id)
            brand_info = {
                "id": brand_obj.id if brand_obj else None,
                "name": brand_obj.name if brand_obj else "Unknown",
                "masterLogoUrl": format_url(brand_obj.logo_url) if (brand_obj and brand_obj.logo_url) else "",
                "logoConfig": brand_obj.logo_config if (brand_obj and brand_obj.logo_config) else {
                    "position": "top-right",
                    "scale": "w-16 md:w-24",
                    "marginX": "right-6",
                    "marginY": "top-6"
                }
            }
            
            best_tpl = template_map.get(client.code.strip().upper())
            fallback_footer = format_url(best_tpl.template_url_dark or best_tpl.template_url_light) if best_tpl else f"/assets/dealers/{client.code.lower()}_footer.png"
            footer_url = format_url(client.footer_url) if client.footer_url else fallback_footer

            result_clients.append({
                "id": client.id,
                "brand_id": client.brand_id,
                "name": client.name,
                "code": client.code,
                "brand_name": resolve_brand_name(client),
                "region": client.region,
                "powertrains": client.powertrains,
                "active_models": client.active_models,
                "model_colors": client.model_colors,
                "footerUrl": footer_url,
                "brand": brand_info
            })

        return result_clients
    except Exception as e:
        logger.error(f"Failed to fetch clients: {e}")
        raise HTTPException(status_code=500, detail="Database error occurred.")

class SanitizePromptRequest(BaseModel):
    prompts: List[str]

@app.post("/api/campaign/preview")
async def preview_campaign(payload: CampaignRequest):
    """
    Runs the rules engine and LLM Prompt Blender pre-flight to preview the generated campaign.
    """
    from orchestrator import preview_campaign_tasks
    try:
        tasks = await preview_campaign_tasks(
            client_id=payload.client_id,
            month_filter=payload.month,
            offer_details=payload.offer_details
        )
        return {"tasks": tasks}
    except Exception as e:
        logger.error(f"Failed to preview campaign: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/generate")
async def generate_campaign(payload: CampaignRequest, background_tasks: BackgroundTasks):
    """
    Trigger campaign generation rules engine, create a campaign tracking session,
    and queue asynchronous tasks to workers. All tasks are registered in the MySQL database.
    """
    from database import get_client_profile
    from orchestrator import run_campaign_orchestrator

    # 1. Validate that the client exists in MySQL
    try:
        client = await get_client_profile(payload.client_id)
        if not client:
            raise HTTPException(status_code=404, detail="Client not found")
    except HTTPException:
        raise
    except Exception as db_err:
        logger.error(f"Failed to check client profile: {db_err}")
        raise HTTPException(status_code=500, detail="Database connectivity issue.")

    # 2. Initialize a unique campaign grouping ID
    campaign_id = f"camp_{uuid.uuid4().hex[:12]}"

    # If custom tasks are provided, bypass normal rules engine and directly queue these tasks
    if payload.custom_tasks:
        from database import save_tasks_to_db, Brand, ASYNC_MODE, async_session, sync_session, Task
        from sqlalchemy.future import select
        import anyio
        from asset_loader import get_car_image_base64

        models = client.active_models or []
        if isinstance(models, str):
            import json
            try:
                models = json.loads(models)
            except Exception:
                models = [models]

        model_colors = client.model_colors or {}
        if isinstance(model_colors, str):
            import json
            try:
                model_colors = json.loads(model_colors)
            except Exception:
                model_colors = {}

        if ASYNC_MODE:
            async with async_session() as session:
                brand_res = await session.execute(select(Brand).where(Brand.id == client.brand_id))
                brand = brand_res.scalars().first()
        else:
            def sync_brand():
                with sync_session() as session:
                    return session.query(Brand).filter(Brand.id == client.brand_id).first()
            brand = await anyio.to_thread.run_sync(sync_brand)
        brand_name = brand.name if brand else "Unknown Brand"

        all_final_tasks = []
        import random
        for t in payload.custom_tasks:
            task_seed = random.randint(100000, 999999)
            task = Task(
                task_id=f"task_{uuid.uuid4().hex[:12]}",
                campaign_id=campaign_id,
                client_id=client.id,
                month=t.month,
                festival_name=t.festival_name,
                final_prompt=t.final_prompt,
                negative_prompt=t.negative_prompt,
                model=t.model,
                status="Pending",
                result_url="",
                seed=task_seed
            )
            all_final_tasks.append(task)

        try:
            await save_tasks_to_db(all_final_tasks)
        except Exception as db_save_err:
            logger.error(f"Failed to save custom tasks: {db_save_err}")
            raise HTTPException(status_code=500, detail="Database save failed.")

        # Resolve asset base64 shapes and queue them
        try:
            from worker import generate_image_celery
            from celery import group
            CELERY_SUPPORTED = True
        except ImportError:
            CELERY_SUPPORTED = False

        payloads = []
        for task in all_final_tasks:
            model_to_load = task.model
            if model_to_load in ("EV Range", "Premium PV Range"):
                model_to_load = models[0] if models else "Vehicle"

            color = model_colors.get(model_to_load, "white")
            try:
                base64_image = get_car_image_base64(brand_name, model_to_load, color)
            except Exception as asset_err:
                logger.error(f"Asset Loader Failure for brand {brand_name} {model_to_load}: {asset_err}. Proceeding with empty base64 string.")
                base64_image = ""

            payloads.append({
                "task": task,
                "base64_image": base64_image
            })

        celery_dispatched = False
        if CELERY_SUPPORTED:
            try:
                job = group(
                    generate_image_celery.s(
                        task_id=p["task"].task_id,
                        client_id=client.id,
                        month=p["task"].month,
                        festival_name=p["task"].festival_name,
                        prompt=p["task"].final_prompt,
                        negative_prompt=getattr(p["task"], "negative_prompt", ""),
                        model=p["task"].model,
                        base64_image=p["base64_image"],
                        seed=getattr(p["task"], "seed", None)
                    ) for p in payloads
                )
                job.apply_async()
                celery_dispatched = True
            except Exception as celery_err:
                logger.warning(f"Failed to dispatch Celery group for custom tasks: {celery_err}")

        if not celery_dispatched and background_tasks:
            from worker import execute_generate_images_batch_async
            tasks_list = [
                {
                    "task_id": p["task"].task_id,
                    "client_id": client.id,
                    "month": p["task"].month,
                    "festival_name": p["task"].festival_name,
                    "prompt": p["task"].final_prompt,
                    "negative_prompt": getattr(p["task"], "negative_prompt", ""),
                    "model": p["task"].model,
                    "base64_image": p["base64_image"],
                    "seed": getattr(p["task"], "seed", None)
                }
                for p in payloads
            ]
            background_tasks.add_task(execute_generate_images_batch_async, tasks_list)

        return {
            "success": True,
            "campaign_id": campaign_id,
            "total_tasks": len(all_final_tasks)
        }

    # 3. Run the rules engine pipeline asynchronously
    try:
        tasks_to_generate = await run_campaign_orchestrator(
            client_id=payload.client_id,
            campaign_id=campaign_id,
            month_filter=payload.month,
            offer_details=payload.offer_details,
            background_tasks=background_tasks
        )
    except Exception as orchestrator_err:
        logger.error(f"Rules engine orchestration failed: {orchestrator_err}")
        raise HTTPException(status_code=500, detail=f"Failed to generate campaign: {orchestrator_err}")

    if not tasks_to_generate:
        raise HTTPException(status_code=400, detail="No festivals matched for this client's region or criteria.")

    return {
        "success": True,
        "campaign_id": campaign_id,
        "total_tasks": len(tasks_to_generate)
    }

@app.post("/api/campaign/generate-month")
async def generate_month(payload: GenerateMonthRequest, background_tasks: BackgroundTasks):
    """
    Generate all campaigns for the dealership for the given month.
    """
    from database import get_client_profile
    from orchestrator import MonthlyCampaignGenerator

    try:
        client = await get_client_profile(str(payload.dealership_id))
        if not client:
            raise HTTPException(status_code=404, detail="Dealership not found")
    except HTTPException:
        raise
    except Exception as db_err:
        logger.error(f"Failed to check client profile: {db_err}")
        raise HTTPException(status_code=500, detail="Database connectivity issue.")

    try:
        # Schedule the batch generator in the background
        tasks = await MonthlyCampaignGenerator.generate_full_month(
            dealership_id=payload.dealership_id,
            target_month=payload.month,
            background_tasks=background_tasks
        )
    except Exception as e:
        logger.error(f"Batch monthly campaign generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Generation failed: {e}")

    if not tasks:
        raise HTTPException(
            status_code=400,
            detail=f"No active festivals or regional match found for month {payload.month} and dealership region {client.region}"
        )

    # Since tasks share the same campaign_id, let's extract it from the first task
    campaign_id = tasks[0].campaign_id

    return {
        "success": True,
        "campaign_id": campaign_id,
        "total_tasks": len(tasks)
    }

@app.get("/campaign/{campaign_id}")
async def get_campaign_status(campaign_id: str):
    """Retrieve details, status, and completed image URLs for a campaign from MySQL."""
    from database import get_client_profile, Task, CalendarEvent, ContentType, ASYNC_MODE, async_session, sync_session
    from sqlalchemy.future import select
    import anyio

    try:
        if ASYNC_MODE:
            async with async_session() as session:
                query = (
                    select(Task, CalendarEvent.event_name, ContentType.name)
                    .outerjoin(CalendarEvent, Task.event_id == CalendarEvent.id)
                    .outerjoin(ContentType, Task.content_type_id == ContentType.id)
                    .where(Task.campaign_id == campaign_id)
                )
                res = await session.execute(query)
                rows = list(res.all())
        else:
            def sync_query():
                with sync_session() as session:
                    return (
                        session.query(Task, CalendarEvent.event_name, ContentType.name)
                        .outerjoin(CalendarEvent, Task.event_id == CalendarEvent.id)
                        .outerjoin(ContentType, Task.content_type_id == ContentType.id)
                        .filter(Task.campaign_id == campaign_id)
                        .all()
                    )
            rows = await anyio.to_thread.run_sync(sync_query)

        if not rows:
            raise HTTPException(status_code=404, detail="Campaign not found")

        # Extract metadata from the first task's client
        first_task = rows[0][0]
        client_id = first_task.client_id
        client = await get_client_profile(client_id)
        if client:
            from database import Brand
            if ASYNC_MODE:
                async with async_session() as session:
                    brand_res = await session.execute(select(Brand).where(Brand.id == client.brand_id))
                    brand = brand_res.scalars().first()
            else:
                def sync_brand():
                    with sync_session() as session:
                        return session.query(Brand).filter(Brand.id == client.brand_id).first()
                brand = await anyio.to_thread.run_sync(sync_brand)
            client_name = f"{brand.name if brand else 'Unknown'} ({client.name})"
        else:
            client_name = "Unknown Client"

        total_tasks = len(rows)
        completed_tasks = sum(1 for row in rows if row[0].status in ("Completed", "Failed"))

        # Determine overall status: 'completed' if all are done, 'processing' otherwise
        overall_status = "completed" if completed_tasks == total_tasks else "processing"

        images = []
        for task, event_name, content_type_name in rows:
            images.append({
                "id": task.task_id,
                "month": task.month,
                "festival_name": event_name if event_name else task.festival_name,
                "model": task.model,
                "prompt": task.final_prompt,
                "image_url": task.result_url if task.status == "Completed" else "",
                "status": task.status,
                "seed": getattr(task, "seed", None),
                "content_type_name": content_type_name if content_type_name else "Sales Poster"
            })

        return {
            "id": campaign_id,
            "client_name": client_name,
            "status": overall_status,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "images": images
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to query campaign status: {e}")
        raise HTTPException(status_code=500, detail="Failed to query database.")

@app.get("/download-zip/{campaign_id}")
async def download_zip(campaign_id: str, dealership_id: Optional[int] = None):
    """Compile all generated campaign image files into a single .ZIP package, optionally applying dealership branding templates."""
    from database import get_campaign_tasks, Dealership, Template, Brand, ASYNC_MODE, async_session, sync_session
    from sqlalchemy.future import select
    import anyio
    from PIL import Image, ImageOps

    # Find dealership and active template if dealership_id is provided
    template_path = None
    brand = None
    if dealership_id:
        try:
            dealership = None
            if ASYNC_MODE:
                async with async_session() as session:
                    result = await session.execute(select(Dealership).where(Dealership.id == dealership_id))
                    dealership = result.scalars().first()
            else:
                def sync_dealer_query():
                    with sync_session() as session:
                        return session.query(Dealership).filter(Dealership.id == dealership_id).first()
                dealership = await anyio.to_thread.run_sync(sync_dealer_query)

            if dealership:
                template = None
                if ASYNC_MODE:
                    async with async_session() as session:
                        result = await session.execute(
                            select(Template).where(
                                Template.dealership_code == dealership.code,
                                Template.status == "active"
                            )
                        )
                        template = resolve_best_branding_template(result.scalars().all())
                        brand_res = await session.execute(select(Brand).where(Brand.id == dealership.brand_id))
                        brand = brand_res.scalars().first()
                else:
                    def sync_tpl_query():
                        with sync_session() as session:
                            active_templates = session.query(Template).filter(
                                Template.dealership_code == dealership.code,
                                Template.status == "active"
                            ).all()
                            best_tpl = resolve_best_branding_template(active_templates)
                            br = session.query(Brand).filter(Brand.id == dealership.brand_id).first()
                            return best_tpl, br
                    template, brand = await anyio.to_thread.run_sync(sync_tpl_query)
        except Exception as db_err:
            logger.error(f"ZIP branded: Failed to resolve template/brand for dealership {dealership_id}: {db_err}")

    try:
        tasks = await get_campaign_tasks(campaign_id)
        if not tasks:
            raise HTTPException(status_code=404, detail="Campaign not found")

        completed_tasks = [t for t in tasks if t.status == "Completed" and t.result_url]

        if not completed_tasks:
            raise HTTPException(status_code=400, detail="No images have been generated for this campaign yet.")

        # Write images to in-memory bytes buffer
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "a", zipfile.ZIP_DEFLATED, False) as zip_file:
            for idx, task in enumerate(completed_tasks):
                image_url = task.result_url
                if image_url.startswith("/static/outputs/"):
                    filename = image_url.replace("/static/outputs/", "")
                    local_path = os.path.join(OUTPUTS_DIR, filename)
                    if os.path.exists(local_path):
                        clean_fest = task.festival_name.replace(" ", "_").replace("/", "_")
                        clean_model = task.model.replace(" ", "_").replace("/", "_")
                        zip_filename = f"{clean_fest}_{clean_model}_{idx}.png"
                        try:
                            if template:
                                # Package the merged/branded image with template overlay
                                with open(local_path, "rb") as f:
                                    raw_image_bytes = f.read()
                                    
                                layout_metadata = None
                                if template.layout_metadata:
                                    import json
                                    try:
                                        if isinstance(template.layout_metadata, str):
                                            layout_metadata = json.loads(template.layout_metadata)
                                        else:
                                            layout_metadata = template.layout_metadata
                                    except Exception as json_err:
                                        logger.error(f"Error parsing layout metadata: {json_err}")
                                        
                                brand_logo_path = None
                                brand_logo_config = None
                                if brand and brand.logo_url:
                                    brand_logo_path = resolve_local_asset_path(brand.logo_url)
                                    brand_logo_config = brand.logo_config

                                from services.image_merger import composite_dealership_template
                                composite_buffer = await composite_dealership_template(
                                    raw_image_bytes=raw_image_bytes,
                                    template_record=template,
                                    layout_metadata=layout_metadata,
                                    assets_dir=ASSETS_DIR,
                                    brand_logo_path=brand_logo_path,
                                    brand_logo_config=brand_logo_config
                                )
                                zip_file.writestr(zip_filename, composite_buffer.read())
                            else:
                                # Package the raw unbranded image
                                zip_file.write(local_path, zip_filename)
                        except Exception as e:
                            logger.error(f"Error packing images for task {local_path} into ZIP: {e}")

        zip_buffer.seek(0)

        filename_prefix = f"branded_{dealership_id}_" if template else ""
        return StreamingResponse(
            zip_buffer,
            media_type="application/x-zip-compressed",
            headers={"Content-Disposition": f"attachment; filename={filename_prefix}campaign_{campaign_id}.zip"}
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to compile ZIP: {e}")
        raise HTTPException(status_code=500, detail="Failed to compile ZIP package.")
@app.get("/api/brands")
async def get_brands():
    """Fetch all active brands asynchronously from MySQL."""
    from database import Brand, ASYNC_MODE, async_session, sync_session
    from sqlalchemy.future import select
    import anyio
    
    try:
        if ASYNC_MODE:
            async with async_session() as session:
                result = await session.execute(select(Brand))
                brands = result.scalars().all()
        else:
            def sync_query():
                with sync_session() as session:
                    return session.query(Brand).all()
            brands = await anyio.to_thread.run_sync(sync_query)
            
        return [
            {
                "id": b.id,
                "name": b.name,
                "code_prefix": b.code_prefix,
                "logo_url": b.logo_url,
                "logo_config": b.logo_config
            }
            for b in brands
        ]
    except Exception as e:
        logger.error(f"Failed to fetch brands: {e}")
        raise HTTPException(status_code=500, detail="Database query failed")

@app.put("/api/brands/{brand_id}")
async def update_brand_config(brand_id: int, payload: BrandConfigPayload):
    from database import Brand, ASYNC_MODE, async_session, sync_session
    from sqlalchemy.future import select
    import anyio
    
    try:
        if ASYNC_MODE:
            async with async_session() as session:
                brand_res = await session.execute(select(Brand).where(Brand.id == brand_id))
                brand = brand_res.scalars().first()
                if not brand:
                    raise HTTPException(status_code=404, detail="Brand not found")
                brand.logo_config = payload.logo_config
                if payload.logo_url is not None:
                    brand.logo_url = payload.logo_url
                await session.commit()
        else:
            def sync_update():
                with sync_session() as session:
                    brand = session.query(Brand).filter(Brand.id == brand_id).first()
                    if not brand:
                        raise HTTPException(status_code=404, detail="Brand not found")
                    brand.logo_config = payload.logo_config
                    if payload.logo_url is not None:
                        brand.logo_url = payload.logo_url
                    session.commit()
            await anyio.to_thread.run_sync(sync_update)
            
        return {"success": True, "message": "Brand configuration updated successfully."}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update brand config: {e}")
        raise HTTPException(status_code=500, detail="Database write failed")

@app.post("/api/brands/{brand_id}/upload-logo")
async def upload_brand_logo(brand_id: int, file: UploadFile = File(...)):
    from database import Brand, ASYNC_MODE, async_session, sync_session
    from sqlalchemy.future import select
    import anyio
    import shutil
    
    extension = os.path.splitext(file.filename)[1]
    if extension.lower() not in (".png", ".jpg", ".jpeg"):
         raise HTTPException(status_code=400, detail="Invalid image format. Only transparent PNGs or JPGs are allowed.")
         
    filename = f"brand_{brand_id}_logo{extension}"
    dest_path = os.path.join(LOGOS_DIR, filename)
    
    try:
        with open(dest_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        logo_url = f"/assets/logos/{filename}"
        
        if ASYNC_MODE:
            async with async_session() as session:
                brand_res = await session.execute(select(Brand).where(Brand.id == brand_id))
                brand = brand_res.scalars().first()
                if not brand:
                    raise HTTPException(status_code=404, detail="Brand not found")
                brand.logo_url = logo_url
                await session.commit()
        else:
            def sync_update():
                with sync_session() as session:
                    brand = session.query(Brand).filter(Brand.id == brand_id).first()
                    if not brand:
                        raise HTTPException(status_code=404, detail="Brand not found")
                    brand.logo_url = logo_url
                    session.commit()
            await anyio.to_thread.run_sync(sync_update)
            
        return {"success": True, "logo_url": logo_url}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to upload brand logo: {e}")
        raise HTTPException(status_code=500, detail="File upload failed")

@app.get("/api/dealerships")
async def get_dealerships(brand_prefix: Optional[str] = None):
    """Fetch active dealerships asynchronously from MySQL, optionally filtered by brand_prefix."""
    from database import Dealership, Template, Brand, ASYNC_MODE, async_session, sync_session
    from sqlalchemy.future import select
    import anyio
    
    try:
        if ASYNC_MODE:
            async with async_session() as session:
                query = select(Dealership).where(Dealership.status == "active")
                if brand_prefix:
                    upper_prefix = brand_prefix.strip().upper()
                    query = query.where(Dealership.code.ilike(f"{upper_prefix}%"))
                result = await session.execute(query)
                dealerships = result.scalars().all()
                
                # Fetch active templates
                tpl_res = await session.execute(select(Template).where(Template.status == "active"))
                templates = tpl_res.scalars().all()

                # Fetch brands
                brand_res = await session.execute(select(Brand))
                brands = brand_res.scalars().all()
        else:
            def sync_query():
                with sync_session() as session:
                    q = session.query(Dealership).filter(Dealership.status == "active")
                    if brand_prefix:
                        upper_prefix = brand_prefix.strip().upper()
                        q = q.filter(Dealership.code.ilike(f"{upper_prefix}%"))
                    dealers = q.all()
                    
                    tpls = session.query(Template).filter(Template.status == "active").all()
                    brs = session.query(Brand).all()
                    return dealers, tpls, brs
            dealerships, templates, brands = await anyio.to_thread.run_sync(sync_query)
            
        brand_map = {b.id: b for b in brands}

        # Group templates by dealership code to resolve the best branding template frame
        from collections import defaultdict
        templates_by_code = defaultdict(list)
        for t in templates:
            if t.dealership_code:
                templates_by_code[t.dealership_code.strip().upper()].append(t)
                
        template_map = {}
        for code, t_list in templates_by_code.items():
            best_tpl = resolve_best_branding_template(t_list)
            if best_tpl:
                template_map[code] = best_tpl
        
        def format_url(path: Optional[str]) -> Optional[str]:
            if not path:
                return None
            return f"/{path}" if not path.startswith("/") else path
            
        result_dealers = []
        for d in dealerships:
            brand_obj = brand_map.get(d.brand_id)
            brand_info = {
                "id": brand_obj.id if brand_obj else None,
                "name": brand_obj.name if brand_obj else "Unknown",
                "masterLogoUrl": format_url(brand_obj.logo_url) if (brand_obj and brand_obj.logo_url) else "",
                "logoConfig": brand_obj.logo_config if (brand_obj and brand_obj.logo_config) else {
                    "position": "top-right",
                    "scale": "w-16 md:w-24",
                    "marginX": "right-6",
                    "marginY": "top-6"
                }
            }

            best_tpl = template_map.get(d.code.strip().upper())
            fallback_footer = format_url(best_tpl.template_url_dark or best_tpl.template_url_light) if best_tpl else f"/assets/dealers/{d.code.lower()}_footer.png"
            footer_url = format_url(d.footer_url) if d.footer_url else fallback_footer

            result_dealers.append({
                "id": d.id,
                "brand_id": d.brand_id,
                "name": d.name,
                "code": d.code,
                "contact_email": d.contact_email,
                "phone": d.phone,
                "address": d.address,
                "website": d.website,
                "location": d.location,
                "status": d.status,
                "template_image_url": format_url(best_tpl.template_url_dark or best_tpl.template_url_light) if best_tpl else None,
                "template_url_light": format_url(best_tpl.template_url_light) if best_tpl else None,
                "template_url_dark": format_url(best_tpl.template_url_dark) if best_tpl else None,
                "layout_metadata": best_tpl.layout_metadata if best_tpl else None,
                "safe_zone_bbox": best_tpl.safe_zone_bbox if best_tpl else None,
                "aspect_ratio": best_tpl.aspect_ratio if best_tpl else "4:5",
                "footerUrl": footer_url,
                "brand": brand_info
            })

        return result_dealers
    except Exception as e:
        logger.error(f"Failed to fetch dealerships: {e}")
        raise HTTPException(status_code=500, detail="Database query failed")

@app.get("/api/images/download-branded")
async def download_branded_image(
    generated_image_url: str,
    dealership_code: str,
    template_id: Optional[int] = None
):
    """
    Downloads raw generated image, composites active transparent template from MySQL,
    and returns a StreamingResponse file download.
    """
    from database import Template, ASYNC_MODE, async_session, sync_session
    from sqlalchemy.future import select
    from fastapi.responses import StreamingResponse
    import anyio
    import httpx
    import urllib.parse
    import io
    
    # 1. Database Query: Look up the templates table using dealership_code
    template = None
    try:
        if ASYNC_MODE:
            async with async_session() as session:
                query = select(Template).where(
                    Template.dealership_code.ilike(dealership_code),
                    Template.status == "active"
                )
                if template_id:
                    query = query.where(Template.id == template_id)
                    result = await session.execute(query)
                    template = result.scalars().first()
                else:
                    result = await session.execute(query)
                    template = resolve_best_branding_template(result.scalars().all())
        else:
            def sync_tpl_query():
                with sync_session() as session:
                    q = session.query(Template).filter(
                        Template.dealership_code.ilike(dealership_code),
                        Template.status == "active"
                    )
                    if template_id:
                        return q.filter(Template.id == template_id).first()
                    else:
                        return resolve_best_branding_template(q.all())
            template = await anyio.to_thread.run_sync(sync_tpl_query)
    except Exception as db_err:
        logger.error(f"Branded download: DB lookup failed: {db_err}")

    # 2. Fetch the raw generated image (locally from outputs directory if relative/local, or via HTTP)
    raw_image_bytes = None
    try:
        parsed_url = urllib.parse.urlparse(generated_image_url)
        path_str = parsed_url.path
        
        # Check if local path to outputs
        if path_str.startswith("/static/outputs/"):
            filename = path_str.replace("/static/outputs/", "")
            local_path = os.path.join(OUTPUTS_DIR, filename)
            if os.path.exists(local_path):
                with open(local_path, "rb") as f:
                    raw_image_bytes = f.read()
                    
        if not raw_image_bytes:
            fetch_url = generated_image_url
            if not fetch_url.startswith("http"):
                fetch_url = f"http://localhost:8000{fetch_url}"
                
            async with httpx.AsyncClient() as client:
                resp = await client.get(fetch_url, timeout=15.0)
                if resp.status_code == 200:
                    raw_image_bytes = resp.content
                else:
                    logger.error(f"Failed to fetch image: status code {resp.status_code}")
    except Exception as fetch_err:
        logger.error(f"Branded download: failed to fetch raw image: {fetch_err}")
        
    if not raw_image_bytes:
        raise HTTPException(status_code=400, detail="Could not retrieve raw AI-generated image.")

    # 3. If template exists, perform PIL compositing using smart contrast selection
    if template:
        try:
            layout_metadata = None
            if template.layout_metadata:
                import json
                try:
                    if isinstance(template.layout_metadata, str):
                        layout_metadata = json.loads(template.layout_metadata)
                    else:
                        layout_metadata = template.layout_metadata
                except Exception as json_err:
                    logger.error(f"Error parsing layout metadata: {json_err}")

            # Resolve dynamic brand logo path & config
            from database import Dealership, Brand, ASYNC_MODE, async_session, sync_session
            from sqlalchemy.future import select
            import anyio
            
            brand_logo_path = None
            brand_logo_config = None
            try:
                dealership = None
                brand = None
                if ASYNC_MODE:
                    async with async_session() as session:
                        result = await session.execute(select(Dealership).where(Dealership.code.ilike(dealership_code)))
                        dealership = result.scalars().first()
                        if dealership:
                            brand_res = await session.execute(select(Brand).where(Brand.id == dealership.brand_id))
                            brand = brand_res.scalars().first()
                else:
                    def sync_dealer_query():
                        with sync_session() as session:
                            d = session.query(Dealership).filter(Dealership.code.ilike(dealership_code)).first()
                            b = session.query(Brand).filter(Brand.id == d.brand_id).first() if d else None
                            return d, b
                    dealership, brand = await anyio.to_thread.run_sync(sync_dealer_query)
                    
                if brand and brand.logo_url:
                    brand_logo_path = resolve_local_asset_path(brand.logo_url)
                    brand_logo_config = brand.logo_config
            except Exception as brand_lookup_err:
                logger.error(f"Branded download: failed to resolve brand info: {brand_lookup_err}")

            from services.image_merger import composite_dealership_template
            composite_buffer = await composite_dealership_template(
                raw_image_bytes=raw_image_bytes,
                template_record=template,
                layout_metadata=layout_metadata,
                assets_dir=ASSETS_DIR,
                brand_logo_path=brand_logo_path,
                brand_logo_config=brand_logo_config
            )
            return StreamingResponse(
                composite_buffer,
                media_type="image/jpeg",
                headers={"Content-Disposition": "attachment; filename=branded_banner.jpg"}
            )
        except Exception as compositing_err:
            logger.error(f"Branded download: compositing failed: {compositing_err}")
            
    # 4. Fallback: serve raw image directly
    media_type = "image/png"
    filename = "banner.png"
    if generated_image_url.endswith(".jpg") or generated_image_url.endswith(".jpeg"):
        media_type = "image/jpeg"
        filename = "banner.jpg"
        
    return StreamingResponse(
        io.BytesIO(raw_image_bytes),
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

class MergeRequest(BaseModel):
    base_image_url: str
    dealership_id: int

@app.post("/api/images/merge-on-demand")
async def merge_on_demand(payload: MergeRequest):
    """
    POST endpoint to dynamically composite a transparent dealership template
    over an AI-generated background image on-demand.
    """
    from database import Dealership, Template, Brand, ASYNC_MODE, async_session, sync_session
    from sqlalchemy.future import select
    import anyio
    import httpx
    import urllib.parse
    import io
    from PIL import Image, ImageOps
    
    # 1. Fetch Dealership & Brand
    dealership = None
    brand = None
    try:
        if ASYNC_MODE:
            async with async_session() as session:
                result = await session.execute(select(Dealership).where(Dealership.id == payload.dealership_id))
                dealership = result.scalars().first()
                if dealership:
                    brand_res = await session.execute(select(Brand).where(Brand.id == dealership.brand_id))
                    brand = brand_res.scalars().first()
        else:
            def sync_dealer_query():
                with sync_session() as session:
                    d = session.query(Dealership).filter(Dealership.id == payload.dealership_id).first()
                    b = session.query(Brand).filter(Brand.id == d.brand_id).first() if d else None
                    return d, b
            dealership, brand = await anyio.to_thread.run_sync(sync_dealer_query)
    except Exception as db_err:
        logger.error(f"On-demand merge: Dealer/Brand DB lookup failed: {db_err}")
        raise HTTPException(status_code=500, detail="Database query failed.")

    if not dealership:
        raise HTTPException(status_code=404, detail="Dealership profile not found.")

    # 2. Fetch Active Template for Dealership
    template = None
    try:
        if ASYNC_MODE:
            async with async_session() as session:
                result = await session.execute(
                    select(Template).where(
                        Template.dealership_code == dealership.code,
                        Template.status == "active"
                    )
                )
                template = resolve_best_branding_template(result.scalars().all())
        else:
            def sync_tpl_query():
                with sync_session() as session:
                    active_templates = session.query(Template).filter(
                        Template.dealership_code == dealership.code,
                        Template.status == "active"
                    ).all()
                    return resolve_best_branding_template(active_templates)
            template = await anyio.to_thread.run_sync(sync_tpl_query)
    except Exception as db_err:
        logger.error(f"On-demand merge: Template DB lookup failed: {db_err}")
        raise HTTPException(status_code=500, detail="Database query failed.")

    if not template or not (template.template_url_light or template.template_url_dark):
        raise HTTPException(status_code=404, detail="Active template not found for this dealership.")

    # 3. Fetch/Download Base AI Image
    raw_image_bytes = None
    try:
        parsed_url = urllib.parse.urlparse(payload.base_image_url)
        path_str = parsed_url.path
        
        # Check if local path to outputs
        if path_str.startswith("/static/outputs/"):
            filename = path_str.replace("/static/outputs/", "")
            local_path = os.path.join(OUTPUTS_DIR, filename)
            if os.path.exists(local_path):
                with open(local_path, "rb") as f:
                    raw_image_bytes = f.read()
                    
        if not raw_image_bytes:
            fetch_url = payload.base_image_url
            if not fetch_url.startswith("http"):
                fetch_url = f"http://localhost:8000{fetch_url}"
                
            async with httpx.AsyncClient() as client:
                resp = await client.get(fetch_url, timeout=15.0)
                if resp.status_code == 200:
                    raw_image_bytes = resp.content
                else:
                    logger.error(f"On-demand merge: Failed to fetch image, status code {resp.status_code}")
    except Exception as fetch_err:
        logger.error(f"On-demand merge: Failed to download base image: {fetch_err}")
        raise HTTPException(status_code=400, detail="Base image URL is unreachable or invalid.")

    if not raw_image_bytes:
        raise HTTPException(status_code=400, detail="Could not retrieve base AI-generated image.")

    # 4. Composite Images Using Pillow (PIL)
    try:
        layout_metadata = None
        if template.layout_metadata:
            import json
            try:
                if isinstance(template.layout_metadata, str):
                    layout_metadata = json.loads(template.layout_metadata)
                else:
                    layout_metadata = template.layout_metadata
            except Exception as json_err:
                logger.error(f"Error parsing layout metadata: {json_err}")

        brand_logo_path = None
        brand_logo_config = None
        if brand and brand.logo_url:
            brand_logo_path = resolve_local_asset_path(brand.logo_url)
            brand_logo_config = brand.logo_config

        from services.image_merger import composite_dealership_template
        composite_buffer = await composite_dealership_template(
            raw_image_bytes=raw_image_bytes,
            template_record=template,
            layout_metadata=layout_metadata,
            assets_dir=ASSETS_DIR,
            brand_logo_path=brand_logo_path,
            brand_logo_config=brand_logo_config
        )
        return StreamingResponse(
            composite_buffer,
            media_type="image/jpeg",
            headers={"Content-Disposition": 'attachment; filename="branded_campaign.jpg"'}
        )
    except Exception as merge_err:
        logger.error(f"On-demand merge: Image compositing failed: {merge_err}")
        raise HTTPException(status_code=500, detail="Image compositing failed.")

# Temporary test-db endpoint removed as per cleanup instructions.

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


