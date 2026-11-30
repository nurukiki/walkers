import hmac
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

from .database import credential_hash, initialize

root = Path(__file__).resolve().parent
token = secrets.token_urlsafe
db: psycopg.Connection

@asynccontextmanager
async def lifespan(app):
    global db
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, row_factory=dict_row) as db:
        initialize(db)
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
async def callback(request: Request, code: str, state: str):
    try:
        result = await oauth.google.authorize_access_token(request)
    except OAuthError:
        raise HTTPException(401, "Google 인증에 실패했습니다.")
    profile = result["userinfo"]
    account = db.execute("""
        INSERT INTO users (id, google_sub, email, name) VALUES (%s, %s, %s, %s)
        ON CONFLICT (google_sub) DO UPDATE SET
            email=EXCLUDED.email, name=EXCLUDED.name, last_login_at=now()
        RETURNING id
    """, (profile["sub"], profile["sub"], profile.get("email"), profile.get("name"))).fetchone()
    request.session.clear()
    request.session["user"] = account["id"]
    return RedirectResponse("/")

@app.post("/auth/logout")
async def logout(request: Request):
    user(request)
    request.session.clear()

def user(request):
    if not db.execute("SELECT 1 FROM users WHERE id=%s", (request.session.get("user"),)).fetchone():
        raise HTTPException(401, "로그인이 필요합니다.")
    return request.session["user"]

@app.get("/user/me")
async def me(request: Request):
    return {"id": user(request)}

def access(request, eid, main=True, *, lock=False):
    query = "SELECT * FROM experiences WHERE id=%s AND status='active' AND expires_at > now()"
    row = db.execute(query + (" FOR UPDATE" if lock else ""), (eid,)).fetchone()
    if not row:
        raise HTTPException(404, "활성 체험을 찾을 수 없습니다.")
    if row["owner_id"] == request.session.get("user"):
        return row, "front"
    device = request.session.get("device")
    if not main and device and db.execute("""
        SELECT 1 FROM devices WHERE experience_id=%s AND token_hash=%s AND status='connected'
    """, (eid, credential_hash(device))).fetchone():
        return row, "side"
    raise HTTPException(403, "체험 접근 권한이 없습니다.")


@app.post("/experiences")
async def create(request: Request):
    owner = user(request)
    eid = token(18)
    with db.transaction():
        while True:
            code = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))
            if db.execute("""
                INSERT INTO experiences (id, owner_id, pairing_code_hash) VALUES (%s, %s, %s)
                ON CONFLICT (pairing_code_hash) DO NOTHING
            """, (eid, owner, credential_hash(code))).rowcount:
                break
        db.execute("INSERT INTO devices (id, experience_id, role) VALUES (%s, %s, 'front')", (eid, eid))
    return {"experience_id": eid, "pairing_code": code, "status": "active"}


@app.get("/experiences/{experience_id}")
async def experience(experience_id: str, request: Request):
    row, _ = access(request, experience_id, False)
    return {"experience_id": row["id"], "status": row["status"]}


class Pair(BaseModel):
    pairing_code: str = Field(pattern=r"^[A-Z0-9]{6}$")


@app.post("/device-pairings")
async def pair(body: Pair, request: Request):
    with db.transaction():
        row = db.execute("""
            SELECT id, owner_id FROM experiences WHERE pairing_code_hash=%s AND status='active'
              AND pairing_expires_at > now() AND expires_at > now() FOR UPDATE
        """, (credential_hash(body.pairing_code),)).fetchone()
        if not row:
            raise HTTPException(404, "연결 코드를 확인해 주세요.")
        eid = row["id"]
        if row["owner_id"] == request.session.get("user"):
            raise HTTPException(409, "메인 기기와 다른 브라우저에서 서브 기기로 참여해 주세요.")
        current = db.execute("""
            SELECT id, token_hash FROM devices WHERE experience_id=%s AND role='side' AND status='connected'
        """, (eid,)).fetchone()
        if current:
            if hmac.compare_digest(current["token_hash"], credential_hash(request.session.get("device", ""))):
                return {"device_id": current["id"], "experience_id": eid}
            if "side" in peers.get(eid, {}).values():
                raise HTTPException(409, "이미 측면 기기가 연결되어 있습니다.")
            # 이전 서브 기기가 실시간 연결 없이 남아 있으면(새로고침·쿠키 유실) 유효한 코드로 교체한다.
            db.execute("""
                UPDATE devices SET status='disconnected', token_hash=NULL, disconnected_at=now() WHERE id=%s
            """, (current["id"],))
        device_id, device_token = token(18), token(32)
        db.execute("""
            INSERT INTO devices (id, experience_id, role, token_hash) VALUES (%s, %s, 'side', %s)
        """, (device_id, eid, credential_hash(device_token)))
    request.session["device"] = device_token
    return {"device_id": device_id, "experience_id": eid}


