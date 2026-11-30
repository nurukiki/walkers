import json
import os
import secrets
from contextlib import asynccontextmanager

import psycopg
from psycopg.rows import dict_row
import string
from pathlib import Path
from typing import Literal

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import FastAPI, Form, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

root = Path(__file__).resolve().parent
schema = """
CREATE TABLE IF NOT EXISTS experiences (
 experience_id TEXT PRIMARY KEY, owner TEXT NOT NULL, pairing_code TEXT UNIQUE,
 status TEXT DEFAULT 'active', saved INTEGER DEFAULT 0, device TEXT);
CREATE TABLE IF NOT EXISTS recordings (
 id TEXT PRIMARY KEY, experience TEXT NOT NULL, stopped INTEGER DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS active_capture ON recordings(experience) WHERE stopped=0;
CREATE TABLE IF NOT EXISTS media (
 id TEXT PRIMARY KEY, parent TEXT NOT NULL, kind TEXT NOT NULL, mime TEXT, body BYTEA);
CREATE UNIQUE INDEX IF NOT EXISTS video_slot ON media(parent,kind) WHERE kind IN ('front','side');
"""
token = secrets.token_urlsafe
db: psycopg.Connection

@asynccontextmanager
async def lifespan(app):
    global db
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, row_factory=dict_row) as db:
        with db.transaction():
            db.execute(schema)
        yield

app = FastAPI(lifespan=lifespan)
origin = os.getenv("WALKERS_ORIGIN", "http://localhost:5173").rstrip("/")
app.add_middleware(SessionMiddleware, secret_key=os.environ["SESSION_SECRET"],
                   session_cookie="walkers", https_only=origin.startswith("https:"))
oauth = OAuth()
oauth.register("google", client_id=os.getenv("GOOGLE_CLIENT_ID"), client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
               server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
               client_kwargs={"scope": "openid profile email"})

@app.get("/auth/google")
async def login(request: Request):
    if not os.getenv("GOOGLE_CLIENT_ID") or not os.getenv("GOOGLE_CLIENT_SECRET"):
        raise HTTPException(503, "Google 로그인 설정이 필요합니다.")
    return await oauth.google.authorize_redirect(request, origin + "/auth/google/callback")

@app.get("/auth/google/callback")
async def callback(request: Request):
    try:
        result = await oauth.google.authorize_access_token(request)
    except OAuthError:
        raise HTTPException(401, "Google 인증에 실패했습니다.")
    request.session.clear()
    request.session["user"] = result["userinfo"]["sub"]
    return RedirectResponse("/")

@app.post("/auth/logout")
async def logout(request: Request):
    request.session.clear()

def user(request):
    if not request.session.get("user"):
        raise HTTPException(401, "로그인이 필요합니다.")
    return request.session["user"]

@app.get("/user/me")
async def me(request: Request):
    return {"id": user(request)}

def access(request, eid, main=True):
    row = db.execute("SELECT * FROM experiences WHERE experience_id=%s", (eid,)).fetchone()
    if not row or row["status"] != "active":
        raise HTTPException(404, "활성 체험을 찾을 수 없습니다.")
    if row["owner"] == request.session.get("user"):
        return row, "front"
    if not main and row["device"] and row["device"] == request.session.get("device"):
        return row, "side"
    raise HTTPException(403, "체험 접근 권한이 없습니다.")

def info(row):
    return {key: row[key] for key in ("experience_id", "pairing_code", "status")}

@app.post("/experiences")
async def create(request: Request):
    owner = user(request)
    eid = token(18)
    while True:
        code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))
        with db.transaction():
            if db.execute("INSERT INTO experiences(experience_id,owner,pairing_code) VALUES(%s,%s,%s) ON CONFLICT (pairing_code) DO NOTHING",
                          (eid, owner, code)).rowcount:
                break
    return info(access(request, eid)[0])

@app.get("/experiences/{eid}")
async def experience(eid: str, request: Request):
    return info(access(request, eid, False)[0])

class Pair(BaseModel):
    pairing_code: str = Field(pattern=r"^[A-Z0-9]{6}$")

