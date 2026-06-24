import logging
import uuid
import random
from typing import List, Dict, Any, Optional
from database import db, doc_to_model, model_to_doc, save_tasks_to_db, get_client_profile, get_id_filter, Dealership, Brand, Template, Task, Festival, Vehicle
from bson import ObjectId
from asset_loader import get_car_image_base64
from services.openai_service import sanitize_and_blend_prompt
from worker import resolve_best_branding_template

import anyio

logger = logging.getLogger(__name__)

async def build_and_blend_prompt(
    event,
    content_type_name: str,
    brand_name: str,
    model_name: str,
    color_name: str,
    offer_details: Optional[str],
    dealership_name: str,
    image_idx: int
) -> str:
    # 1. Parse prompt concepts from database event
    raw_concepts = getattr(event, "prompt_concepts", None) or []
    if isinstance(raw_concepts, str):
        import json
        try:
            raw_concepts = json.loads(raw_concepts)
        except Exception:
            raw_concepts = [raw_concepts]
            
    if isinstance(raw_concepts, dict):
        if content_type_name in raw_concepts:
            raw_concepts = raw_concepts[content_type_name]
        else:
            raw_concepts = list(raw_concepts.values())
            
    # Normalize to a list of items
    if isinstance(raw_concepts, dict):
        concepts = [raw_concepts]
    elif isinstance(raw_concepts, list):
        concepts = raw_concepts
    else:
        concepts = [str(raw_concepts)]
        
    if not concepts:
        concepts = [f"A premium automotive presentation celebrating {event.event_name}"]
        
    concept_template_raw = concepts[image_idx % len(concepts)]
    
    # If the template item is a JSON object (dict), extract the actual prompt template key
    if isinstance(concept_template_raw, dict):
        concept_template = concept_template_raw.get("image_prompt_template") or concept_template_raw.get("creative_concept") or str(concept_template_raw)
    elif isinstance(concept_template_raw, str):
        # In case the string itself is a JSON object
        if concept_template_raw.strip().startswith("{"):
            import json
            try:
                parsed_template = json.loads(concept_template_raw)
                if isinstance(parsed_template, dict):
                    concept_template = parsed_template.get("image_prompt_template") or parsed_template.get("creative_concept") or concept_template_raw
                else:
                    concept_template = concept_template_raw
            except Exception:
                concept_template = concept_template_raw
        else:
            concept_template = concept_template_raw
    else:
        concept_template = str(concept_template_raw)
        
    # Clean up any potential encoding artifact characters (e.g. ’ -> ')
    concept_template = concept_template.replace("’", "'").replace("`", "'").replace("\uFFFD", "'")
    
    # 2. Dynamic Hydration using replacements dictionary
    replacements = {
        # Double curly braces variables
        "brand": brand_name,
        "car_model": f"{brand_name} {model_name}" if brand_name not in model_name else model_name,
        "color": color_name,
        "offer_details": offer_details or "exclusive benefits",
        "starting_price": "attractive pricing",
        "website_link": "our official website",
        
        # Single curly braces variables
        "brand_name": brand_name,
        "model_name": model_name,
        "color_name": color_name,
        "dealership_name": dealership_name,
    }
    
    import re
    def safe_replace(tmpl: str, reps: dict) -> str:
        # First replace double braces {{key}}
        def replace_double(match):
            key = match.group(1).strip()
            return str(reps.get(key, match.group(0)))
        tmpl = re.sub(r"\{\{([^{}]+)\}\}", replace_double, tmpl)
        
        # Then replace single braces {key}
        def replace_single(match):
            key = match.group(1).strip()
            return str(reps.get(key, match.group(0)))
        tmpl = re.sub(r"\{([^{}]+)\}", replace_single, tmpl)
        
        return tmpl
        
    hydrated_concept = safe_replace(concept_template, replacements)
    
    # Clean up/remove text generation instructions for the AI generator
    sentences = hydrated_concept.split(".")
    cleaned_sentences = []
    for s in sentences:
        s_clean = s.strip().lower()
        if not s_clean:
            continue
        # Skip sentences requesting typography, headline, logo placement, or text integration
        if any(w in s_clean for w in ["headline", "typography", "text overlay", "text integrated", "font", "logo space", "label", "starting price"]):
            continue
        cleaned_sentences.append(s.strip())
    hydrated_concept = ". ".join(cleaned_sentences).strip()
    if hydrated_concept and not hydrated_concept.endswith("."):
        hydrated_concept += "."

    # Ensure the vehicle is always mentioned in the prompt (crucial for automotive branding images)
    has_brand = brand_name.lower() in hydrated_concept.lower()
    has_model = model_name.lower() in hydrated_concept.lower()
    if not (has_brand or has_model):
        hydrated_concept = f"A premium {color_name} {brand_name} {model_name} is featured in the scene. {hydrated_concept}"
        
    return hydrated_concept