peers = {}

async def notify(eid, role, event):
    for ws, side in list(peers.get(eid, {}).items()):
        if role is None or role == side:
            try:
                await ws.send_json(event)
            except (RuntimeError, OSError):
                pass

@app.get("/experiences/{experience_id}/devices")
async def devices(experience_id: str, request: Request):
    access(request, experience_id, False)
    connected_roles = peers.get(experience_id, {}).values()
    rows = db.execute("""
        SELECT id, role FROM devices WHERE experience_id=%s AND status='connected' ORDER BY role
    """, (experience_id,))
    return [
        {"device_id": row["id"], "camera_view": row["role"],
         "status": "connected" if row["role"] == "front" or row["role"] in connected_roles else "disconnected"}
        for row in rows
    ]


async def close_peers(eid, role):
    for ws, side in list(peers.get(eid, {}).items()):
        if role is None or role == side:
            try:
                await ws.close()
            except (RuntimeError, OSError):
                pass

@app.delete("/experiences/{experience_id}/devices/{device_id}")
async def disconnect(experience_id: str, device_id: str, request: Request):
    with db.transaction():
        access(request, experience_id, False, lock=True)
        changed = db.execute("""
            UPDATE devices SET status='disconnected', token_hash=NULL, disconnected_at=now()
            WHERE id=%s AND experience_id=%s AND role='side' AND status='connected'
        """, (device_id, experience_id)).rowcount
        if not changed:
            raise HTTPException(404)
    await notify(experience_id, None, {"type":"device_disconnected","camera_view":"side"})
    await close_peers(experience_id, "side")

@app.post("/experiences/{experience_id}/end")
async def end(experience_id: str, request: Request):
    with db.transaction():
        access(request, experience_id, lock=True)
        db.execute("UPDATE experiences SET status='ended', ended_at=now(), pairing_code_hash=NULL WHERE id=%s", (experience_id,))
        db.execute("""
            UPDATE recordings SET status='stopped', stopped_at=now()
            WHERE experience_id=%s AND status='recording'
        """, (experience_id,))
        db.execute("""
            UPDATE devices SET status='disconnected', token_hash=NULL, disconnected_at=now()
            WHERE experience_id=%s AND status='connected'
        """, (experience_id,))
    await notify(experience_id, None, {"type":"experience_ended"})
    await close_peers(experience_id, None)

@app.post("/experiences/{experience_id}/recordings")
async def start(experience_id: str, request: Request):
    rid = token(18)
    try:
        with db.transaction():
            access(request, experience_id, lock=True)
            db.execute("INSERT INTO recordings (id, experience_id) VALUES (%s, %s)", (rid, experience_id))
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "진행 중인 촬영이 있습니다.")
    return {"recording_id": rid}

def capture(request, rid, main=True, *, lock=False):
    row = db.execute("SELECT * FROM recordings WHERE id=%s", (rid,)).fetchone()
    if not row:
        raise HTTPException(404)
    role = access(request, row["experience_id"], main, lock=lock)[1]
    if lock:
        row = db.execute("SELECT * FROM recordings WHERE id=%s", (rid,)).fetchone()
    return row, role

@app.post("/recordings/{recording_id}/stop")
async def stop(recording_id: str, request: Request):
    with db.transaction():
        capture(request, recording_id, lock=True)
        db.execute("""
            UPDATE recordings SET status='stopped', stopped_at=now() WHERE id=%s AND status='recording'
        """, (recording_id,))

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

@app.post("/recordings/{recording_id}/videos")
async def video(recording_id: str, request: Request, file: UploadFile, camera_view: Literal["front","side"] = Form()):
    def validate(*, lock=False):
        row, role = capture(request, recording_id, False, lock=lock)
        if role != camera_view:
            raise HTTPException(403)
        return row
    validate()
    mime, body = await payload(file, {"video/mp4","video/webm"}, 64 << 20)
    with db.transaction():
        row = validate(lock=True)
        if db.execute("""
            SELECT 1 FROM media_files WHERE recording_id=%s AND camera_view=%s AND kind='video'
        """, (recording_id, camera_view)).fetchone():
            return
        if row["status"] != "recording":
            raise HTTPException(409)
        store_media(row["experience_id"], "video", mime, body, recording_id, camera_view)


