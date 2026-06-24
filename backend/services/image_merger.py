import io
import os
import logging
import re
from io import BytesIO
from PIL import Image, ImageStat, ImageOps, ImageDraw, ImageFont
from typing import Optional, Tuple, Dict, Any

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

# ----------------------------------------------------
# PILLOW FONT & DRAWING ENGINE
# ----------------------------------------------------

def get_pillow_font(font_name: str, size: int) -> ImageFont.ImageFont:
    """Loads a TTF font safely across Windows and Linux, falling back to default."""
    font_paths = [
        font_name,
        f"C:\\Windows\\Fonts\\{font_name}",
        f"/usr/share/fonts/truetype/dejavu/{font_name}",
        f"/usr/share/fonts/truetype/liberation/{font_name}",
        "arial.ttf",
        "DejaVuSans.ttf"
    ]
    for path in font_paths:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()

def get_pillow_font_bold(size: int) -> ImageFont.ImageFont:
    """Loads a bold font variant safely."""
    bold_names = ["arialbd.ttf", "calibrib.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"]
    for name in bold_names:
        font = get_pillow_font(name, size)
        # Verify it is scalable (not default fallback font which returns default text size)
        try:
            # test size check
            font.getbbox("A")
            return font
        except Exception:
            continue
    return get_pillow_font("arial.ttf", size)

def wrap_text_to_width(text: str, font, max_width: int, draw: ImageDraw.Draw) -> list:
    """Wraps text into a list of lines so that each line fits max_width pixels."""
    words = text.split(' ')
    lines = []
    current_line = []
    
    for word in words:
        test_line = ' '.join(current_line + [word]) if current_line else word
        try:
            w = font.getbbox(test_line)[2]
        except AttributeError:
            w = draw.textsize(test_line, font=font)[0]
            
        if w <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(' '.join(current_line))
                current_line = [word]
            else:
                # Word itself is too wide, force wrap it
                lines.append(word)
                current_line = []
                
    if current_line:
        lines.append(' '.join(current_line))
    return lines

def get_fitting_font_and_lines(
    text: str, 
    max_w: int, 
    max_h: int, 
    initial_size: int, 
    is_bold: bool, 
    draw: ImageDraw.Draw
) -> Tuple[ImageFont.ImageFont, list, int]:
    """
    Fits and wraps a string inside a bounding box by shrinking font size dynamically
    until both wrapping width and accumulated height fit.
    """
    font_name = "arialbd.ttf" if is_bold else "arial.ttf"
    size = initial_size
    while size > 12:
        font = get_pillow_font(font_name, size) if not is_bold else get_pillow_font_bold(size)
        lines = wrap_text_to_width(text, font, max_w, draw)
        
        # Calculate vertical spacing
        line_heights = []
        for line in lines:
            try:
                bbox = font.getbbox(line)
                line_height = bbox[3] - bbox[1] if bbox else size
            except AttributeError:
                line_height = draw.textsize(line, font=font)[1]
            line_heights.append(line_height)
            
        total_h = sum(line_heights) + int((len(lines) - 1) * (size * 0.15))
        if total_h <= max_h:
            return font, lines, total_h
        size -= 2
        
    font = get_pillow_font(font_name, 12) if not is_bold else get_pillow_font_bold(12)
    return font, [text], 12

def resolve_brand_color(brand_name_str: Optional[str]) -> Tuple[int, int, int, int]:
    """Maps common car brands to their primary colors for composition accent elements."""
    if not brand_name_str:
        return (0, 90, 156, 255) # default premium blue
        
    name = brand_name_str.lower()
    if "toyota" in name:
        return (217, 0, 0, 255)  # Toyota Red
    elif "ford" in name:
        return (0, 51, 153, 255)  # Ford Blue
    elif "tata" in name:
        return (0, 90, 156, 255)  # Tata Blue
    elif "hyundai" in name:
        return (0, 44, 95, 255)  # Hyundai Dark Blue
    elif "maruti" in name or "suzuki" in name:
        return (10, 80, 160, 255)  # Suzuki Blue
    elif "mahindra" in name:
        return (221, 20, 29, 255)  # Mahindra Red
    else:
        return (0, 90, 156, 255)  # Neutral Blue

def get_attr(obj, name, default=None):
    if not obj:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)

