"""Image-plane walking measurements; lengths are relative to torso length."""
from math import atan2, degrees, hypot
from statistics import median, pstdev


from .contact import score_contacts

def measure(frames, aspect, view):
    samples = []
    for frame in frames:
        t = frame["time_ms"]
        p = {int(k): (v["x"] * aspect, v["y"]) for k, v in frame["joints"].items()}
        values = {"time_ms": t}
        for hip, knee, ankle, label in [(23,25,27,"left_knee_deg"), (24,26,28,"right_knee_deg")]:
            if all(i in p for i in (hip,knee,ankle)):
                ax, ay = (p[hip][i]-p[knee][i] for i in (0,1))
                bx, by = (p[ankle][i]-p[knee][i] for i in (0,1))
                if hypot(ax,ay)*hypot(bx,by) > 1e-6:
                    values[label] = round(degrees(atan2(abs(ax*by-ay*bx), ax*bx+ay*by)),1)
        trunks = [(p[h][0]-p[s][0], p[h][1]-p[s][1]) for s,h in [(11,23),(12,24)] if s in p and h in p]
        if trunks:
            dx,dy = map(median,zip(*trunks))
            length = hypot(dx,dy)
            if length > 0.03:
                values["trunk_deg"] = round(degrees(atan2(dx,dy)),1)
        samples.append(values)
    metrics = [score_contacts(frames, samples, aspect)] if view == "side" else []
    for key,label,unit,fn in [
        ("left_knee_deg","왼쪽 무릎 각도","°",median), ("right_knee_deg","오른쪽 무릎 각도","°",median),
        ("trunk_deg","상체 기울기 변동","°",pstdev), ("step_length_ratio","추정 보폭 / 몸통 길이","배",median),
        ("step_interval_ms","추정 걸음 간격","초",lambda x: median(x)/1000)]:
        vals = [s[key] for s in samples if key in s]
        if key in ("step_interval_ms","step_length_ratio") and view!="side":
            continue
        valid = len(vals)>=3
        feedback = "관절이 잘 보이는 연속 걸음을 더 촬영해 주세요."
        if valid:
            if key=="step_interval_ms":
                feedback = f"걸음 간격의 표준편차는 {pstdev(vals)/1000:.2f}초예요. 영상에서 빠르기가 바뀐 구간을 확인해 보세요."
            elif key=="trunk_deg":
                feedback = f"상체 기울기는 {min(vals):.1f}°에서 {max(vals):.1f}° 사이였어요. 상체가 움직인 구간을 확인해 보세요."
            elif key=="step_length_ratio":
                feedback = f"접지 시점 중 최대 간격은 몸통 길이의 {max(vals):.2f}배였어요. 좌우 걸음의 크기를 비교해 보세요."
            else:
                feedback = f"가장 굽혀졌을 때의 영상상 각도는 {min(vals):.1f}°예요."
        metrics.append({"label": ("정면 " if view=="front" else "측면 ")+label,
                        "value": f"{fn(vals):.2f}{unit}" if valid else "측정 자료 부족", "feedback":feedback})
    return samples,metrics
