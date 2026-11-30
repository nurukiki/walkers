import hashlib
import hmac
import os
from pathlib import Path


def credential_hash(value: str) -> str:
    return hmac.new(os.environ["SESSION_SECRET"].encode(), value.encode(), hashlib.sha256).hexdigest()


def initialize(db):
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(60258310)")
        legacy = db.execute("""
            SELECT EXISTS (
                SELECT 1 FROM pg_attribute
                WHERE attrelid = to_regclass('experiences') AND attname = 'experience_id' AND NOT attisdropped
            ) AS present
        """).fetchone()["present"]
        if legacy:
            db.execute("""
                CREATE SCHEMA walkers_legacy;
                ALTER TABLE experiences SET SCHEMA walkers_legacy;
                ALTER TABLE recordings SET SCHEMA walkers_legacy;
                ALTER TABLE media SET SCHEMA walkers_legacy;
            """)
        db.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
        if legacy:
            migrate_legacy(db)


def migrate_legacy(db):
    # Keep Google subjects as user IDs so existing signed sessions remain valid.
    db.execute("""
        INSERT INTO users (id, google_sub)
        SELECT DISTINCT owner, owner FROM walkers_legacy.experiences;
        INSERT INTO experiences (id, owner_id, status, ended_at, result_saved_at)
        SELECT experience_id, owner, status, CASE WHEN status = 'ended' THEN now() END,
               CASE WHEN saved <> 0 THEN now() END
        FROM walkers_legacy.experiences;
        INSERT INTO devices (id, experience_id, role, status, disconnected_at)
        SELECT experience_id, experience_id, 'front',
               CASE WHEN status = 'active' THEN 'connected' ELSE 'disconnected' END,
               CASE WHEN status = 'ended' THEN now() END
        FROM walkers_legacy.experiences;
        INSERT INTO recordings (id, experience_id, status, stopped_at)
        SELECT id, experience, CASE WHEN stopped = 0 THEN 'recording' ELSE 'stopped' END,
               CASE WHEN stopped <> 0 THEN now() END FROM walkers_legacy.recordings;
        INSERT INTO media_files (id, experience_id, recording_id, kind, camera_view,
                                 storage_key, content_type, size_bytes)
        SELECT m.id, COALESCE(r.experience, m.parent), r.id,
               CASE WHEN m.kind = 'image' THEN 'image' ELSE 'video' END,
               CASE WHEN m.kind <> 'image' THEN m.kind END,
               'pglo:' || lo_from_bytea(0, m.body)::text, m.mime, octet_length(m.body)
        FROM walkers_legacy.media m
        LEFT JOIN walkers_legacy.recordings r ON m.kind <> 'image' AND m.parent = r.id;
    """)
    for row in db.execute("""
        SELECT experience_id, pairing_code, device FROM walkers_legacy.experiences WHERE status = 'active'
    """):
        if row["pairing_code"]:
            db.execute("UPDATE experiences SET pairing_code_hash=%s WHERE id=%s",
                       (credential_hash(row["pairing_code"]), row["experience_id"]))
        if row["device"]:
            db.execute("""
                INSERT INTO devices (id, experience_id, role, token_hash) VALUES (%s, %s, 'side', %s)
            """, (row["device"], row["experience_id"], credential_hash(row["device"])))
