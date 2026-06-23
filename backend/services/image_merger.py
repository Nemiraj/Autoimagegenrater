import io
import os
import logging
from io import BytesIO
from PIL import Image, ImageStat, ImageOps
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

def get_logo_region_box(img_w: int, img_h: int, layout_metadata: dict) -> Tuple[int, int, int, int]:
    """
    Computes the bounding box of the negative space zone (where logos/text sit)
    based on the layout_metadata properties.
    """
    if not layout_metadata:
        # Default fallback: top 25% logo zone
        return (0, 0, img_w, int(img_h * 0.25))
        
    layout_type = layout_metadata.get("layout_type")
    
    # Parse percentage strings
    def parse_pct(val):
        if not val:
            return 0
        try:
            return int(val.replace("%", "")) if isinstance(val, str) else int(val)
        except Exception:
            return 0
            
    top_pct = parse_pct(layout_metadata.get("negative_space_top"))
    bot_pct = parse_pct(layout_metadata.get("negative_space_bottom"))
    left_pct = parse_pct(layout_metadata.get("negative_space_left"))
    right_pct = parse_pct(layout_metadata.get("negative_space_right"))
    
    # Determine region box based on the largest negative space zone
    max_side = max(top_pct, bot_pct, left_pct, right_pct)
    
    if max_side == 0:
        return (0, 0, img_w, int(img_h * 0.25))
        
    if max_side == top_pct:
        return (0, 0, img_w, int(img_h * (top_pct / 100)))
    elif max_side == bot_pct:
        return (0, int(img_h * (1 - bot_pct / 100)), img_w, img_h)
    elif max_side == left_pct:
        return (0, 0, int(img_w * (left_pct / 100)), img_h)
    else:
        return (int(img_w * (1 - right_pct / 100)), 0, img_w, img_h)

def get_region_brightness(raw_image, region_box: Tuple[int, int, int, int]) -> float:
    """
    Calculates the perceived brightness of a specific region in the image.
    Supports raw image bytes or a PIL Image object.
    """
    try:
        if isinstance(raw_image, bytes):
            img = Image.open(BytesIO(raw_image))
        else:
            img = raw_image
            
        cropped = img.crop(region_box)
        gray = cropped.convert("L")
        stat = ImageStat.Stat(gray)
        return stat.mean[0]
    except Exception as e:
        logger.error(f"Error calculating region brightness: {e}")
        return 128.0

def select_best_template(raw_image, template_record, logo_region_box: Tuple[int, int, int, int]) -> str:
    """
    Selects either template_url_light or template_url_dark based on region brightness.
    """
    brightness = get_region_brightness(raw_image, logo_region_box)
    logger.info(f"Contrast Selector: Calculated region brightness is {brightness:.2f} (threshold: 130)")
    
    # Support both SQLAlchemy model object and dictionary mapping
    if isinstance(template_record, dict):
        url_light = template_record.get("template_url_light")
        url_dark = template_record.get("template_url_dark")
    else:
        url_light = getattr(template_record, "template_url_light", None)
        url_dark = getattr(template_record, "template_url_dark", None)
        
    if brightness < 130:
        logger.info("Contrast Selector: Background is DARK. Selecting template_url_light (White text/logos).")
        return url_light or url_dark
    else:
        logger.info("Contrast Selector: Background is LIGHT. Selecting template_url_dark (Dark/colored text/logos).")
        return url_dark or url_light

