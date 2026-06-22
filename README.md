# AI Image Generation Automation Studio

A production-ready full-stack AI image generation automation studio. Enter your product or subject information, and the system automatically generates **5 distinct, high-quality, professional image variations** (background, position, lighting, mood, camera angle/composition) utilizing OpenAI's DALL-E 3 models with parallel async processing.

## 🚀 Key Features

*   **FastAPI Backend:** Secure, fast, and structured using Pydantic validation schemas.
*   **Dual Mode Capability:** Leverages OpenAI DALL-E 3 for automated image rendering. If the OpenAI API key is missing or DALL-E generation fails, it falls back to returning the 5 variations using gen.pollinations.ai.
*   **React Dashboard UI:** Responsive, modern design styled with HSL color tokens, glassmorphism, loading skeletons, and interactive confetti animations.
*   **Async Parallel Execution:** Generates the 5 image variations concurrently using `asyncio.gather` for fast loading times.
*   **Custom Preset Fallbacks:** Extensible dropdown menus with custom input options for ultimate user flexibility.

---

## 📁 Project Structure

```text
AI image automation/
├── backend/
│   ├── routes/                      # API Endpoints
│   ├── services/
│   │   └── openai_service.py       # OpenAI prompt & DALL-E 3 client wrappers
│   ├── .env                         # Secure Local Environment Variables (Git ignored)
│   ├── .env.example                 # Environment variable template
│   ├── main.py                      # FastAPI App initialization & CORS routing
│   ├── prompt_builder.py            # Automation Pydantic models & prompt templates
│   └── requirements.txt             # Python backend dependencies
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── GeneratorForm.jsx    # Stateful options preset & custom inputs form
│   │   │   └── ImageCard.jsx        # Downloadable images & clipboard copy card
│   │   ├── services/
│   │   │   └── api.js               # Backend Axios communication layer
│   │   ├── App.jsx                  # Main interface logic & state coordinating
│   │   ├── index.css                # Glassmorphic responsive dark mode styling
│   │   └── main.jsx                 # React DOM mount point
│   ├── index.html                   # HTML entry point (Outfit & Inter fonts loaded)
│   ├── package.json                 # Node modules & dependencies configuration
│   └── vite.config.js               # Vite development bundler config
└── README.md                        # Master setup & execution guide
```

---

## 🛠️ Setup & Installation

Ensure you have **Python 3.10+** and **Node.js 18+** installed on your system.

### 1. Backend Setup

1.  Open your terminal and navigate to the backend folder:
    ```bash
    cd backend
    ```
2.  Create and activate a virtual environment (recommended):
    ```bash
    # On Windows:
    python -m venv venv
    venv\Scripts\activate
    
    # On macOS/Linux:
    python3 -m venv venv
    source venv/bin/activate
    ```
3.  Install the required dependencies:
    ```bash
    pip install -r requirements.txt
    ```
4.  Configure your environment variables:
    *   Duplicate the `.env.example` file and rename it to `.env`:
        ```bash
        copy .env.example .env
        ```
    *   Open `.env` and replace `your_openai_api_key_here` with your actual OpenAI API key:
        ```text
        OPENAI_API_KEY=sk-...your_actual_key_here
        ```

> [!IMPORTANT]
> **API Key Security:** Never check the `.env` file into Git or expose it on the frontend. The React app connects only to FastAPI, which safely uses the key server-side.

### 2. Frontend Setup

1.  Open a new terminal window/tab and navigate to the frontend folder:
    ```bash
    cd frontend
    ```
2.  Install the npm dependencies:
    ```bash
    npm install
    ```

---

## ⚙️ Running the Project

### Start the Backend
From the `backend/` folder (with virtual environment activated):
```bash
uvicorn main:app --reload
```
*   The FastAPI server will start at `http://localhost:8000`.
*   You can access the interactive Swagger API documentation at `http://localhost:8000/docs` to test endpoints manually.

### Start the Frontend
From the `frontend/` folder:
```bash
npm run dev
```
*   The Vite development server will start at `http://localhost:5173`.
*   Open your browser and navigate to `http://localhost:5173` to experience the studio.

---

## 🧪 Prompt Template Structure

Each prompt is formatted programmatically on the backend to match the exact template:

> "Create a high-quality professional image of **[subject]**.  
> Main details: **[description]**.  
> Style: **[style]**.  
> Background: **[unique background]**.  
> Position: **[unique position]**.  
> Lighting: **[lighting]**.  
> Mood: **[mood]**.  
> Color theme: **[color theme]**.  
> Occasion/theme: **[calendar theme]**.  
> Composition: **[camera angle and framing]**.  
> Extra instructions: **[extra instructions]**.  
> Make it realistic, detailed, clean, visually attractive, and suitable for social media or advertising."

---

## 🛡️ Safe API Key Replacement

To replace the OpenAI API key securely:
1.  Navigate to the `backend/` directory.
2.  Open the `.env` file.
3.  Update the value of `OPENAI_API_KEY`.
4.  Save the file.
5.  Uvicorn will automatically reload with the new configurations. You do not need to restart the React app or compile changes!
