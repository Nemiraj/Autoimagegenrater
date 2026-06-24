import logging

logger = logging.getLogger(__name__)

# Complete mapping of brand names (lowercase keys) to their actual product categories and models
BRAND_PRODUCT_REGISTRY = {
    "tata": {
        "category": "passenger vehicle",
        "product_name": "car",
        "models": ["Nexon", "Curvv", "Altroz", "Harrier", "Safari"],
        "default_color": "white",
        "vehicle_type": "car"
    },
    "toyota": {
        "category": "passenger vehicle",
        "product_name": "SUV",
        "models": ["Fortuner", "Innova", "Hyryder", "Glanza", "Hilux"],
        "default_color": "white",
        "vehicle_type": "car"
    },
    "ford": {
        "category": "passenger vehicle",
        "product_name": "SUV",
        "models": ["Endeavour", "Mustang", "Ranger"],
        "default_color": "red",
        "vehicle_type": "car"
    },
    "ashok": {
        "category": "commercial vehicle",
        "product_name": "heavy-duty commercial truck",
        "models": ["Bada Dost", "Dost", "Saathi"],
        "default_color": "blue",
        "vehicle_type": "truck"
    },
    "ashok leyland": {
        "category": "commercial vehicle",
        "product_name": "heavy-duty commercial truck",
        "models": ["Bada Dost", "Dost", "Saathi"],
        "default_color": "blue",
        "vehicle_type": "truck"
    },
    "ather": {
        "category": "electric two-wheeler",
        "product_name": "electric scooter",
        "models": ["450X", "Rizta", "450S", "Apex"],
        "default_color": "mint green",
        "vehicle_type": "scooter"
    },
    "chetak": {
        "category": "electric two-wheeler",
        "product_name": "electric scooter",
        "models": ["Chetak EV", "Chetak Premium"],
        "default_color": "gold",
        "vehicle_type": "scooter"
    },
    "byd": {
        "category": "electric vehicle",
        "product_name": "electric SUV",
        "models": ["Atto 3", "Seal", "E6"],
        "default_color": "blue",
        "vehicle_type": "car"
    },
    "bajaj": {
        "category": "two-wheeler",
        "product_name": "motorcycle",
        "models": ["Pulsar", "Dominar", "Platina", "Chetak"],
        "default_color": "black",
        "vehicle_type": "motorcycle"
    },
    "bigbikes": {
        "category": "two-wheeler",
        "product_name": "premium superbike",
        "models": ["Ninja", "Hayabusa", "Goldwing"],
        "default_color": "green",
        "vehicle_type": "motorcycle"
    },
    "citroen": {
        "category": "passenger vehicle",
        "product_name": "car",
        "models": ["C3", "C5 Aircross", "eC3"],
        "default_color": "orange",
        "vehicle_type": "car"
    },
    "harlydavidson": {
        "category": "two-wheeler",
        "product_name": "premium cruiser motorcycle",
        "models": ["Fat Boy", "Iron 883", "Pan America"],
        "default_color": "black",
        "vehicle_type": "motorcycle"
    },
    "hondabike": {
        "category": "two-wheeler",
        "product_name": "motorcycle",
        "models": ["Activa", "Shine", "Unicorn", "CB350"],
        "default_color": "red",
        "vehicle_type": "motorcycle"
    },
    "hyundai": {
        "category": "passenger vehicle",
        "product_name": "car",
        "models": ["Creta", "i20", "Verna", "Tucson"],
        "default_color": "white",
        "vehicle_type": "car"
    },
    "jeep": {
        "category": "passenger vehicle",
        "product_name": "premium off-road SUV",
        "models": ["Compass", "Meridian", "Wrangler", "Grand Cherokee"],
        "default_color": "dark green",
        "vehicle_type": "car"
    },
    "kia": {
        "category": "passenger vehicle",
        "product_name": "car",
        "models": ["Seltos", "Sonet", "Carens", "EV6"],
        "default_color": "grey",
        "vehicle_type": "car"
    },
    "mg": {
        "category": "passenger vehicle",
        "product_name": "car",
        "models": ["Hector", "Astor", "ZS EV", "Comet EV"],
        "default_color": "red",
        "vehicle_type": "car"
    },
    "mahindra": {
        "category": "passenger vehicle",
        "product_name": "rugged SUV",
        "models": ["Thar", "XUV700", "Scorpio-N", "Bolero"],
        "default_color": "black",
        "vehicle_type": "car"
    },
    "maruti": {
        "category": "passenger vehicle",
        "product_name": "car",
        "models": ["Swift", "Baleno", "Brezza", "Grand Vitara"],
        "default_color": "blue",
        "vehicle_type": "car"
    },
    "nissan": {
        "category": "passenger vehicle",
        "product_name": "car",
        "models": ["Magnite", "Kicks"],
        "default_color": "silver",
        "vehicle_type": "car"
    },
    "piaggio": {
        "category": "two-wheeler",
        "product_name": "Vespa scooter",
        "models": ["Vespa VXL", "Vespa SXL", "Aprilia SR"],
        "default_color": "yellow",
        "vehicle_type": "scooter"
    },
    "renault": {
        "category": "passenger vehicle",
        "product_name": "car",
        "models": ["Kwid", "Kiger", "Triber"],
        "default_color": "blue",
        "vehicle_type": "car"
    },
    "royanenfield": {
        "category": "two-wheeler",
        "product_name": "classic cruiser motorcycle",
        "models": ["Classic 350", "Bullet 350", "Himalayan", "Interceptor"],
        "default_color": "black",
        "vehicle_type": "motorcycle"
    },
    "skoda": {
        "category": "passenger vehicle",
        "product_name": "car",
        "models": ["Slavia", "Kushaq", "Kodiaq"],
        "default_color": "red",
        "vehicle_type": "car"
    },
    "vw": {
        "category": "passenger vehicle",
        "product_name": "car",
        "models": ["Taigun", "Virtus", "Tiguan"],
        "default_color": "silver",
        "vehicle_type": "car"
    },
    "volkswagen": {
        "category": "passenger vehicle",
        "product_name": "car",
        "models": ["Taigun", "Virtus", "Tiguan"],
        "default_color": "silver",
        "vehicle_type": "car"
    },
    "vinfast": {
        "category": "electric vehicle",
        "product_name": "electric car",
        "models": ["VF 8", "VF 9", "VF e34"],
        "default_color": "blue",
        "vehicle_type": "car"
    }
}

def resolve_brand_product_info(brand_name: str) -> dict:
    """
    Looks up a brand name in the registry to determine its actual product category,
    product type noun, real vehicle models list, and default color.
    """
    if not brand_name:
        return {
            "category": "passenger vehicle",
            "product_name": "vehicle",
            "models": ["Vehicle"],
            "default_color": "white",
            "vehicle_type": "car"
        }
        
    name_clean = brand_name.strip().lower()
    
    # Check for direct match
    if name_clean in BRAND_PRODUCT_REGISTRY:
        return BRAND_PRODUCT_REGISTRY[name_clean]
        
    # Check for partial matches
    for key, info in BRAND_PRODUCT_REGISTRY.items():
        if key in name_clean or name_clean in key:
            return info
            
    # Generic fallback
    return {
        "category": "passenger vehicle",
        "product_name": "vehicle",
        "models": [f"{brand_name} Model"],
        "default_color": "white",
        "vehicle_type": "car"
    }
