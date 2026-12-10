import unittest

from .contact import score_contacts


def walking_frames():
    frames = []
    for t in range(0, 5000, 25):
        joints = {}
        for offset, heel, toe in [(0,"29","31"),(500,"30","32")]:
            phase = (t-offset)%1000
            for key, delay in [(heel,0),(toe,75)]:
                # Right foot lands toe first, left foot heel first.
                landing = delay if heel=="29" else 75-delay
                joints[key] = {"x":0.5, "y":0.9 if landing<=phase<600 else 0.8}
        frames.append({"time_ms":t, "joints":joints})
    return frames


class ContactTest(unittest.TestCase):
    def test_alternating_initial_contacts(self):
        frames = walking_frames()
        series = [{} for _ in frames]
        score = score_contacts(frames,series,1)
        self.assertEqual(score["value"], "100점")
        for frame,s in zip(frames,series):
            if "step_interval_ms" in s:
                self.assertEqual(s["step_interval_ms"],500)
                self.assertEqual(frame["time_ms"]%500,0)

    def test_no_swing_no_score(self):
        frames = walking_frames()
        for f in frames:
            for p in f["joints"].values():
                p["y"] = 0.9
        self.assertEqual(score_contacts(frames,[{} for _ in frames],1)["value"],"채점 보류")