def get_negative_prompt_for_type(content_type_name: str) -> str:
    strict_negative_prompt = (
        "text, watermark, letters, signature, logo, typography, words, font, "
        "deformed, mutated, ugly, bad anatomy, bad proportions, extra limbs, "
        "extra wheels, warped grille, broken windows, blurry, poorly drawn, "
        "out of frame, split screen, collage, multiple cars"
    )
    
    ctype_lower = content_type_name.lower()
    if "wish" in ctype_lower or "innovative" in ctype_lower:
        return strict_negative_prompt + ", price tag, sale banner, discount badge, commercial text, percentage off, promo banner, dealership text"
    
    return strict_negative_prompt

def generate_task_texts(
    event,
    content_type_name: str,
    brand_name: str,
    model_name: str,
    dealership_name: str,
    offer_details: Optional[str]
) -> tuple:
    ctype_lower = content_type_name.lower()
    event_name = event.event_name
    
    # Try to parse design_layout and title_template from event.prompt_concepts if available
    design_layout = None
    title_template = None
    raw_concepts = event.prompt_concepts
    if raw_concepts:
        import json
        parsed = None
        if isinstance(raw_concepts, str):
            try:
                parsed = json.loads(raw_concepts)
            except Exception:
                pass
        elif isinstance(raw_concepts, dict):
            parsed = raw_concepts
        elif isinstance(raw_concepts, list) and len(raw_concepts) > 0:
            # Check if any item in the list is a JSON object/dict containing creative_concept/design_layout
            for item in raw_concepts:
                if isinstance(item, dict):
                    parsed = item
                    break
                elif isinstance(item, str):
                    try:
                        p_item = json.loads(item)
                        if isinstance(p_item, dict):
                            parsed = p_item
                            break
                    except Exception:
                        pass
        
        if isinstance(parsed, dict):
            design_layout = parsed.get("design_layout")
            title_template = parsed.get("title_template") or (design_layout.get("title") if isinstance(design_layout, dict) else None)

    # Resolve pricing starting from model price map
    prices_map = {
        "nexon": "₹ 7.99 Lakh**",
        "curvv": "₹ 9.99 Lakh**",
        "altroz": "₹ 6.60 Lakh**",
        "tiago": "₹ 5.60 Lakh**",
        "tigor": "₹ 6.30 Lakh**",
        "harrier": "₹ 15.49 Lakh**",
        "safari": "₹ 16.19 Lakh**",
        "punch": "₹ 6.13 Lakh**",
        "fortuner": "₹ 33.43 Lakh**",
        "innova": "₹ 19.99 Lakh**",
        "hyryder": "₹ 11.14 Lakh**",
        "glanza": "₹ 6.86 Lakh**",
        "tumar": "₹ 8.00 Lakh**",
        "mustang": "₹ 74.62 Lakh**",
        "endeavour": "₹ 40.00 Lakh**",
    }
    model_key = model_name.lower().strip()
    resolved_price = "attractive pricing"
    for k, v in prices_map.items():
        if k in model_key:
            resolved_price = v
            break

    # Determine offer details value
    off_val = offer_details or "50,000"
    if off_val.isdigit():
        off_val = f"₹ {int(off_val):,}*"
    elif not off_val.startswith("₹") and any(c.isdigit() for c in off_val):
        # Format if it doesn't already have currency symbol
        off_val = f"₹ {off_val}"
        if not off_val.endswith("*"):
            off_val += "*"

    reps = {
        "brand_name": brand_name,
        "model_name": model_name,
        "car_model": f"{brand_name} {model_name}" if brand_name not in model_name else model_name,
        "dealership_name": dealership_name,
        "offer_details": off_val,
        "starting_price": resolved_price
    }

    # 1. Sales Poster
    if "sales" in ctype_lower:
        headline = None
        if title_template:
            headline = title_template
            for k, v in reps.items():
                headline = headline.replace(f"{{{{{k}}}}}", str(v)).replace(f"{{{k}}}", str(v))
        if not headline:
            headline = f"Drive Home a {brand_name} {model_name}"

        subheadline = f"Celebrate {event_name} with {dealership_name}"

        offer_text = None
        if design_layout and isinstance(design_layout, dict):
            offer_section = design_layout.get("offer_section")
            if isinstance(offer_section, dict):
                label = offer_section.get("label", "Benefits Up To")
                value = offer_section.get("value", "{{offer_details}}")
                starting_from = offer_section.get("starting_from", "Starts From {{starting_price}}")

                for k, v in reps.items():
                    label = label.replace(f"{{{{{k}}}}}", str(v)).replace(f"{{{k}}}", str(v))
                    value = value.replace(f"{{{{{k}}}}}", str(v)).replace(f"{{{k}}}", str(v))
                    starting_from = starting_from.replace(f"{{{{{k}}}}}", str(v)).replace(f"{{{k}}}", str(v))

                offer_text = f"{label.upper()} {value} | {starting_from.upper()}"

        if not offer_text:
            offer_text = f"BENEFITS UPTO {off_val} | STARTS AT {resolved_price.upper()}"
            
    # 2. Wishes (Innovative or Generic Wish)
    elif "wish" in ctype_lower or "innovative" in ctype_lower or "generic" in ctype_lower:
        headline = f"Happy {event_name}"
        subheadline = f"Wishing you a memorable day from all of us at {dealership_name}"
        offer_text = ""  # Wishes have no commercial offer
    # 3. Delivery
    elif "delivery" in ctype_lower:
        headline = f"Congratulations on Your New Ride!"
        subheadline = f"Delivering happiness at {dealership_name}"
        offer_text = f"New {brand_name} {model_name}"
    # 4. Hiring
    elif "hiring" in ctype_lower:
        headline = "We Are Hiring!"
        subheadline = f"Join the dynamic team at {dealership_name}"
        offer_text = "Apply Now"
    # 5. Price Hike
    elif "hike" in ctype_lower:
        headline = f"Price Hike Notice"
        subheadline = f"Secure your new {brand_name} {model_name} at current prices"
        offer_text = "Book Your Ride Now"
    # 6. Model Range
    elif "range" in ctype_lower:
        headline = f"Explore the {brand_name} Range"
        subheadline = f"Find your perfect drive at {dealership_name}"
        offer_text = "Schedule a Test Drive"
    # 7. Fallback
    else:
        headline = f"Celebrate {event_name}"
        subheadline = f"Experience excellence with {dealership_name}"
        offer_text = offer_details or getattr(event, "cta_text", None) or "Learn More"
        
    return headline, subheadline, offer_text

