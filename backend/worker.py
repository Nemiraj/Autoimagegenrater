# Reload trigger: model selection changed to GPT Image 2
import os
from dotenv import load_dotenv
load_dotenv()
import logging
import requests
import time
from typing import Any, Optional, List, Dict
import json
import base64

# Import SQLAlchemy sync connection pools to guarantee thread safety inside worker threads
from database import sync_db, doc_to_model, model_to_doc, Dealership, Brand, Template, Task
from bson import ObjectId

# Config logging
logger = logging.getLogger(__name__)

# Output directory mimicking cloud storage locally
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)
FINAL_OUTPUT_DIR = os.path.join(OUTPUT_DIR, "final")
os.makedirs(FINAL_OUTPUT_DIR, exist_ok=True)
LOGOS_DIR = os.path.join(os.path.dirname(__file__), "logos")
parent_assets_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets"))
if os.path.exists(parent_assets_dir) and os.path.isdir(parent_assets_dir):
    ASSETS_DIR = parent_assets_dir
else:
    ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")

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

# Resilient Import for Celery
try:
    from celery import Celery
    CELERY_AVAILABLE = True
except ImportError:
    Celery = None
    CELERY_AVAILABLE = False

# Setup Celery Configuration
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
if CELERY_AVAILABLE:
    celery_app = Celery("tasks", broker=REDIS_URL, backend=REDIS_URL)
    celery_app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
    )
else:
    # Dummy placeholder so FastAPI compiles without Celery package installed
    class DummyCelery:
        def task(self, *args, **kwargs):
            return lambda fn: fn
    celery_app = DummyCelery()

def resolve_best_branding_template(templates: list) -> Optional[object]:
    if not templates:
        return None
    # 0. Prioritize layout templates with 4:5 aspect ratio
    for t in templates:
        if getattr(t, "aspect_ratio", "") == "4:5" and "logo" not in t.name.lower():
            return t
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

def parse_layout_metadata(raw_meta) -> Optional[dict]:
    if not raw_meta:
        return None
    if isinstance(raw_meta, dict):
        return raw_meta
    if isinstance(raw_meta, str):
        try:
            return json.loads(raw_meta)
        except Exception as e:
            logger.error(f"Error decoding layout_metadata JSON string: {e}")
    return None

def get_layout_metadata_fallback(brand_name: str) -> dict:
    brand_lower = brand_name.lower().strip()
    if "volkswagen" in brand_lower or "vw" in brand_lower:
        return {
            "layout_type": "horizontal_split",
            "safe_zone": "middle",
            "negative_space_top": "35%",
            "negative_space_bottom": "25%",
            "negative_space_left": "0%",
            "negative_space_right": "0%"
        }
    elif "toyota" in brand_lower:
        return {
            "layout_type": "vertical_split",
            "safe_zone": "right",
            "negative_space_top": "0%",
            "negative_space_bottom": "0%",
            "negative_space_left": "40%",
            "negative_space_right": "0%"
        }
    elif "tata" in brand_lower:
        return {
            "layout_type": "horizontal_split",
            "safe_zone": "middle",
            "negative_space_top": "0%",
            "negative_space_bottom": "30%",
            "negative_space_left": "0%",
            "negative_space_right": "0%"
        }
    elif "ford" in brand_lower:
        return {
            "layout_type": "asymmetrical",
            "safe_zone": "bottom_right",
            "negative_space_top": "30%",
            "negative_space_bottom": "0%",
            "negative_space_left": "35%",
            "negative_space_right": "0%"
        }
    else:
        return {
            "layout_type": "horizontal_split",
            "safe_zone": "middle",
            "negative_space_top": "20%",
            "negative_space_bottom": "20%",
            "negative_space_left": "0%",
            "negative_space_right": "0%"
        }

def get_sd_dimensions(aspect_ratio: str):
    if aspect_ratio == "4:5":
        return {"width": 896, "height": 1152}
    elif aspect_ratio == "16:9":
        return {"width": 1344, "height": 768}
    else:
        return {"width": 1024, "height": 1024}

