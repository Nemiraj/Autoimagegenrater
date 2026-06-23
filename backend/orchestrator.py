import logging
import uuid
import random
from typing import List, Dict, Any, Optional
from database import Task, get_client_profile, Brand, Template, CalendarEvent, ContentType, CalendarEventContent, ASYNC_MODE, async_session, sync_session, save_tasks_to_db
from asset_loader import get_car_image_base64
from services.openai_service import sanitize_and_blend_prompt
from worker import resolve_best_branding_template
from sqlalchemy.future import select
from sqlalchemy import text, func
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
    # 1. Parse prompt concepts
    concepts = event.prompt_concepts or []
    if isinstance(concepts, str):
        import json
        try:
            concepts = json.loads(concepts)
        except Exception:
            concepts = [concepts]
    if not isinstance(concepts, list):
        concepts = [str(concepts)]
    if not concepts:
        concepts = [f"A premium automotive presentation celebrating {event.event_name}"]
        
    concept_template = concepts[image_idx % len(concepts)]
    
    # Hydrate concept
    try:
        hydrated_concept = concept_template.format(
            brand_name=brand_name,
            model_name=model_name,
            color_name=color_name
        )
    except Exception:
        hydrated_concept = concept_template.replace("{brand_name}", brand_name).replace("{model_name}", model_name).replace("{color_name}", color_name)
        
    # Variation detail to ensure distinct imagery
    variation_details = [
        "shot from a dynamic low-angle, cinematic lighting",
        "dramatic side profile shot, warm golden hour sun flare",
        "clean studio lighting, detailed reflection on pristine paint",
        "scenic road setting, motion blur background",
        "minimalist premium backdrop, elegant soft shadows"
    ]
    variation = variation_details[image_idx % len(variation_details)]
    
    # 2. Category-Specific Prompts based on Master Festival Prompt Engine
    cat_lower = (event.event_category or "").lower()
    fest_name = event.event_name
    vehicle_name = f"{brand_name} {model_name}"
    
    # Base prompt mapping
    if cat_lower == "family" or any(x in fest_name.lower() for x in ["father", "mother", "parent", "friendship", "sister", "raksha"]):
        base_style = f"A beautiful lifestyle photograph showing a happy family sharing joyful moments beside a {color_name} {vehicle_name}, warm golden-hour lighting, emotional atmosphere, realistic driveway setting, premium cinematic photography, ultra detailed, natural reflections, shallow depth of field."
    elif cat_lower == "religious" or any(x in fest_name.lower() for x in ["guru", "panchami", "nag", "vratam", "teej", "muharram", "parsi"]):
        base_style = f"A serene festive morning scene with traditional decorations and people celebrating {fest_name} beside a pristine {color_name} {vehicle_name}, warm sunlight, authentic cultural ambience, realistic photography, premium lifestyle scene, highly detailed."
    elif cat_lower == "national" or any(x in fest_name.lower() for x in ["independence", "republic", "kargil", "patriotic"]):
        base_style = f"A patriotic lifestyle photograph with families celebrating {fest_name}, subtle tricolor decorations, proud atmosphere, with a premium {color_name} {vehicle_name} parked elegantly, cinematic sunlight, realistic reflections, hyper realistic photography."
    elif cat_lower == "professional" or any(x in fest_name.lower() for x in ["doctor", "ca day", "engineer"]):
        base_style = f"A realistic lifestyle scene featuring successful professionals enjoying family time beside a luxurious {color_name} {vehicle_name}, sophisticated ambience, modern architecture, cinematic lighting, premium photography."
    elif cat_lower == "nature" or any(x in fest_name.lower() for x in ["tiger", "elephant", "environment", "earth"]):
        base_style = f"A beautiful eco-inspired lifestyle photograph with lush greenery and natural surroundings, featuring a premium {color_name} {vehicle_name}, warm sunlight, cinematic atmosphere, highly detailed, realistic reflections."
    elif cat_lower == "food" or any(x in fest_name.lower() for x in ["chocolate", "pizza", "food"]):
        base_style = f"A joyful lifestyle photograph with a family enjoying sweet moments during {fest_name}, premium outdoor setting, warm atmosphere, cinematic lighting, with a pristine {color_name} {vehicle_name} parked nearby, hyper realistic."
    elif cat_lower == "health" or any(x in fest_name.lower() for x in ["yoga", "cancer", "health", "lung"]):
        base_style = f"A peaceful morning wellness lifestyle scene with people practicing healthy activities in natural surroundings beside a sleek {color_name} {vehicle_name}, sunrise lighting, premium cinematic photography, ultra realistic."
    elif cat_lower == "social" or any(x in fest_name.lower() for x in ["population", "awareness", "community"]):
        base_style = f"A meaningful lifestyle scene emphasizing community and togetherness, featuring families and modern urban surroundings with a premium {color_name} {vehicle_name}, natural lighting, cinematic photography."
    elif cat_lower == "fun" or any(x in fest_name.lower() for x in ["emoji", "laughter", "smile"]):
        base_style = f"A vibrant cheerful lifestyle photograph filled with laughter and happiness, young people enjoying memorable moments beside a stylish {color_name} {vehicle_name}, cinematic golden-hour lighting, ultra realistic."
    elif cat_lower == "creative" or any(x in fest_name.lower() for x in ["photography", "art"]):
        base_style = f"A premium photography-inspired lifestyle scene with photographers capturing beautiful memories around a pristine {color_name} {vehicle_name}, artistic atmosphere, cinematic depth, ultra realistic."
    else:
        # Default fallback
        base_style = f"A high-quality realistic lifestyle DSLR photograph capturing a pristine {color_name} {vehicle_name} parked in an elegant setting, warm sunlight, authentic ambience, premium lifestyle scene, highly detailed."

    # Rules formatting
    strict_rules = (
        "STRICT RULES:\n"
        "* Single environment only.\n"
        "* No split screens.\n"
        "* No collages.\n"
        "* No floating objects.\n"
        "* No text inside image.\n"
        "* No logos inside image.\n"
        "* No watermark.\n"
        "* No duplicate humans.\n"
        "* Natural lighting.\n"
        "* Premium lifestyle photography.\n"
        "* Cinematic depth.\n"
        "* 8k ultra realistic.\n"
        "* Vehicle must be properly proportioned.\n"
        "* Realistic reflections.\n"
        "* Warm emotions.\n"
        "* Brand awareness photography.\n"
    )

    ctype_lower = content_type_name.lower()
    
    if "sales" in ctype_lower:
        prompt_parts = [
            f"A premium high-impact automotive marketing campaign advertisement for {vehicle_name}.",
            strict_rules,
            f"Visual composition: {base_style} Concept details: {hydrated_concept}.",
            f"Featuring a glossy {color_name} {vehicle_name} in {variation}.",
            f"Special Campaign Offer: {offer_details or event.cta_text or 'Exclusive Seasonal Benefits'}.",
            f"Showroom context/details: {dealership_name}."
        ]
    elif "innovative" in ctype_lower:
        prompt_parts = [
            f"A creative lifestyle brand awareness photograph celebrating {fest_name}.",
            strict_rules,
            f"Visual composition: {base_style} Concept details: {hydrated_concept}.",
            f"Featuring a beautiful glossy {color_name} {vehicle_name} integrated naturally in {variation}.",
            "Instruct the Prompt Blender: strictly include NO pricing details, NO price tags, NO promo discount badges, and NO call-to-action text in the image. Focus purely on emotion and brand awareness."
        ]
    elif "generic" in ctype_lower:
        prompt_parts = [
            f"A warm, heartfelt greetings and wishes image celebrating {fest_name}.",
            strict_rules,
            f"Visual composition: {base_style} Concept details: {hydrated_concept}.",
            f"Showcase the premium {color_name} {vehicle_name} in a peaceful and serene environment with {variation}.",
            "Strictly exclude any commercial showroom setting, sales copy, price banners, or marketing overlay. Maintain a clean, emotive, greeting design."
        ]
    else:
        prompt_parts = [
            f"A professional automotive creative image for {content_type_name} celebrating {fest_name}.",
            strict_rules,
            f"Visual composition: {base_style} Concept details: {hydrated_concept}.",
            f"Featuring a premium {color_name} {vehicle_name} in {variation}."
        ]
        
    blended = await sanitize_and_blend_prompt(prompt_parts)
    return blended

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
    if ASYNC_MODE:
        async with async_session() as session:
            brand_res = await session.execute(select(Brand).where(Brand.id == client.brand_id))
            brand = brand_res.scalars().first()
            
            # Fetch templates
            templates_res = await session.execute(
                select(Template).where(
                    Template.dealership_code == client.code,
                    Template.status == "active"
                )
            )
            templates = list(templates_res.scalars().all())
    else:
        def sync_brand_and_templates():
            with sync_session() as session:
                b = session.query(Brand).filter(Brand.id == client.brand_id).first()
                t = session.query(Template).filter(
                    Template.dealership_code == client.code,
                    Template.status == "active"
                ).all()
                return b, t
        brand, templates = await anyio.to_thread.run_sync(sync_brand_and_templates)
        
    brand_name = brand.name if brand else "Unknown Brand"
    
    # Resolve best branding template for aspect ratio
    best_temp = resolve_best_branding_template(templates)
    template_id = best_temp.id if best_temp else None
    aspect_ratio = getattr(best_temp, "aspect_ratio", "4:5") or "4:5"

    # 2. Fetch active calendar events for target month
    target_month = month_filter or "July"
    
    event_data = []
    if ASYNC_MODE:
        async with async_session() as session:
            events_res = await session.execute(
                select(CalendarEvent).where(
                    func.lower(CalendarEvent.month) == target_month.lower(),
                    CalendarEvent.status == "active"
                )
            )
            events = events_res.scalars().all()
            for ev in events:
                contents_res = await session.execute(
                    select(CalendarEventContent, ContentType)
                    .join(ContentType, CalendarEventContent.content_type_id == ContentType.id)
                    .where(
                        CalendarEventContent.event_id == ev.id,
                        CalendarEventContent.status == "active"
                    )
                )
                contents_list = [(ec, ct) for ec, ct in contents_res]
                event_data.append((ev, contents_list))
    else:
        def sync_fetch_events():
            with sync_session() as session:
                events = session.query(CalendarEvent).filter(
                    func.lower(CalendarEvent.month) == target_month.lower(),
                    CalendarEvent.status == "active"
                ).all()
                data = []
                for ev in events:
                    contents = session.query(CalendarEventContent, ContentType).join(
                        ContentType, CalendarEventContent.content_type_id == ContentType.id
                    ).filter(
                        CalendarEventContent.event_id == ev.id,
                        CalendarEventContent.status == "active"
                    ).all()
                    data.append((ev, contents))
                return data
        event_data = await anyio.to_thread.run_sync(sync_fetch_events)

    # Parse active_models, model_colors safely
    models = client.active_models or []
    if isinstance(models, str):
        import json
        try:
            models = json.loads(models)
        except Exception:
            models = [models]
    if not models:
        models = ["Vehicle"]

    model_colors = client.model_colors or {}
    if isinstance(model_colors, str):
        import json
        try:
            model_colors = json.loads(model_colors)
        except Exception:
            model_colors = {}

    all_final_tasks: List[Task] = []
    task_idx = 0
    for event, contents in event_data:
        for ec, ct in contents:
            image_count = ec.image_count
            for img_idx in range(image_count):
                model_name = models[task_idx % len(models)]
                color_name = model_colors.get(model_name, "white")
                
                # Fetch vehicle_id from DB
                vehicle_id = None
                if ASYNC_MODE:
                    async with async_session() as session:
                        veh_res = await session.execute(
                            text("SELECT id FROM vehicles WHERE make = :make AND model = :model"),
                            {"make": brand_name, "model": model_name}
                        )
                        veh_row = veh_res.fetchone()
                        vehicle_id = veh_row[0] if veh_row else None
                else:
                    def sync_get_vehicle():
                        with sync_session() as session:
                            res = session.execute(
                                text("SELECT id FROM vehicles WHERE make = :make AND model = :model"),
                                {"make": brand_name, "model": model_name}
                            )
                            row = res.fetchone()
                            return row[0] if row else None
                    vehicle_id = await anyio.to_thread.run_sync(sync_get_vehicle)
                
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
                    content_type_id=ct.id,
                    aspect_ratio=aspect_ratio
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
        if ASYNC_MODE:
            async with async_session() as session:
                brand_res = await session.execute(select(Brand).where(Brand.id == dealership.brand_id))
                brand = brand_res.scalars().first()
                
                templates_res = await session.execute(
                    select(Template).where(
                        Template.dealership_code == dealership.code,
                        Template.status == "active"
                    )
                )
                templates = list(templates_res.scalars().all())
        else:
            def sync_brand_and_templates():
                with sync_session() as session:
                    b = session.query(Brand).filter(Brand.id == dealership.brand_id).first()
                    t = session.query(Template).filter(
                        Template.dealership_code == dealership.code,
                        Template.status == "active"
                    ).all()
                    return b, t
            brand, templates = await anyio.to_thread.run_sync(sync_brand_and_templates)
            
        brand_name = brand.name if brand else "Unknown Brand"
        
        # Resolve aspect ratio and template_id
        best_temp = resolve_best_branding_template(templates)
        template_id = best_temp.id if best_temp else None
        aspect_ratio = getattr(best_temp, "aspect_ratio", "4:5") or "4:5"

        # 2. Fetch active calendar events for target month
        event_data = []
        if ASYNC_MODE:
            async with async_session() as session:
                events_res = await session.execute(
                    select(CalendarEvent).where(
                        func.lower(CalendarEvent.month) == target_month.lower(),
                        CalendarEvent.status == "active"
                    )
                )
                events = events_res.scalars().all()
                for ev in events:
                    contents_res = await session.execute(
                        select(CalendarEventContent, ContentType)
                        .join(ContentType, CalendarEventContent.content_type_id == ContentType.id)
                        .where(
                            CalendarEventContent.event_id == ev.id,
                            CalendarEventContent.status == "active"
                        )
                    )
                    contents_list = [(ec, ct) for ec, ct in contents_res]
                    event_data.append((ev, contents_list))
        else:
            def sync_fetch_events():
                with sync_session() as session:
                    events = session.query(CalendarEvent).filter(
                        func.lower(CalendarEvent.month) == target_month.lower(),
                        CalendarEvent.status == "active"
                    ).all()
                    data = []
                    for ev in events:
                        contents = session.query(CalendarEventContent, ContentType).join(
                            ContentType, CalendarEventContent.content_type_id == ContentType.id
                        ).filter(
                            CalendarEventContent.event_id == ev.id,
                            CalendarEventContent.status == "active"
                        ).all()
                        data.append((ev, contents))
                    return data
            event_data = await anyio.to_thread.run_sync(sync_fetch_events)

        # Parse dealership models and colors safely
        models = dealership.active_models or []
        if isinstance(models, str):
            import json
            try:
                models = json.loads(models)
            except Exception:
                models = [models]
        if not models:
            models = ["Vehicle"]

        model_colors = dealership.model_colors or {}
        if isinstance(model_colors, str):
            import json
            try:
                model_colors = json.loads(model_colors)
            except Exception:
                model_colors = {}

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
                    vehicle_id = None
                    if ASYNC_MODE:
                        async with async_session() as session:
                            veh_res = await session.execute(
                                text("SELECT id FROM vehicles WHERE make = :make AND model = :model"),
                                {"make": brand_name, "model": model_name}
                            )
                            veh_row = veh_res.fetchone()
                            vehicle_id = veh_row[0] if veh_row else None
                    else:
                        def sync_get_vehicle():
                            with sync_session() as session:
                                res = session.execute(
                                    text("SELECT id FROM vehicles WHERE make = :make AND model = :model"),
                                    {"make": brand_name, "model": model_name}
                                )
                                row = res.fetchone()
                                return row[0] if row else None
                        vehicle_id = await anyio.to_thread.run_sync(sync_get_vehicle)
                    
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
                        content_type_id=ct.id,
                        aspect_ratio=aspect_ratio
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
    if ASYNC_MODE:
        async with async_session() as session:
            brand_res = await session.execute(select(Brand).where(Brand.id == client.brand_id))
            brand = brand_res.scalars().first()
            
            templates_res = await session.execute(
                select(Template).where(
                    Template.dealership_code == client.code,
                    Template.status == "active"
                )
            )
            templates = list(templates_res.scalars().all())
    else:
        def sync_brand_and_templates():
            with sync_session() as session:
                b = session.query(Brand).filter(Brand.id == client.brand_id).first()
                t = session.query(Template).filter(
                    Template.dealership_code == client.code,
                    Template.status == "active"
                ).all()
                return b, t
        brand, templates = await anyio.to_thread.run_sync(sync_brand_and_templates)
        
    brand_name = brand.name if brand else "Unknown Brand"
    
    # Resolve best branding template for aspect ratio
    best_temp = resolve_best_branding_template(templates)
    aspect_ratio = getattr(best_temp, "aspect_ratio", "4:5") or "4:5"

    # 2. Fetch active calendar events for target month
    target_month = month_filter or "July"
    
    event_data = []
    if ASYNC_MODE:
        async with async_session() as session:
            events_res = await session.execute(
                select(CalendarEvent).where(
                    func.lower(CalendarEvent.month) == target_month.lower(),
                    CalendarEvent.status == "active"
                )
            )
            events = events_res.scalars().all()
            for ev in events:
                contents_res = await session.execute(
                    select(CalendarEventContent, ContentType)
                    .join(ContentType, CalendarEventContent.content_type_id == ContentType.id)
                    .where(
                        CalendarEventContent.event_id == ev.id,
                        CalendarEventContent.status == "active"
                    )
                )
                contents_list = [(ec, ct) for ec, ct in contents_res]
                event_data.append((ev, contents_list))
    else:
        def sync_fetch_events():
            with sync_session() as session:
                events = session.query(CalendarEvent).filter(
                    func.lower(CalendarEvent.month) == target_month.lower(),
                    CalendarEvent.status == "active"
                ).all()
                data = []
                for ev in events:
                    contents = session.query(CalendarEventContent, ContentType).join(
                        ContentType, CalendarEventContent.content_type_id == ContentType.id
                    ).filter(
                        CalendarEventContent.event_id == ev.id,
                        CalendarEventContent.status == "active"
                    ).all()
                    data.append((ev, contents))
                return data
        event_data = await anyio.to_thread.run_sync(sync_fetch_events)

    # Parse models and colors safely
    models = client.active_models or []
    if isinstance(models, str):
        import json
        try:
            models = json.loads(models)
        except Exception:
            models = [models]
    if not models:
        models = ["Vehicle"]

    model_colors = client.model_colors or {}
    if isinstance(model_colors, str):
        import json
        try:
            model_colors = json.loads(model_colors)
        except Exception:
            model_colors = {}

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
                
                all_preview_tasks.append({
                    "festival_name": event.event_name,
                    "month": event.month,
                    "model": model_name,
                    "final_prompt": final_prompt,
                    "negative_prompt": neg_prompt,
                    "aspect_ratio": aspect_ratio,
                    "seed": task_seed,
                    "content_type_name": ct.name
                })
                task_idx += 1

    return all_preview_tasks
