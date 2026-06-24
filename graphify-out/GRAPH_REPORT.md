# Graph Report - ..  (2026-06-24)

## Corpus Check
- 37 files · ~1,309,283 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 304 nodes · 486 edges · 26 communities (21 shown, 5 thin omitted)
- Extraction: 78% EXTRACTED · 22% INFERRED · 0% AMBIGUOUS · INFERRED: 105 edges (avg confidence: 0.67)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Community 0|Community 0]]
- [[_COMMUNITY_Community 1|Community 1]]
- [[_COMMUNITY_Community 2|Community 2]]
- [[_COMMUNITY_Community 3|Community 3]]
- [[_COMMUNITY_Community 4|Community 4]]
- [[_COMMUNITY_Community 5|Community 5]]
- [[_COMMUNITY_Community 6|Community 6]]
- [[_COMMUNITY_Community 7|Community 7]]
- [[_COMMUNITY_Community 8|Community 8]]
- [[_COMMUNITY_Community 9|Community 9]]
- [[_COMMUNITY_Community 10|Community 10]]
- [[_COMMUNITY_Community 11|Community 11]]
- [[_COMMUNITY_Community 12|Community 12]]
- [[_COMMUNITY_Community 13|Community 13]]
- [[_COMMUNITY_Community 14|Community 14]]
- [[_COMMUNITY_Community 15|Community 15]]
- [[_COMMUNITY_Community 16|Community 16]]
- [[_COMMUNITY_Community 17|Community 17]]
- [[_COMMUNITY_Community 18|Community 18]]
- [[_COMMUNITY_Community 19|Community 19]]
- [[_COMMUNITY_Community 20|Community 20]]
- [[_COMMUNITY_Community 22|Community 22]]
- [[_COMMUNITY_Community 23|Community 23]]
- [[_COMMUNITY_Community 24|Community 24]]

## God Nodes (most connected - your core abstractions)
1. `doc_to_model()` - 20 edges
2. `MonthlyCampaignGenerator` - 15 edges
3. `composite_dealership_template()` - 15 edges
4. `Task` - 14 edges
5. `get_id_filter()` - 14 edges
6. `run_campaign_orchestrator()` - 13 edges
7. `Dealership` - 12 edges
8. `get_client_profile()` - 12 edges
9. `What You Must Do When Invoked` - 12 edges
10. `Template` - 11 edges

## Surprising Connections (you probably didn't know these)
- `download_and_save_locally()` --calls--> `get_car_image_base64()`  [INFERRED]
  backend/worker.py → backend/asset_loader.py
- `MonthlyCampaignGenerator` --uses--> `Vehicle`  [INFERRED]
  backend/orchestrator.py → backend/database.py
- `get_brands()` --calls--> `doc_to_model()`  [INFERRED]
  backend/main.py → backend/database.py
- `execute_generate_image_sync()` --calls--> `doc_to_model()`  [INFERRED]
  backend/worker.py → backend/database.py
- `generate_image_celery()` --calls--> `doc_to_model()`  [INFERRED]
  backend/worker.py → backend/database.py

## Import Cycles
- None detected.

## Communities (26 total, 5 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.10
Nodes (36): Any, get_car_image_base64(), Standardizes strings, constructs local paths, and searches for reference car ima, doc_to_model(), get_all_clients(), get_client_profile(), get_id_filter(), model_to_doc() (+28 more)

### Community 1 - "Community 1"
Cohesion: 0.14
Nodes (27): Brand, Dealership, Festival, Task, Template, BrandConfigPayload, CampaignRequest, CustomTaskPayload (+19 more)

### Community 2 - "Community 2"
Cohesion: 0.07
Nodes (26): For /graphify add and --watch, For /graphify query, For the commit hook and native CLAUDE.md integration, For --update and --cluster-only, /graphify, Honesty Rules, Interpreter guard for subcommands, Part A - Structural extraction for code files (+18 more)

### Community 3 - "Community 3"
Cohesion: 0.15
Nodes (22): BytesIO, Draw, ImageFont, composite_dealership_template(), get_attr(), get_fitting_font_and_lines(), get_logo_region_box(), get_pillow_font() (+14 more)

### Community 4 - "Community 4"
Cohesion: 0.11
Nodes (18): dependencies, canvas-confetti, lucide-react, react, react-dom, devDependencies, @types/react, @types/react-dom (+10 more)

### Community 5 - "Community 5"
Cohesion: 0.20
Nodes (16): download_and_save_locally(), execute_generate_controlnet_image(), execute_generate_image_sync(), execute_generate_images_batch_async(), generate_image_celery(), get_layout_metadata_fallback(), parse_layout_metadata(), Generates an image via pollinations.ai using the user's API key.          Stru (+8 more)

### Community 6 - "Community 6"
Cohesion: 0.16
Nodes (12): create_dummy_car_assets(), get_all_festivals(), get_campaign_tasks(), init_db(), Configures database collections and indices in MongoDB., Retrieve list of festivals sorted chronologically by Month/Day., Retrieve campaign generation tasks by campaign ID., seed_database() (+4 more)