async def run_campaign_orchestrator(
    client_id: str,
    campaign_id: str,
    month_filter: Optional[str] = None,
    offer_details: Optional[str] = None,
    background_tasks: Optional[Any] = None
) -> List[Task]:
    logger.info(f"Campaign Orchestrator: Starting generation for client {client_id}")
    
    # 1. Fetch client profile
    client = await get_client_profile(client_id)
    if not client:
        logger.error(f"Client profile with ID {client_id} not found in MySQL.")
        return []

    # Fetch corresponding brand to get the logo/folder name
    brand_doc = await db.brands.find_one({"_id": get_id_filter(client.brand_id)})
    brand = doc_to_model(brand_doc, Brand)
    
    # Fetch templates
    templates_cursor = db.templates.find({"dealership_code": client.code, "status": "active"})
    templates_docs = await templates_cursor.to_list(length=1000)
    templates = [doc_to_model(t, Template) for t in templates_docs]
        
    brand_name = brand.name if brand else "Unknown Brand"
    
    # Resolve best branding template for aspect ratio
    best_temp = resolve_best_branding_template(templates)
    template_id = best_temp.id if best_temp else None
    aspect_ratio = getattr(best_temp, "aspect_ratio", "4:5") or "4:5"

    # 2. Fetch active calendar events for target month
    target_month = month_filter or "July"
    
    event_data = []
    events_cursor = db.calendar_events.find({"month": {"$regex": f"^{target_month}$", "$options": "i"}, "status": "active"})
    events_docs = await events_cursor.to_list(length=1000)
    
    class MockContentType:
        def __init__(self, name):
            self.name = name

    class MockEventContent:
        def __init__(self, image_count):
            self.image_count = image_count

    for d in events_docs:
        ev = doc_to_model(d, Festival)
        contents_list = []
        ev_id = d.get("_id")
        contents_cursor = db.calendar_event_contents.find({"event_id": ev_id, "status": "active"})
        contents_docs = await contents_cursor.to_list(length=100)
        for ec_doc in contents_docs:
            ct_id = ec_doc.get("content_type_id")
            ct_doc = await db.content_types.find_one({"_id": ct_id})
            if ct_doc:
                contents_list.append((
                    MockEventContent(ec_doc.get("image_count", 1)),
                    MockContentType(ct_doc.get("name", "Wishes"))
                ))
        event_data.append((ev, contents_list))

    # Resolve brand product specifications via Research Engine
    from services.brand_research import resolve_brand_product_info
    brand_info = resolve_brand_product_info(brand_name)

    # Parse active_models, model_colors safely
    models = client.active_models or []
    if isinstance(models, str):
        import json
        try:
            models = json.loads(models)
        except Exception:
            models = [models]

    # Clean model list of generic placeholders (like "Brand SUV", "Brand Sedan")
    cleaned_models = []
    for m in models:
        m_lower = m.lower().strip()
        is_generic = False
        m_stripped = m_lower
        for prefix in [brand_name.lower().strip(), brand_name.lower().replace(" ", "").strip(), "vehicle"]:
            if m_stripped.startswith(prefix):
                m_stripped = m_stripped[len(prefix):].strip()
        if m_stripped in ("suv", "sedan", "", "vehicle", "pv", "car"):
            is_generic = True
        if not is_generic:
            cleaned_models.append(m)

    if not cleaned_models:
        models = brand_info.get("models", ["Vehicle"])
    else:
        models = cleaned_models

    model_colors = client.model_colors or {}
    if isinstance(model_colors, str):
        import json
        try:
            model_colors = json.loads(model_colors)
        except Exception:
            model_colors = {}
    if not model_colors:
        model_colors = {m: brand_info.get("default_color", "white") for m in models}
    else:
        # Guarantee fallbacks for resolved model colors
        for m in models:
            if m not in model_colors:
                model_colors[m] = brand_info.get("default_color", "white")

    all_final_tasks: List[Task] = []
    task_idx = 0
    for event, contents in event_data:
        for ec, ct in contents:
            image_count = ec.image_count
            for img_idx in range(image_count):
                model_name = models[task_idx % len(models)]
                color_name = model_colors.get(model_name, "white")
                
                # Fetch vehicle_id from DB
                veh_doc = await db.vehicles.find_one({"make": brand_name, "model": model_name})
                vehicle_id = str(veh_doc["_id"]) if veh_doc else None
                
                # Build and blend prompt
                final_prompt = await build_and_blend_prompt(
                    event=event,
                    content_type_name=ct.name,
                    brand_name=brand_name,
                    model_name=model_name,
                    color_name=color_name,
                    offer_details=offer_details,
                    dealership_name=client.name,
                    image_idx=img_idx
                )
                
                neg_prompt = get_negative_prompt_for_type(ct.name)
                
                task_seed = random.randint(100000, 999999)
                
                headline, subheadline, offer_text = generate_task_texts(
                    event=event,
                    content_type_name=ct.name,
                    brand_name=brand_name,
                    model_name=model_name,
                    dealership_name=client.name,
                    offer_details=offer_details
                )
                
                task = Task(
                    task_id=f"task_{uuid.uuid4().hex[:12]}",
                    campaign_id=campaign_id,
                    client_id=client.id,
                    month=event.month,
                    festival_name=event.event_name,
                    final_prompt=final_prompt,
                    negative_prompt=neg_prompt,
                    model=model_name,
                    status="Pending",
                    result_url="",
                    seed=task_seed,
                    brand_id=client.brand_id,
                    dealer_id=client.id,
                    vehicle_id=vehicle_id,
                    template_id=template_id,
                    event_id=event.id,
                    content_type_id=None,
                    content_type_name=ct.name,
                    aspect_ratio=aspect_ratio,
                    headline=headline,
                    subheadline=subheadline,
                    offer_text=offer_text
                )
                all_final_tasks.append(task)
                task_idx += 1

    # ----------------------------------------------------
    # RULE D: PAYLOAD ASSEMBLY & DISPATCH TO WORKERS (BATCH MODE)
    # ----------------------------------------------------
    if all_final_tasks:
        await save_tasks_to_db(all_final_tasks)

        # Import Celery task safely to prevent circular reference cycles
        try:
            from worker import generate_image_celery
            from celery import group
            CELERY_SUPPORTED = True
        except ImportError:
            CELERY_SUPPORTED = False

        # Prepare all task payloads
        payloads = []
        for task in all_final_tasks:
            color = model_colors.get(task.model, "white")
            try:
                base64_image = get_car_image_base64(brand_name, task.model, color)
            except Exception as asset_err:
                logger.error(f"Asset Loader Failure for brand {brand_name} {task.model}: {asset_err}. Proceeding with empty base64 string.")
                base64_image = ""

            payloads.append({
                "task": task,
                "base64_image": base64_image
            })

        # Try batch dispatch via Celery Group if supported
        celery_dispatched = False
        if CELERY_SUPPORTED:
            try:
                logger.info(f"RULE D DISPATCH: Dispatching batch of {len(payloads)} tasks using Celery group...")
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
                logger.warning(f"Failed to dispatch Celery group: {celery_err}. Falling back to FastAPI BackgroundTasks...")

        # Fallback to local async gather batch if Celery is offline
        if not celery_dispatched and background_tasks:
            logger.info(f"RULE D DISPATCH FALLBACK: Adding batch of {len(payloads)} tasks to BackgroundTasks pool...")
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

    return all_final_tasks