@app.post("/device-pairings")
async def pair(body: Pair, request: Request):
    row = db.execute("SELECT * FROM experiences WHERE pairing_code=%s AND status='active'", (body.pairing_code,)).fetchone()
    if not row:
        raise HTTPException(404, "연결 코드를 확인해 주세요.")
    device = row["device"]
    if device and device != request.session.get("device"):
        raise HTTPException(409, "이미 측면 기기가 연결되어 있습니다.")
    device = device or token(24)
    with db.transaction():
        db.execute("UPDATE experiences SET device=%s WHERE experience_id=%s", (device, row["experience_id"]))
    request.session["device"] = device
    return {"device_id": device, "experience_id": row["experience_id"]}

peers = {}

async def notify(eid, role, event):
    for ws, side in list(peers.get(eid, {}).items()):
        if role is None or role == side:
            try:
                await ws.send_json(event)
            except (RuntimeError, OSError):
                pass

@app.get("/experiences/{eid}/devices")
async def devices(eid: str, request: Request):
    row, _ = access(request, eid, False)
    return [dict(camera_view="front", device_id=eid, status="connected")] + (
        [dict(camera_view="side", device_id=row["device"], status="connected" if "side" in peers.get(eid, {}).values() else "disconnected")] if row["device"] else [])

async def close_peers(eid, role):
    for ws, side in list(peers.get(eid, {}).items()):
        if role is None or role == side:
            try:
                await ws.close()
            except (RuntimeError, OSError):
                pass

@app.delete("/experiences/{eid}/devices/{device}")
async def disconnect(eid: str, device: str, request: Request):
    row, _ = access(request, eid, False)
    if device != row["device"]:
        raise HTTPException(404)
    with db.transaction():
        db.execute("UPDATE experiences SET device=NULL WHERE experience_id=%s", (eid,))
    await notify(eid, None, {"type":"device_disconnected","camera_view":"side"})
    await close_peers(eid, "side")

@app.post("/experiences/{eid}/end")
async def end(eid: str, request: Request):
    access(request, eid)
    with db.transaction():
        db.execute("UPDATE experiences SET status='ended', device=NULL WHERE experience_id=%s", (eid,))
        db.execute("UPDATE recordings SET stopped=1 WHERE experience=%s", (eid,))
    await notify(eid, None, {"type":"experience_ended"})
    await close_peers(eid, None)

@app.post("/experiences/{eid}/recordings")
async def start(eid: str, request: Request):
    access(request, eid)
    rid = token(18)
    try:
        with db.transaction():
            db.execute("INSERT INTO recordings(id,experience) VALUES(%s,%s)", (rid,eid))
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "진행 중인 촬영이 있습니다.")
    return {"recording_id": rid}

def capture(request, rid, main=True):
    row = db.execute("SELECT * FROM recordings WHERE id=%s", (rid,)).fetchone()
    if not row:
        raise HTTPException(404)
    return row, access(request, row["experience"], main)[1]

@app.post("/recordings/{rid}/stop")
async def stop(rid: str, request: Request):
    capture(request, rid)
    with db.transaction():
        db.execute("UPDATE recordings SET stopped=1 WHERE id=%s", (rid,))

async def payload(file, allowed, limit):
    mime = (file.content_type or "").split(";")[0]
    if mime not in allowed:
        raise HTTPException(415)
    if file.size and file.size > limit:
        raise HTTPException(413)
    body = await file.read(limit + 1)
    if not body or len(body) > limit:
        raise HTTPException(413 if body else 422)
    return mime, body

@app.post("/recordings/{rid}/videos")
async def video(rid: str, request: Request, file: UploadFile, camera_view: Literal["front","side"] = Form()):
    def validate():
        row, role = capture(request, rid, False)
        if role != camera_view:
            raise HTTPException(403)
        return row
    validate()
    mime, body = await payload(file, {"video/mp4","video/webm"}, 64 << 20)
    row = validate()
    if db.execute("SELECT 1 FROM media WHERE parent=%s AND kind=%s", (rid,camera_view)).fetchone():
        return
    if row["stopped"]:
        raise HTTPException(409)
    with db.transaction():
        db.execute("INSERT INTO media VALUES(%s,%s,%s,%s,%s)", (token(18),rid,camera_view,mime,body))

@app.get("/fashion-styles")
async def styles(request: Request):
    user(request)
    return [{"id": key, "name": name} for key,name in [("casual","캐주얼"),("formal","포멀"),("sporty","스포티")]]