def store_media(eid, kind, mime, body, recording_id=None, camera_view=None):
    media_id = token(18)
    db.execute("""
        INSERT INTO media_files (id, experience_id, recording_id, kind, camera_view,
                                 storage_key, content_type, size_bytes)
        VALUES (%s, %s, %s, %s, %s, 'pglo:' || lo_from_bytea(0, %s)::text, %s, %s)
    """, (media_id, eid, recording_id, kind, camera_view, body, mime, len(body)))
    return media_id


@app.get("/fashion-styles")
async def styles(request: Request):
    user(request)
    return db.execute("SELECT id, name FROM fashion_styles WHERE is_active ORDER BY code").fetchall()

@app.post("/experiences/{experience_id}/fashion-images")
async def image(experience_id: str, request: Request, file: UploadFile):
    access(request,experience_id)
    mime, body = await payload(file, {"image/jpeg","image/png","image/webp"}, 10 << 20)
    with db.transaction():
        access(request, experience_id, lock=True)
        iid = store_media(experience_id, "image", mime, body)
    return {"image_id": iid}

@app.post("/experiences/{experience_id}/results/save")
async def save(experience_id: str, request: Request):
    with db.transaction():
        access(request, experience_id, lock=True)
        if not db.execute("""
            SELECT 1 FROM analyses WHERE experience_id=%s
              AND status IN ('completed', 'succeeded') AND result IS NOT NULL
        """, (experience_id,)).fetchone():
            raise HTTPException(409, "저장할 완료된 분석 결과가 없습니다.")
        db.execute("UPDATE experiences SET result_saved_at=COALESCE(result_saved_at, now()) WHERE id=%s", (experience_id,))

def ai_pending():
    raise HTTPException(501, detail="AI 기능 연동 예정입니다.")


@app.post("/recordings/{recording_id}/walking-analyses", tags=["AI 연동 예정"])
async def request_walking(recording_id: str, request: Request):
    capture(request, recording_id)
    ai_pending()


class FashionRequest(BaseModel):
    image_id: str
    preferred_style_id: str


def image_owner(iid, request):
    row = db.execute("SELECT experience_id FROM media_files WHERE id=%s AND kind='image'", (iid,)).fetchone()
    if not row:
        raise HTTPException(404)
    access(request, row["experience_id"])
    return row["experience_id"]


@app.post("/fashion-images/{image_id}/quality-check", tags=["AI 연동 예정"])
async def quality(image_id: str, request: Request):
    image_owner(image_id, request)
    ai_pending()


@app.post("/experiences/{experience_id}/fashion-analyses", tags=["AI 연동 예정"])
async def request_fashion(experience_id: str, body: FashionRequest, request: Request):
    access(request, experience_id)
    if image_owner(body.image_id, request) != experience_id:
        raise HTTPException(404)
    if not db.execute("SELECT 1 FROM fashion_styles WHERE id=%s AND is_active", (body.preferred_style_id,)).fetchone():
        raise HTTPException(404, "선호 스타일을 찾을 수 없습니다.")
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

def touch_device(eid, role):
    db.execute("""
        UPDATE devices SET last_seen_at=now() WHERE experience_id=%s AND role=%s AND status='connected'
    """, (eid, role))


@app.websocket("/ws/experiences/{experience_id}")
async def channel(ws: WebSocket, experience_id: str):
    if ws.headers.get("origin") != origin:
        await ws.close(code=1008)
        return
    try:
        _, role = access(ws,experience_id,False)
    except HTTPException:
        await ws.close(code=1008)
        return
    touch_device(experience_id, role)
    await ws.accept()
    room = peers.setdefault(experience_id,{})
    room[ws] = role
    other = "side" if role == "front" else "front"
    try:
        while True:
            msg = await ws.receive_json()
            access(ws,experience_id,False)
            touch_device(experience_id, role)
            kind = msg.get("type") if isinstance(msg,dict) else None
            if not isinstance(kind,str) or kind not in events[role]:
                continue
            event = {"type":kind}
            if role == "side":
                event["camera_view"] = role
            if not kind.startswith("camera_"):
                rid = msg.get("recording_id")
                if not isinstance(rid,str) or not db.execute("SELECT 1 FROM recordings WHERE id=%s AND experience_id=%s", (rid,experience_id)).fetchone():
                    continue
                event["recording_id"] = rid
            await notify(experience_id,other,event)
    except (WebSocketDisconnect, HTTPException, RuntimeError, json.JSONDecodeError):
        pass
    finally:
        room.pop(ws,None)
        if role not in room.values():
            await notify(experience_id,other,{"type":"device_disconnected","camera_view":role})
        if not room:
            peers.pop(experience_id,None)

dist = root.parent / "fe/dist"
if dist.is_dir():
    app.mount("/static", StaticFiles(directory=dist / "static"), name="static")

    @app.get("/")
    async def home():
        return FileResponse(dist / "templates/index.html")
