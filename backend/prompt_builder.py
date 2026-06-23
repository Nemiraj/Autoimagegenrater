from pydantic import BaseModel, Field
from typing import List, Optional, Union

class ImageGenerationRequest(BaseModel):
    poster_type: str = Field("Sales Poster", description="Type of poster: Sales Poster, Wishes Poster, Hiring Poster, Delivery Poster, Price Hike Poster, Model Range Poster")
    aspect_ratio: str = Field("16:9", description="Aspect ratio (e.g. 1:1, 16:9)")
    
    # Sales Poster & General Automobile Fields
    brand: Optional[str] = Field(None, description="Brand name of the automobile")
    dealership_name: Optional[str] = Field(None, description="Dealership Name")
    car_model: Optional[str] = Field(None, description="Car Model")
    offer_details: Optional[str] = Field(None, description="Details of the offer")
    starting_price: Optional[str] = Field(None, description="Starting Price")
    location: Optional[str] = Field(None, description="Location context")
    website_cta: Optional[str] = Field(None, description="Website or Call to Action link")
    vehicle_color: Optional[str] = Field(None, description="Vehicle Color Selection")
    offer_type: Optional[str] = Field(None, description="Offer Type")
    features: Optional[Union[List[str], str]] = Field(None, description="Added features list")
    cta_text: Optional[str] = Field(None, description="CTA button text")
    contact_number: Optional[str] = Field(None, description="Contact Number")
    
    # Wishes Poster Fields
    occasion: Optional[str] = Field(None, description="Wishes occasion (e.g., Diwali, Birthday)")
    greeting_message: Optional[str] = Field(None, description="Greeting Message")
    background_style: Optional[str] = Field(None, description="Background Style description")
    
    # Hiring Poster Fields
    job_position: Optional[str] = Field(None, description="Job Position")
    department: Optional[str] = Field(None, description="Department")
    experience: Optional[str] = Field(None, description="Experience required")
    salary_range: Optional[str] = Field(None, description="Salary Range")
    job_location: Optional[str] = Field(None, description="Job Location")
    apply_contact: Optional[str] = Field(None, description="Apply Contact email/phone")
    hiring_badge_style: Optional[str] = Field(None, description="Hiring Badge Style (e.g., Modern, Bold)")
    
    # Delivery Poster Fields
    customer_name: Optional[str] = Field(None, description="Customer Name")
    delivery_date: Optional[str] = Field(None, description="Delivery Date")
    delivery_location: Optional[str] = Field(None, description="Delivery Location")
    thank_you_message: Optional[str] = Field(None, description="Thank You Message")
    
    # Price Hike Poster Fields
    current_price: Optional[str] = Field(None, description="Current Price")
    upcoming_price: Optional[str] = Field(None, description="Upcoming Price")
    effective_date: Optional[str] = Field(None, description="Effective Date of Price Hike")
    price_difference: Optional[str] = Field(None, description="Price Difference")
    benefits_before_hike: Optional[str] = Field(None, description="Benefits Before Price Hike")
    urgency_message: Optional[str] = Field(None, description="Urgency Message")
    
    # Model Range Poster Fields
    selected_models: Optional[List[str]] = Field(None, description="List of selected vehicle models")
    main_headline: Optional[str] = Field(None, description="Main Headline")
    sub_headline: Optional[str] = Field(None, description="Sub Headline")
    
    # Dynamic Retrieval Data Fields
    model: Optional[str] = Field(None, description="Model alias/fallback name")
    variants: Optional[List[str]] = Field(None, description="Retrieved Variant Names list")
    colors: Optional[List[dict]] = Field(None, description="Retrieved Colors list (name and hex)")
    images: Optional[List[dict]] = Field(None, description="Retrieved Images list (image_type and image_url)")
    fuel_type: Optional[str] = Field(None, description="Retrieved Fuel Type")
    transmission: Optional[str] = Field(None, description="Retrieved Transmission Type")
    reference_images: Optional[List[str]] = Field(None, description="List of base64 reference images")

# Predefined variation concepts matching the Creative Idea Engine
BACKGROUNDS = [
    "Giant City Takeover",
    "3D Billboard Experience",
    "Magazine Cover Campaign",
    "Road Domination",
    "Minimal Luxury"
]

import re

def safe_format(tmpl: str, replacements_dict: dict) -> str:
    """
    Safely replace placeholder variables in curly braces without raising KeyErrors.
    """
    def replace(match):
        key = match.group(1)
        return str(replacements_dict.get(key, match.group(0)))
    return re.sub(r"\{([^{}]+)\}", replace, tmpl)

