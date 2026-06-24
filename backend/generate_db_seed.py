#!/usr/bin/env python3
"""
Imagenix Database Seed Generator
Author: Senior Python Backend Engineer

This script scans a directory of transparent templates structured by brand and dealership,
and generates a complete, clean, ready-to-run MySQL seed SQL file.

Directory structure scanned:
  assets/dealers/<Brand-Folder>/<Dealership-Folder>/<Image-Files>

Generated Output:
  generated_dealerships_seed.sql
"""

import os
import sys
import json
import random

def escape_sql_string(val):
    """Escapes single quotes in string variables for SQL insertion."""
    if val is None:
        return "NULL"
    # Double single quotes to escape them in MySQL literals
    escaped = str(val).replace("'", "''")
    return f"'{escaped}'"

def escape_sql_json(data):
    """Encodes dictionaries or lists into JSON and escapes them for MySQL JSON columns."""
    if data is None:
        return "NULL"
    json_str = json.dumps(data)
    escaped = json_str.replace("'", "''")
    return f"'{escaped}'"

def get_brand_defaults(brand_name):
    """
    Returns standard fallback active models, model colors, and powertrains
    based on the cleaned brand name.
    """
    brand_lower = brand_name.lower().strip()
    if "tata" in brand_lower:
        return {
            "powertrains": ["EV", "PV"],
            "active_models": ["Nexon", "Curvv", "Altroz"],
            "model_colors": {"Nexon": "red", "Curvv": "blue", "Altroz": "white"},
            "code_prefix": "TATA"
        }
    elif "toyota" in brand_lower:
        return {
            "powertrains": ["PV", "EV"],
            "active_models": ["Fortuner", "Innova", "Hyryder"],
            "model_colors": {"Fortuner": "black", "Innova": "bronze", "Hyryder": "blue"},
            "code_prefix": "TOY"
        }
    elif "ford" in brand_lower:
        return {
            "powertrains": ["PV"],
            "active_models": ["Endeavour", "Mustang"],
            "model_colors": {"Endeavour": "silver", "Mustang": "red"},
            "code_prefix": "FORD"
        }
    else:
        # Generic fallback for any other brand
        model_1 = f"{brand_name} SUV"
        model_2 = f"{brand_name} Sedan"
        return {
            "powertrains": ["ICE", "EV"],
            "active_models": [model_1, model_2],
            "model_colors": {model_1: "white", model_2: "black"},
            "code_prefix": brand_name[:3].upper()
        }

def get_template_layout_metadata(brand_name, template_name):
    """
    Dynamically returns layout metadata based on brand name heuristics.
    """
    brand_lower = brand_name.lower().strip()
    
    # 1. VW Template (Text Top & Bottom)
    if "volkswagen" in brand_lower or "vw" in brand_lower:
        return {
            "layout_type": "horizontal_split",
            "safe_zone": "middle",
            "negative_space_top": "35%",
            "negative_space_bottom": "25%",
            "negative_space_left": "0%",
            "negative_space_right": "0%"
        }
    # 2. Toyota Template (Text Left Side)
    elif "toyota" in brand_lower:
        return {
            "layout_type": "vertical_split",
            "safe_zone": "right",
            "negative_space_top": "0%",
            "negative_space_bottom": "0%",
            "negative_space_left": "40%",
            "negative_space_right": "0%"
        }
    # 3. Tata Template (Text at the Bottom Center/Bottom Right)
    elif "tata" in brand_lower:
        return {
            "layout_type": "horizontal_split",
            "safe_zone": "middle",
            "negative_space_top": "0%",
            "negative_space_bottom": "30%",
            "negative_space_left": "0%",
            "negative_space_right": "0%"
        }
    # 4. Ford Template (Text at the Top Left or Bottom Right)
    elif "ford" in brand_lower:
        return {
            "layout_type": "asymmetrical",
            "safe_zone": "bottom_right",
            "negative_space_top": "30%",
            "negative_space_bottom": "0%",
            "negative_space_left": "35%",
            "negative_space_right": "0%"
        }
    # Default fallback: safe_zone: middle
    else:
        return {
            "layout_type": "horizontal_split",
            "safe_zone": "middle",
            "negative_space_top": "20%",
            "negative_space_bottom": "20%",
            "negative_space_left": "0%",
            "negative_space_right": "0%"
        }

