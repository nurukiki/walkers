CREATE TABLE IF NOT EXISTS users (
    id text PRIMARY KEY,
    google_sub text NOT NULL UNIQUE,
    email text,
    name text,
    created_at timestamptz NOT NULL DEFAULT now(),
    last_login_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS experiences (
    id text PRIMARY KEY,
    owner_id text NOT NULL REFERENCES users(id),
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'ended')),
    pairing_code_hash text UNIQUE,
    pairing_expires_at timestamptz NOT NULL DEFAULT now() + interval '15 minutes',
    expires_at timestamptz NOT NULL DEFAULT now() + interval '2 hours',
    created_at timestamptz NOT NULL DEFAULT now(),
    ended_at timestamptz,
    result_saved_at timestamptz
);

CREATE TABLE IF NOT EXISTS devices (
    id text PRIMARY KEY,
    experience_id text NOT NULL REFERENCES experiences(id),
    role text NOT NULL CHECK (role IN ('front', 'side')),
    token_hash text UNIQUE,
    status text NOT NULL DEFAULT 'connected' CHECK (status IN ('connected', 'disconnected')),
    connected_at timestamptz NOT NULL DEFAULT now(),
    last_seen_at timestamptz NOT NULL DEFAULT now(),
    disconnected_at timestamptz,
    CHECK ((token_hash IS NOT NULL) = (role = 'side' AND status = 'connected'))
);
CREATE UNIQUE INDEX IF NOT EXISTS connected_device_role
    ON devices (experience_id, role) WHERE status = 'connected';

CREATE TABLE IF NOT EXISTS recordings (
    id text PRIMARY KEY,
    experience_id text NOT NULL REFERENCES experiences(id),
    status text NOT NULL DEFAULT 'recording' CHECK (status IN ('recording', 'stopped')),
    started_at timestamptz NOT NULL DEFAULT now(),
    stopped_at timestamptz,
    UNIQUE (id, experience_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS recording_in_progress
    ON recordings (experience_id) WHERE status = 'recording';

CREATE TABLE IF NOT EXISTS media_files (
    id text PRIMARY KEY,
    experience_id text NOT NULL REFERENCES experiences(id),
    recording_id text,
    kind text NOT NULL,
    camera_view text,
    storage_key text NOT NULL UNIQUE,
    content_type text,
    size_bytes bigint NOT NULL CHECK (size_bytes >= 0),
    duration_ms bigint,
    fps numeric,
    width integer,
    height integer,
    start_offset_ms bigint,
    quality_status text,
    quality_reason text,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, experience_id, kind),
    FOREIGN KEY (recording_id, experience_id) REFERENCES recordings (id, experience_id),
    CHECK ((kind = 'video' AND recording_id IS NOT NULL AND camera_view IS NOT NULL
            AND camera_view IN ('front', 'side'))
        OR (kind = 'image' AND recording_id IS NULL AND camera_view IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS recording_camera_video
    ON media_files (recording_id, camera_view) WHERE kind = 'video';

CREATE TABLE IF NOT EXISTS fashion_styles (
    id text PRIMARY KEY,
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    is_active boolean NOT NULL DEFAULT true
);
INSERT INTO fashion_styles (id, code, name) VALUES
    ('casual', 'casual', '캐주얼'), ('formal', 'formal', '포멀'), ('sporty', 'sporty', '스포티')
ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS analyses (
    id text PRIMARY KEY,
    experience_id text NOT NULL REFERENCES experiences(id),
    recording_id text,
    image_id text,
    image_kind text GENERATED ALWAYS AS ('image') STORED,
    style_id text REFERENCES fashion_styles(id),
    type text NOT NULL,
    status text NOT NULL,
    summary text,
    result jsonb,
    error_code text,
    requested_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz,
    UNIQUE (id, type),
    FOREIGN KEY (recording_id, experience_id) REFERENCES recordings (id, experience_id),
    FOREIGN KEY (image_id, experience_id, image_kind) REFERENCES media_files (id, experience_id, kind),
    CHECK ((type = 'walking' AND recording_id IS NOT NULL AND image_id IS NULL AND style_id IS NULL)
        OR (type = 'fashion' AND recording_id IS NULL AND image_id IS NOT NULL AND style_id IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS analysis_timelines (
    analysis_id text NOT NULL,
    analysis_type text GENERATED ALWAYS AS ('walking') STORED,
    camera_view text NOT NULL CHECK (camera_view IN ('front', 'side')),
    frames jsonb NOT NULL,
    series jsonb,
    PRIMARY KEY (analysis_id, camera_view),
    FOREIGN KEY (analysis_id, analysis_type) REFERENCES analyses (id, type)
);
