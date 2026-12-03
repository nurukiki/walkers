"""CPU-only, single-person inference for time-aligned video overlays."""
import logging
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .contact import contacts
from .gait import measure

MODEL = Path(__file__).with_name("models") / "pose_landmarker_lite.task"
BODY_CONNECTIONS = [
    (11, 12), (11, 13), (13, 15), (15, 17), (15, 19), (17, 19), (15, 21),
    (12, 14), (14, 16), (16, 18), (16, 20), (18, 20), (16, 22),
    (11, 23), (12, 24), (23, 24), (23, 25), (25, 27), (27, 29),
    (29, 31), (27, 31), (24, 26), (26, 28), (28, 30), (30, 32), (28, 32),
]


def infer_video(path, windows=None):
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    options = vision.PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL)),
        running_mode=vision.RunningMode.VIDEO, num_poses=1, output_segmentation_masks=False,
    )
    frames = []
    index = 0
    video = cv2.VideoCapture(path)
    try:
        with vision.PoseLandmarker.create_from_options(options) as model:
            last = -100
            fps = video.get(cv2.CAP_PROP_FPS)
            while video.grab():
                pts = video.get(cv2.CAP_PROP_POS_MSEC)
                if not math.isfinite(pts) or (pts <= 0 and video.get(cv2.CAP_PROP_POS_FRAMES) > 1):
                    if not 0 < fps <= 240:
                        raise ValueError("invalid_video_timing")
                    pts = (video.get(cv2.CAP_PROP_POS_FRAMES) - 1) * 1000 / fps
                ms = round(pts)
                if ms > 180_000:
                    raise ValueError("video_too_long")
                if windows is not None:
                    while index < len(windows) and ms > windows[index][1]:
                        index += 1
                    if index == len(windows):
                        break
                    if ms < windows[index][0] or ms <= last:
                        continue
                elif ms - last < 90:
                    continue
                ok, image = video.retrieve()
                if not ok:
                    raise ValueError("video_decode_failed")
                h, w = image.shape[:2]
                if max(w, h) > 640:
                    scale = 640 / max(w, h)
                    image = cv2.resize(image, (max(1, round(w * scale)), max(1, round(h * scale))))
                rgb = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
                poses = model.detect_for_video(rgb, ms).pose_landmarks
                joints = {}
                if poses:
                    for i, point in enumerate(poses[0][11:33], 11):
                        if point.visibility >= 0.5 and 0 <= point.x <= 1 and 0 <= point.y <= 1:
                            joints[str(i)] = {"x": round(point.x, 4), "y": round(point.y, 4)}
                frames.append({"time_ms": ms, "joints": joints})
                last = ms
    finally:
        video.release()
    if not frames:
        raise ValueError("video_decode_failed")
    return frames, w / h


def run_job(aid, rid):
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, row_factory=dict_row) as conn:
        conn.execute("UPDATE analyses SET status='processing' WHERE id=%s", (aid,))
        try:
            media = conn.execute("""
                SELECT camera_view, storage_key, size_bytes FROM media_files
                WHERE recording_id=%s AND kind='video' ORDER BY camera_view
            """, (rid,)).fetchall()
            with conn.transaction():
                metrics = []
                detected = 0
                for item in media:
                    oid = int(item["storage_key"].split(":")[1])
                    with NamedTemporaryFile() as source:
                        for offset in range(0, item["size_bytes"], 1 << 20):
                            block = conn.execute("SELECT lo_get(%s::oid,%s,%s) AS data",
                                                 (oid, offset, 1 << 20)).fetchone()
                            source.write(block["data"])
                        source.flush()
                        frames, aspect = infer_video(source.name)
                        if item["camera_view"] == "side":
                            windows = [(t-250,t+200) for t, _ in contacts(frames)]
                            if windows:
                                fine, _ = infer_video(source.name, windows)
                                merged = {f["time_ms"]: f for f in frames}
                                merged.update((f["time_ms"], f) for f in fine)
                                frames = [merged[t] for t in sorted(merged)]
                    view = item["camera_view"]
                    series, gait_metrics = measure(frames, aspect, view)
                    metrics.extend(gait_metrics)
                    conn.execute("INSERT INTO analysis_timelines (analysis_id,camera_view,frames,series) VALUES (%s,%s,%s,%s)",
                                 (aid, view, Jsonb(frames), Jsonb(series)))
                    count = sum(bool(frame["joints"]) for frame in frames)
                    detected += count
                    label = "정면" if view == "front" else "측면"
                    metrics.append({"label": f"{label} 신체 좌표 검출률", "value": f"{count / len(frames):.0%}"})
                if not detected:
                    raise ValueError("no_body_detected")
                summary = "촬영 영상에서 추출한 신체 관절선을 재생 시점에 맞춰 표시합니다."
                conn.execute("""UPDATE analyses SET status='completed', completed_at=now(), summary=%s,
                             result=%s WHERE id=%s""", (summary, Jsonb({"summary": summary, "metrics": metrics}), aid))
        except Exception as exc:
            logging.exception("Walking analysis failed")
            known = {"video_decode_failed", "video_too_long", "invalid_video_timing", "no_body_detected"}
            code = str(exc) if str(exc) in known else "inference_failed"
            conn.execute("UPDATE analyses SET status='failed', completed_at=now(), error_code=%s WHERE id=%s",
                         (code, aid))
