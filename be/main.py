import asyncio
import logging
import re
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
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

from psycopg.types.json import Jsonb
from . import fashion
from .walking import BODY_CONNECTIONS, run_job
from .database import credential_hash, initialize

root = Path(__file__).resolve().parent
token = secrets.token_urlsafe
db: psycopg.Connection

def purge_expired_media(eid=None):
    # Only new temporary uploads are eligible. Older stored recordings retain their lifecycle.
    with db.transaction():
        # Keep the image row for the analysis foreign key, but remove the original bytes.
        photos = db.execute("""
            SELECT m.id, split_part(m.storage_key, ':', 2)::oid AS oid
            FROM media_files m JOIN experiences e ON m.experience_id=e.id
            WHERE m.kind='image' AND starts_with(m.storage_key, 'pglo:')
              AND (e.status='ended' OR e.expires_at <= now())
              AND (%s::text IS NULL OR e.id=%s)
            FOR UPDATE OF m
        """, (eid, eid)).fetchall()
        for photo in photos:
            db.execute("SELECT lo_unlink(oid) FROM pg_largeobject_metadata WHERE oid=%s::oid", (photo["oid"],))
            db.execute("UPDATE media_files SET storage_key='purged:' || id, size_bytes=0 WHERE id=%s",
                       (photo["id"],))
        files = db.execute("""
            DELETE FROM media_files m USING experiences e
            WHERE m.experience_id=e.id AND starts_with(m.storage_key, 'temp-pglo:')
              AND (e.status='ended' OR e.expires_at <= now())
              AND (%s::text IS NULL OR e.id=%s)
            RETURNING m.storage_key
        """, (eid, eid)).fetchall()
        for item in files:
            db.execute("SELECT lo_unlink(oid) FROM pg_largeobject_metadata WHERE oid=%s::oid", (int(item["storage_key"].split(":")[1]),))


def try_purge_expired_media(eid=None):
    try:
        purge_expired_media(eid)
    except Exception:
        logging.exception("Expired media cleanup failed; will retry")


async def walking_worker(stop, wake):
    loop = asyncio.get_running_loop()
    next_cleanup = 0.0
    while not stop.is_set():
        if loop.time() >= next_cleanup:
            try_purge_expired_media()
            next_cleanup = loop.time() + 30
        try:
            job = db.execute("""
                SELECT * FROM analyses WHERE status='queued'
                ORDER BY requested_at LIMIT 1
            """).fetchone()
            if job:
                if job["type"] == "fashion":
                    await run_fashion(job)
                    continue
                await asyncio.to_thread(run_job, job["id"], job["recording_id"])
                continue
        except Exception:
            logging.exception("Walking worker error")
        wake.clear()
        try:
            await asyncio.wait_for(wake.wait(), timeout=30)
        except TimeoutError:
            pass


@asynccontextmanager
async def lifespan(app):
    global db
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, row_factory=dict_row) as db:
        initialize(db)
        db.execute("UPDATE analyses SET status='queued' WHERE status='processing'")
        stop = asyncio.Event()
        app.state.walking_wake = asyncio.Event()
        worker = asyncio.create_task(walking_worker(stop, app.state.walking_wake))
        try:
            yield
        finally:
            stop.set()
            app.state.walking_wake.set()
            await worker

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

@app.get("/user/me/walking-results")
async def saved_walking_results(request: Request):
    owner = user(request)
    if side_token(request):
        raise HTTPException(403)
    return db.execute("""
        SELECT a.id AS analysis_id, e.result_saved_at AS saved_at, a.result
        FROM experiences e JOIN analyses a ON a.experience_id=e.id
        WHERE e.owner_id=%s AND e.result_saved_at IS NOT NULL
          AND a.type='walking' AND a.status IN ('completed','succeeded') AND a.result IS NOT NULL
          AND a.requested_at <= e.result_saved_at
        ORDER BY e.result_saved_at DESC, a.requested_at DESC, a.id
    """, (owner,)).fetchall()