def get_template_safe_zone_bbox(brand_name, w, h):
    """
    Returns standard safe bounding box coordinates based on brand name heuristics.
    Pastes base image starting at y=0 to cover transparent headers and overlays.
    Restricts height to avoid covering details behind solid bottom footers.
    """
    brand_lower = brand_name.lower().strip()
    
    # 1. VW Template (Bottom 25% negative space)
    if "volkswagen" in brand_lower or "vw" in brand_lower:
        return {
            "safe_x": 0,
            "safe_y": 0,
            "safe_width": w,
            "safe_height": int(h * 0.75)
        }
    # 2. Toyota Template (Bottom 15% negative space)
    elif "toyota" in brand_lower:
        return {
            "safe_x": 0,
            "safe_y": 0,
            "safe_width": w,
            "safe_height": int(h * 0.85)
        }
    # 3. Tata Template (Bottom 20% negative space)
    elif "tata" in brand_lower:
        return {
            "safe_x": 0,
            "safe_y": 0,
            "safe_width": w,
            "safe_height": int(h * 0.80)
        }
    # 4. Ford Template (Bottom 20% negative space)
    elif "ford" in brand_lower:
        return {
            "safe_x": 0,
            "safe_y": 0,
            "safe_width": w,
            "safe_height": int(h * 0.80)
        }
    # Default fallback: safe_zone: top 80%
    else:
        return {
            "safe_x": 0,
            "safe_y": 0,
            "safe_width": w,
            "safe_height": int(h * 0.80)
        }

def get_template_aspect_ratio(w, h):
    """
    Resolves the aspect ratio based on actual image dimensions.
    """
    if w == h:
        return "1:1"
    elif w < h:
        return "4:5"
    else:
        return "16:9"

def seed_dummy_directories(base_path):
    """Proactively seeds a sample directory structure if none is present on disk."""
    print(f"Target folder '{base_path}' is empty or missing.")
    print("Creating a sample brand/dealership directory structure for local testing...")
    
    samples = [
        ("Tata-accounts", "Jasper-tata-delhi", ["diwali_banner_1.png", "nexon_promo.jpg"]),
        ("Toyota-group", "Lanson-toyota-mumbai", ["hyryder_showcase.png"]),
        ("Ford-motors", "Harpreet-ford-chennai", ["endeavour_banner.jpg", "mustang_overlay.png"])
    ]
    
    for brand, dealer, files in samples:
        dealer_path = os.path.join(base_path, brand, dealer)
        os.makedirs(dealer_path, exist_ok=True)
        for f in files:
            file_path = os.path.join(dealer_path, f)
            with open(file_path, "w") as file:
                file.write("DUMMY IMAGE BINARY CONTENT")
            print(f"  [Created Sample] {os.path.relpath(file_path, base_path)}")
    print("Sample directory setup completed successfully.\n")