### Community 7 - "Community 7"
Cohesion: 0.18
Nodes (15): escape_sql_json(), escape_sql_string(), get_brand_defaults(), get_template_aspect_ratio(), get_template_layout_metadata(), get_template_safe_zone_bbox(), main(), Returns standard safe bounding box coordinates based on brand name heuristics. (+7 more)

### Community 8 - "Community 8"
Cohesion: 0.13
Nodes (14): 1. Summary of Freed Resources, 2. Directories and Files Removed, 3. Dependency Optimization, 4. Code Quality & Formatting Polishes, 5. Potential Issues and Notes, 6. Clean Project Structure, 7. Verification Verification, Backend Legacy Tests (Actively Pruned Scripts) (+6 more)

### Community 9 - "Community 9"
Cohesion: 0.21
Nodes (12): AsyncOpenAI, compose_prompt_variations(), generate_single_image(), get_client(), pollinations_fallback(), Asynchronously calls the simple, free Pollinations image generation endpoint., Calls OpenAI Chat Completion (gpt-4o-mini) to compose 5 distinct variation promp, Instantiates and returns the OpenAI Async Client. (+4 more)

### Community 10 - "Community 10"
Cohesion: 0.24
Nodes (10): MockTemplateRecord, run_tests(), _analyze_png(), _analyze_psd(), analyze_template_layout(), _get_fallback_coordinates(), Analyze a transparent PNG template's alpha channel., Analyzes a PSD or transparent PNG template to detect coordinate regions:     - c (+2 more)

### Community 11 - "Community 11"
Cohesion: 0.17
Nodes (11): 1. Backend Setup, 2. Frontend Setup, AI Image Generation Automation Studio, 🚀 Key Features, 📁 Project Structure, 🧪 Prompt Template Structure, ⚙️ Running the Project, 🛡️ Safe API Key Replacement (+3 more)

### Community 12 - "Community 12"
Cohesion: 0.29
Nodes (4): BrandAssetManager(), Dashboard(), ImageCard(), App()

### Community 13 - "Community 13"
Cohesion: 0.22
Nodes (8): graphify reference: extra exports and benchmark, Step 6b - Wiki (only if --wiki flag), Step 7 - Neo4j export (only if --neo4j or --neo4j-push flag), Step 7a - FalkorDB export (only if --falkordb or --falkordb-push flag), Step 7b - SVG export (only if --svg flag), Step 7c - GraphML export (only if --graphml flag), Step 7d - MCP server (only if --mcp flag), Step 8 - Token reduction benchmark (only if total_words > 5000)

### Community 14 - "Community 14"
Cohesion: 0.47
Nodes (5): create_prompt_variation(), ImageGenerationRequest, Safely replace placeholder variables in curly braces without raising KeyErrors., Fallback builder that formats database templates or hardcoded defaults., safe_format()

### Community 15 - "Community 15"
Cohesion: 0.33
Nodes (5): For /graphify explain, For /graphify path, graphify reference: query, path, explain, Step 0 — Constrained query expansion (REQUIRED before traversal), Step 1 — Traversal

### Community 16 - "Community 16"
Cohesion: 0.50
Nodes (3): For /graphify add, For --watch, graphify reference: add a URL and watch a folder

### Community 17 - "Community 17"
Cohesion: 0.50
Nodes (3): For git commit hook, For native CLAUDE.md integration, graphify reference: commit hook and native CLAUDE.md integration

### Community 18 - "Community 18"
Cohesion: 0.50
Nodes (3): For --cluster-only, For --update (incremental re-extraction), graphify reference: incremental update and cluster-only

## Knowledge Gaps
- **78 isolated node(s):** `name`, `private`, `version`, `type`, `build` (+73 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **5 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `composite_dealership_template()` connect `Community 3` to `Community 0`, `Community 10`, `Community 5`?**
  _High betweenness centrality (0.095) - this node is a cross-community bridge._
- **Why does `analyze_template_layout()` connect `Community 10` to `Community 1`, `Community 7`?**
  _High betweenness centrality (0.083) - this node is a cross-community bridge._
- **Why does `upload_dealership_template()` connect `Community 1` to `Community 0`, `Community 10`?**
  _High betweenness centrality (0.064) - this node is a cross-community bridge._
- **Are the 14 inferred relationships involving `doc_to_model()` (e.g. with `download_branded_image()` and `download_zip()`) actually correct?**
  _`doc_to_model()` has 14 INFERRED edges - model-reasoned connections that need verification._
- **Are the 12 inferred relationships involving `MonthlyCampaignGenerator` (e.g. with `BrandConfigPayload` and `CampaignRequest`) actually correct?**
  _`MonthlyCampaignGenerator` has 12 INFERRED edges - model-reasoned connections that need verification._
- **Are the 4 inferred relationships involving `composite_dealership_template()` (e.g. with `download_branded_image()` and `download_zip()`) actually correct?**
  _`composite_dealership_template()` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Are the 8 inferred relationships involving `Task` (e.g. with `BrandConfigPayload` and `CampaignRequest`) actually correct?**
  _`Task` has 8 INFERRED edges - model-reasoned connections that need verification._