def execute_generate_controlnet_image(prompt: str, negative_prompt: str, base64_image: str, layout_metadata: dict = None, aspect_ratio: str = "1:1", seed: Optional[int] = None) -> tuple:
    """
    Generates an image via pollinations.ai using the user's API key.
    
    Structure of mock ControlNet Stable Diffusion payload:
    {
      "prompt": prompt,
      "negative_prompt": negative_prompt + ", deformed, blurry, ugly",
      "image": base64_image,
      "controlnet_model": "canny"
    }
    """
    # Check if the prompt contains concatenated concepts (slashes) and needs prompt blending
    if "/" in prompt or " / " in prompt:
        import asyncio
        from services.openai_service import sanitize_and_blend_prompt
        logger.info(f"Worker: Concatenated prompt detected. Running through LLM Prompt Blender: '{prompt[:80]}...'")
        try:
            blended = asyncio.run(sanitize_and_blend_prompt([prompt]))
            if blended:
                prompt = blended
                logger.info(f"Worker: Prompt Blender output: '{prompt}'")
        except Exception as blend_err:
            logger.error(f"Worker: Prompt Blender failed: {blend_err}. Using original prompt.")

    layout_type = None
    safe_zone = None
    if layout_metadata:
        layout_type = layout_metadata.get("layout_type")
        safe_zone = layout_metadata.get("safe_zone")

    # 1. Dynamic Prompt Modifier Injection based on safe_zone
    modifier = ", centered composition, car in the middle"
    if safe_zone == "middle":
        top_pct = layout_metadata.get("negative_space_top", "0%")
        bot_pct = layout_metadata.get("negative_space_bottom", "0%")
        try:
            top_val = int(top_pct.replace("%", "")) if isinstance(top_pct, str) else int(top_pct or 0)
            bot_val = int(bot_pct.replace("%", "")) if isinstance(bot_pct, str) else int(bot_pct or 0)
        except Exception:
            top_val = 0
            bot_val = 0
            
        if top_val > 0 and bot_val > 0:
            modifier = ", centered composition, car placed in the middle, safe zone, clean background scenery at the top and bottom"
        elif bot_val > 0:
            modifier = ", composition with car in the upper-middle, clean background scenery at the bottom"
        elif top_val > 0:
            modifier = ", composition with car in the lower-middle, clean background scenery at the top"
        else:
            modifier = ", centered composition, car placed in the middle, safe zone"
    elif safe_zone == "right":
        modifier = ", offset composition, car placed on the right side, empty negative space on the left"
    elif safe_zone == "bottom_right":
        modifier = ", asymmetrical composition, car in the bottom right, negative space at top and left"
        
    modified_prompt = prompt.rstrip(".") + modifier

    # 2. Stable Diffusion Regional Prompter Payload construction
    use_regional_prompter = False
    regional_prompt = ""
    alwayson_scripts = {}

    if layout_type in ("horizontal_split", "vertical_split"):
        if layout_type == "horizontal_split":
            top_pct = layout_metadata.get("negative_space_top", "0%")
            bot_pct = layout_metadata.get("negative_space_bottom", "0%")
            try:
                top_val = int(top_pct.replace("%", "")) if isinstance(top_pct, str) else int(top_pct or 0)
                bot_val = int(bot_pct.replace("%", "")) if isinstance(bot_pct, str) else int(bot_pct or 0)
            except Exception:
                top_val = 0
                bot_val = 0

            if top_val > 0 and bot_val > 0:
                divide_ratio = f"{top_val},{100 - top_val - bot_val},{bot_val}"
                regional_prompt = f"minimalist simple clean background BREAK {modified_prompt} BREAK minimalist simple clean background"
                use_regional_prompter = True
            elif bot_val > 0:
                divide_ratio = f"{100 - bot_val},{bot_val}"
                regional_prompt = f"{modified_prompt} BREAK minimalist simple clean background"
                use_regional_prompter = True
            elif top_val > 0:
                divide_ratio = f"{top_val},{100 - top_val}"
                regional_prompt = f"minimalist simple clean background BREAK {modified_prompt}"
                use_regional_prompter = True
            divide_mode = "Horizontal"

        elif layout_type == "vertical_split":
            left_pct = layout_metadata.get("negative_space_left", "0%")
            right_pct = layout_metadata.get("negative_space_right", "0%")
            try:
                left_val = int(left_pct.replace("%", "")) if isinstance(left_pct, str) else int(left_pct or 0)
                right_val = int(right_pct.replace("%", "")) if isinstance(right_pct, str) else int(right_pct or 0)
            except Exception:
                left_val = 0
                right_val = 0

            if left_val > 0 and right_val > 0:
                divide_ratio = f"{left_val},{100 - left_val - right_val},{right_val}"
                regional_prompt = f"minimalist simple clean background BREAK {modified_prompt} BREAK minimalist simple clean background"
                use_regional_prompter = True
            elif left_val > 0:
                divide_ratio = f"{left_val},{100 - left_val}"
                regional_prompt = f"minimalist simple clean background BREAK {modified_prompt}"
                use_regional_prompter = True
            elif right_val > 0:
                divide_ratio = f"{100 - right_val},{right_val}"
                regional_prompt = f"{modified_prompt} BREAK minimalist simple clean background"
                use_regional_prompter = True
            divide_mode = "Vertical"

        if use_regional_prompter:
            alwayson_scripts["Regional Prompter"] = {
                "args": [
                    True,          # 0: Enable Regional Prompter
                    False,         # 1: debug
                    divide_mode,   # 2: Divide Mode ("Matrix", "Vertical", "Horizontal")
                    divide_mode,   # 3: Base Mode ("Horizontal", "Vertical", "Mask")
                    "Mask",        # 4: Mask Mode ("Mask", "Prompt")
                    "Prompt",      # 5: Prompt Weight Mode
                    divide_ratio,  # 6: Divide Ratio (e.g. "1,1")
                    "",            # 7: Base Ratio
                    False,         # 8: Use Common Prompt
                    False,         # 9: Use Base Prompt
                    False,         # 10: Use Base Prompt (extended)
                    "Attention"    # 11: Calculation Mode ("Attention", "Latent")
                ]
            }

    # Log payload configuration
    logger.info(f"Layout-Aware Prompter Configured: layout_type={layout_type}, safe_zone={safe_zone}")
    logger.info(f"Original Prompt: {prompt}")
    logger.info(f"Modified Prompt: {modified_prompt}")
    if use_regional_prompter:
        logger.info(f"Regional Prompter Enabled: divide_ratio={divide_ratio}, divide_mode={divide_mode}")
        logger.info(f"Regional Prompt String: {regional_prompt}")

    # ====================================================
    # COMMENTED OUT MOCK CONTROLNET STABLE DIFFUSION API
    # ====================================================
    # sd_endpoint = os.getenv("SD_CONTROLNET_ENDPOINT", "http://localhost:7860/controlnet/txt2img")
    # dimensions = get_sd_dimensions(aspect_ratio)
    # strict_negative_prompt = (
    #     "text, watermark, letters, signature, logo, typography, words, font, "
    #     "deformed, mutated, ugly, bad anatomy, bad proportions, extra limbs, "
    #     "extra wheels, warped grille, broken windows, blurry, poorly drawn, "
    #     "out of frame, split screen, collage, multiple cars"
    # )
    # merged_negatives = (negative_prompt or "") + ", " + strict_negative_prompt if negative_prompt else strict_negative_prompt
    # 
    # # ControlNet settings: weight 1.0, control_mode 2 (ControlNet is more important)
    # alwayson_scripts["ControlNet"] = {
    #     "args": [
    #         {
    #             "input_image": base64_image,
    #             "module": "canny",
    #             "model": "control_v11p_sd15_canny [d14cfaaa]",
    #             "weight": 1.0,
    #             "control_mode": 2,  # 2 = ControlNet is more important
    #             "pixel_perfect": True
    #         }
    #     ]
    # }
    # 
    # payload = {
    #     "prompt": regional_prompt if use_regional_prompter else modified_prompt,
    #     "negative_prompt": merged_negatives,
    #     "steps": 30,
    #     "cfg_scale": 7.5,
    #     "denoising_strength": 0.5,
    #     "width": dimensions["width"],
    #     "height": dimensions["height"],
    #     "seed": seed if seed is not None else -1,
    #     "alwayson_scripts": alwayson_scripts
    # }
    # logger.info(f"Worker: Posting ControlNet Stable Diffusion payload to {sd_endpoint}...")
    # try:
    #     response = requests.post(sd_endpoint, json=payload, timeout=2.0)
    #     if response.status_code == 200:
    #         data = response.json()
    #         return data.get("images", [None])[0] or "https://images.unsplash.com/photo-1533473359331-0135ef1b58bf?q=80&w=1024"
    # except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as timeout_err:
    #     logger.warning(f"ControlNet SD API timeout or connection refused: {timeout_err}. Using fallback Unsplash template...")
    # except Exception as e:
    #     logger.error(f"Failed to query ControlNet SD API: {e}")
    # ====================================================

    # Map aspect ratio to standard DALL-E sizes
    dalle_size = "1024x1024"
    if aspect_ratio == "4:5":
        dalle_size = "1024x1792"
    elif aspect_ratio == "16:9":
        dalle_size = "1792x1024"

    # Request image generation via OpenAI DALL-E 3 / GPT-OSS 120B
    api_key = os.getenv("OPENAI_API_KEY", "")
    model_env = os.getenv("IMAGE_MODEL", "GPT-OSS 120B")
    from services.openai_service import resolve_api_model
    api_model = resolve_api_model(model_env)

    try:
        from openai import OpenAI
        logger.info(f"Worker: Attempting image generation via OpenAI {api_model} (Size: {dalle_size}, Seed: {seed})...")
        client = OpenAI(api_key=api_key)
        
        prompt_with_seed = modified_prompt
        if seed is not None:
            prompt_with_seed = f"{modified_prompt}, seed: {seed}"
            
        response = client.images.generate(
            model=api_model,
            prompt=prompt_with_seed,
            size=dalle_size,
            quality="auto",
            n=1
        )
        if response.data and len(response.data) > 0:
            item = response.data[0]
            image_url = getattr(item, 'url', None)
            if not image_url and getattr(item, 'b64_json', None):
                image_url = f"data:image/png;base64,{item.b64_json}"
            
            logger.info(f"Worker: OpenAI {api_model} generation successful. URL/Data: {image_url[:80] if image_url else 'None'}...")
            return image_url, prompt
        else:
            raise ValueError("No image data returned from OpenAI API.")
    except Exception as e:
        logger.error(f"Worker: OpenAI {api_model} generation failed: {e}.")
        return None, prompt