async def composite_dealership_template(
    raw_image_bytes: bytes, 
    template_record: object, 
    layout_metadata: dict = None,
    assets_dir: str = "assets",
    brand_logo_path: Optional[str] = None,
    brand_logo_config: Optional[dict] = None,
    headline_text: Optional[str] = None,
    subheadline_text: Optional[str] = None,
    offer_text: Optional[str] = None,
    dealership_info: Optional[dict] = None,
    brand_name: Optional[str] = None,
    logo_record: Optional[object] = None
) -> BytesIO:
    """
    Universal composition engine:
    1. Resizes and center-crops base AI image into the coordinates of the 'hero' transparent window.
    2. Overlays the transparent/semi-transparent layout frame on top.
    3. Renders brand logo inside logo coordinates, automatically scaling and centering.
    4. Renders headlines and subheadlines with wrapping and auto-shrinking fonts.
    5. Renders CTA/Offer box using brand-specific colors and centering text.
    6. Renders dealership contact parameters inside the footer block.
    """
    # 1. Open raw AI background image
    raw_img = Image.open(BytesIO(raw_image_bytes))
    raw_w, raw_h = raw_img.size
    
    # Safely parse layout_metadata if passed as string
    if isinstance(layout_metadata, str):
        try:
            import json
            layout_metadata = json.loads(layout_metadata)
        except Exception:
            layout_metadata = None
            
    # 2. Variant Contrast Selection (light/dark template path)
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
        
    # 3. Open overlay template image
    tpl_img = Image.open(template_file_path)
    tpl_w, tpl_h = tpl_img.size
    
    # 4. Resolve template coordinates
    canvas_w = get_attr(template_record, "canvas_width") or tpl_w
    canvas_h = get_attr(template_record, "canvas_height") or tpl_h
    
    # Proportional scaling factors (in case template file sizes differ from DB coordinates)
    scale_w = tpl_w / canvas_w if canvas_w else 1.0
    scale_h = tpl_h / canvas_h if canvas_h else 1.0
    
    # Load safe_zone_bbox JSON if present
    import json
    safe_bbox = {}
    safe_bbox_raw = get_attr(template_record, "safe_zone_bbox")
    if safe_bbox_raw:
        if isinstance(safe_bbox_raw, str):
            try:
                safe_bbox = json.loads(safe_bbox_raw)
            except Exception:
                pass
        elif isinstance(safe_bbox_raw, dict):
            safe_bbox = safe_bbox_raw
            
    # Define proportional default coordinates to fall back if DB values are missing
    fallbacks = {
        "hero_x": 0, "hero_y": 0, "hero_width": canvas_w, "hero_height": int(canvas_h * 0.85),
        "headline_x": int(canvas_w * 0.06), "headline_y": int(canvas_h * 0.08),
        "headline_width": int(canvas_w * 0.65), "headline_height": int(canvas_h * 0.15),
        "subheadline_x": int(canvas_w * 0.06), "subheadline_y": int(canvas_h * 0.24),
        "logo_x": int(canvas_w * 0.06), "logo_y": int(canvas_h * 0.05),
        "logo_width": int(canvas_w * 0.20), "logo_height": int(canvas_h * 0.09),
        "offer_x": int(canvas_w * 0.06), "offer_y": int(canvas_h * 0.42),
        "offer_width": int(canvas_w * 0.38), "offer_height": int(canvas_h * 0.24),
        "footer_x": 0, "footer_y": int(canvas_h * 0.85),
        "footer_width": canvas_w, "footer_height": int(canvas_h * 0.15)
    }
    
    # Parse negative space zones from layout_metadata
    top_pct = 0
    bot_pct = 0
    if layout_metadata:
        def parse_pct(val):
            if not val:
                return 0
            try:
                return int(str(val).replace("%", ""))
            except Exception:
                return 0
        top_pct = parse_pct(layout_metadata.get("negative_space_top"))
        bot_pct = parse_pct(layout_metadata.get("negative_space_bottom"))
        
    # Default fallbacks if layout_metadata negative spaces are not set
    if top_pct == 0:
        top_pct = 30
    if bot_pct == 0:
        bot_pct = 20
        
    top_h = int(canvas_h * (top_pct / 100))
    bottom_h = int(canvas_h * (bot_pct / 100))
    
    # Resolve footer top based on safe_zone_bbox
    safe_y = safe_bbox.get("safe_y", 0)
    safe_h_val = safe_bbox.get("safe_height", canvas_h)
    footer_top = safe_y + safe_h_val if (safe_y + safe_h_val < canvas_h) else int(canvas_h * 0.85)

    def get_val(name):
        val = None
        # Use safe_zone_bbox if available for hero properties
        if name == "hero_x":
            val = safe_bbox.get("safe_x")
        elif name == "hero_y":
            val = safe_bbox.get("safe_y")
        elif name == "hero_width":
            val = safe_bbox.get("safe_width")
        elif name == "hero_height":
            val = safe_bbox.get("safe_height")
        elif name == "footer_y":
            val = footer_top
        elif name == "footer_height":
            val = canvas_h - footer_top
            
        if val is None or val == 0:
            val = get_attr(template_record, name)
            
        # If still None/0, calculate dynamically using negative space info
        if val is None or val == 0:
            if name == "headline_x":
                val = int(canvas_w * 0.08)
            elif name == "headline_y":
                val = int(top_h * 0.20)
            elif name == "headline_width":
                val = int(canvas_w * 0.84)
            elif name == "headline_height":
                val = int(top_h * 0.50)
            elif name == "subheadline_x":
                val = int(canvas_w * 0.08)
            elif name == "subheadline_y":
                val = int(top_h * 0.70)
            elif name == "logo_x":
                val = int(canvas_w * 0.08)
            elif name == "logo_y":
                val = int(top_h * 0.05)
            elif name == "logo_width":
                val = int(canvas_w * 0.18)
            elif name == "logo_height":
                val = int(top_h * 0.15)
            elif name == "offer_x":
                val = int(canvas_w * 0.08)
            elif name == "offer_y":
                val = canvas_h - bottom_h + 10
            elif name == "offer_width":
                val = int(canvas_w * 0.84)
            elif name == "offer_height":
                val = max(footer_top - (canvas_h - bottom_h) - 20, 50)
            elif name in ["hero_x", "hero_y", "hero_width", "hero_height"]:
                val = fallbacks.get(name, 0)
            else:
                val = 0
                
        scale = scale_h if "y" in name.lower() or "height" in name.lower() else scale_w
        return int(val * scale)
        
    hx = get_val("hero_x")
    hy = get_val("hero_y")
    hw = get_val("hero_width")
    hh = get_val("hero_height")
    
    head_x = get_val("headline_x")
    head_y = get_val("headline_y")
    head_w = get_val("headline_width")
    head_h = get_val("headline_height")
    
    subhead_x = get_val("subheadline_x")
    subhead_y = get_val("subheadline_y")
    
    lx = get_val("logo_x")
    ly = get_val("logo_y")
    lw = get_val("logo_width")
    lh = get_val("logo_height")
    
    ox = get_val("offer_x")
    oy = get_val("offer_y")
    ow = get_val("offer_width")
    oh = get_val("offer_height")
    
    fx = get_val("footer_x")
    fy = get_val("footer_y")
    fw = get_val("footer_width")
    fh = get_val("footer_height")
    
    # 5. Smart scale base AI image to cover full template dimensions (base background)
    bg_full = ImageOps.fit(raw_img, (tpl_w, tpl_h), method=Image.Resampling.LANCZOS)
    canvas = bg_full.convert("RGBA")
    
    # 6. Fit background image inside the transparent hero window boundaries
    cropped_img = ImageOps.fit(raw_img, (hw, hh), method=Image.Resampling.LANCZOS)
    canvas.paste(cropped_img.convert("RGBA"), (hx, hy))
    
    # 7. Overlay transparent template layout frame
    tpl_rgba = tpl_img.convert("RGBA")
    canvas.paste(tpl_rgba, (0, 0), tpl_rgba)
    
    # Initialize PIL Draw
    draw = ImageDraw.Draw(canvas)
    
    # 8. Determine text colors based on dark/light template choice
    brightness = get_region_brightness(raw_img, logo_box)
    text_color = (255, 255, 255, 255) if brightness < 130 else (20, 20, 20, 255)
    
    # 9. Draw dynamic brand logo at logo coordinates
    resolved_logo_path = None
    if logo_record:
        # Select best logo template (light/dark) based on brightness of region
        chosen_logo_url = select_best_template(raw_img, logo_record, logo_box)
        if chosen_logo_url:
            logo_suffix = chosen_logo_url
            if logo_suffix.startswith("/assets/"):
                logo_suffix = logo_suffix.replace("/assets/", "", 1)
            elif logo_suffix.startswith("assets/"):
                logo_suffix = logo_suffix.replace("assets/", "", 1)
            resolved_logo_path = os.path.join(assets_dir, logo_suffix)
            if not os.path.exists(resolved_logo_path):
                resolved_logo_path = None
                
    if not resolved_logo_path:
        resolved_logo_path = brand_logo_path
        
    if resolved_logo_path and os.path.exists(resolved_logo_path) and lx > 0 and ly > 0 and lw > 0 and lh > 0:
        try:
            logo_img = Image.open(resolved_logo_path)
            logo_orig_w, logo_orig_h = logo_img.size
            
            # Scale logo to fit within lx, ly limits
            logo_scale = min(lw / logo_orig_w, lh / logo_orig_h)
            logo_fit_w = int(logo_orig_w * logo_scale)
            logo_fit_h = int(logo_orig_h * logo_scale)
            
            logo_resized = logo_img.resize((logo_fit_w, logo_fit_h), Image.Resampling.LANCZOS)
            # Align logo to the left edge of the bounding box
            logo_x_pos = lx
            logo_y_pos = ly + (lh - logo_fit_h) // 2
            
            logo_rgba = logo_resized.convert("RGBA")
            canvas.paste(logo_rgba, (logo_x_pos, logo_y_pos), logo_rgba)
            logo_img.close()
            logo_resized.close()
        except Exception as logo_err:
            logger.error(f"Failed to overlay brand logo: {logo_err}")
            
    # 10. Draw Headline text
    next_y_start = subhead_y
    if headline_text and head_x > 0 and head_y > 0 and head_w > 0 and head_h > 0:
        try:
            font, lines, total_h = get_fitting_font_and_lines(headline_text, head_w, head_h, 48, True, draw)
            curr_y = head_y
            for line in lines:
                try:
                    line_w = font.getbbox(line)[2] - font.getbbox(line)[0]
                    line_h = font.getbbox(line)[3] - font.getbbox(line)[1]
                except AttributeError:
                    line_w, line_h = draw.textsize(line, font=font)
                x_pos = head_x + (head_w - line_w) // 2
                draw.text((x_pos, curr_y), line, fill=text_color, font=font)
                curr_y += line_h + int(font.size * 0.15)
            next_y_start = curr_y + int(tpl_h * 0.02)
        except Exception as head_err:
            logger.error(f"Failed to draw headline text: {head_err}")
            
    # 11. Draw Subheadline text
    if subheadline_text and subhead_x > 0 and subhead_y > 0:
        try:
            sub_max_w = tpl_w - subhead_x - int(tpl_w * 0.05)
            font, lines, total_h = get_fitting_font_and_lines(subheadline_text, sub_max_w, int(tpl_h * 0.08), 24, False, draw)
            curr_y = max(subhead_y, next_y_start)
            for line in lines:
                try:
                    line_w = font.getbbox(line)[2] - font.getbbox(line)[0]
                    line_h = font.getbbox(line)[3] - font.getbbox(line)[1]
                except AttributeError:
                    line_w, line_h = draw.textsize(line, font=font)
                x_pos = subhead_x + (sub_max_w - line_w) // 2
                draw.text((x_pos, curr_y), line, fill=text_color, font=font)
                curr_y += line_h + int(font.size * 0.15)
        except Exception as subhead_err:
            logger.error(f"Failed to draw subheadline text: {subhead_err}")
            
    # 12. Draw CTA Offer Box
    if offer_text and ox > 0 and ow > 0 and oh > 0:
        try:
            brand_color = resolve_brand_color(brand_name)
            parts = offer_text.split("|")
            
            if len(parts) == 2:
                # Two-column layout (e.g. BENEFITS UPTO ... | STARTS AT ...)
                col_w = ow // 2
                card_bg = (10, 10, 10, 140) if brightness < 130 else (245, 245, 245, 180)
                text_col = (255, 255, 255, 255) if brightness < 130 else (20, 20, 20, 255)
                
                # Draw rounded container for the offers
                draw.rounded_rectangle(
                    [ox, oy, ox + ow, oy + oh],
                    radius=12,
                    fill=card_bg
                )
                # Draw a small brand accent highlight line at the top edge of the box
                draw.rectangle(
                    [ox + 20, oy, ox + ow - 20, oy + 4],
                    fill=brand_color
                )
                
                # Column 1 (Left)
                part_l = parts[0].strip()
                font_l, lines_l, total_h_l = get_fitting_font_and_lines(part_l, col_w - 20, oh - 20, 24, True, draw)
                curr_y = oy + (oh - total_h_l) // 2
                for line in lines_l:
                    try:
                        line_w = font_l.getbbox(line)[2] - font_l.getbbox(line)[0]
                        line_h = font_l.getbbox(line)[3] - font_l.getbbox(line)[1]
                    except AttributeError:
                        line_w, line_h = draw.textsize(line, font=font_l)
                    x_pos = ox + (col_w - line_w) // 2
                    draw.text((x_pos, curr_y), line, fill=text_col, font=font_l)
                    curr_y += line_h + int(font_l.size * 0.15)
                    
                # Column 2 (Right)
                part_r = parts[1].strip()
                font_r, lines_r, total_h_r = get_fitting_font_and_lines(part_r, col_w - 20, oh - 20, 24, True, draw)
                curr_y = oy + (oh - total_h_r) // 2
                for line in lines_r:
                    try:
                        line_w = font_r.getbbox(line)[2] - font_r.getbbox(line)[0]
                        line_h = font_r.getbbox(line)[3] - font_r.getbbox(line)[1]
                    except AttributeError:
                        line_w, line_h = draw.textsize(line, font=font_r)
                    x_pos = ox + col_w + (col_w - line_w) // 2
                    draw.text((x_pos, curr_y), line, fill=text_col, font=font_r)
                    curr_y += line_h + int(font_r.size * 0.15)
            else:
                # Standard single CTA button box
                draw.rounded_rectangle(
                    [ox, oy, ox + ow, oy + oh],
                    radius=10,
                    fill=brand_color
                )
                font, lines, total_h = get_fitting_font_and_lines(offer_text, ow - 20, oh - 20, 26, True, draw)
                curr_y = oy + (oh - total_h) // 2
                for line in lines:
                    try:
                        line_w = font.getbbox(line)[2] - font.getbbox(line)[0]
                        line_h = font.getbbox(line)[3] - font.getbbox(line)[1]
                    except AttributeError:
                        line_w, line_h = draw.textsize(line, font=font)
                    x_pos = ox + (ow - line_w) // 2
                    draw.text((x_pos, curr_y), line, fill=(255, 255, 255, 255), font=font)
                    curr_y += line_h + int(font.size * 0.15)
        except Exception as offer_err:
            logger.error(f"Failed to draw CTA offer box: {offer_err}")
            
    # 13. Draw Dealership Contact Info in solid Footer block
    is_db_footer_defined = get_attr(template_record, "footer_y") is not None and get_attr(template_record, "footer_y") > 0
    if is_db_footer_defined and fx >= 0 and fy > 0 and fw > 0 and fh > 0:
        try:
            contact_parts = []
            if dealership_info:
                d_name = dealership_info.get("name")
                d_phone = dealership_info.get("phone")
                d_web = dealership_info.get("website")
                if d_name:
                    contact_parts.append(d_name.upper())
                if d_phone:
                    contact_parts.append(f"CALL: {d_phone}")
                if d_web:
                    contact_parts.append(d_web)
            
            contact_str = "   |   ".join(contact_parts)
            if contact_str:
                font, lines, total_h = get_fitting_font_and_lines(contact_str, fw - 40, fh - 10, 16, True, draw)
                curr_y = fy + (fh - total_h) // 2
                for line in lines:
                    try:
                        line_w = font.getbbox(line)[2] - font.getbbox(line)[0]
                        line_h = font.getbbox(line)[3] - font.getbbox(line)[1]
                    except AttributeError:
                        line_w, line_h = draw.textsize(line, font=font)
                    x_pos = fx + (fw - line_w) // 2
                    # Use contrasting text color inside footer block
                    draw.text((x_pos, curr_y), line, fill=text_color, font=font)
                    curr_y += line_h + int(font.size * 0.15)
        except Exception as footer_err:
            logger.error(f"Failed to draw footer contact info: {footer_err}")
            
    # 14. Save result to BytesIO buffer
    output_buffer = BytesIO()
    canvas.convert("RGB").save(output_buffer, format="JPEG", quality=95)
    output_buffer.seek(0)
    
    # Clean up files
    raw_img.close()
    tpl_img.close()
    cropped_img.close()
    canvas.close()
    
    return output_buffer
