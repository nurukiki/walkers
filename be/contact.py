"""Estimate initial contacts in a fixed, level side view."""
from statistics import mean, pstdev


def contacts(frames):
    events = []
    lowest = sorted(max(p["y"] for k,p in frame["joints"].items() if k in ("29","30","31","32"))
                    for frame in frames if any(k in frame["joints"] for k in ("29","30","31","32")))
    if len(lowest) < 5:
        return events
    floor = lowest[int(0.90 * (len(lowest)-1))]
    for foot, heel, toe in (("left", "29", "31"), ("right", "30", "32")):
        heights = []
        for frame in frames:
            joints = frame["joints"]
            heights.append(max(joints[heel]["y"], joints[toe]["y"])
                           if heel in joints and toe in joints else None)
        airborne = False
        first = None
        previous = -1000
        for frame, y in zip(frames, heights):
            t = frame["time_ms"]
            if y is None or t - previous > 180:
                airborne, first = False, None
            previous = t
            if y is None:
                continue
            if y < floor - 0.035:
                airborne, first = True, None
            elif airborne and abs(floor - y) <= 0.012:
                if first is None:
                    first = t
                elif t - first >= 55:
                    events.append((first, foot))
                    airborne, first = False, None
            else:
                first = None
    return sorted(events)


def score_contacts(frames, samples, aspect):
    events = {}
    for time_ms, foot in contacts(frames):
        events[time_ms] = None if time_ms in events else foot
    previous = None
    last_frame = None
    intervals = []
    for frame, sample in zip(frames, samples):
        t, joints = frame["time_ms"], frame["joints"]
        if last_frame is not None and t-last_frame > 180:
            previous = None
        last_frame = t
        if not all(k in joints for k in ("29","30","31","32")):
            previous = None
            continue
        foot = events.get(t)
        if foot is None:
            if t in events:
                previous = None
            continue
        sample["contact_foot"] = foot
        if previous and previous[1] != foot:
            start = previous[0]
            dt = t - start
            if 250 <= dt <= 1500:
                sample.update(step_start_ms=start, step_interval_ms=dt)
                intervals.append(dt)
                hip, shoulder = ("23","11") if foot=="left" else ("24","12")
                if hip in joints and shoulder in joints:
                    dx = (joints[hip]["x"]-joints[shoulder]["x"])*aspect
                    dy = joints[hip]["y"]-joints[shoulder]["y"]
                    length = (dx*dx+dy*dy)**0.5
                    if length > 0.03:
                        sample["step_length_ratio"] = round(abs(joints["29"]["x"]-joints["30"]["x"])*aspect/length, 2)
        previous = (t,foot)
    if len(intervals)<4:
        return {"label":"워킹 점수 · 접지 리듬", "value":"채점 보류", "feedback":"양발이 보이도록 측면에서 여러 걸음을 촬영해 주세요."}
    variation = pstdev(intervals)/mean(intervals)
    return {"label":"워킹 점수 · 접지 리듬", "value":f"{round(100 * max(0, 1-variation))}점",
            "feedback":f"좌우 접지 사이 {len(intervals)}개 구간의 걸음 간격 변동률은 {variation:.0%}예요."}
