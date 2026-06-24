import asyncio
import logging
import sys
from bson import ObjectId

# Configure basic logging to console
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

from database import init_db, get_client_profile, Brand, Task, db, doc_to_model
from orchestrator import MonthlyCampaignGenerator

async def main():
    print("=" * 80)
    print("TESTING DATABASE-DRIVEN CAMPAIGN GENERATOR")
    print("=" * 80)

    # 1. Initialize and seed DB to apply new schema changes
    print("\n[1/3] Initializing and seeding MongoDB database...")
    await init_db()
    print("Database seeding completed.")

    # Resolve expected brand name for dealership 1 dynamically from DB
    dealership = await get_client_profile("1")
    if not dealership:
        # Fallback to get any profile
        brand_doc = await db.brands.find_one({})
        brand = doc_to_model(brand_doc, Brand)
        expected_brand_name = brand.name if brand else "Tata"
        dealership_id = "1"
    else:
        brand_id = dealership.brand_id
        brand_doc = await db.brands.find_one({"_id": ObjectId(brand_id) if ObjectId.is_valid(brand_id) else brand_id})
        brand = doc_to_model(brand_doc, Brand)
        expected_brand_name = brand.name if brand else "Tata"
        dealership_id = str(dealership.id)

    # 2. Run monthly generator for dealership in July
    print(f"\n[2/3] Generating campaign tasks for July 2026 (Doctor's Day)...")
    july_tasks = await MonthlyCampaignGenerator.generate_full_month(
        dealership_id=dealership_id,
        target_month="July"
    )
    print(f"Generated {len(july_tasks)} tasks for July.")

    assert len(july_tasks) > 0, f"Expected tasks to be generated for July calendar events, got {len(july_tasks)}"

    print("\n--- July Generated Tasks ---")
    for idx, task in enumerate(july_tasks, start=1):
        print(f"\nTask #{idx}:")
        print(f"  • Event Name : {task.festival_name}")
        print(f"  • Model      : {task.model}")
        print(f"  • AspectRatio: {task.aspect_ratio}")
        print(f"  • Seed       : {task.seed}")
        print(f"  • Brand ID   : {task.brand_id}")
        print(f"  • Dealer ID  : {task.dealer_id}")
        print(f"  • Event ID   : {task.event_id}")
        print(f"  • ContentType: {task.content_type_id}")
        print(f"  • Prompt     : {task.final_prompt[:120]}...")
        print(f"  • Negative   : {task.negative_prompt}")

        # Assert foreign keys are populated
        assert task.brand_id is not None, "brand_id should be populated"
        assert task.dealer_id is not None, "dealer_id should be populated"
        assert task.seed is not None, "seed should be populated"
        assert task.aspect_ratio is not None, "aspect_ratio should be populated"

        # Basic prompt sanity
        assert expected_brand_name in task.final_prompt or task.model in task.final_prompt, "Prompt blending fallback issue"

    print("\n" + "=" * 80)
    print("ALL TEST-CASES PASSED SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(main())
