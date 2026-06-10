import os
# pyrefly: ignore [missing-import]
from fastapi import FastAPI, Request, Response
# pyrefly: ignore [missing-import]
from fastapi.responses import HTMLResponse
# pyrefly: ignore [missing-import]
from fastapi.staticfiles import StaticFiles
# pyrefly: ignore [missing-import]
from fastapi.templating import Jinja2Templates
# pyrefly: ignore [missing-import]
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.api.routers import auth, trips, stats, ws, settings as settings_router
from app.redis import redis_service

app = FastAPI(
    title="Khorezm Taxi Bot API & Admin Panel",
    description="Backend API and Real-time Admin Monitoring for Khorezm Taxi Bot",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Routers
app.include_router(auth.router)
app.include_router(trips.router)
app.include_router(stats.router)
app.include_router(ws.router)
app.include_router(settings_router.router)

# Setup Templates & Static files
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
templates_dir = os.path.join(BASE_DIR, "admin", "templates")
static_dir = os.path.join(BASE_DIR, "admin", "static")

# Create directories if they do not exist
os.makedirs(templates_dir, exist_ok=True)
os.makedirs(static_dir, exist_ok=True)

templates = Jinja2Templates(directory=templates_dir)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.on_event("startup")
async def startup_event():
    from app.database import init_db
    await init_db()

@app.on_event("shutdown")
async def shutdown_event():
    await redis_service.close()

# --- WEB DASHBOARD PAGE ROUTERS ---

@app.get("/", response_class=HTMLResponse)
async def get_dashboard_page(request: Request):
    return templates.TemplateResponse(request, "dashboard.html")

@app.get("/login", response_class=HTMLResponse)
async def get_login_page(request: Request):
    return templates.TemplateResponse(request, "login.html")

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text y=".9em" font-size="90">🚕</text></svg>'
    return Response(content=svg, media_type="image/svg+xml")

@app.get("/.well-known/appspecific/com.chrome.devtools.json", include_in_schema=False)
async def chrome_devtools_json():
    return Response(status_code=204)