DEVICE_PROTOCOL = "walkers"


def side_token(conn):
    """서브 탭이 직접 보낸 기기 토큰. 브라우저 공용 쿠키와 달리 탭마다 따로 전달된다."""
    if conn.scope["type"] == "websocket":
        for protocol in conn.scope.get("subprotocols", []):
            if protocol.startswith("device."):
                return protocol.removeprefix("device.")
        return None
    return conn.headers.get("x-walkers-device") or None


def access(request, eid, main=True, *, lock=False):
    query = "SELECT * FROM experiences WHERE id=%s AND status='active' AND expires_at > now()"
    row = db.execute(query + (" FOR UPDATE" if lock else ""), (eid,)).fetchone()
    if not row:
        raise HTTPException(404, "활성 체험을 찾을 수 없습니다.")
    explicit = side_token(request)
    # 서브 토큰을 보낸 탭은 같은 브라우저에 메인 로그인 쿠키가 있어도 서브로 판정한다.
    if not explicit and row["owner_id"] == request.session.get("user"):
        return row, "front"
    device = explicit or request.session.get("device")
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
        current = db.execute("""
            SELECT id, token_hash FROM devices WHERE experience_id=%s AND role='side' AND status='connected'
        """, (eid,)).fetchone()
        if current:
            mine = side_token(request) or request.session.get("device") or ""
            if hmac.compare_digest(current["token_hash"], credential_hash(mine)):
                return {"device_id": current["id"], "experience_id": eid, "device_token": mine}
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
    return {"device_id": device_id, "experience_id": eid, "device_token": device_token}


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
    try_purge_expired_media(experience_id)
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
        VALUES (%s, %s, %s, %s, %s, %s || lo_from_bytea(0, %s)::text, %s, %s)
    """, (media_id, eid, recording_id, kind, camera_view, "temp-pglo:" if kind == "video" else "pglo:", body, mime, len(body)))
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


@app.post("/recordings/{recording_id}/walking-analyses", status_code=202)
async def request_walking(recording_id: str, request: Request):
    with db.transaction():
        recording, _ = capture(request, recording_id, lock=True)
        if recording["status"] != "stopped":
            raise HTTPException(409, "촬영을 먼저 종료해 주세요.")
        existing = db.execute("""
            SELECT id AS analysis_id, status FROM analyses WHERE recording_id=%s
              AND type='walking' AND status IN ('queued','processing','completed') LIMIT 1
        """, (recording_id,)).fetchone()
        if existing:
            return existing
        if not db.execute("SELECT 1 FROM media_files WHERE recording_id=%s", (recording_id,)).fetchone():
            raise HTTPException(409, "분석할 영상이 없습니다.")
        aid = token(18)
        db.execute("""INSERT INTO analyses (id, experience_id, recording_id, type, status)
                   VALUES (%s,%s,%s,'walking','queued')""", (aid, recording["experience_id"], recording_id))
    app.state.walking_wake.set()
    return {"analysis_id": aid, "status": "queued"}


class FashionRequest(BaseModel):
    image_id: str
    preferred_style_id: str


def image_owner(iid, request):
    row = db.execute("SELECT experience_id FROM media_files WHERE id=%s AND kind='image'", (iid,)).fetchone()
    if not row:
        raise HTTPException(404)
    access(request, row["experience_id"])
    return row["experience_id"]


@app.get("/fashion-styles/connection")
async def fashion_connection(request: Request):
    user(request)
    return {"configured": bool(fashion.key())}


def outfit(iid):
    return db.execute("""SELECT content_type, lo_get(split_part(storage_key, ':', 2)::oid) AS data
                      FROM media_files WHERE id=%s AND kind='image' AND starts_with(storage_key, 'pglo:')""", (iid,)).fetchone()


@app.post("/fashion-images/{image_id}/quality-check")
async def quality(image_id: str, request: Request):
    image_owner(image_id, request)
    photo = outfit(image_id)
    if not photo:
        raise HTTPException(404, "착장 사진이 만료되었습니다.")
    answer = await fashion.evaluate(photo["data"], photo["content_type"],
                                    "착장의 색과 실루엣을 평가할 수 있을 만큼 선명하고 옷이 보이면 passed=true. 이유는 한국어로.", fashion.Quality)
    db.execute("UPDATE media_files SET quality_status=%s, quality_reason=%s WHERE id=%s",
               ("passed" if answer.passed else "rejected", answer.message, image_id))
    return answer


@app.post("/experiences/{experience_id}/fashion-analyses")
async def request_fashion(experience_id: str, body: FashionRequest, request: Request):
    access(request, experience_id)
    if image_owner(body.image_id, request) != experience_id:
        raise HTTPException(404)
    style = db.execute("SELECT name FROM fashion_styles WHERE id=%s AND is_active", (body.preferred_style_id,)).fetchone()
    if not style:
        raise HTTPException(404)
    if not fashion.key():
        raise HTTPException(503, "API 연결 필요")
    with db.transaction():
        access(request, experience_id, lock=True)
        existing = db.execute("""SELECT id AS analysis_id,status FROM analyses WHERE image_id=%s AND style_id=%s
                             AND status IN ('queued','processing','completed') LIMIT 1""",
                             (body.image_id, body.preferred_style_id)).fetchone()
        if existing:
            return existing
        aid = token(18)
        db.execute("""INSERT INTO analyses (id,experience_id,image_id,style_id,type,status)
                   VALUES (%s,%s,%s,%s,'fashion','queued')""", (aid,experience_id,body.image_id,body.preferred_style_id))
    app.state.walking_wake.set()
    return {"analysis_id": aid, "status": "queued"}


async def run_fashion(job):
    aid = job["id"]
    db.execute("UPDATE analyses SET status='processing' WHERE id=%s", (aid,))
    try:
        photo = outfit(job["image_id"])
        if not photo:
            db.execute("UPDATE analyses SET status='cancelled', completed_at=now() WHERE id=%s", (aid,))
            return
        style = db.execute("SELECT name FROM fashion_styles WHERE id=%s",(job["style_id"],)).fetchone()
        result = await fashion.evaluate(photo["data"],photo["content_type"],
            f"착장의 색상·배색·실루엣과 {style['name']} 스타일의 어울림을 한국어로 요약하고 구체적인 코디를 제안하세요. 옷만 평가하세요.",fashion.Evaluation)
        db.execute("UPDATE analyses SET status='completed', completed_at=now(),summary=%s,result=%s WHERE id=%s",
                   (result.summary,Jsonb(result.model_dump()),aid))
    except Exception as exc:
        code = "gemini_unavailable" if isinstance(exc, HTTPException) else "fashion_failed"
        db.execute("UPDATE analyses SET status='failed', completed_at=now(),error_code=%s WHERE id=%s",(code,aid))


def fashion_row(aid, request):
    row = db.execute("SELECT * FROM analyses WHERE id=%s AND type='fashion'", (aid,)).fetchone()
    if not row:
        raise HTTPException(404)
    access(request, row["experience_id"])
    return row


@app.get("/fashion-analyses/{analysis_id}")
async def fashion_status(analysis_id: str, request: Request):
    row = fashion_row(analysis_id, request)
    return {"analysis_id": analysis_id, "status": row["status"], "error_code": row["error_code"]}


@app.get("/fashion-analyses/{analysis_id}/results")
async def fashion_results(analysis_id: str, request: Request):
    row = fashion_row(analysis_id, request)
    if row["status"] != "completed":
        raise HTTPException(409, "평가 결과가 아직 없습니다.")
    return row["result"]


def walking_owner(aid, request):
    row = db.execute("SELECT * FROM analyses WHERE id=%s AND type='walking'", (aid,)).fetchone()
    if not row:
        raise HTTPException(404)
    access(request, row["experience_id"])
    return row


@app.get("/walking-analyses/{analysis_id}")
async def walking_status(analysis_id: str, request: Request):
    row = walking_owner(analysis_id, request)
    return {"analysis_id": analysis_id, "status": row["status"], "error_code": row["error_code"]}


@app.get("/walking-analyses/{analysis_id}/result")
async def walking_result(analysis_id: str, request: Request):
    row = walking_owner(analysis_id, request)
    if row["status"] != "completed":
        raise HTTPException(409, "분석 결과가 아직 없습니다.")
    return row["result"]


def walking_video(aid, view, request):
    row = walking_owner(aid, request)
    item = db.execute("""SELECT storage_key, size_bytes, content_type FROM media_files
                      WHERE recording_id=%s AND camera_view=%s""", (row["recording_id"], view)).fetchone()
    if not item:
        raise HTTPException(404)
    return item


@app.get("/walking-analyses/{analysis_id}/videos/{camera_view}")
async def replay(analysis_id: str, camera_view: Literal["front", "side"], request: Request):
    walking_video(analysis_id, camera_view, request)
    return {"url": f"/walking-analyses/{analysis_id}/videos/{camera_view}/content"}


@app.get("/walking-analyses/{analysis_id}/videos/{camera_view}/content")
async def replay_content(analysis_id: str, camera_view: Literal["front", "side"], request: Request):
    item = walking_video(analysis_id, camera_view, request)
    oid = int(item["storage_key"].split(":")[1])
    size = item["size_bytes"]
    start, end = 0, size - 1
    headers = {"Accept-Ranges": "bytes", "Cache-Control": "private, no-store"}
    requested = request.headers.get("range")
    if requested:
        match = re.fullmatch(r"bytes=([0-9]{0,18})-([0-9]{0,18})", requested)
        if not match or not any(match.groups()):
            raise HTTPException(416, headers={"Content-Range": f"bytes */{size}"})
        first, last = match.groups()
        if first:
            start = int(first)
            if last:
                end = min(end, int(last))
        else:
            start = max(0, size - int(last))
        if start > end:
            raise HTTPException(416, headers={"Content-Range": f"bytes */{size}"})
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    headers["Content-Length"] = str(end - start + 1)

    async def chunks():
        for offset in range(start, end + 1, 256 * 1024):
            length = min(256 * 1024, end - offset + 1)
            yield db.execute("SELECT lo_get(%s::oid,%s,%s) AS data", (oid, offset, length)).fetchone()["data"]

    return StreamingResponse(chunks(), status_code=206 if requested else 200,
                             media_type=item["content_type"], headers=headers)


@app.get("/walking-analyses/{analysis_id}/timeline")
async def timeline(analysis_id: str, request: Request, camera_view: Literal["front", "side"] = "front",
                   start_ms: int | None = None, end_ms: int | None = None):
    walking_owner(analysis_id, request)
    if (start_ms or 0) < 0 or (end_ms is not None and end_ms < (start_ms or 0)):
        raise HTTPException(422, "조회 시간 범위를 확인해 주세요.")
    row = db.execute("SELECT frames, series FROM analysis_timelines WHERE analysis_id=%s AND camera_view=%s",
                     (analysis_id, camera_view)).fetchone()
    if not row:
        raise HTTPException(404)
    frames = [f for f in row["frames"] if f["time_ms"] >= (start_ms or 0)
              and (end_ms is None or f["time_ms"] <= end_ms)]
    series = [s for s in row["series"] or [] if s["time_ms"] >= (start_ms or 0) and (end_ms is None or s["time_ms"] <= end_ms)]
    return {"frames": frames, "series": series, "connections": [(str(a), str(b)) for a, b in BODY_CONNECTIONS]}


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
    await ws.accept(subprotocol=DEVICE_PROTOCOL if DEVICE_PROTOCOL in ws.scope.get("subprotocols", []) else None)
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