def main():
    print("=" * 80)
    print("IMAGENIX AUTOMATIC SQL DATABASE SEED GENERATOR")
    print("=" * 80)

    # 1. Resolve dealers directory path
    script_dir = os.path.dirname(os.path.abspath(__file__))
    workspace_root = os.path.dirname(script_dir)
    cwd = os.getcwd()
    
    # We look for 'assets/dealers' in workspace root, current working directory, or relative to the script directory
    paths_to_check = [
        os.path.join(workspace_root, "assets", "dealers"),
        os.path.join(cwd, "assets", "dealers"),
        os.path.join(script_dir, "assets", "dealers")
    ]
    
    dealers_dir = None
    for path in paths_to_check:
        if os.path.exists(path) and os.path.isdir(path):
            dealers_dir = path
            break
            
    if not dealers_dir:
        # Default to script_dir/assets/dealers for standard FastAPI serving layout
        dealers_dir = os.path.join(script_dir, "assets", "dealers")
        os.makedirs(dealers_dir, exist_ok=True)
        seed_dummy_directories(dealers_dir)
    else:
        # Check if empty
        if not os.listdir(dealers_dir):
            seed_dummy_directories(dealers_dir)

    print(f"Scanning templates directory: {dealers_dir}\n")

    # SQL output structures
    sql_statements = []
    
    # Predefined known Brand ID map to sync perfectly with live `brands` table
    brand_id_map = {
        "tata": 1,
        "toyota": 2,
        "ford": 3
    }
    next_brand_id = 4
    
    generated_codes = set()
    
    # Header initialization
    sql_statements.append("-- =====================================================")
    sql_statements.append("-- Generated Dealerships and Templates Seed Script")
    sql_statements.append("-- Automatically generated by generate_db_seed.py")
    sql_statements.append("-- =====================================================")
    sql_statements.append("\nUSE `ai_image_gen`;\n")
    sql_statements.append("SET FOREIGN_KEY_CHECKS = 0;")
    sql_statements.append("TRUNCATE TABLE `templates`;")
    sql_statements.append("TRUNCATE TABLE `dealerships`;")
    sql_statements.append("SET FOREIGN_KEY_CHECKS = 1;\n")

    brand_count = 0
    dealer_count = 0
    template_count = 0
    
    # Track Brand inserts for dynamically added brands
    brand_inserts = []
    
    # Iterate through brand directories
    brand_folders = sorted([f for f in os.listdir(dealers_dir) if os.path.isdir(os.path.join(dealers_dir, f))])
    
    for brand_folder in brand_folders:
        brand_path = os.path.join(dealers_dir, brand_folder)
        
        # Clean brand name (e.g. "Tata-accounts" -> "Tata")
        brand_clean = brand_folder.split("-")[0].split("_")[0].strip().title()
        brand_key = brand_clean.lower()
        
        # Resolve brand ID
        if brand_key in brand_id_map:
            brand_id = brand_id_map[brand_key]
        else:
            brand_id = next_brand_id
            brand_id_map[brand_key] = brand_id
            next_brand_id += 1
            
            # Formulate dynamic brand insertion statement if it is not a pre-seeded one
            brand_prefix = brand_clean[:3].upper()
            brand_inserts.append(
                f"INSERT IGNORE INTO `brands` (`id`, `name`, `code_prefix`, `logo_url`) "
                f"VALUES ({brand_id}, {escape_sql_string(brand_clean)}, {escape_sql_string(brand_prefix)}, NULL);"
            )
            print(f"Registered new brand dynamically: '{brand_clean}' with ID {brand_id}")
            
        brand_count += 1
        
        # Fetch brand default specifications
        defaults = get_brand_defaults(brand_clean)
        
        # Parse dealerships under this brand
        dealer_folders = sorted([d for d in os.listdir(brand_path) if os.path.isdir(os.path.join(brand_path, d))])
        
        for dealer_folder in dealer_folders:
            dealer_path = os.path.join(brand_path, dealer_folder)
            
            # Clean dealership name (e.g. "Jasper-tata-delhi" -> "Jasper Tata Delhi")
            dealer_clean = dealer_folder.replace("-", " ").replace("_", " ").strip().title()
            
            # Generate unique dealership code: TAT-DEL-8492
            words = dealer_folder.replace("-", " ").replace("_", " ").split()
            city = words[-1] if words else "LOC"
            
            brand_prefix = defaults["code_prefix"]
            city_prefix = city[:3].upper()
            
            # Guarantee uniqueness
            while True:
                rand_num = random.randint(1000, 9999)
                dealer_code = f"{brand_prefix}-{city_prefix}-{rand_num}"
                if dealer_code not in generated_codes:
                    generated_codes.add(dealer_code)
                    break
            
            # Create dealership variables
            contact_email = f"sales@{dealer_folder.lower()}.com"
            phone = f"+91 {random.randint(70, 99)} {random.randint(1000, 9999)} {random.randint(1000, 9999)}"
            address = f"Showroom Address for {dealer_clean}, {city.title()}, India"
            website = f"www.{dealer_folder.lower()}.co.in"
            location = city.title()
            
            # Regions heuristic
            regions = ["North", "South", "East", "West"]
            region = random.choice(regions)
            
            # Generate SQL statement for dealership
            sql_statements.append(f"-- Dealership: {dealer_clean}")
            sql_statements.append(
                f"INSERT INTO `dealerships` (\n"
                f"  `brand_id`, `name`, `code`, `contact_email`, `phone`, \n"
                f"  `address`, `website`, `location`, `region`, \n"
                f"  `powertrains`, `active_models`, `model_colors`, `status`\n"
                f") VALUES (\n"
                f"  {brand_id}, {escape_sql_string(dealer_clean)}, {escape_sql_string(dealer_code)}, \n"
                f"  {escape_sql_string(contact_email)}, {escape_sql_string(phone)}, {escape_sql_string(address)}, \n"
                f"  {escape_sql_string(website)}, {escape_sql_string(location)}, {escape_sql_string(region)}, \n"
                f"  {escape_sql_json(defaults['powertrains'])}, \n"
                f"  {escape_sql_json(defaults['active_models'])}, \n"
                f"  {escape_sql_json(defaults['model_colors'])}, \n"
                f"  'active'\n"
                f");\n"
            )
            dealer_count += 1
            
            # Parse template files inside dealership folder (.png, .jpg, .jpeg)
            files = sorted([f for f in os.listdir(dealer_path) if os.path.isfile(os.path.join(dealer_path, f))])
            image_extensions = (".png", ".jpg", ".jpeg")
            
            for filename in files:
                if filename.lower().endswith(image_extensions):
                    # Clean template name (e.g. "diwali_banner_1.png" -> "Diwali Banner 1")
                    base_name, _ = os.path.splitext(filename)
                    template_name = base_name.replace("-", " ").replace("_", " ").strip().title()
                    
                    # Web relative path: e.g. /assets/dealers/Tata-accounts/Jasper-tata-delhi/diwali_banner_1.png
                    # Make sure we represent it as relative to backend web server mount
                    relative_image_path = f"/assets/dealers/{brand_folder}/{dealer_folder}/{filename}"
                    
                    # Set up light and dark URL columns
                    template_url_light = relative_image_path
                    template_url_dark = relative_image_path
                    
                    # Dynamic variant pairing for logo or template variants
                    if "dark" in filename.lower():
                        light_filename = filename.lower().replace("dark", "light")
                        for f in files:
                            if f.lower() == light_filename:
                                template_url_light = f"/assets/dealers/{brand_folder}/{dealer_folder}/{f}"
                                break
                    elif "light" in filename.lower():
                        dark_filename = filename.lower().replace("light", "dark")
                        for f in files:
                            if f.lower() == dark_filename:
                                template_url_dark = f"/assets/dealers/{brand_folder}/{dealer_folder}/{f}"
                                break

                    from PIL import Image
                    full_path = os.path.join(dealer_path, filename)
                    try:
                        with Image.open(full_path) as img:
                            w, h = img.size
                    except Exception:
                        w, h = 1080, 1080

                    layout_meta = get_template_layout_metadata(brand_clean, template_name)
                    try:
                        from services.template_analyzer import analyze_template_layout
                        layout = analyze_template_layout(full_path)
                        safe_bbox = {
                            "safe_x": layout["hero_x"],
                            "safe_y": layout["hero_y"],
                            "safe_width": layout["hero_width"],
                            "safe_height": layout["hero_height"]
                        }
                    except Exception:
                        safe_bbox = get_template_safe_zone_bbox(brand_clean, w, h)
                    ar = get_template_aspect_ratio(w, h)
                    sql_statements.append(
                        f"INSERT INTO `templates` (`name`, `dealership_code`, `template_url_light`, `template_url_dark`, `status`, `layout_metadata`, `safe_zone_bbox`, `aspect_ratio`) \n"
                        f"VALUES ({escape_sql_string(template_name)}, {escape_sql_string(dealer_code)}, {escape_sql_string(template_url_light)}, {escape_sql_string(template_url_dark)}, 'active', {escape_sql_json(layout_meta)}, {escape_sql_json(safe_bbox)}, {escape_sql_string(ar)});\n"
                    )
                    template_count += 1

    # Insert brand statements at the beginning of the file (after truncating) if any dynamic brand was added
    if brand_inserts:
        insertion_index = 8  # Insert index right after truncation headers
        sql_statements.insert(insertion_index, "\n-- Dynamic brand registrations from folders")
        for i, statement in enumerate(brand_inserts):
            sql_statements.insert(insertion_index + 1 + i, statement)
        sql_statements.insert(insertion_index + 1 + len(brand_inserts), "")

    # 4. Write SQL file
    output_filename = "generated_dealerships_seed.sql"
    # Ensure it writes to the workspace root (parent of script_dir which is 'backend')
    workspace_root = os.path.dirname(script_dir)
    output_path = os.path.join(workspace_root, output_filename)
    
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(sql_statements))
        
    print("-" * 80)
    print(f"SUCCESS: Seed SQL file successfully generated at:")
    print(f"  {output_path}")
    print("-" * 80)
    print(f"Generation Summary:")
    print(f"  • Brand folders scanned  : {brand_count}")
    print(f"  • Dealerships parsed     : {dealer_count}")
    print(f"  • Templates discovered   : {template_count}")
    print(f"  • Total SQL statements   : {dealer_count + template_count + len(brand_inserts) + 5}")
    print("=" * 80)

if __name__ == "__main__":
    main()
