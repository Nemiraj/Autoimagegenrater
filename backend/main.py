# Reload trigger: model selection changed to GPT Image 2
import os
import re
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
    """Fetch all available client profiles dynamically from MongoDB."""
    from database import db, doc_to_model, get_all_clients, Brand, Template
    import anyio

    try:
        # Fetch brands and active templates to resolve nested configs
        brands_cursor = db.brands.find({})
        brands_docs = await brands_cursor.to_list(length=1000)
        brands = [doc_to_model(b, Brand) for b in brands_docs]

        templates_cursor = db.templates.find({"status": "active"})
        templates_docs = await templates_cursor.to_list(length=1000)
        templates = [doc_to_model(t, Template) for t in templates_docs]

        brand_map = {}
        brand_map_objs = {}
        brand_prefix_map = {}
        for b in brands:
            if b.id is not None:
                brand_map[str(b.id)] = b.name
                brand_map_objs[str(b.id)] = b
                try:
                    brand_map[int(b.id)] = b.name
                    brand_map_objs[int(b.id)] = b
                except Exception:
                    pass
            if b.code_prefix:
                brand_prefix_map[b.code_prefix.strip().upper()] = b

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
                prefix = client.code.split("-")[0].strip().upper()
                brand_obj = brand_prefix_map.get(prefix)
                if brand_obj:
                    return brand_obj.name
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
            brand_obj = brand_map_objs.get(str(client.brand_id)) or brand_map_objs.get(client.brand_id)
            if not brand_obj and client.code:
                prefix = client.code.split("-")[0].strip().upper()
                brand_obj = brand_prefix_map.get(prefix)
                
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
        from database import db, doc_to_model, model_to_doc, serialize_doc, get_id_filter, Brand, Dealership, Template, Task, Festival
        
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

        brand_doc = None
        if client.brand_id:
            brand_doc = await db.brands.find_one({"_id": get_id_filter(client.brand_id)})
        if not brand_doc and client.code:
            prefix = client.code.split("-")[0].strip().upper()
            brand_doc = await db.brands.find_one({"code_prefix": {"$regex": f"^{re.escape(prefix)}$", "$options": "i"}})
        brand = doc_to_model(brand_doc, Brand)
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
    from database import db, doc_to_model, model_to_doc, serialize_doc, get_id_filter, Brand, Dealership, Template, Task, Festival
    import anyio

    try:
        tasks_cursor = db.tasks.find({"campaign_id": campaign_id})
        tasks_docs = await tasks_cursor.to_list(length=1000)
        tasks = [doc_to_model(t, Task) for t in tasks_docs]
        
        if not tasks:
            raise HTTPException(status_code=404, detail="Campaign not found")
            
        first_task = tasks[0]
        client_id = first_task.client_id
        client = await get_client_profile(client_id)
        brand = None
        if client:
            brand_doc = None
            if client.brand_id:
                brand_doc = await db.brands.find_one({"_id": get_id_filter(client.brand_id)})
            if not brand_doc and client.code:
                prefix = client.code.split("-")[0].strip().upper()
                brand_doc = await db.brands.find_one({"code_prefix": {"$regex": f"^{re.escape(prefix)}$", "$options": "i"}})
            brand = doc_to_model(brand_doc, Brand)
            client_name = f"{brand.name if brand else 'Unknown'} ({client.name})"
        else:
            client_name = "Unknown Client"

        total_tasks = len(tasks)
        completed_tasks = sum(1 for t in tasks if t.status in ("Completed", "Failed"))

        # Determine overall status: 'completed' if all are done, 'processing' otherwise
        overall_status = "completed" if completed_tasks == total_tasks else "processing"

        images = []
        for task in tasks:
            images.append({
                "id": task.task_id,
                "month": task.month,
                "festival_name": getattr(task, "festival_name", ""),
                "model": task.model,
                "prompt": task.final_prompt,
                "image_url": task.result_url if task.status == "Completed" else "",
                "status": task.status,
                "seed": getattr(task, "seed", None),
                "content_type_name": getattr(task, "content_type_name", "Sales Poster") or "Sales Poster"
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
async def download_zip(campaign_id: str, dealership_id: Optional[str] = None):
    """Compile all generated campaign image files into a single .ZIP package, optionally applying dealership branding templates."""
    from database import db, doc_to_model, model_to_doc, serialize_doc, get_id_filter, Brand, Dealership, Template, Task, Festival
    import anyio
    from PIL import Image, ImageOps

    # Find dealership and active template if dealership_id is provided
    template_path = None
    brand = None
    if dealership_id:
        try:
            dealership = None
            dealership_doc = await db.dealerships.find_one({"_id": get_id_filter(dealership_id)})
            dealership = doc_to_model(dealership_doc, Dealership)

            if dealership:
                template = None
                logo_record = None
                
                # Fetch templates from MongoDB matching dealership.code
                templates_cursor = db.templates.find({
                    "dealership_code": dealership.code,
                    "status": "active"
                })
                templates_docs = await templates_cursor.to_list(length=1000)
                all_templates = [doc_to_model(t, Template) for t in templates_docs]
                
                template = resolve_best_branding_template(all_templates)
                logo_record = next((t for t in all_templates if "logo" in t.name.lower()), None)
                
                # Fetch brand from MongoDB with fallback to code prefix
                brand_doc = None
                if dealership.brand_id:
                    brand_doc = await db.brands.find_one({"_id": get_id_filter(dealership.brand_id)})
                if not brand_doc and dealership.code:
                    prefix = dealership.code.split("-")[0].strip().upper()
                    brand_doc = await db.brands.find_one({"code_prefix": {"$regex": f"^{re.escape(prefix)}$", "$options": "i"}})
                brand = doc_to_model(brand_doc, Brand)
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
                    filename = os.path.basename(image_url)
                    final_path = os.path.join(OUTPUTS_DIR, "final", filename)
                    raw_path = os.path.join(OUTPUTS_DIR, filename)
                    
                    clean_fest = task.festival_name.replace(" ", "_").replace("/", "_")
                    clean_model = task.model.replace(" ", "_").replace("/", "_")
                    zip_filename = f"{clean_fest}_{clean_model}_{idx}.png"
                    
                    try:
                        # Determine if we can package the pre-composed final image directly
                        use_precomposed = True
                        if dealership_id:
                            if task.dealer_id and int(task.dealer_id) != int(dealership_id):
                                use_precomposed = False
                        
                        if use_precomposed and os.path.exists(final_path):
                            zip_file.write(final_path, zip_filename)
                        elif os.path.exists(raw_path):
                            if template:
                                # Package the dynamically merged/branded image
                                with open(raw_path, "rb") as f:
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
                                dealership_info = {
                                    "name": dealership.name,
                                    "phone": dealership.phone,
                                    "address": dealership.address,
                                    "website": dealership.website
                                } if dealership else None
                                composite_buffer = await composite_dealership_template(
                                    raw_image_bytes=raw_image_bytes,
                                    template_record=template,
                                    layout_metadata=layout_metadata,
                                    assets_dir=ASSETS_DIR,
                                    brand_logo_path=brand_logo_path,
                                    brand_logo_config=brand_logo_config,
                                    headline_text=task.headline,
                                    subheadline_text=task.subheadline,
                                    offer_text=task.offer_text,
                                    dealership_info=dealership_info,
                                    brand_name=brand.name if brand else None,
                                    logo_record=logo_record
                                )
                                zip_file.writestr(zip_filename, composite_buffer.read())
                            else:
                                zip_file.write(raw_path, zip_filename)
                        else:
                            # Fallback if raw path is missing but final exists
                            if os.path.exists(final_path):
                                zip_file.write(final_path, zip_filename)
                    except Exception as e:
                        logger.error(f"Error packing images for task {filename} into ZIP: {e}")

        zip_buffer.seek(0)

        filename_prefix = f"branded_{dealership_id}_" if (dealership_id and not use_precomposed) else ""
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
    from database import db, doc_to_model, model_to_doc, serialize_doc, get_id_filter, Brand, Dealership, Template, Task, Festival
    import anyio
    
    try:
        brands_cursor = db.brands.find({})
        brands_docs = await brands_cursor.to_list(length=1000)
        brands = [doc_to_model(b, Brand) for b in brands_docs]
            
        return [
            {
                "_id": b.id,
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
async def update_brand_config(brand_id: str, payload: BrandConfigPayload):
    from database import db, doc_to_model, model_to_doc, serialize_doc, get_id_filter, Brand, Dealership, Template, Task, Festival
    import anyio
    
    try:
        update_fields = {"logo_config": payload.logo_config}
        if payload.logo_url is not None:
            update_fields["logo_url"] = payload.logo_url
            
        res = await db.brands.update_one({"_id": get_id_filter(brand_id)}, {"$set": update_fields})
        if res.matched_count == 0:
            raise HTTPException(status_code=404, detail="Brand not found")
            
        return {"success": True, "message": "Brand configuration updated successfully."}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update brand config: {e}")
        raise HTTPException(status_code=500, detail="Database write failed")

@app.post("/api/brands/{brand_id}/upload-logo")
async def upload_brand_logo(brand_id: str, file: UploadFile = File(...)):
    from database import db, doc_to_model, model_to_doc, serialize_doc, get_id_filter, Brand, Dealership, Template, Task, Festival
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
        
        res = await db.brands.update_one({"_id": get_id_filter(brand_id)}, {"$set": {"logo_url": logo_url}})
        if res.matched_count == 0:
            raise HTTPException(status_code=404, detail="Brand not found")
            
        return {"success": True, "logo_url": logo_url}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to upload brand logo: {e}")
        raise HTTPException(status_code=500, detail="File upload failed")

@app.get("/api/dealerships")
async def get_dealerships(brand_prefix: Optional[str] = None):
    """Fetch active dealerships asynchronously from MongoDB, optionally filtered by brand_prefix."""
    from database import db, doc_to_model, model_to_doc, serialize_doc, get_id_filter, Brand, Dealership, Template, Task, Festival
    import anyio
    
    try:
        query = {"status": "active"}
        if brand_prefix:
            upper_prefix = brand_prefix.strip().upper()
            # To handle mismatched brand_id fields, look up brand IDs matching the prefix/name/ID
            matched_brands_cursor = db.brands.find({
                "$or": [
                    {"code_prefix": {"$regex": f"^{re.escape(upper_prefix)}$", "$options": "i"}},
                    {"name": {"$regex": f"^{re.escape(upper_prefix)}$", "$options": "i"}},
                    {"_id": get_id_filter(brand_prefix)}
                ]
            })
            matched_brands = await matched_brands_cursor.to_list(length=20)
            brand_ids_expanded = []
            for b in matched_brands:
                brand_ids_expanded.append(b["_id"])
                try:
                    brand_ids_expanded.append(str(b["_id"]))
                except Exception:
                    pass
                try:
                    brand_ids_expanded.append(int(b["_id"]))
                except Exception:
                    pass
            
            query["$or"] = [
                {"code": {"$regex": f"^{re.escape(upper_prefix)}", "$options": "i"}},
                {"brand_id": {"$in": brand_ids_expanded}}
            ]
        
        dealerships_cursor = db.dealerships.find(query)
        dealerships_docs = await dealerships_cursor.to_list(length=1000)
        dealerships = [doc_to_model(d, Dealership) for d in dealerships_docs]
        
        templates_cursor = db.templates.find({"status": "active"})
        templates_docs = await templates_cursor.to_list(length=1000)
        templates = [doc_to_model(t, Template) for t in templates_docs]
        
        brands_cursor = db.brands.find({})
        brands_docs = await brands_cursor.to_list(length=1000)
        brands = [doc_to_model(b, Brand) for b in brands_docs]
        
        brand_map = {}
        brand_prefix_map = {}
        for b in brands:
            if b.id is not None:
                brand_map[str(b.id)] = b
                try:
                    brand_map[int(b.id)] = b
                except Exception:
                    pass
            if b.code_prefix:
                brand_prefix_map[b.code_prefix.strip().upper()] = b

        # Group templates by dealership code to resolve the best branding template frame & custom logo
        from collections import defaultdict
        templates_by_code = defaultdict(list)
        for t in templates:
            if t.dealership_code:
                templates_by_code[t.dealership_code.strip().upper()].append(t)
                
        template_map = {}
        logo_map = {}
        for code, t_list in templates_by_code.items():
            best_tpl = resolve_best_branding_template(t_list)
            if best_tpl:
                template_map[code] = best_tpl
            logo_tpl = next((t for t in t_list if "logo" in t.name.lower()), None)
            if logo_tpl:
                logo_map[code] = logo_tpl
        
        def format_url(path: Optional[str]) -> Optional[str]:
            if not path:
                return None
            return f"/{path}" if not path.startswith("/") else path
            
        result_dealers = []
        for d in dealerships:
            brand_obj = brand_map.get(str(d.brand_id)) or brand_map.get(d.brand_id)
            if not brand_obj and d.code:
                prefix = d.code.split("-")[0].strip().upper()
                brand_obj = brand_prefix_map.get(prefix)
                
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
            logo_tpl = logo_map.get(d.code.strip().upper())
            fallback_footer = format_url(best_tpl.template_url_dark or best_tpl.template_url_light) if best_tpl else f"/assets/dealers/{d.code.lower()}_footer.png"
            footer_url = format_url(d.footer_url) if d.footer_url else fallback_footer

            result_dealers.append({
                "_id": d.id,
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
                "logo_image_url": format_url(logo_tpl.template_url_dark or logo_tpl.template_url_light) if logo_tpl else brand_info["masterLogoUrl"],
                "logo_url_light": format_url(logo_tpl.template_url_light) if logo_tpl else brand_info["masterLogoUrl"],
                "logo_url_dark": format_url(logo_tpl.template_url_dark) if logo_tpl else brand_info["masterLogoUrl"],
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
    from database import db, doc_to_model, model_to_doc, serialize_doc, get_id_filter, Brand, Dealership, Template, Task, Festival
    
    from fastapi.responses import StreamingResponse
    import anyio
    import httpx
    import urllib.parse
    import io
    
    parsed_url = urllib.parse.urlparse(generated_image_url)
    path_str = parsed_url.path
    filename = os.path.basename(path_str)
    
    final_path = os.path.join(OUTPUTS_DIR, "final", filename)
    raw_path = os.path.join(OUTPUTS_DIR, filename)
    
    task_id = os.path.splitext(filename)[0]
    
    # 1. Determine if we can serve the pre-composed final image directly
    use_precomposed = False
    try:
        task_doc = await db.tasks.find_one({"task_id": task_id})
        task_record = doc_to_model(task_doc, Task) if task_doc else None
            
        if task_record:
            dealer_code = None
            dealer_doc = await db.dealerships.find_one({"_id": get_id_filter(task_record.dealer_id)})
            dealer = doc_to_model(dealer_doc, Dealership) if dealer_doc else None
            dealer_code = dealer.code if dealer else None
                
            if dealer_code and dealer_code.strip().lower() == dealership_code.strip().lower():
                # Check if template_id is provided and if it matches task template
                if not template_id or int(template_id) == int(task_record.template_id or 0):
                    use_precomposed = True
    except Exception as e:
        logger.warning(f"Error checking pre-composed task matching in download: {e}")
        
    if use_precomposed and os.path.exists(final_path):
        logger.info(f"Serving pre-composed final branded image from {final_path}")
        return StreamingResponse(
            open(final_path, "rb"),
            media_type="image/png",
            headers={"Content-Disposition": f"attachment; filename=branded_{filename}"}
        )

    # If different dealership/template requested, perform dynamic compositing
    # 1. Database Query: Look up the templates table using dealership_code
    template = None
    logo_record = None
    try:
        templates_cursor = db.templates.find({
            "dealership_code": {"$regex": f"^{re.escape(dealership_code)}$", "$options": "i"},
            "status": "active"
        })
        templates_docs = await templates_cursor.to_list(length=1000)
        all_templates = [doc_to_model(t, Template) for t in templates_docs]
        
        logo_record = next((t for t in all_templates if "logo" in t.name.lower()), None)
        if template_id:
            template = next((t for t in all_templates if str(t.id) == str(template_id)), None)
        else:
            template = resolve_best_branding_template(all_templates)
    except Exception as db_err:
        logger.error(f"Branded download: DB lookup failed: {db_err}")

    # 2. Fetch the raw generated image (locally from outputs directory if relative/local, or via HTTP)
    raw_image_bytes = None
    try:
        # Check if local path to outputs
        if path_str.startswith("/static/outputs/"):
            clean_filename = path_str.replace("/static/outputs/", "")
            if clean_filename.startswith("final/"):
                clean_filename = clean_filename.replace("final/", "", 1)
            local_path = os.path.join(OUTPUTS_DIR, clean_filename)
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
            from database import db, doc_to_model, model_to_doc, serialize_doc, get_id_filter, Brand, Dealership, Template, Task, Festival
            
            import anyio
            
            brand_logo_path = None
            brand_logo_config = None
            try:
                dealership = None
                brand = None
                dealership_doc = await db.dealerships.find_one({
                    "code": {"$regex": f"^{re.escape(dealership_code)}$", "$options": "i"}
                })
                dealership = doc_to_model(dealership_doc, Dealership) if dealership_doc else None
                if dealership:
                    brand_doc = None
                    if dealership.brand_id:
                        brand_doc = await db.brands.find_one({"_id": get_id_filter(dealership.brand_id)})
                    if not brand_doc and dealership.code:
                        prefix = dealership.code.split("-")[0].strip().upper()
                        brand_doc = await db.brands.find_one({"code_prefix": {"$regex": f"^{re.escape(prefix)}$", "$options": "i"}})
                    brand = doc_to_model(brand_doc, Brand)
                    
                if brand and brand.logo_url:
                    brand_logo_path = resolve_local_asset_path(brand.logo_url)
                    brand_logo_config = brand.logo_config
            except Exception as brand_lookup_err:
                logger.error(f"Branded download: failed to resolve brand info: {brand_lookup_err}")

            # Search for a matching task to fetch headline, subheadline, and offer_text
            task_record = None
            try:
                task_doc = await db.tasks.find_one({"task_id": task_id})
                task_record = doc_to_model(task_doc, Task) if task_doc else None
            except Exception as query_err:
                logger.warning(f"Could not find matching task for text overlay: {query_err}")

            dealership_info = {
                "name": dealership.name,
                "phone": dealership.phone,
                "address": dealership.address,
                "website": dealership.website
            } if dealership else None

            from services.image_merger import composite_dealership_template
            composite_buffer = await composite_dealership_template(
                raw_image_bytes=raw_image_bytes,
                template_record=template,
                layout_metadata=layout_metadata,
                assets_dir=ASSETS_DIR,
                brand_logo_path=brand_logo_path,
                brand_logo_config=brand_logo_config,
                headline_text=task_record.headline if task_record else None,
                subheadline_text=task_record.subheadline if task_record else None,
                offer_text=task_record.offer_text if task_record else None,
                dealership_info=dealership_info,
                brand_name=brand.name if brand else None,
                logo_record=logo_record
            )
            return StreamingResponse(
                composite_buffer,
                media_type="image/jpeg",
                headers={"Content-Disposition": f"attachment; filename=branded_{filename}"}
            )
        except Exception as compositing_err:
            logger.error(f"Branded download: compositing failed: {compositing_err}")
            
    # 4. Fallback: serve raw image directly
    media_type = "image/png"
    if filename.endswith(".jpg") or filename.endswith(".jpeg"):
        media_type = "image/jpeg"
        
    return StreamingResponse(
        io.BytesIO(raw_image_bytes),
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

class MergeRequest(BaseModel):
    base_image_url: str
    dealership_id: str

@app.post("/api/images/merge-on-demand")
async def merge_on_demand(payload: MergeRequest):
    """
    POST endpoint to dynamically composite a transparent dealership template
    over an AI-generated background image on-demand.
    """
    from database import db, doc_to_model, model_to_doc, serialize_doc, get_id_filter, Brand, Dealership, Template, Task, Festival
    import anyio
    import httpx
    import urllib.parse
    import io
    from PIL import Image, ImageOps
    
    # 1. Fetch Dealership & Brand
    dealership = None
    brand = None
    try:
        dealership_doc = await db.dealerships.find_one({"_id": get_id_filter(payload.dealership_id)})
        dealership = doc_to_model(dealership_doc, Dealership)
        brand = None
        if dealership:
            brand_doc = None
            if dealership.brand_id:
                brand_doc = await db.brands.find_one({"_id": get_id_filter(dealership.brand_id)})
            if not brand_doc and dealership.code:
                prefix = dealership.code.split("-")[0].strip().upper()
                brand_doc = await db.brands.find_one({"code_prefix": {"$regex": f"^{re.escape(prefix)}$", "$options": "i"}})
            brand = doc_to_model(brand_doc, Brand)
    except Exception as db_err:
        logger.error(f"On-demand merge: Dealer/Brand DB lookup failed: {db_err}")
        raise HTTPException(status_code=500, detail="Database query failed.")

    if not dealership:
        raise HTTPException(status_code=404, detail="Dealership profile not found.")

    # 2. Fetch Active Template for Dealership
    template = None
    logo_record = None
    try:
        templates_cursor = db.templates.find({
            "dealership_code": dealership.code,
            "status": "active"
        })
        templates_docs = await templates_cursor.to_list(length=1000)
        all_templates = [doc_to_model(t, Template) for t in templates_docs]
        
        template = resolve_best_branding_template(all_templates)
        logo_record = next((t for t in all_templates if "logo" in t.name.lower()), None)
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
            if filename.startswith("final/"):
                filename = filename.replace("final/", "", 1)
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

        # Search for a matching task to fetch headline, subheadline, and offer_text
        task_record = None
        try:
            filename_base = os.path.basename(path_str)
            task_id = os.path.splitext(filename_base)[0]
            task_doc = await db.tasks.find_one({"task_id": task_id})
            task_record = doc_to_model(task_doc, Task) if task_doc else None
        except Exception as query_err:
            logger.warning(f"Could not find matching task for text overlay: {query_err}")

        dealership_info = {
            "name": dealership.name,
            "phone": dealership.phone,
            "address": dealership.address,
            "website": dealership.website
        } if dealership else None

        from services.image_merger import composite_dealership_template
        composite_buffer = await composite_dealership_template(
            raw_image_bytes=raw_image_bytes,
            template_record=template,
            layout_metadata=layout_metadata,
            assets_dir=ASSETS_DIR,
            brand_logo_path=brand_logo_path,
            brand_logo_config=brand_logo_config,
            headline_text=task_record.headline if task_record else None,
            subheadline_text=task_record.subheadline if task_record else None,
            offer_text=task_record.offer_text if task_record else None,
            dealership_info=dealership_info,
            brand_name=brand.name if brand else None,
            logo_record=logo_record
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

@app.post("/api/templates/upload")
async def upload_dealership_template(
    dealership_code: str,
    name: str,
    aspect_ratio: str,
    file: UploadFile = File(...)
):
    """
    Onboard a client template image:
    1. Saves file in assets/dealers/.
    2. Runs template layout analyzer to detect transparent hero, solid footer, logo corners.
    3. Registers layout parameters in MySQL templates table.
    """
    from database import db, doc_to_model, model_to_doc, serialize_doc, get_id_filter, Brand, Dealership, Template, Task, Festival
    import anyio
    import shutil
    from services.template_analyzer import analyze_template_layout
    
    extension = os.path.splitext(file.filename)[1]
    if extension.lower() not in (".png", ".psd"):
         raise HTTPException(status_code=400, detail="Invalid template format. Only PNG or PSD files are allowed.")
         
    # Ensure dealers directory exists in ASSETS_DIR
    dealers_dir = os.path.join(ASSETS_DIR, "dealers")
    os.makedirs(dealers_dir, exist_ok=True)
    
    unique_filename = f"{dealership_code.lower()}_{uuid.uuid4().hex[:8]}{extension}"
    dest_path = os.path.join(dealers_dir, unique_filename)
    
    try:
        # Save file to disk
        with open(dest_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        relative_url = f"assets/dealers/{unique_filename}"
        
        # Analyze template image using layout engine
        coords = analyze_template_layout(dest_path)
        
        # Deactivate existing template for this dealership if any, keeping schema clean
        await db.templates.update_many(
            {"dealership_code": dealership_code, "status": "active"},
            {"$set": {"status": "inactive"}}
        )
            
        # Create template database entry
        template_obj = Template(
            name=name,
            dealership_code=dealership_code,
            template_url_light=relative_url,
            template_url_dark=relative_url,
            status="active",
            aspect_ratio=aspect_ratio,
            canvas_width=coords.get("canvas_width", 1080),
            canvas_height=coords.get("canvas_height", 1350),
            hero_x=coords.get("hero_x", 0),
            hero_y=coords.get("hero_y", 0),
            hero_width=coords.get("hero_width", 1080),
            hero_height=coords.get("hero_height", 1350),
            headline_x=coords.get("headline_x", int(1080 * 0.06)),
            headline_y=coords.get("headline_y", int(1350 * 0.08)),
            headline_width=coords.get("headline_width", int(1080 * 0.65)),
            headline_height=coords.get("headline_height", int(1350 * 0.15)),
            subheadline_x=coords.get("subheadline_x", int(1080 * 0.06)),
            subheadline_y=coords.get("subheadline_y", int(1350 * 0.24)),
            logo_x=coords.get("logo_x", int(1080 * 0.75)),
            logo_y=coords.get("logo_y", int(1350 * 0.05)),
            logo_width=coords.get("logo_width", int(1080 * 0.20)),
            logo_height=coords.get("logo_height", int(1350 * 0.09)),
            offer_x=coords.get("offer_x", int(1080 * 0.06)),
            offer_y=coords.get("offer_y", int(1350 * 0.42)),
            offer_width=coords.get("offer_width", int(1080 * 0.38)),
            offer_height=coords.get("offer_height", int(1350 * 0.24)),
            footer_x=coords.get("footer_x", 0),
            footer_y=coords.get("footer_y", int(1350 * 0.85)),
            footer_width=coords.get("footer_width", 1080),
            footer_height=coords.get("footer_height", int(1350 * 0.15)),
            overlay_png=relative_url
        )
        
        doc = model_to_doc(template_obj)
        res = await db.templates.insert_one(doc)
        template_obj._id = str(res.inserted_id)
        template_obj.id = str(res.inserted_id)
            
        return {
            "success": True,
            "message": "Template layout uploaded and analyzed successfully.",
            "template": {
                "id": template_obj.id,
                "name": template_obj.name,
                "dealership_code": template_obj.dealership_code,
                "template_url": f"/{relative_url}",
                "aspect_ratio": template_obj.aspect_ratio,
                "canvas_width": template_obj.canvas_width,
                "canvas_height": template_obj.canvas_height,
                "hero": {"x": template_obj.hero_x, "y": template_obj.hero_y, "w": template_obj.hero_width, "h": template_obj.hero_height},
                "headline": {"x": template_obj.headline_x, "y": template_obj.headline_y, "w": template_obj.headline_width, "h": template_obj.headline_height},
                "subheadline": {"x": template_obj.subheadline_x, "y": template_obj.subheadline_y},
                "logo": {"x": template_obj.logo_x, "y": template_obj.logo_y, "w": template_obj.logo_width, "h": template_obj.logo_height},
                "offer": {"x": template_obj.offer_x, "y": template_obj.offer_y, "w": template_obj.offer_width, "h": template_obj.offer_height},
                "footer": {"x": template_obj.footer_x, "y": template_obj.footer_y, "w": template_obj.footer_width, "h": template_obj.footer_height}
            }
        }
    except Exception as e:
        logger.error(f"Template upload & analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {e}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