class MonthlyCampaignGenerator:
    """Service to batch generate a full month's festival campaigns for a dealership."""

    @staticmethod
    async def generate_full_month(
        dealership_id: str,
        target_month: str,
        background_tasks: Optional[Any] = None
    ) -> List[Task]:
        logger.info(f"Monthly Generator: Starting monthly campaign generation for dealership {dealership_id} in {target_month}")
        
        # 1. Fetch dealership profile
        dealership = await get_client_profile(dealership_id)
        if not dealership:
            logger.error(f"Monthly Generator Error: Dealership with ID/Code {dealership_id} not found.")
            return []

        # Fetch corresponding brand name & templates
        brand_doc = await db.brands.find_one({"_id": get_id_filter(dealership.brand_id)})
        brand = doc_to_model(brand_doc, Brand)
        
        templates_cursor = db.templates.find({"dealership_code": dealership.code, "status": "active"})
        templates_docs = await templates_cursor.to_list(length=1000)
        templates = [doc_to_model(t, Template) for t in templates_docs]
            
        brand_name = brand.name if brand else "Unknown Brand"
        
        # Resolve aspect ratio and template_id
        best_temp = resolve_best_branding_template(templates)
        template_id = best_temp.id if best_temp else None
        aspect_ratio = getattr(best_temp, "aspect_ratio", "4:5") or "4:5"

        # 2. Fetch active calendar events for target month
        event_data = []
        events_cursor = db.calendar_events.find({"month": {"$regex": f"^{target_month}$", "$options": "i"}, "status": "active"})
        events_docs = await events_cursor.to_list(length=1000)
        
        class MockContentType:
            def __init__(self, name):
                self.name = name

        class MockEventContent:
            def __init__(self, image_count):
                self.image_count = image_count

        for d in events_docs:
            ev = doc_to_model(d, Festival)
            contents_list = []
            ev_id = d.get("_id")
            contents_cursor = db.calendar_event_contents.find({"event_id": ev_id, "status": "active"})
            contents_docs = await contents_cursor.to_list(length=100)
            for ec_doc in contents_docs:
                ct_id = ec_doc.get("content_type_id")
                ct_doc = await db.content_types.find_one({"_id": ct_id})
                if ct_doc:
                    contents_list.append((
                        MockEventContent(ec_doc.get("image_count", 1)),
                        MockContentType(ct_doc.get("name", "Wishes"))
                    ))
            event_data.append((ev, contents_list))

        # Resolve brand product specifications via Research Engine
        from services.brand_research import resolve_brand_product_info
        brand_info = resolve_brand_product_info(brand_name)

        # Parse dealership models and colors safely
        models = dealership.active_models or []
        if isinstance(models, str):
            import json
            try:
                models = json.loads(models)
            except Exception:
                models = [models]

        # Clean model list of generic placeholders (like "Brand SUV", "Brand Sedan")
        cleaned_models = []
        for m in models:
            m_lower = m.lower().strip()
            is_generic = False
            m_stripped = m_lower
            for prefix in [brand_name.lower().strip(), brand_name.lower().replace(" ", "").strip(), "vehicle"]:
                if m_stripped.startswith(prefix):
                    m_stripped = m_stripped[len(prefix):].strip()
            if m_stripped in ("suv", "sedan", "", "vehicle", "pv", "car"):
                is_generic = True
            if not is_generic:
                cleaned_models.append(m)

        if not cleaned_models:
            models = brand_info.get("models", ["Vehicle"])
        else:
            models = cleaned_models

        model_colors = dealership.model_colors or {}
        if isinstance(model_colors, str):
            import json
            try:
                model_colors = json.loads(model_colors)
            except Exception:
                model_colors = {}
        if not model_colors:
            model_colors = {m: brand_info.get("default_color", "white") for m in models}
        else:
            # Guarantee fallbacks for resolved model colors
            for m in models:
                if m not in model_colors:
                    model_colors[m] = brand_info.get("default_color", "white")

        campaign_id = f"camp_{uuid.uuid4().hex[:12]}"
        generated_tasks: List[Task] = []

        task_idx = 0
        for event, contents in event_data:
            for ec, ct in contents:
                image_count = ec.image_count
                for img_idx in range(image_count):
                    model_name = models[task_idx % len(models)]
                    color_name = model_colors.get(model_name, "white")
                    
                    # Fetch vehicle_id from DB
                    veh_doc = await db.vehicles.find_one({"make": brand_name, "model": model_name})
                    vehicle_id = str(veh_doc["_id"]) if veh_doc else None
                    
                    # Build and blend prompt
                    final_prompt = await build_and_blend_prompt(
                        event=event,
                        content_type_name=ct.name,
                        brand_name=brand_name,
                        model_name=model_name,
                        color_name=color_name,
                        offer_details=None,
                        dealership_name=dealership.name,
                        image_idx=img_idx
                    )
                    
                    neg_prompt = get_negative_prompt_for_type(ct.name)
                    
                    task_seed = random.randint(100000, 999999)
                    
                    headline, subheadline, offer_text = generate_task_texts(
                        event=event,
                        content_type_name=ct.name,
                        brand_name=brand_name,
                        model_name=model_name,
                        dealership_name=dealership.name,
                        offer_details=None
                    )
                    
                    task = Task(
                        task_id=f"task_{uuid.uuid4().hex[:12]}",
                        campaign_id=campaign_id,
                        client_id=dealership.id,
                        month=event.month,
                        festival_name=event.event_name,
                        final_prompt=final_prompt,
                        negative_prompt=neg_prompt,
                        model=model_name,
                        status="Pending",
                        result_url="",
                        seed=task_seed,
                        brand_id=dealership.brand_id,
                        dealer_id=dealership.id,
                        vehicle_id=vehicle_id,
                        template_id=template_id,
                        event_id=event.id,
                        content_type_id=None,
                        content_type_name=ct.name,
                        aspect_ratio=aspect_ratio,
                        headline=headline,
                        subheadline=subheadline,
                        offer_text=offer_text
                    )
                    generated_tasks.append(task)
                    task_idx += 1

        if not generated_tasks:
            logger.info("Monthly Generator: No tasks generated.")
            return []

        # Save generated tasks to database
        await save_tasks_to_db(generated_tasks)

        # 5. Resolve assets and dispatch tasks (BATCH MODE)
        try:
            from worker import generate_image_celery
            from celery import group
            CELERY_SUPPORTED = True
        except ImportError:
            CELERY_SUPPORTED = False

        # Prepare all task payloads
        payloads = []
        for task in generated_tasks:
            color = model_colors.get(task.model, "white")
            try:
                base64_image = get_car_image_base64(brand_name, task.model, color)
            except Exception as asset_err:
                logger.error(f"Asset Loader Failure for brand {brand_name} {task.model}: {asset_err}. Proceeding with empty base64 string.")
                base64_image = ""

            payloads.append({
                "task": task,
                "base64_image": base64_image
            })

        # Try batch dispatch via Celery Group if supported
        celery_dispatched = False
        if CELERY_SUPPORTED:
            try:
                logger.info(f"Monthly Generator DISPATCH: Dispatching batch of {len(payloads)} tasks using Celery group...")
                job = group(
                    generate_image_celery.s(
                        task_id=p["task"].task_id,
                        client_id=dealership.id,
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
                logger.warning(f"Failed to dispatch Celery group: {celery_err}. Falling back to background tasks...")

        # Fallback to local async gather batch if Celery is offline
        if not celery_dispatched and background_tasks:
            logger.info(f"Monthly Generator DISPATCH FALLBACK: Adding batch of {len(payloads)} tasks to BackgroundTasks pool...")
            from worker import execute_generate_images_batch_async
            tasks_list = [
                {
                    "task_id": p["task"].task_id,
                    "client_id": dealership.id,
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

        return generated_tasks


async def preview_campaign_tasks(
    client_id: str,
    month_filter: Optional[str] = None,
    offer_details: Optional[str] = None
) -> List[Dict[str, Any]]:
    # 1. Fetch client profile
    client = await get_client_profile(client_id)
    if not client:
        logger.error(f"Client profile with ID {client_id} not found in MySQL.")
        return []

    # Fetch corresponding brand name & templates
    brand_doc = await db.brands.find_one({"_id": get_id_filter(client.brand_id)})
    brand = doc_to_model(brand_doc, Brand)
    
    templates_cursor = db.templates.find({"dealership_code": client.code, "status": "active"})
    templates_docs = await templates_cursor.to_list(length=1000)
    templates = [doc_to_model(t, Template) for t in templates_docs]
        
    brand_name = brand.name if brand else "Unknown Brand"
    
    # Resolve best branding template for aspect ratio
    best_temp = resolve_best_branding_template(templates)
    aspect_ratio = getattr(best_temp, "aspect_ratio", "4:5") or "4:5"

    # 2. Fetch active calendar events for target month
    target_month = month_filter or "July"
    
    event_data = []
    events_cursor = db.calendar_events.find({"month": {"$regex": f"^{target_month}$", "$options": "i"}, "status": "active"})
    events_docs = await events_cursor.to_list(length=1000)
    
    class MockContentType:
        def __init__(self, name):
            self.name = name

    class MockEventContent:
        def __init__(self, image_count):
            self.image_count = image_count

    for d in events_docs:
        ev = doc_to_model(d, Festival)
        contents_list = []
        ev_id = d.get("_id")
        contents_cursor = db.calendar_event_contents.find({"event_id": ev_id, "status": "active"})
        contents_docs = await contents_cursor.to_list(length=100)
        for ec_doc in contents_docs:
            ct_id = ec_doc.get("content_type_id")
            ct_doc = await db.content_types.find_one({"_id": ct_id})
            if ct_doc:
                contents_list.append((
                    MockEventContent(ec_doc.get("image_count", 1)),
                    MockContentType(ct_doc.get("name", "Wishes"))
                ))
        event_data.append((ev, contents_list))

    # Resolve brand product specifications via Research Engine
    from services.brand_research import resolve_brand_product_info
    brand_info = resolve_brand_product_info(brand_name)

    # Parse models and colors safely
    models = client.active_models or []
    if isinstance(models, str):
        import json
        try:
            models = json.loads(models)
        except Exception:
            models = [models]

    # Clean model list of generic placeholders (like "Brand SUV", "Brand Sedan")
    cleaned_models = []
    for m in models:
        m_lower = m.lower().strip()
        is_generic = False
        m_stripped = m_lower
        for prefix in [brand_name.lower().strip(), brand_name.lower().replace(" ", "").strip(), "vehicle"]:
            if m_stripped.startswith(prefix):
                m_stripped = m_stripped[len(prefix):].strip()
        if m_stripped in ("suv", "sedan", "", "vehicle", "pv", "car"):
            is_generic = True
        if not is_generic:
            cleaned_models.append(m)

    if not cleaned_models:
        models = brand_info.get("models", ["Vehicle"])
    else:
        models = cleaned_models

    model_colors = client.model_colors or {}
    if isinstance(model_colors, str):
        import json
        try:
            model_colors = json.loads(model_colors)
        except Exception:
            model_colors = {}
    if not model_colors:
        model_colors = {m: brand_info.get("default_color", "white") for m in models}
    else:
        # Guarantee fallbacks for resolved model colors
        for m in models:
            if m not in model_colors:
                model_colors[m] = brand_info.get("default_color", "white")

    all_preview_tasks = []
    task_idx = 0
    for event, contents in event_data:
        for ec, ct in contents:
            image_count = ec.image_count
            for img_idx in range(image_count):
                model_name = models[task_idx % len(models)]
                color_name = model_colors.get(model_name, "white")
                
                # Build and blend prompt
                final_prompt = await build_and_blend_prompt(
                    event=event,
                    content_type_name=ct.name,
                    brand_name=brand_name,
                    model_name=model_name,
                    color_name=color_name,
                    offer_details=offer_details,
                    dealership_name=client.name,
                    image_idx=img_idx
                )
                
                neg_prompt = get_negative_prompt_for_type(ct.name)
                task_seed = random.randint(100000, 999999)
                
                headline, subheadline, offer_text = generate_task_texts(
                    event=event,
                    content_type_name=ct.name,
                    brand_name=brand_name,
                    model_name=model_name,
                    dealership_name=client.name,
                    offer_details=offer_details
                )
                
                all_preview_tasks.append({
                    "festival_name": event.event_name,
                    "month": event.month,
                    "model": model_name,
                    "final_prompt": final_prompt,
                    "negative_prompt": neg_prompt,
                    "aspect_ratio": aspect_ratio,
                    "seed": task_seed,
                    "content_type_name": ct.name,
                    "headline": headline,
                    "subheadline": subheadline,
                    "offer_text": offer_text
                })
                task_idx += 1

    return all_preview_tasks
