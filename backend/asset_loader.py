import os
import base64
import logging

logger = logging.getLogger(__name__)

def get_car_image_base64(brand: str, model: str, color: str) -> str:
    """
    Standardizes strings, constructs local paths, and searches for reference car images.
    
    Supports:
    1. Color-specific model assets: assets/cars/{brand}/{model}/{color}.png
    2. Model default fallback assets: assets/cars/{brand}/{model}/white.png
    3. Direct brand directory model assets: assets/cars/{brand}/{model}.png
    4. Dynamic case-insensitive substring matching: e.g. "All New Altroz.png" matches model "Altroz"
    5. Brand folder fallback: returns the first available PNG inside assets/cars/{brand}/
    """
    # 1. Normalize inputs
    norm_brand = brand.lower().strip()
    if norm_brand in ("ashok", "ashok leyland", "ashoka"):
        norm_brand = "ashoka"
        
    norm_model = model.lower().strip()
    norm_color = color.lower().strip()

    base_dir = os.path.dirname(__file__)
    brand_dir = os.path.join(base_dir, "assets", "cars", norm_brand)

    # 2. Priority paths check list with various extensions
    allowed_exts = [".png", ".jpg", ".jpeg", ".webp"]
    possible_paths = []
    for ext in allowed_exts:
        possible_paths.extend([
            os.path.join(brand_dir, norm_model, f"{norm_color}{ext}"),
            os.path.join(brand_dir, norm_model, f"white{ext}"),
            os.path.join(brand_dir, f"{norm_model}{ext}")
        ])

    resolved_path = None
    for p in possible_paths:
        if os.path.exists(p):
            resolved_path = p
            break

    # 3. Clean norm model name for substring matching
    norm_model_clean = norm_model.replace("_", " ").replace("-", " ").replace("+", " ").strip()

    # 4. Search in brand folder with case-insensitive substring match
    if not resolved_path and os.path.exists(brand_dir):
        try:
            files = os.listdir(brand_dir)
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext in allowed_exts:
                    name_without_ext = os.path.splitext(f)[0].lower()
                    name_clean = name_without_ext.replace("_", " ").replace("-", " ").replace("+", " ").strip()
                    # Match if clean model name is inside clean filename or vice-versa
                    if norm_model_clean in name_clean or name_clean in norm_model_clean:
                        resolved_path = os.path.join(brand_dir, f)
                        logger.info(f"Asset Loader: Substring matched custom asset '{f}' for model '{model}'")
                        break
        except Exception as list_err:
            logger.error(f"Asset Loader: Error listing files in {brand_dir}: {list_err}")

    # 5. Fallback to the first available image inside the brand folder
    if not resolved_path and os.path.exists(brand_dir):
        try:
            files = os.listdir(brand_dir)
            allowed_files = [f for f in files if os.path.splitext(f)[1].lower() in allowed_exts]
            if allowed_files:
                resolved_path = os.path.join(brand_dir, allowed_files[0])
                logger.warning(f"Asset Loader: No exact match. Falling back to first brand asset: '{allowed_files[0]}'")
        except Exception:
            pass

    # 6. FileNotFoundError check
    if not resolved_path:
        err_msg = f"Asset Loader FileNotFoundError: No reference image asset found for brand '{norm_brand}' and model '{norm_model}'."
        logger.error(err_msg)
        raise FileNotFoundError(err_msg)

    logger.info(f"Asset Loader: Successfully loaded image from {resolved_path}")

    # 7. Convert to base64
    with open(resolved_path, "rb") as image_file:
        binary_data = image_file.read()
        return base64.b64encode(binary_data).decode("utf-8")

