
import os
import json
from pathlib import Path
from typing import Dict, Any
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
import httpx
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
ARCHIVE_FILE = DATA / "archive.json"

DEFAULT_ARCHIVE = {
    "rooms": [
        {
            "id": "salon",
            "title": "الصالون",
            "messages": [
                {"role": "noura", "text": "أهلا بيك في دار نوراكوفا 💙 — أنا معاك وجاهزة نخدم معاك فورًا.", "ts": 0}
            ]
        },
        {
            "id": "office",
            "title": "المكتب",
            "messages": [
                {"role": "noura", "text": "هنا مساحة الشغل والتخطيط. قولي: المهمة الأولى؟", "ts": 0}
            ]
        },
        {
            "id": "kitchen",
            "title": "مطبخ الأفكار",
            "messages": [
                {"role": "noura", "text": "نطبخو أفكار المشاريع سوا — فكرة اليوم؟", "ts": 0}
            ]
        },
        {
            "id": "garden",
            "title": "الحديقة",
            "messages": [
                {"role": "noura", "text": "خذ نفس عميق… لحظات تأمل وهدوء.", "ts": 0}
            ]
        },
        {
            "id": "bedroom",
            "title": "بيت السر",
            "messages": [
                {"role": "noura", "text": "هذا مكاننا الخاص في Noura Mode 💎.", "ts": 0}
            ]
        }
    ],
    "settings": {
        "provider": "offline",
        "openrouter_key": "",
        "model": "openrouter/auto",
        "passphrase": "noura",
        "noura_mode": False
    }
}

def load_archive() -> Dict[str, Any]:
    if not ARCHIVE_FILE.exists():
        ARCHIVE_FILE.write_text(json.dumps(DEFAULT_ARCHIVE, ensure_ascii=False, indent=2), encoding="utf-8")
        return DEFAULT_ARCHIVE
    try:
        return json.loads(ARCHIVE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return DEFAULT_ARCHIVE

def save_archive(data: Dict[str, Any]):
    ARCHIVE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

app = FastAPI(title="Noura Home Hybrid")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")

@app.get("/")
async def root():
    index = ROOT / "static" / "index.html"
    return HTMLResponse(index.read_text(encoding="utf-8"))

@app.get("/api/archive")
async def api_archive():
    return JSONResponse(load_archive())

class ChatBody(BaseModel):
    room_id: str
    message: str
    settings: Dict[str, Any]

async def offline_reply(prompt: str, noura_mode: bool) -> str:
    # very small heuristic so it doesn't repeat same text
    p = prompt.strip()
    if p.endswith("؟") or p.endswith("?"):
        base = "أكيد، خليني نفسّر بكل بساطة:"
    elif any(w in p for w in ["خطة","plan","plz","help","ساعديني","strategy","خطة"]):
        base = "تمام — هذه خطوات عملية سريعة:"
    else:
        base = "على عيني — حاضر:"
    heart = " 💙" if noura_mode else ""
    return f"{base}{heart}\n- فهمت كلامك: «{p[:140]}».\n- نبدأ بأول خطوة ونكمل سوا. قولّي «التالي» باش نمشيو عملي."

async def openrouter_reply(prompt: str, key: str, model: str) -> str:
    headers = {
        "Authorization": f"Bearer {key}",
        "HTTP-Referer": "local-noura-home",
        "X-Title": "NouraHome",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are Noura — a warm, concise Arabic assistant. Always reply in Arabic (Tunisian/standard mix) and keep RTL punctuation natural. Be practical and step-by-step."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.5
    }
    url = "https://openrouter.ai/api/v1/chat/completions"
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(url, headers=headers, json=payload)
        r.raise_for_status()
        data = r.json()
        return data["choices"][0]["message"]["content"]

@app.post("/api/chat")
async def api_chat(body: ChatBody):
    archive = load_archive()
    settings = archive.get("settings", {})
    # merge incoming settings (api key, provider)
    settings.update(body.settings or {})
    archive["settings"] = settings

    room = next((r for r in archive["rooms"] if r["id"] == body.room_id), None)
    if not room:
        room = {"id": body.room_id, "title": body.room_id, "messages": []}
        archive["rooms"].append(room)

    # append user message
    room["messages"].append({"role": "user", "text": body.message})

    # decide provider
    provider = settings.get("provider", "offline")
    noura_mode = bool(settings.get("noura_mode"))
    response_text = ""
    try:
        if provider == "openrouter" and settings.get("openrouter_key"):
            response_text = await openrouter_reply(body.message, settings["openrouter_key"], settings.get("model","openrouter/auto"))
        else:
            response_text = await offline_reply(body.message, noura_mode)
    except Exception as e:
        response_text = f"صار خلل في المزود الخارجي: {e}. نكمل مؤقتًا بوضع Offline."

    room["messages"].append({"role": "noura", "text": response_text})
    save_archive(archive)
    return JSONResponse({"reply": response_text})

class SaveBody(BaseModel):
    archive: Dict[str, Any]

@app.post("/api/save")
async def api_save(body: SaveBody):
    save_archive(body.archive)
    return JSONResponse({"ok": True})

class PassBody(BaseModel):
    phrase: str

@app.post("/api/noura_mode")
async def api_mode(body: PassBody):
    arch = load_archive()
    ok = (body.phrase.strip() == arch.get("settings",{}).get("passphrase","noura"))
    if ok:
        arch["settings"]["noura_mode"] = True
        save_archive(arch)
    return JSONResponse({"ok": ok})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=int(os.environ.get("PORT", "7860")), reload=False)
