import os
import logging
import urllib.parse
import httpx
from typing import List, Optional
from openai import AsyncOpenAI

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MODEL_MAPPING = {
    "GPT-OSS 120B": "gpt-oss-120b",
    "GPT Image 2": "gpt-image-2",
    "gpt-image-2": "gpt-image-2",
    "gpt-oss-120b": "gpt-oss-120b",
}

def resolve_api_model(model_name: str) -> str:
    return MODEL_MAPPING.get(model_name, model_name.lower().replace(" ", "-"))

def get_client() -> AsyncOpenAI:
    """
    Instantiates and returns the OpenAI Async Client.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY environment variable is missing.")
    return AsyncOpenAI(api_key=api_key)

async def sanitize_and_blend_prompt(prompts: List[str]) -> str:
    """
    Synthesize conflicting or multiple holiday concepts into a single cohesive scene using gpt-4o-mini.
    """
    if not prompts:
        return ""
    if len(prompts) == 1 and " / " not in prompts[0] and "/" not in prompts[0]:
        return prompts[0]
        
    try:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is missing.")
            
        client = AsyncOpenAI(api_key=api_key)
        
        system_prompt = (
            "You are an expert AI photographer. The user will provide multiple, sometimes "
            "conflicting themes. Your ONLY job is to merge them into ONE realistic, cohesive "
            "lifestyle photography prompt happening in a SINGLE physical location. "
            "CRITICAL: NEVER use terms like 'split-screen', 'collage', or describe two separate "
            "environments. The scene must be organically unified. Output only the final prompt, and nothing else."
        )
        
        # Split prompts if they contain slashes indicating combined holidays
        split_prompts = []
        for p in prompts:
            if " / " in p:
                split_prompts.extend(p.split(" / "))
            elif "/" in p:
                split_prompts.extend(p.split("/"))
            else:
                split_prompts.append(p)
                
        user_content = "Synthesize these concepts:\n" + "\n".join(f"- {p.strip()}" for p in split_prompts if p.strip())
        
        logger.info(f"Prompt Blender: Synthesizing {len(split_prompts)} concepts...")
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            temperature=0.7
        )
        
        sanitized = response.choices[0].message.content.strip()
        if (sanitized.startswith('"') and sanitized.endswith('"')) or (sanitized.startswith("'") and sanitized.endswith("'")):
            sanitized = sanitized[1:-1].strip()
            
        logger.info(f"Prompt Blender Result: {sanitized}")
        return sanitized
    except Exception as e:
        logger.error(f"Prompt Blender failed: {e}. Falling back to original.")
        return " / ".join(prompts)

async def generate_single_image(client: AsyncOpenAI, prompt: str, aspect_ratio: str) -> str:
    """
    Generates a single image using the resolved model (e.g. gpt-oss-120b).
































    
    Returns the image URL or base64 data URI.
    Raises exceptions on failure.
    """
    # Map aspect ratios to gpt-image-2/gpt-oss-120b supported dimensions
    size_map = {
        "1:1": "1024x1024",
        "16:9": "1792x1024",  # Landscape
        "9:16": "1024x1792",  # Portrait
        "4:3": "1024x1024",   # Fallback to square
        "3:4": "1024x1024"    # Fallback to square
    }
    size = size_map.get(aspect_ratio, "1024x1024")
    
    model_env = os.getenv("IMAGE_MODEL", "GPT-OSS 120B")
    api_model = resolve_api_model(model_env)
    
    logger.info(f"Attempting OpenAI {api_model} generation with size {size}...")
    response = await client.images.generate(
        model=api_model,
        prompt=prompt,
        n=1,
        size=size,
        quality="auto"
    )

    
    if response.data:
        item = response.data[0]
        if getattr(item, 'url', None):
            return item.url
        elif getattr(item, 'b64_json', None):
            return f"data:image/png;base64,{item.b64_json}"
        else:
            raise ValueError("No image URL or base64 data found in OpenAI response.")
    else:
        raise ValueError("Empty response received from OpenAI gpt-image-2 API.")

async def pollinations_fallback(prompt: str) -> str:
    """
    Asynchronously calls the simple, free Pollinations image generation endpoint.
    Returns the final redirected image URL string directly.
    """
    clean_prompt = prompt.replace("\n", " ").replace("\r", " ").replace("  ", " ").strip()
    encoded_prompt = urllib.parse.quote(clean_prompt)
    
    url = f"https://gen.pollinations.ai/image/{encoded_prompt}"
    logger.info(f"Attempting Pollinations fallback for: {url[:80]}...")
    
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(url)
        
    if response.status_code != 200:
        raise Exception(f"Pollinations fallback failed with HTTP {response.status_code}")
        
    return str(response.url)

async def compose_prompt_variations(client: AsyncOpenAI, data, template_str: Optional[str] = None, master_prompt: Optional[str] = None) -> list:
    """
    Calls OpenAI Chat Completion (gpt-4o-mini) to compose 5 distinct variation prompts
    using the master prompt instructions based on the requested poster_type.
    """
    import json
    system_prompt = (
        "You are an AI Prompt Composer specializing in high-end automotive, corporate, and lifestyle marketing campaigns.\n\n"
        "Your task is to create 5 distinct, final, optimized image-generation prompts based on the following master prompt guidelines.\n\n"
        "--- MASTER PROMPT SYSTEM ---\n"
        "Create a never-seen-before innovative advertisement creative that looks like a global viral marketing campaign.\n"
        "Act as a combination of:\n"
        "- Award-winning creative director\n"
        "- High-end advertising photographer\n"
        "- Luxury brand strategist\n"
        "- Viral social media campaign creator\n\n"
        "Goal: Create an advertising moment people will stop, photograph, and share (NOT a simple poster).\n\n"
        "--- RULES ---\n"
        "1. VISUAL BRAND INTEGRATION: Reflect the brand or occasion's premium design language, colors, and premium personality.\n"
        "2. ACCURACY: Depict objects (vehicles, office assets, people, greetings) with high precision, clear outlines, and authentic styling.\n"
        "3. LIFESTYLE & FEATURE INTEGRATION: Integrate the key details (offers, jobs, greetings, customer names, price differences) naturally into the environment (e.g., billboard, newspaper, digital screen, office entrance, abstract studio, highway) rather than copy-pasting text in a boring way.\n"
        "4. POSTER TYPE ADAPTATION:\n"
        "   - SALES: Show vehicles in city/studio settings, displaying pricing, offer details, CTA, and dealership names.\n"
        "   - WISHES: Focus on warm, emotive, festive setups (e.g. Diwali lights, Christmas trees, Mother's Day floral themes) with beautifully styled greetings.\n"
        "   - HIRING: Focus on professional corporate environments (offices, tech workspaces, lounges) highlighting a modern, inviting workspace.\n"
        "   - DELIVERY: Focus on the celebratory dealership moment—keys handover, big red bows, happy families, clean vehicle finish.\n"
        "   - PRICE HIKE: Focus on dramatic, bold vehicle highlights, generating a premium urgency/book-now campaign.\n"
        "   - MODEL RANGE: Focus on a clean symmetric lineup of multiple models parked in premium studio or architectural environments, emphasizing scale and cohesive design.\n"
        "5. VISUAL STYLE: Real DSLR photography, cinematic framing, golden hour or studio lighting, luxury composition. Strict avoid: CGI appearance, normal cheap posters, bad spelling, fake specs.\n"
        "6. REFERENCE IMAGES: If reference images are provided, analyze their exact visual features, styling, angles, shape, color, or modifications. Incorporate specific descriptive details from the reference images into the generated prompts so that the generated designs visually match the provided reference assets.\n\n"
        "--- OUTPUT FORMAT ---\n"
        "Output JSON only in this format:\n"
        "{\n"
        "  \"variations\": [\n"
        "    {\n"
        "      \"selected_template\": \"<concept name, e.g. Giant City Takeover>\",\n"
        "      \"final_image_prompt\": \"<complete optimized image prompt containing composition, lighting, camera angle, depth, color grading, exact text details and placements>\"\n"
        "    },\n"
        "    ...\n"
        "  ]\n"
        "}"
    )
    
    # Define viral concepts based on poster type
    ptype = (data.poster_type or "").lower()
    
    if "wishes" in ptype:
        viral_concepts = [
            {"name": "Giant City Takeover", "desc": "A massive billboard in a central city square showing a stunning greeting display for the occasion. Crowds of people looking up, capturing the bright warm design on their smartphones."},
            {"name": "Luminous Exhibition", "desc": "A premium indoor gallery light box displaying the celebration theme, casting a soft warm glow onto polished concrete floors. Visitors admiring the art."},
            {"name": "Magazine Cover Campaign", "desc": "The front page of a high-end luxury lifestyle magazine sitting on a marble coffee table, featuring the festive greeting artwork in elegant gold-foil typography."},
            {"name": "Warm Home Vibe", "desc": "A cosy modern home setting during golden hour, with the greeting poster framed on a sleek accent wall surrounded by atmospheric lighting."},
            {"name": "Minimal Luxury", "desc": "An ultra-premium, clean, abstract presentation with soft shadows, delicate light rays, and beautiful minimalist typography presenting the wishes."}
        ]
    elif "hiring" in ptype:
        viral_concepts = [
            {"name": "Giant City Takeover", "desc": "A huge building-mounted hiring advertisement in a bustling tech hub like San Francisco, showing a modern tech office graphic. Passersby taking notice."},
            {"name": "Office Welcome Display", "desc": "A modern glass lobby of a corporate headquarters. A premium digital screen displays the hiring announcement, with professional staff chatting in the background."},
            {"name": "Magazine Cover Campaign", "desc": "A clean business magazine cover layout on an executive desk, showing the recruitment details in bold aesthetic typography."},
            {"name": "Creative Agency Vibe", "desc": "A professional DSLR shot of a vibrant, creative collaborative design studio, with the 'we are hiring' banner integrated into the glass window partition."},
            {"name": "Minimal Luxury", "desc": "A high-end, clean SaaS recruitment card design with premium layout, high-contrast typography, and a modern badge."}
        ]
    elif "delivery" in ptype:
        viral_concepts = [
            {"name": "Giant City Takeover", "desc": "A grand billboard celebrating customer happiness. It showcases a brand new car delivery in a beautiful city location, radiating joy."},
            {"name": "Showroom Spotlight", "desc": "A modern dealership showroom during delivery. The vehicle is draped in a massive red ribbon, under warm, soft spotlights, with reflections on the polished floor."},
            {"name": "Magazine Cover Campaign", "desc": "A lifestyle magazine cover detailing the perfect car delivery experience, showing family joy, and premium keys."},
            {"name": "Scenic Road Trip Start", "desc": "A stunning outdoor shot at the start of a family road trip. The brand new car is clean, parked on a scenic overlook at sunrise, with keys in hand."},
            {"name": "Minimal Luxury", "desc": "A clean, artistic layout highlighting the handoff of a vehicle, with a thank you message, premium metal keychain, and sleek vehicle profile."}
        ]
    elif "price hike" in ptype:
        viral_concepts = [
            {"name": "Giant City Takeover", "desc": "A huge, high-contrast billboard warning drivers of the upcoming price increase, highlighting the car model against a dramatic skyline. People turning to look."},
            {"name": "3D Billboard Experience", "desc": "A curved 3D LED screen showing the car model emerging from the screen, accompanied by a bold ticker warning about the price change date."},
            {"name": "Magazine Cover Campaign", "desc": "An urgent financial/automotive magazine front page detailing the price hike and why to buy now. Bold, editorial layout."},
            {"name": "Dramatic Road Shot", "desc": "An action DSLR photograph of the car driving through storm clouds at dusk, evoking an intense sense of urgency and power."},
            {"name": "Minimal Luxury", "desc": "A clean, high-contrast studio portrait of the vehicle under dramatic spotlights, with a sleek, minimalist warning card detailing prices."}
        ]
    elif "range" in ptype:
        viral_concepts = [
            {"name": "Giant City Takeover", "desc": "A massive building-size horizontal billboard in a premium downtown area displaying a fleet of luxury cars lined up. Modern lighting, cinematic scale."},
            {"name": "3D Billboard Experience", "desc": "A futuristic curved 3D screen where a series of brand new cars drive forward side by side, popping out in perspective."},
            {"name": "Magazine Cover Campaign", "desc": "A double-page spread in an elite automotive magazine showing the fleet lined up in a symmetrical design. Minimalist headline, elegant branding."},
            {"name": "Epic Landscape Lineup", "desc": "A professional drone shot of a range of vehicles driving in a staggered formation along a scenic coastal highway during sunset."},
            {"name": "Minimal Luxury", "desc": "A clean modern architectural showroom with a lineup of glossy luxury vehicles in monochromatic tones. High-end lighting, reflections."}
        ]
    else:
        # Sales Poster
        viral_concepts = [
            {"name": "Giant City Takeover", "desc": "A massive building-size premium digital screen hoarding in a luxury city district showcasing the car. People looking amazed and recording videos with their smartphones."},
            {"name": "3D Billboard Experience", "desc": "A realistic famous city-style curved LED screen with the vehicle appearing to burst through in a perspective illusion. Crowd reaction and viral outdoor marketing feel."},
            {"name": "Newspaper Comes Alive", "desc": "A person reading a high-end physical morning newspaper on a premium wood coffee table. The car and offer blend beautifully into the front page layout."},
            {"name": "Road Domination", "desc": "Cinematic automobile photography of the vehicle driving through powerful landscapes, capturing an adventurous and aspirational lifestyle journey during sunset."},
            {"name": "Minimal Luxury", "desc": "An ultra-premium, clean exhibition space with luxury lighting, high-end reflections, and clean typography highlighting the vehicle and offer."}
        ]
        
    # Build dynamic database template instruction if provided
    template_instruction = ""
    if template_str or master_prompt:
        template_instruction = (
            f"\n\n--- DATABASE PROMPT TEMPLATE REQUIREMENTS ---\n"
            f"You MUST align the final prompt concepts with these database template requirements:\n"
            f"Master prompt style guidelines: {master_prompt or 'None'}\n"
            f"Database template prompt: {template_str or 'None'}\n"
            f"Be sure to resolve and integrate all fields such as color, features, price, and CTA text exactly as requested."
        )

    user_content = (
        f"Poster Type: {data.poster_type}\n"
        f"Input Variables:\n"
        f"- Brand: {data.brand}\n"
        f"- Dealership Name: {data.dealership_name}\n"
        f"- Car Model: {data.car_model}\n"
        f"- Offer Details: {data.offer_details}\n"
        f"- Starting Price: {data.starting_price}\n"
        f"- Location: {data.location}\n"
        f"- Website / CTA: {data.website_cta}\n"
        f"- Aspect Ratio: {data.aspect_ratio}\n"
        f"- Vehicle Color: {data.vehicle_color}\n"
        f"- Offer Type: {data.offer_type}\n"
        f"- Features: {data.features}\n"
        f"- CTA Text: {data.cta_text}\n"
        f"- Contact Number: {data.contact_number}\n"
        f"- Occasion: {data.occasion}\n"
        f"- Greeting Message: {data.greeting_message}\n"
        f"- Background Style: {data.background_style}\n"
        f"- Job Position: {data.job_position}\n"
        f"- Department: {data.department}\n"
        f"- Experience: {data.experience}\n"
        f"- Salary Range: {data.salary_range}\n"
        f"- Job Location: {data.job_location}\n"
        f"- Apply Contact: {data.apply_contact}\n"
        f"- Hiring Badge Style: {data.hiring_badge_style}\n"
        f"- Customer Name: {data.customer_name}\n"
        f"- Delivery Date: {data.delivery_date}\n"
        f"- Delivery Location: {data.delivery_location}\n"
        f"- Thank You Message: {data.thank_you_message}\n"
        f"- Current Price: {data.current_price}\n"
        f"- Upcoming Price: {data.upcoming_price}\n"
        f"- Effective Date: {data.effective_date}\n"
        f"- Price Difference: {data.price_difference}\n"
        f"- Benefits Before Hike: {data.benefits_before_hike}\n"
        f"- Urgency Message: {data.urgency_message}\n"
        f"- Selected Models: {', '.join(data.selected_models) if data.selected_models else None}\n"
        f"- Main Headline: {data.main_headline}\n"
        f"- Sub Headline: {data.sub_headline}{template_instruction}\n\n"
        "Please generate 5 distinct final prompts, each corresponding to one of these concept directions:\n"
    )
    for idx, c in enumerate(viral_concepts):
        user_content += f"{idx+1}. {c['name']}: {c['desc']}\n"
        
    user_content_list = [{"type": "text", "text": user_content}]
    
    if getattr(data, "reference_images", None):
        for img in data.reference_images:
            if img.startswith("data:") or img.startswith("http"):
                user_content_list.append({
                    "type": "image_url",
                    "image_url": {
                        "url": img
                    }
                })

    logger.info(f"Calling OpenAI Chat Completion to compose {data.poster_type} prompts (with reference images)...")
    response = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content_list}
        ],
        response_format={"type": "json_object"},
        temperature=0.75
    )
    
    content = response.choices[0].message.content
    result = json.loads(content)
    return result.get("variations", [])
