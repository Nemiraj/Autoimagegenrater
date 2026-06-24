import os
import logging
from PIL import Image, ImageChops

logger = logging.getLogger(__name__)

# Check if psd-tools is available for layer-based PSD parsing
try:
    from psd_tools import PSDImage
    PSD_AVAILABLE = True
    logger.info("Template Analyzer: psd-tools is available for layer-based PSD parsing.")
except ImportError:
    PSD_AVAILABLE = False
    logger.warning("Template Analyzer: psd-tools not found. Falling back to PNG raster analysis.")

def analyze_template_layout(file_path: str) -> dict:
    """
    Analyzes a PSD or transparent PNG template to detect coordinate regions:
    - canvas_width, canvas_height
    - hero_x, hero_y, hero_width, hero_height
    - headline_x, headline_y, headline_width, headline_height
    - subheadline_x, subheadline_y
    - logo_x, logo_y, logo_width, logo_height
    - offer_x, offer_y, offer_width, offer_height
    - footer_x, footer_y, footer_width, footer_height
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Template file not found at: {file_path}")

    # 1. Parse PSD layer structure if available
    if PSD_AVAILABLE and file_path.lower().endswith('.psd'):
        try:
            return _analyze_psd(file_path)
        except Exception as e:
            logger.error(f"PSD analysis failed: {e}. Falling back to flattened image analysis.")

    # 2. Flat raster image analysis (PNG with transparency)
    try:
        return _analyze_png(file_path)
    except Exception as e:
        logger.error(f"Flat image analysis failed: {e}")
        # Return fallback default coordinates if analysis completely fails
        return _get_fallback_coordinates(1080, 1350)

def _analyze_psd(file_path: str) -> dict:
    """Extract coordinates from named PSD layers."""
    logger.info(f"Analyzing PSD template: {file_path}")
    psd = PSDImage.open(file_path)
    w, h = psd.width, psd.height

    # Initialize layout defaults
    layout = _get_fallback_coordinates(w, h)

    # Scan layers recursively
    def scan_layers(layers):
        for layer in layers:
            name = layer.name.lower().strip()
            bbox = layer.bbox
            if bbox and bbox.width > 0 and bbox.height > 0:
                # Map coordinates relative to canvas
                x, y, width, height = bbox.x1, bbox.y1, bbox.width, bbox.height
                if "hero" in name or "background" in name or "bg" in name:
                    layout["hero_x"] = x
                    layout["hero_y"] = y
                    layout["hero_width"] = width
                    layout["hero_height"] = height
                elif "headline" in name or "title" in name:
                    layout["headline_x"] = x
                    layout["headline_y"] = y
                    layout["headline_width"] = width
                    layout["headline_height"] = height
                    layout["subheadline_x"] = x
                    layout["subheadline_y"] = y + height + 10
                elif "subheadline" in name or "subtitle" in name:
                    layout["subheadline_x"] = x
                    layout["subheadline_y"] = y
                elif "logo" in name:
                    layout["logo_x"] = x
                    layout["logo_y"] = y
                    layout["logo_width"] = width
                    layout["logo_height"] = height
                elif "offer" in name or "price" in name:
                    layout["offer_x"] = x
                    layout["offer_y"] = y
                    layout["offer_width"] = width
                    layout["offer_height"] = height
                elif "footer" in name or "dealer" in name:
                    layout["footer_x"] = x
                    layout["footer_y"] = y
                    layout["footer_width"] = width
                    layout["footer_height"] = height
            
            if hasattr(layer, 'is_group') and layer.is_group():
                scan_layers(layer)

    scan_layers(psd)
    return layout

def _analyze_png(file_path: str) -> dict:
    """Analyze a transparent PNG template's alpha channel."""
    logger.info(f"Analyzing transparent PNG template: {file_path}")
    img = Image.open(file_path)
    if img.mode != 'RGBA':
        img = img.convert('RGBA')
    w, h = img.size

    # Initialize layout defaults
    layout = _get_fallback_coordinates(w, h)

    # Extract alpha channel
    alpha = img.split()[-1]

    # 1. Detect Hero Area (fully transparent window inside the template using center-out scanning)
    # Scanning center-out prevents transparent gaps inside header/footer from corrupting the hero bbox.
    pixels = alpha.load()
    center_x = w // 2
    center_y = h // 2
    
    # Scan upwards from center to find bottom of header (top of hero window)
    hero_y = 0
    for y in range(center_y, -1, -1):
        row_has_opacity = False
        for x in range(0, w, 5):
            if pixels[x, y] > 10:
                row_has_opacity = True
                break
        if row_has_opacity:
            hero_y = y + 1
            break
            
    # Scan downwards from center to find top of footer (bottom of hero window)
    hero_bottom = h
    for y in range(center_y, h):
        row_has_opacity = False
        for x in range(0, w, 5):
            if pixels[x, y] > 10:
                row_has_opacity = True
                break
        if row_has_opacity:
            hero_bottom = y
            break
            
    layout["hero_x"] = 0
    layout["hero_y"] = hero_y
    layout["hero_width"] = w
    layout["hero_height"] = hero_bottom - hero_y
    logger.info(f"Detected Hero safe zone center-out: x=0, y={hero_y}, w={w}, h={hero_bottom-hero_y}")

    # 2. Detect Footer Area (Solid bottom info bar)
    # Scan from bottom to middle. Find transition from solid to transparency.
    pixels = img.load()
    footer_y = int(h * 0.85)  # Default bottom 15%
    for y in range(h - 1, int(h * 0.5), -1):
        has_transparency = False
        for x in range(0, w, 10):  # Sample every 10 pixels for speed
            _, _, _, a = pixels[x, y]
            if a < 200:  # Transparent pixel found
                has_transparency = True
                break
        if has_transparency:
            # The solid footer starts right below the transparent region
            footer_y = y + 1
            break
    
    layout["footer_x"] = 0
    layout["footer_y"] = footer_y
    layout["footer_width"] = w
    layout["footer_height"] = h - footer_y
    logger.info(f"Detected solid Footer zone: y={footer_y}, h={h - footer_y}")

    # 3. Detect Logo Area (Search for a pre-positioned logo container in the upper corners)
    # Check top-right first: x=[0.65w, 0.95w], y=[0.02h, 0.18h]
    tr_rect = (int(w * 0.65), int(h * 0.02), int(w * 0.95), int(h * 0.18))
    tr_alpha = alpha.crop(tr_rect)
    tr_bbox = tr_alpha.getbbox()
    if tr_bbox:
        layout["logo_x"] = int(w * 0.65) + tr_bbox[0]
        layout["logo_y"] = int(h * 0.02) + tr_bbox[1]
        layout["logo_width"] = tr_bbox[2] - tr_bbox[0]
        layout["logo_height"] = tr_bbox[3] - tr_bbox[1]
        logger.info(f"Detected Logo zone in top-right: x={layout['logo_x']}, w={layout['logo_width']}")
    else:
        # Check top-left: x=[0.05w, 0.35w], y=[0.02h, 0.18h]
        tl_rect = (int(w * 0.05), int(h * 0.02), int(w * 0.35), int(h * 0.18))
        tl_alpha = alpha.crop(tl_rect)
        tl_bbox = tl_alpha.getbbox()
        if tl_bbox:
            layout["logo_x"] = int(w * 0.05) + tl_bbox[0]
            layout["logo_y"] = int(h * 0.02) + tl_bbox[1]
            layout["logo_width"] = tl_bbox[2] - tl_bbox[0]
            layout["logo_height"] = tl_bbox[3] - tl_bbox[1]
            logger.info(f"Detected Logo zone in top-left: x={layout['logo_x']}, w={layout['logo_width']}")

    img.close()
    return layout

def _get_fallback_coordinates(w: int, h: int) -> dict:
    """Returns safe proportional default layout boundaries for a given canvas size."""
    headline_h = int(h * 0.15)
    return {
        "canvas_width": w,
        "canvas_height": h,
        "hero_x": 0,
        "hero_y": 0,
        "hero_width": w,
        "hero_height": int(h * 0.85),
        "headline_x": int(w * 0.06),
        "headline_y": int(h * 0.08),
        "headline_width": int(w * 0.65),
        "headline_height": headline_h,
        "subheadline_x": int(w * 0.06),
        "subheadline_y": int(h * 0.08) + headline_h + 12,
        "logo_x": int(w * 0.75),
        "logo_y": int(h * 0.05),
        "logo_width": int(w * 0.20),
        "logo_height": int(h * 0.09),
        "offer_x": int(w * 0.06),
        "offer_y": int(h * 0.42),
        "offer_width": int(w * 0.38),
        "offer_height": int(h * 0.24),
        "footer_x": 0,
        "footer_y": int(h * 0.85),
        "footer_width": w,
        "footer_height": int(h * 0.15),
    }