def create_prompt_variation(data: ImageGenerationRequest, idx: int, template_str: Optional[str] = None, master_prompt: Optional[str] = None) -> str:
    """
    Fallback builder that formats database templates or hardcoded defaults.
    """
    # Common Concepts mapped to general environments
    concepts = [
        f"A massive building-size billboard advertisement in {data.location or 'a major metropolitan area'} displaying the creative campaign.",
        f"A curved 3D LED billboard screen in a busy shopping district showcasing the creative in realistic perspective, with crowds taking photos.",
        f"A premium editorial magazine page on a clean marble table displaying the creative print campaign.",
        f"A high-quality realistic lifestyle DSLR photograph capturing the subject in action in a premium cinematic setting.",
        f"A clean, minimalist high-end studio showcase of the subject with premium lighting, luxury details, and abstract reflections."
    ]
    concept = concepts[idx % len(concepts)]

    # Prepare replacements dictionary covering all possible template variables
    features_str = ""
    if data.features:
        if isinstance(data.features, list):
            features_str = ", ".join(data.features)
        else:
            features_str = str(data.features)

    models_str = ""
    if data.selected_models:
        models_str = ", ".join(data.selected_models)

    bg_style = data.background_style or "studio showroom lighting"
    
    replacements = {
        "year": "2026",
        "make": data.brand or "Vehicle",
        "model": data.car_model or data.model or "Model",
        "color": data.vehicle_color or "standard",
        "offer_amount": data.offer_details or "exclusive benefits",
        "offer_type": data.offer_type or "special offer",
        "key_features": features_str or "advanced specifications",
        "ex_showroom_price": data.starting_price or data.price or "attractive pricing",
        "background_style": bg_style,
        "cta_text": data.cta_text or "Book Now",
        "occasion": data.occasion or "Celebration",
        "greeting_message": data.greeting_message or "Greetings from our family to yours.",
        "dealer_name": data.dealership_name or "our dealership",
        "location": data.location or data.job_location or data.delivery_location or "Main Showroom",
        "job_position": data.job_position or "Sales Consultant",
        "phone": data.contact_number or data.apply_contact or "our contact number",
        "customer_name": data.customer_name or "Valued Customer",
        "delivery_date": data.delivery_date or "Today",
        "current_price": data.current_price or "current price",
        "future_price": data.upcoming_price or "new price",
        "effective_date": data.effective_date or "effective date",
        "range_models": models_str or "SUV fleet",
        "range_details": data.sub_headline or "cohesive styling and safety",
        "brand_theme_color": "premium palette",
        "brand_logo": data.dealership_name or "Brand Logo"
    }

    # Use template_str if present, fallback to master_prompt if present
    active_template = template_str if template_str else master_prompt
    if active_template:
        formatted_subject = safe_format(active_template, replacements)
        return (
            f"Create an ultra-realistic 4K professional creative image.\n"
            f"Concept: {concept}\n"
            f"Visual features: {formatted_subject}\n"
            f"Ensure clean layout, warm inviting lighting, and a premium editorial look."
        )

    # Hardcoded program fallback list if template is not available
    ptype = data.poster_type.lower()
    
    if "wishes" in ptype:
        occasion = data.occasion or "Celebration"
        greeting = data.greeting_message or "Warmest greetings from our family to yours."
        bg = data.background_style or "a premium festive lighting backdrop"
        brand_info = f" featuring subtle branding for {data.dealership_name}" if data.dealership_name else ""
        
        return (
            f"Create an ultra-realistic 4K professional greeting poster for {occasion}.\n"
            f"Concept: {concept}\n"
            f"Visual features: A beautifully designed {occasion} poster in a {bg} background, with high-quality festive motifs.{brand_info}\n"
            f"Text content: '{greeting}' printed in elegant premium typography.\n"
            f"Ensure clean layout, warm inviting lighting, and a premium editorial look."
        )
        
    elif "hiring" in ptype:
        pos = data.job_position or "Professional"
        dept = data.department or "Operations"
        exp = f"with {data.experience} experience" if data.experience else ""
        salary = f"offering {data.salary_range}" if data.salary_range else ""
        loc = f"in {data.job_location}" if data.job_location else ""
        contact = f"Apply via: {data.apply_contact}" if data.apply_contact else ""
        badge = data.hiring_badge_style or "modern SaaS badge"
        comp = f"at {data.dealership_name}" if data.dealership_name else "at a premium dealership"
        
        return (
            f"Create an ultra-realistic 4K corporate recruitment poster.\n"
            f"Concept: {concept}\n"
            f"Visual features: A sleek modern office background showcasing a professional workspace. Includes a '{badge}' style recruitment emblem saying 'WE ARE HIRING'.\n"
            f"Details: Position: {pos} - Department: {dept} {exp} {salary} {loc}.{comp}\n"
            f"CTA: {contact}\n"
            f"Ensure it looks like a modern tech startup hiring announcement with balanced typography and corporate branding."
        )
        
    elif "delivery" in ptype:
        cust = data.customer_name or "Valued Customer"
        model = data.car_model or "Premium Car"
        loc = f"at {data.delivery_location}" if data.delivery_location else ""
        date = f"on {data.delivery_date}" if data.delivery_date else ""
        msg = data.thank_you_message or "Thank you for choosing us!"
        dealer = f"Presented by {data.dealership_name}" if data.dealership_name else ""
        
        return (
            f"Create an ultra-realistic 4K emotional customer celebration poster.\n"
            f"Concept: {concept}\n"
            f"Visual features: A happy family/customer standing next to their brand new glossy {model} wrapped in a large red gift bow {loc} {date}.\n"
            f"Details: The vehicle is clean and pristine with shiny paint and wheels.\n"
            f"Text banner: '{msg}' {dealer}.\n"
            f"Ensure high-end lighting, warm happy emotional vibe, and authentic dealership showroom reflections."
        )
        
    elif "price hike" in ptype:
        model = data.car_model or "Vehicle Model"
        brand_name = data.brand or "Automobile"
        curr = data.current_price or "current price"
        upc = data.upcoming_price or "upcoming price"
        diff = f"Save {data.price_difference} today" if data.price_difference else ""
        eff = f"Effective date: {data.effective_date}" if data.effective_date else ""
        benefits = f"Benefits: {data.benefits_before_hike}" if data.benefits_before_hike else ""
        urgency = data.urgency_message or "Hurry, book yours before the price increases!"
        
        return (
            f"Create an ultra-realistic 4K urgent automotive announcement poster.\n"
            f"Concept: {concept}\n"
            f"Visual features: A dramatic and powerful shot of the {brand_name} {model} with bold countdown-style warning indicators.\n"
            f"Details: Current price {curr} rising to {upc}. {eff}. {benefits}. {diff}.\n"
            f"Urgency message: '{urgency}'\n"
            f"Ensure premium high-contrast lighting, bold corporate urgency themes, and sharp legible text layout."
        )
        
    elif "range" in ptype:
        models = ", ".join(data.selected_models) if data.selected_models else "multiple cars"
        bg = data.background_style or "modern abstract studio"
        brand_name = data.brand or "Brand"
        head = data.main_headline or "The Premium Range"
        sub = data.sub_headline or "Experience luxury at every scale"
        cta = f"Book online: {data.website_cta}" if data.website_cta else ""
        
        return (
            f"Create an ultra-realistic 4K premium automotive fleet lineup poster.\n"
            f"Concept: {concept}\n"
            f"Visual features: A line of luxury {brand_name} vehicles ({models}) parked symmetrically in a premium {bg} setting. Dramatic lighting highlighting each vehicle silhouette.\n"
            f"Typography: Main title '{head}' and subtitle '{sub}'.\n"
            f"CTA: {cta}\n"
            f"Ensure strict editorial alignment, professional vehicle styling, and high-end automotive campaign aesthetic."
        )
        
    else:
        # Default: Sales Poster
        color_info = f" featuring a {data.vehicle_color} model" if data.vehicle_color else ""
        if data.features:
            if isinstance(data.features, list):
                features_info = f" Features: {', '.join(data.features)}."
            else:
                features_info = f" Features: {data.features}."
        else:
            features_info = ""
            
        price_info = f" Price: Starting From {data.starting_price}" if data.starting_price else ""
        cta_info = f" CTA: {data.website_cta}" if data.website_cta else ""
        brand_info = f"{data.brand} " if data.brand else ""
        model_info = data.car_model or "Vehicle"
        
        return (
            f"Create an ultra-realistic 4K professional automotive advertisement for {brand_info}{model_info}{color_info}.\n"
            f"Concept: {concept}\n"
            f"Dealership context: {data.dealership_name or 'Premium Dealership'}\n"
            f"Offer details: {data.offer_details or 'Exclusive seasonal offers'}.{features_info}\n"
            f"{price_info}\n"
            f"{cta_info}\n"
            f"Ensure it looks like a real luxury brand marketing campaign, with natural lighting and professional composition."
        )