def update_task_state(task_id: str, status: str, result_url: str = "", final_prompt: str = "") -> None:
    """Updates database task record using thread-safe synchronous connection."""
    try:
        update_fields = {"status": status, "result_url": result_url}
        if final_prompt:
            update_fields["final_prompt"] = final_prompt
        
        # Try both formats for task_id
        res = sync_db.tasks.update_one({"_id": ObjectId(task_id)}, {"$set": update_fields})
        if res.matched_count == 0:
            res = sync_db.tasks.update_one({"_id": task_id}, {"$set": update_fields})
            
        if res.matched_count > 0:
            logger.info(f"Database task {task_id} marked as {status} (URL: {result_url}, Prompt updated: {bool(final_prompt)})")
        else:
            logger.warning(f"Task record {task_id} not found in database.")
    except Exception as db_err:
        logger.error(f"Failed to write task update to database: {db_err}")

def download_and_save_locally(
    task_id: str,
    image_url: str,
    base64_image: str = "",
    model: str = "",
    brand_name: str = "",
    active_models: list = [],
    model_colors: dict = {},
    template_record: Optional[object] = None,
    brand_record: Optional[object] = None,
    dealership_record: Optional[object] = None,
    task_record: Optional[object] = None,
    logo_record: Optional[object] = None
) -> str:
    """Downloads remote visual locally, overlays range vehicles if needed, and saves raw and final branded images."""
    local_filename = f"{task_id}.png"
    local_path = os.path.join(OUTPUT_DIR, local_filename)
    saved_url = f"/static/outputs/{local_filename}"

    try:
        logger.info(f"Saving ControlNet visual locally to simulate cloud storage...")
        if image_url.startswith("data:image"):
            header, encoded = image_url.split(",", 1)
            bg_data = base64.b64decode(encoded)
            is_success = True
        else:
            response = requests.get(image_url, timeout=30)
            is_success = response.status_code == 200
            if is_success:
                bg_data = response.content
            
        if is_success:
            from PIL import Image
            import io
            from asset_loader import get_car_image_base64
            
            bg_img = Image.open(io.BytesIO(bg_data)).convert("RGBA")
            
            # Determine models to composite side-by-side for showcase ranges
            range_models = []
            if model == "EV Range":
                if brand_name.lower() == "tata":
                    range_models = ["Nexon", "Curvv"]
                elif brand_name.lower() == "toyota":
                    range_models = ["Hyryder"]
            elif model == "Premium PV Range":
                if brand_name.lower() == "tata":
                    range_models = ["Nexon", "Curvv", "Altroz"]
                elif brand_name.lower() == "toyota":
                    range_models = ["Fortuner", "Innova", "Hyryder"]
                elif brand_name.lower() == "ford":
                    range_models = ["Endeavour", "Mustang"]

            resized_cars = []
            if len(range_models) > 1:
                logger.info(f"Compositing a range lineup of {len(range_models)} vehicles: {range_models}")
                for m_name in range_models:
                    color = model_colors.get(m_name, "white")
                    try:
                        m_b64 = get_car_image_base64(brand_name, m_name, color)
                        m_data = base64.b64decode(m_b64)
                        m_img = Image.open(io.BytesIO(m_data)).convert("RGBA")
                        bbox = m_img.getbbox()
                        if bbox:
                            cropped_car = m_img.crop(bbox)
                            resized_cars.append(cropped_car)
                    except Exception as load_err:
                        logger.warning(f"Range composition failed to load vehicle {m_name}: {load_err}")

            if len(resized_cars) > 1:
                # Composite multiple cars side-by-side
                N = len(resized_cars)
                avail_width = int(bg_img.width * 0.85)
                target_width_per_car = int(avail_width / N)
                
                scaled_cars = []
                for car in resized_cars:
                    aspect_ratio = car.width / car.height
                    target_height = int(target_width_per_car / aspect_ratio)
                    res_car = car.resize((target_width_per_car, target_height), Image.Resampling.LANCZOS)
                    scaled_cars.append(res_car)
                
                total_width = target_width_per_car * N
                start_x = (bg_img.width - total_width) // 2
                y_baseline = bg_img.height - int(bg_img.height * 0.15)
                
                for idx, car in enumerate(scaled_cars):
                    x = start_x + (idx * target_width_per_car)
                    y = y_baseline - car.height
                    bg_img.alpha_composite(car, dest=(x, y))
                
                # Save composited image as PNG
                bg_img.convert("RGB").save(local_path, format="PNG")
                logger.info(f"Composited range image successfully saved to {local_path}")
            elif base64_image:
                logger.info("Bypassing single car cutout compositing (preserving AI generated vehicle). Saving background as-is.")
                with open(local_path, "wb") as f:
                    f.write(bg_data)
            else:
                with open(local_path, "wb") as f:
                    f.write(bg_data)

            # --- Pill Composition Execution ---
            # If template exists, run Pillow composition
            if template_record:
                try:
                    import asyncio
                    from services.image_merger import composite_dealership_template
                    
                    # Read the raw image bytes that we just saved
                    with open(local_path, "rb") as f:
                        raw_bg_bytes = f.read()
                    
                    layout_metadata = None
                    if template_record.layout_metadata:
                        if isinstance(template_record.layout_metadata, str):
                            layout_metadata = json.loads(template_record.layout_metadata)
                        else:
                            layout_metadata = template_record.layout_metadata
                            
                    brand_logo_path = None
                    brand_logo_config = None
                    if brand_record and brand_record.logo_url:
                        brand_logo_path = resolve_local_asset_path(brand_record.logo_url)
                        brand_logo_config = brand_record.logo_config
                        
                    dealership_info = {
                        "name": dealership_record.name,
                        "phone": dealership_record.phone,
                        "address": dealership_record.address,
                        "website": dealership_record.website
                    } if dealership_record else None
                    
                    headline_text = task_record.headline if task_record else None
                    subheadline_text = task_record.subheadline if task_record else None
                    offer_text = task_record.offer_text if task_record else None
                    brand_name_str = brand_record.name if brand_record else brand_name
                    
                    composite_buffer = asyncio.run(composite_dealership_template(
                        raw_image_bytes=raw_bg_bytes,
                        template_record=template_record,
                        layout_metadata=layout_metadata,
                        assets_dir=ASSETS_DIR,
                        brand_logo_path=brand_logo_path,
                        brand_logo_config=brand_logo_config,
                        headline_text=headline_text,
                        subheadline_text=subheadline_text,
                        offer_text=offer_text,
                        dealership_info=dealership_info,
                        brand_name=brand_name_str,
                        logo_record=logo_record
                    ))
                    
                    final_path = os.path.join(FINAL_OUTPUT_DIR, local_filename)
                    with open(final_path, "wb") as f:
                        f.write(composite_buffer.read())
                    
                    saved_url = f"/static/outputs/final/{local_filename}"
                    logger.info(f"Composited and saved final branded image to {final_path}")
                except Exception as comp_err:
                    logger.error(f"Failed background composition: {comp_err}. Falling back to copy of raw background.")
                    import shutil
                    final_path = os.path.join(FINAL_OUTPUT_DIR, local_filename)
                    shutil.copy(local_path, final_path)
                    saved_url = f"/static/outputs/final/{local_filename}"
            else:
                import shutil
                final_path = os.path.join(FINAL_OUTPUT_DIR, local_filename)
                shutil.copy(local_path, final_path)
                saved_url = f"/static/outputs/final/{local_filename}"
        else:
            saved_url = image_url
    except Exception as e:
        logger.error(f"Failed to write image to storage: {e}")
        saved_url = image_url

    return saved_url