async def composite_dealership_template(
    raw_image_bytes: bytes, 
    template_record: object, 
    layout_metadata: dict = None,
    assets_dir: str = "assets",
    brand_logo_path: Optional[str] = None,
    brand_logo_config: Optional[dict] = None
) -> BytesIO:
    """
    Resizes and center-crops a raw AI image to match dynamic dealership template dimensions,
    calculates region brightness to select the best contrast template variant (light/dark),
    overlays the transparent template frame, and returns the result as an in-memory BytesIO buffer.
    Also dynamically composites the global brand logo based on configuration.
    """
    # 1. Open raw AI-generated image
    raw_img = Image.open(BytesIO(raw_image_bytes))
    raw_w, raw_h = raw_img.size
    
    # 2. Bounding Box & Contrast Variant Selection
    logo_box = get_logo_region_box(raw_w, raw_h, layout_metadata)
    chosen_path = select_best_template(raw_img, template_record, logo_box)
    
    if not chosen_path:
        raise ValueError("No template path found in template variant fields.")
        
    # Strip '/assets/' or 'assets/' prefix to join correctly with assets_dir
    path_suffix = chosen_path
    if path_suffix.startswith("/assets/"):
        path_suffix = path_suffix.replace("/assets/", "", 1)
    elif path_suffix.startswith("assets/"):
        path_suffix = path_suffix.replace("assets/", "", 1)
    template_file_path = os.path.join(assets_dir, path_suffix)
    
    if not os.path.exists(template_file_path):
        raise FileNotFoundError(f"Template variant file not found at {template_file_path}")
        
    # 3. Open dealership template
    tpl_img = Image.open(template_file_path)
    tpl_w, tpl_h = tpl_img.size
    
    # 4. Resolve safe zone bounding box from template record or layout metadata
    safe_x, safe_y, safe_width, safe_height = None, None, None, None
    if isinstance(template_record, dict):
        bbox = template_record.get("safe_zone_bbox")
    else:
        bbox = getattr(template_record, "safe_zone_bbox", None)
        
    # Parse JSON if stored as string in db
    if bbox and isinstance(bbox, str):
        import json
        try:
            bbox = json.loads(bbox)
        except Exception:
            bbox = None
            
    if bbox and isinstance(bbox, dict):
        safe_x = bbox.get("safe_x")
        safe_y = bbox.get("safe_y")
        safe_width = bbox.get("safe_width")
        safe_height = bbox.get("safe_height")
        
    # Fallback to full size if any parameter is missing
    if safe_x is None or safe_y is None or safe_width is None or safe_height is None:
        safe_x = 0
        safe_y = 0
        safe_width = tpl_w
        safe_height = tpl_h
        
    # 5. Smart Scaling & Center-Cropping of the raw image to match the safe zone size
    cropped_img = ImageOps.fit(raw_img, (safe_width, safe_height), method=Image.Resampling.LANCZOS)
    
    # 6. The Overlay (Alpha compositing with full background canvas and template frame)
    # To prevent black voids from any transparent template elements or safe zone mismatches,
    # we initialize the canvas by resizing the raw AI image to cover the entire template dimensions.
    bg_full = ImageOps.fit(raw_img, (tpl_w, tpl_h), method=Image.Resampling.LANCZOS)
    canvas = bg_full.convert("RGBA")
    
    # Paste the resized generated image into the safe zone of the canvas
    canvas.paste(cropped_img.convert("RGBA"), (safe_x, safe_y))
    # Paste the template on top of the canvas using alpha mask
    tpl_rgba = tpl_img.convert("RGBA")
    canvas.paste(tpl_rgba, (0, 0), tpl_rgba)
    
    # 6b. Paste the Brand Logo dynamically on top of the canvas using logo_config
    if brand_logo_path and os.path.exists(brand_logo_path):
        try:
            logo_img = Image.open(brand_logo_path)
            
            # Resolve scale number from config (e.g. 'w-24')
            scale_num = 24
            if brand_logo_config and isinstance(brand_logo_config, dict):
                scale_str = brand_logo_config.get("scale", "w-24")
                import re
                match = re.search(r"w-(\d+)", scale_str)
                if match:
                    scale_num = int(match.group(1))
            
            # Compute logo width relative to template width
            logo_w = int(tpl_w * (scale_num / 240.0))
            logo_orig_w, logo_orig_h = logo_img.size
            logo_h = int(logo_w * (logo_orig_h / logo_orig_w))
            
            logo_resized = logo_img.resize((logo_w, logo_h), Image.Resampling.LANCZOS)
            
            # Compute position coordinates
            position = "top-right"
            if brand_logo_config and isinstance(brand_logo_config, dict):
                position = brand_logo_config.get("position", "top-right")
                
            margin = int(tpl_w * 0.05) # 5% margin
            
            if position == "top-left":
                x = margin
                y = margin
            elif position == "center-top":
                x = (tpl_w - logo_w) // 2
                y = margin
            else: # top-right
                x = tpl_w - logo_w - margin
                y = margin
                
            # Paste logo using alpha channel mask
            logo_rgba = logo_resized.convert("RGBA")
            canvas.paste(logo_rgba, (x, y), logo_rgba)
            logo_img.close()
            logo_resized.close()
        except Exception as logo_err:
            logger.error(f"Failed to overlay dynamic brand logo in Pillow: {logo_err}")
            
    # 7. Save to BytesIO buffer
    output_buffer = BytesIO()
    canvas.convert("RGB").save(output_buffer, format="JPEG", quality=95)
    output_buffer.seek(0)
    
    # Clean up
    raw_img.close()
    tpl_img.close()
    cropped_img.close()
    canvas.close()
    
    return output_buffer
