"""Interactive 10 s loop from a standalone USD. No full cell, PLC or CAD required."""
from pathlib import Path
from time import perf_counter
import sys
import tkinter as tk
from PIL import ImageTk, ImageChops, Image
from rtx import Engine

HERE = Path(__file__).resolve().parent

class Preview:
    def __init__(self, win, engine):
        self.win = win
        self.engine = engine
        win.title("ShapeRelay   /   IRB 1600 wrist study")
        win.configure(bg="#10171e")
        self.picture = tk.Label(win, bg="#10171e")
        self.picture.pack(fill="both", expand=True)
        self.playing = True
        self.time = 0.0
        self.start = perf_counter()
        self.reset()
        self.toggle = tk.Button(win, text="Pause", bg="#55e2c6", fg="#10171e",
                                width=11, relief="flat", command=self.pause)
        self.toggle.pack(side="left", padx=18, pady=12)
        tk.Label(win, text="Drag to orbit     ·     Wheel to zoom     ·     Space to pause     ·     R to reset view",
                 bg="#10171e", fg="#c4d1de").pack(side="left", padx=10)
        win.bind("<space>", self.pause)
        win.bind("r", self.reset)
        self.picture.bind("<ButtonPress-1>", self.press)
        self.picture.bind("<B1-Motion>", self.orbit)
        self.picture.bind("<MouseWheel>", self.zoom)
        self.tick()

    def reset(self, event=None):
        self.az, self.el, self.distance = -23, 31, 1.49
        self.dirty = True

    def press(self, e):
        self.anchor = e.x, e.y, self.az, self.el

    def orbit(self, e):
        x, y, a, b = self.anchor
        self.az = a - (e.x - x) * .3
        self.el = max(-85, min(85, b + (e.y - y) * .3))
        self.dirty = True

    def zoom(self, e):
        self.distance = min(4, max(.19, self.distance * .87 ** (e.delta / 120)))
        self.dirty = True

    def pause(self, event=None):
        self.playing = not self.playing
        self.toggle.configure(text="Pause" if self.playing else "Play")
        self.start = perf_counter()

    def tick(self):
        now = perf_counter()
        if self.playing:
            self.time = (self.time + now - self.start) % 10
        self.start = now
        if self.playing or self.dirty:
            img = self.engine.frame(self.time, self.az, self.el, self.distance, 2, (.326, 0, 0))
            img.thumbnail((min(1152, self.win.winfo_screenwidth()-70),
                           min(690, self.win.winfo_screenheight()-155)), Image.Resampling.BILINEAR)
            self.image = ImageTk.PhotoImage(img)
            self.picture.configure(image=self.image)
            self.dirty = False
        self.win.after(max(2, round(33 - (perf_counter() - now)*1000)), self.tick)

if __name__ == "__main__":
    engine = Engine(scene_path=HERE / "service/Wrist.usd", keys=[])
    try:
        if "--test" in sys.argv:
            shots = [engine.frame(t, -23, 31, 1.49, 12, (.326, 0, 0)) for t in (0, 2)]
            assert ImageChops.difference(*shots).getbbox()
            shots[1].save(HERE.parents[1] / "docs/wrist.png")
            print("PASS standalone wrist")
        else:
            root = tk.Tk()
            preview = Preview(root, engine)
            root.mainloop()
    finally:
        engine.close()