# ----------------------------------------------------
# CELERY TASK DEFINITIONS & SYNCHRONOUS RUNNERS
# ----------------------------------------------------

@celery_app.task(name="worker.generate_image_celery")
def generate_image_celery(
    task_id: str,
    client_id: str,
    month: str,
    festival_name: str,
    prompt: str,
    negative_prompt: str,
    model: str,
    base64_image: str,
    seed: Optional[int] = None
) -> dict:
    """Celery background task execution worker."""
    logger.info(f"Celery worker picked up task {task_id} (Model: {model})...")
    
    brand_name = "Unknown"
    active_models = []
    model_colors = {}
    layout_meta = None
    template_record = None
    brand_record = None
    client_record = None
    task_record = None
    
    try:
        # 1. Fetch Dealership
        d_doc = None
        try:
            d_doc = sync_db.dealerships.find_one({"_id": ObjectId(client_id)})
        except Exception:
            pass
        if not d_doc:
            d_doc = sync_db.dealerships.find_one({"code": client_id})
        client_record = doc_to_model(d_doc, Dealership) if d_doc else None

        # 2. Fetch Task
        t_doc = None
        try:
            t_doc = sync_db.tasks.find_one({"_id": ObjectId(task_id)})
        except Exception:
            pass
        if not t_doc:
            t_doc = sync_db.tasks.find_one({"_id": task_id})
        task_record = doc_to_model(t_doc, Task) if t_doc else None

        if client_record:
            # 3. Fetch Brand
            b_id = client_record.brand_id
            b_doc = None
            try:
                b_doc = sync_db.brands.find_one({"_id": ObjectId(b_id)})
            except Exception:
                pass
            if not b_doc:
                b_doc = sync_db.brands.find_one({"_id": b_id})
            brand_record = doc_to_model(b_doc, Brand) if b_doc else None
            brand_name = brand_record.name if brand_record else "Unknown"
            active_models = client_record.active_models or []
            model_colors = client_record.model_colors or {}
            
            # 4. Fetch Active Templates
            tpls_cursor = sync_db.templates.find({"dealership_code": client_record.code, "status": "active"})
            active_templates = [doc_to_model(t, Template) for t in tpls_cursor]
            template_record = resolve_best_branding_template(active_templates)
            logo_record = next((t for t in active_templates if "logo" in t.name.lower()), None)
            if template_record:
                layout_meta = parse_layout_metadata(template_record.layout_metadata)
                aspect_ratio = getattr(template_record, "aspect_ratio", "4:5") or "4:5"
    except Exception as db_err:
        logger.error(f"Worker database query failed: {db_err}")
        logo_record = None
        
    if not layout_meta:
        logger.info(f"Using fallback layout metadata for brand {brand_name}")
        layout_meta = get_layout_metadata_fallback(brand_name)
        aspect_ratio = "4:5"
        
    image_url, blended_prompt = execute_generate_controlnet_image(prompt, negative_prompt, base64_image, layout_meta, aspect_ratio, seed=seed)
    
    if not image_url:
        update_task_state(task_id, "Failed")
        return {"status": "Failed", "task_id": task_id}
        
    saved_url = download_and_save_locally(
        task_id, image_url, base64_image, model, brand_name, active_models, model_colors,
        template_record=template_record,
        brand_record=brand_record,
        dealership_record=client_record,
        task_record=task_record,
        logo_record=logo_record
    )
    update_task_state(task_id, "Completed", saved_url, final_prompt=blended_prompt)
    
    return {"status": "Completed", "task_id": task_id, "result_url": saved_url}

