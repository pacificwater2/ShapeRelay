"""Plot the six acknowledged moves in a local plc_test.py log. No network or hardware access."""
import argparse
import csv
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SEQUENCE = [3, 2, 4, 3, 1, 4]
HZ = 120

def cycle(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    events = [(i, row["event"]) for i, row in enumerate(rows) if row["event"].startswith("PLC ")]
    expected = [f"PLC {verb} {seq} / {code}" for seq, code in enumerate(SEQUENCE, 1)
                for verb in ("接收", "结束")]
    for i in range(len(events) - len(expected) + 1):
        block = events[i:i + len(expected)]
        if [event for _, event in block] != expected:
            continue
        start, end = block[0][0], block[-1][0]
        data = {int(row["step"]): row for row in rows[start:end + 1]}
        cuts = [int(rows[k]["step"]) for k, _ in block[::2]] + [int(rows[end]["step"])]
        if cuts[-1] - cuts[0] + 1 == len(data):
            return data, cuts
    raise ValueError("No complete six-command sequence. Supply the log from plc_test.py.")

def draw(data, cuts, lang, output):
    zh = lang == "zh"
    def label(cn, en):
        return cn if zh else en
    im = Image.new("RGB", (1860, 900), "#101a28")
    pen = ImageDraw.Draw(im)
    cyan, gold, white, muted = "#56e0c3", "#ffbc63", "#f2f6fc", "#afc0d1"
    def text(x, y, value, size, color=white, anchor="lm", bold=False):
        font = ("msyhbd.ttc" if bold else "msyh.ttc") if zh else ("segoeuib.ttf" if bold else "segoeui.ttf")
        pen.text((x, y), value, fill=color, font=ImageFont.truetype(font, size), anchor=anchor)
    def x(step):
        return 326 + 1464 * (step - cuts[0]) / (cuts[-1] - cuts[0])
    text(56, 68, label("虚拟 PLC  ·  工件往返", "Virtual PLC  ·  Pick-and-place cycle"), 46, bold=True)
    text(1790, 68, "A   →   B   →   A", 40, cyan, "rm", True)
    phases = label(["A 抓取", "移到 B", "B 放下", "B 抓取", "移到 A", "A 放下"],
                   ["Pick at A", "Move to B", "Place at B", "Pick at B", "Move to A", "Place at A"])
    for a, b, name in zip(cuts, cuts[1:], phases):
        pen.rectangle((x(a)+2, 125, x(b)-2, 194), fill="#22374a")
        text((x(a)+x(b))/2, 158, name, 29, white, "mm", True)
    for step in cuts:
        pen.line((x(step), 202, x(step), 789), fill="#36475c", width=2)
    def track(top, height, title, unit, field, low, high, color):
        text(56, top+height/2-23, title, 30, white, "lm", True)
        text(56, top+height/2+23, unit, 25, muted)
        for y, n in ((top, high), (top+height, low)):
            text(303, y, str(n), 23, muted, "rm")
            pen.line((326, y, 1790, y), fill="#36475c", width=2)
        points = []
        for step, row in data.items():
            v = float(row[field])
            if not low <= v <= high:
                raise ValueError(f"{field} outside chart range. Check model parameters.")
            points.append((x(step), top + height * (high-v) / (high-low)))
        pen.line(points, fill=color, width=6, joint="curve")
    track(232, 145, label("夹爪开度", "Jaw gap"), "mm", "gap_mm", 132, 228, cyan)
    text(56, 473, label("夹持反馈", "Grip state"), 30, white, "lm", True)
    pen.rectangle((326, 443, 1790, 502), fill="#26384b")
    start = None
    for step, row in data.items():
        held = row["held"] == "True"
        if held and start is None:
            start = step
        if not held and start is not None:
            pen.rectangle((x(start), 443, x(step), 502), fill=cyan)
            text((x(start)+x(step))/2, 470, label("已夹持", "Held"), 27, "#0f2930", "mm", True)
            start = None
    track(571, 189, label("J2 力矩", "J2 torque"), label("估算值  N·m", "Estimate  N·m"), "J2_Nm", -400, -150, gold)
    for sec in range(0, int((cuts[-1]-cuts[0])/HZ)+1, 2):
        text(x(cuts[0]+sec*HZ), 804, str(sec), 24, muted, "mm")
    text(1790, 862, label("仿真时间（秒）", "Simulation time (s)"), 26, muted, "rm")
    text(56, 862, "IRB 1600    /    Modbus TCP    /    120 Hz " + label("仿真步频", "simulation"), 25, muted)
    im.save(output / f"cycle-{lang}.png")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="CSV produced by the PLC integration test")
    parser.add_argument("--out", type=Path, default=HERE.parents[1]/"_output")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    data, cuts = cycle(args.log)
    for lang in ("zh", "en"):
        draw(data, cuts, lang, args.out)
