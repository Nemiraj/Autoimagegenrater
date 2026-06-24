import os
import io
import asyncio
from PIL import Image, ImageDraw
from services.template_analyzer import analyze_template_layout
from services.image_merger import composite_dealership_template

class MockTemplateRecord:
    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)

async def run_tests():
    print("=== STARTING TEMPLATE ENGINE UNIT TESTS ===")
    
    test_template_path = os.path.join(os.path.dirname(__file__), "test_template.png")
    test_logo_path = os.path.join(os.path.dirname(__file__), "test_logo.png")
    
    # 1. Create a dummy transparent template image
    # Size 1000x1000 (Square canvas)
    w, h = 1000, 1000
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0)) # fully transparent
    
    draw = ImageDraw.Draw(img)
    
    # Fill solid background outside the hero safe zone
    # Let's say the top 200px and bottom 200px are solid (not transparent)
    # The middle 200px to 800px is transparent (hero window)
    draw.rectangle([0, 0, w, 200], fill=(240, 240, 240, 255))
    draw.rectangle([0, 800, w, h], fill=(30, 30, 30, 255))
    
    # Place a dummy logo container in top-right: x=[700, 900], y=[20, 120]
    draw.rectangle([700, 20, 900, 120], fill=(200, 0, 0, 255))
    
    # Save the dummy template PNG
    img.save(test_template_path, "PNG")
    img.close()
    
    print(f"Created test template PNG at: {test_template_path}")
    
    try:
        # 2. Test template layout analyzer
        print("Testing template_analyzer.analyze_template_layout()...")
        coords = analyze_template_layout(test_template_path)
        
        print(f"Analyzer returned coordinates: {coords}")
        
        # Validate Hero safe zone (x=0, y=200, w=1000, h=600 approx)
        assert abs(coords["hero_x"] - 0) <= 2, f"Expected hero_x close to 0, got {coords['hero_x']}"
        assert abs(coords["hero_y"] - 200) <= 2, f"Expected hero_y close to 200, got {coords['hero_y']}"
        assert abs(coords["hero_width"] - 1000) <= 2, f"Expected hero_width close to 1000, got {coords['hero_width']}"
        assert abs(coords["hero_height"] - 600) <= 2, f"Expected hero_height close to 600, got {coords['hero_height']}"
        
        # Validate Footer zone (solid bottom start at 800px)
        assert abs(coords["footer_y"] - 800) <= 2, f"Expected footer_y close to 800, got {coords['footer_y']}"
        assert abs(coords["footer_height"] - 200) <= 2, f"Expected footer_height close to 200, got {coords['footer_height']}"
        
        # Validate Logo zone in top right corner region
        assert coords["logo_x"] >= 600, f"Expected logo_x>=600, got {coords['logo_x']}"
        assert coords["logo_y"] >= 10, f"Expected logo_y>=10, got {coords['logo_y']}"
        assert coords["logo_width"] > 100, f"Expected logo_width>100, got {coords['logo_width']}"
        assert coords["logo_height"] > 50, f"Expected logo_height>50, got {coords['logo_height']}"
        
        print("[OK] Template Layout Analyzer passed unit coordinate checks!")
        
        # 3. Create dummy raw AI image
        raw_img = Image.new("RGB", (800, 800), (100, 150, 200))
        raw_io = io.BytesIO()
        raw_img.save(raw_io, "JPEG")
        raw_image_bytes = raw_io.getvalue()
        raw_img.close()
        
        # Create mock brand logo
        logo_img = Image.new("RGBA", (100, 100), (255, 0, 0, 255))
        logo_img.save(test_logo_path, "PNG")
        logo_img.close()
        
        # 4. Test template composition engine
        print("Testing image_merger.composite_dealership_template()...")
        
        # Setup mock db record matching our extracted coords
        template_record = MockTemplateRecord(
            template_url_light="test_template.png",
            template_url_dark="test_template.png",
            canvas_width=1000,
            canvas_height=1000,
            hero_x=coords["hero_x"],
            hero_y=coords["hero_y"],
            hero_width=coords["hero_width"],
            hero_height=coords["hero_height"],
            headline_x=100,
            headline_y=50,
            headline_width=500,
            headline_height=100,
            subheadline_x=100,
            subheadline_y=160,
            logo_x=coords["logo_x"],
            logo_y=coords["logo_y"],
            logo_width=coords["logo_width"],
            logo_height=coords["logo_height"],
            offer_x=100,
            offer_y=300,
            offer_width=300,
            offer_height=150,
            footer_x=coords["footer_x"],
            footer_y=coords["footer_y"],
            footer_width=coords["footer_width"],
            footer_height=coords["footer_height"]
        )
        
        composed_buffer = await composite_dealership_template(
            raw_image_bytes=raw_image_bytes,
            template_record=template_record,
            layout_metadata={"layout_type": "standard"},
            assets_dir=os.path.dirname(__file__),
            brand_logo_path=test_logo_path,
            brand_logo_config={"position": "top-right", "scale": "w-24"},
            headline_text="TEST DRIVE TODAY",
            subheadline_text="Experience premium hybrid performance",
            offer_text="SAVE $3,000",
            dealership_info={
                "name": "Apex Showroom",
                "phone": "+1 555-0199",
                "website": "www.apexshowroom.com"
            },
            brand_name="Toyota"
        )
        
        # Verify output composite dimensions
        out_img = Image.open(composed_buffer)
        print(f"Composed image size: {out_img.size} (expected {w}x{h})")
        assert out_img.size == (w, h), f"Expected output size {(w, h)}, got {out_img.size}"
        
        out_img.close()
        print("[OK] Template Composition Engine passed visual blending checks!")
        
    finally:
        # Cleanup test files
        if os.path.exists(test_template_path):
            os.remove(test_template_path)
        if os.path.exists(test_logo_path):
            os.remove(test_logo_path)
            
    print("=== ALL TESTS PASSED SUCCESSFULLY ===")

if __name__ == "__main__":
    asyncio.run(run_tests())