@app.post("/experiences/{eid}/fashion-images")
async def image(eid: str, request: Request, file: UploadFile):
    access(request,eid)
    mime, body = await payload(file, {"image/jpeg","image/png","image/webp"}, 10 << 20)
    access(request,eid)
    iid = token(18)
    with db.transaction():
        db.execute("INSERT INTO media VALUES(%s,%s,%s,%s,%s)", (iid,eid,"image",mime,body))
    return {"image_id": iid}

@app.post("/experiences/{eid}/results/save")
async def save(eid: str, request: Request):
    access(request,eid)
    with db.transaction():
        db.execute("UPDATE experiences SET saved=1 WHERE experience_id=%s", (eid,))

def ai_pending():
    raise HTTPException(501, detail="AI 기능 연동 예정입니다.")


@app.post("/recordings/{rid}/walking-analyses", tags=["AI 연동 예정"])
async def request_walking(rid: str, request: Request):
    capture(request, rid)
    ai_pending()


class FashionRequest(BaseModel):
    image_id: str
    preferred_style_id: str


def image_owner(iid, request):
    row = db.execute("SELECT parent FROM media WHERE id=%s AND kind='image'", (iid,)).fetchone()
    if not row:
        raise HTTPException(404)
    access(request, row["parent"])
    return row["parent"]


@app.post("/fashion-images/{iid}/quality-check", tags=["AI 연동 예정"])
async def quality(iid: str, request: Request):
    image_owner(iid, request)
    ai_pending()


@app.post("/experiences/{eid}/fashion-analyses", tags=["AI 연동 예정"])
async def request_fashion(eid: str, body: FashionRequest, request: Request):
    access(request, eid)
    if image_owner(body.image_id, request) != eid:
        raise HTTPException(404)
    ai_pending()


@app.get("/walking-analyses/{analysis_id}", tags=["AI 연동 예정"])
@app.get("/walking-analyses/{analysis_id}/result", tags=["AI 연동 예정"])
@app.get("/fashion-analyses/{analysis_id}", tags=["AI 연동 예정"])
@app.get("/fashion-analyses/{analysis_id}/results", tags=["AI 연동 예정"])
async def analysis_pending(analysis_id: str, request: Request):
    user(request)
    ai_pending()


@app.get("/walking-analyses/{analysis_id}/videos/{camera_view}", tags=["AI 연동 예정"])
async def replay(analysis_id: str, camera_view: Literal["front", "side"], request: Request):
    user(request)
    ai_pending()


@app.get("/walking-analyses/{analysis_id}/timeline", tags=["AI 연동 예정"])
async def timeline(analysis_id: str, request: Request, camera_view: Literal["front", "side"] = "front",
                   start_ms: int | None = None, end_ms: int | None = None):
    user(request)
    ai_pending()


events = {"front": {"camera_status_request","recording_start","recording_stop","recording_cancel"},
          "side": {"camera_ready","camera_closed","recording_started","recording_failed","video_uploaded","video_upload_failed"}}

@app.websocket("/ws/experiences/{eid}")
async def channel(ws: WebSocket, eid: str):
    if ws.headers.get("origin") != origin:
        await ws.close(code=1008)
        return
    try:
        _, role = access(ws,eid,False)
    except HTTPException:
        await ws.close(code=1008)
        return
    await ws.accept()
    room = peers.setdefault(eid,{})
    room[ws] = role
    other = "side" if role == "front" else "front"
    try:
        while True:
            msg = await ws.receive_json()
            access(ws,eid,False)
            kind = msg.get("type") if isinstance(msg,dict) else None
            if not isinstance(kind,str) or kind not in events[role]:
                continue
            event = {"type":kind}
            if role == "side":
                event["camera_view"] = role
            if not kind.startswith("camera_"):
                rid = msg.get("recording_id")
                if not isinstance(rid,str) or not db.execute("SELECT 1 FROM recordings WHERE id=%s AND experience=%s", (rid,eid)).fetchone():
                    continue
                event["recording_id"] = rid
            await notify(eid,other,event)
    except (WebSocketDisconnect, HTTPException, RuntimeError, json.JSONDecodeError):
        pass
    finally:
        room.pop(ws,None)
        if role not in room.values():
            await notify(eid,other,{"type":"device_disconnected","camera_view":role})
        if not room:
            peers.pop(eid,None)

dist = root.parent / "fe/dist"
if dist.is_dir():
    app.mount("/static", StaticFiles(directory=dist / "static"), name="static")

    @app.get("/")
    async def home():
        return FileResponse(dist / "templates/index.html")