def execute_generate_image_sync(
    task_id: str,
    client_id: str,
    month: str,
    festival_name: str,
    prompt: str,
    negative_prompt: str,
    model: str,
    base64_image: str,
    seed: Optional[int] = None
) -> dict:
    """FastAPI BackgroundTasks local synchronous executor callback."""
    logger.info(f"Local worker thread executing task {task_id} (Model: {model})...")
    
    brand_name = "Unknown"
    active_models = []
    model_colors = {}
    layout_meta = None
    template_record = None
    brand_record = None
    client_record = None
    task_record = None
    
    try:
        # 1. Fetch Dealership
        d_doc = None
        try:
            d_doc = sync_db.dealerships.find_one({"_id": ObjectId(client_id)})
        except Exception:
            pass
        if not d_doc:
            d_doc = sync_db.dealerships.find_one({"code": client_id})
        client_record = doc_to_model(d_doc, Dealership) if d_doc else None

        # 2. Fetch Task
        t_doc = None
        try:
            t_doc = sync_db.tasks.find_one({"_id": ObjectId(task_id)})
        except Exception:
            pass
        if not t_doc:
            t_doc = sync_db.tasks.find_one({"_id": task_id})
        task_record = doc_to_model(t_doc, Task) if t_doc else None

        if client_record:
            # 3. Fetch Brand
            b_id = client_record.brand_id
            b_doc = None
            try:
                b_doc = sync_db.brands.find_one({"_id": ObjectId(b_id)})
            except Exception:
                pass
            if not b_doc:
                b_doc = sync_db.brands.find_one({"_id": b_id})
            brand_record = doc_to_model(b_doc, Brand) if b_doc else None
            brand_name = brand_record.name if brand_record else "Unknown"
            active_models = client_record.active_models or []
            model_colors = client_record.model_colors or {}
            
            # 4. Fetch Active Templates
            tpls_cursor = sync_db.templates.find({"dealership_code": client_record.code, "status": "active"})
            active_templates = [doc_to_model(t, Template) for t in tpls_cursor]
            template_record = resolve_best_branding_template(active_templates)
            logo_record = next((t for t in active_templates if "logo" in t.name.lower()), None)
            if template_record:
                layout_meta = parse_layout_metadata(template_record.layout_metadata)
                aspect_ratio = getattr(template_record, "aspect_ratio", "4:5") or "4:5"
    except Exception as db_err:
        logger.error(f"Worker database query failed: {db_err}")
        logo_record = None
        
    if not layout_meta:
        logger.info(f"Using fallback layout metadata for brand {brand_name}")
        layout_meta = get_layout_metadata_fallback(brand_name)
        aspect_ratio = "4:5"
        
    image_url, blended_prompt = execute_generate_controlnet_image(prompt, negative_prompt, base64_image, layout_meta, aspect_ratio, seed=seed)
    
    if not image_url:
        update_task_state(task_id, "Failed")
        return {"status": "Failed", "task_id": task_id}
        
    saved_url = download_and_save_locally(
        task_id, image_url, base64_image, model, brand_name, active_models, model_colors,
        template_record=template_record,
        brand_record=brand_record,
        dealership_record=client_record,
        task_record=task_record,
        logo_record=logo_record
    )
    update_task_state(task_id, "Completed", saved_url, final_prompt=blended_prompt)
    
    return {"status": "Completed", "task_id": task_id, "result_url": saved_url}

async def execute_generate_images_batch_async(tasks_list: list) -> None:
    """FastAPI BackgroundTasks batch asynchronous executor using asyncio.gather."""
    import asyncio
    
    async def run_single_task(t_data):
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None,
            execute_generate_image_sync,
            t_data["task_id"],
            t_data["client_id"],
            t_data["month"],
            t_data["festival_name"],
            t_data["prompt"],
            t_data.get("negative_prompt", ""),
            t_data["model"],
            t_data["base64_image"],
            t_data.get("seed", None)
        )

    await asyncio.gather(*(run_single_task(t) for t in tasks_list))

