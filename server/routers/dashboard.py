from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import os

router = APIRouter()

# Définir le dossier templates
BASE_DIR = os.path.dirname(os.path.dirname(__file__))  # server/
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
print(TEMPLATES_DIR)
templates = Jinja2Templates(directory=TEMPLATES_DIR)

@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    """
    Endpoint pour afficher la page dashboard
    """
    return templates.TemplateResponse(
        "dashboard.html",
        {"request": request}
    )
