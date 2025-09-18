import tkinter as tk
from tkinter import ttk, messagebox
import time
import threading
import math
import sys

# Optional features
try:
    import pyttsx3
    TTS_AVAILABLE = True
except Exception:
    TTS_AVAILABLE = False

try:
    import numpy as np
    import simpleaudio as sa
    AUDIO_AVAILABLE = True
except Exception:
    AUDIO_AVAILABLE = False

# Utility: thread-safe call to Tkinter mainloop
def after_safe(root, delay_ms, func, *args, **kwargs):
    root.after(delay_ms, lambda: func(*args, **kwargs))

# Audio helpers (optional)
def make_tone(frequency=440.0, duration=0.25, volume=0.2, sample_rate=44100):
    """Return numpy array of a sine tone."""
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    wave = np.sin(frequency * t * 2 * math.pi)
    audio = wave * (32767 * volume)
    return audio.astype(np.int16)

def play_tone(frequency=440.0, duration=0.25):
    if not AUDIO_AVAILABLE:
        return
    audio = make_tone(frequency, duration)
    try:
        play_obj = sa.play_buffer(audio, 1, 2, 44100)
        # don't block; let it play
    except Exception:
        pass

def soft_chime(kind="ping"):
    if not AUDIO_AVAILABLE:
        return
    if kind == "inhale":
        play_tone(440.0, 0.18)
    elif kind == "exhale":
        play_tone(330.0, 0.20)
    elif kind == "wake":
        # small ascending chord
        play_tone(523.25, 0.12)
        time.sleep(0.12)
        play_tone(659.25, 0.12)
    else:
        play_tone(392.0, 0.18)

# TTS helper (optional)
class TTS:
    def __init__(self):
        if TTS_AVAILABLE:
            try:
                self.engine = pyttsx3.init()
                # reduce speaking rate for calmness
                rate = self.engine.getProperty('rate')
                self.engine.setProperty('rate', max(120, rate - 40))
            except Exception:
                self.engine = None
        else:
            self.engine = None

    def say(self, text):
        if not self.engine:
            return
        def _speak():
            try:
                self.engine.say(text)
                self.engine.runAndWait()
            except Exception:
                pass
        threading.Thread(target=_speak, daemon=True).start()

tts = TTS()

# Guided texts
MICRO_MEDITATION = [
    "Close your eyes if comfortable. If not, soften your gaze.",
    "Bring attention to your breathing — no need to change it yet.",
    "Notice the rise and fall of your chest and abdomen.",
    "If your mind wanders, gently bring it back to the breathing.",
    "Now imagine a warm, gentle light softening the muscles in your forehead.",
    "Rest here for a few breaths. You are safe. You are allowed rest."
]

STRETCHES = [
    "Neck tilt: slowly tilt your head toward your right shoulder and hold 10s, then left.",
    "Shoulder rolls: lift shoulders to ears and roll back slowly 5 times.",
    "Hand stretch: extend arm, pull fingers gently back, hold 10s, switch."
]

# Main app
class SicknessCompanion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sickness Companion — Gentle Entrainment")
        self.geometry("760x460")
        self.minsize(640, 420)
        self.configure(bg="#f6f7f9")
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        # State
        self.breathing_running = False
        self.breath_cycle = {"inhale": 4, "hold": 2, "exhale": 6}  # default gentle 4-2-6
        self.dim_mode = False
        self.hydrate_interval_minutes = 30
        self.nap_timer_thread = None

        # Layout
        self.create_widgets()
        self.center_window()

    def create_widgets(self):
        left = ttk.Frame(self)
        left.pack(side="left", fill="both", expand=True, padx=12, pady=12)

        right = ttk.Frame(self, width=260)
        right.pack(side="right", fill="y", padx=12, pady=12)
        right.pack_propagate(False)

        # Canvas for animated breathing circle
        self.canvas = tk.Canvas(left, bg="#ffffff", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=8, pady=8)
        # draw circle
        self.canvas.update_idletasks()
        w, h = 400, 400
        self.circle_center = (350, 200)
        self.base_radius = 60
        self.circle = self.canvas.create_oval(0, 0, 0, 0, fill="#9dd6ff", outline="")
        self.canvas_text = self.canvas.create_text(10, 10, anchor="nw", text="Press ▶ to start\nBreathing: 4-2-6", font=("Helvetica", 14), fill="#333")

        # Controls on right
        ttk.Label(right, text="Breathing Coach", font=("Helvetica", 14, "bold")).pack(anchor="n", pady=(6,2))
        controls = ttk.Frame(right)
        controls.pack(fill="x", pady=6)

        self.play_icon = tk.StringVar(value="▶ Start")
        self.btn_start = ttk.Button(controls, textvariable=self.play_icon, command=self.toggle_breathing)
        self.btn_start.pack(fill="x", pady=4)

        # Breath timing sliders
        ttk.Label(right, text="Inhale (s)").pack(anchor="w", pady=(8,0))
        self.inhale_var = tk.IntVar(value=self.breath_cycle["inhale"])
        ttk.Scale(right, from_=2, to=8, variable=self.inhale_var, orient="horizontal").pack(fill="x")

        ttk.Label(right, text="Hold (s)").pack(anchor="w", pady=(6,0))
        self.hold_var = tk.IntVar(value=self.breath_cycle["hold"])
        ttk.Scale(right, from_=0, to=6, variable=self.hold_var, orient="horizontal").pack(fill="x")

        ttk.Label(right, text="Exhale (s)").pack(anchor="w", pady=(6,0))
        self.exhale_var = tk.IntVar(value=self.breath_cycle["exhale"])
        ttk.Scale(right, from_=4, to=12, variable=self.exhale_var, orient="horizontal").pack(fill="x")

        # Meditation
        ttk.Separator(right).pack(fill="x", pady=8)
        ttk.Label(right, text="Micro-meditation", font=("Helvetica", 12, "bold")).pack(anchor="w")
        ttk.Button(right, text="Play 1-minute script", command=self.start_micro_meditation).pack(fill="x", pady=4)

        # Hydration
        ttk.Separator(right).pack(fill="x", pady=8)
        ttk.Label(right, text="Hydration", font=("Helvetica", 12, "bold")).pack(anchor="w")
        ttk.Button(right, text="Remind me every 30 min", command=self.start_hydration_reminder).pack(fill="x", pady=4)
        ttk.Button(right, text="I drank water ✓", command=self.ack_hydrated).pack(fill="x")

        # Nap timer
        ttk.Separator(right).pack(fill="x", pady=8)
        ttk.Label(right, text="Nap Timer", font=("Helvetica", 12, "bold")).pack(anchor="w")
        nap_frame = ttk.Frame(right)
        nap_frame.pack(fill="x")
        self.nap_minutes = tk.IntVar(value=20)
        ttk.Spinbox(nap_frame, from_=5, to=120, textvariable=self.nap_minutes, width=6).pack(side="left", padx=(0,6))
        ttk.Button(nap_frame, text="Start Nap", command=self.start_nap_timer).pack(side="left")

        # Dim mode & stretches
        ttk.Separator(right).pack(fill="x", pady=8)
        ttk.Button(right, text="Toggle Dim Mode", command=self.toggle_dim).pack(fill="x", pady=4)
        ttk.Button(right, text="Stretch prompts", command=self.show_stretches).pack(fill="x", pady=4)

        # Footer notes
        footer = ttk.Frame(right)
        footer.pack(side="bottom", fill="x", pady=6)
        ttk.Label(footer, text="Tips: keep lights low • hydrate • avoid screens if light hurts", wraplength=220, foreground="#333").pack()

        # Bind resize to reposition circle
        self.bind("<Configure>", lambda e: self.on_resize())

        # Initialize circle update loop
        self.circle_phase = 0.0
        self.update_circle_static()

    def center_window(self):
        self.update_idletasks()
        win = self.winfo_width()
        hin = self.winfo_height()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - win) // 2
        y = (sh - hin) // 2
        self.geometry(f"+{x}+{y}")

    def on_resize(self):
        # reposition circle center to center of left canvas area
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        self.circle_center = (w // 2, h // 2)
        self.update_circle_static()

    def update_circle_static(self):
        cx, cy = self.circle_center
        r = self.base_radius
        self.canvas.coords(self.circle, cx - r, cy - r, cx + r, cy + r)
        self.canvas.itemconfig(self.canvas_text, text=f"Press ▶ to start\nBreathing: {self.inhale_var.get()}-{self.hold_var.get()}-{self.exhale_var.get()}")

    def toggle_breathing(self):
        if self.breathing_running:
            self.stop_breathing()
        else:
            self.start_breathing()

    def start_breathing(self):
        # update settings
        self.breath_cycle["inhale"] = int(self.inhale_var.get())
        self.breath_cycle["hold"] = int(self.hold_var.get())
        self.breath_cycle["exhale"] = int(self.exhale_var.get())
        self.breathing_running = True
        self.play_icon.set("⏸ Pause")
        threading.Thread(target=self.breathing_loop, daemon=True).start()

    def stop_breathing(self):
        self.breathing_running = False
        self.play_icon.set("▶ Start")
        # reset circle
        self.base_radius = 60
        after_safe(self, 10, self.update_circle_static)

    def breathing_loop(self):
        """Runs in background thread to animate circle and optional audio/tts prompts."""
        # Local copies for stability
        inhale = self.breath_cycle["inhale"]
        hold = self.breath_cycle["hold"]
        exhale = self.breath_cycle["exhale"]

        while self.breathing_running:
            # Inhale: expand
            self.set_canvas_note("Inhale — gently")
            t0 = time.time()
            duration = inhale
            while time.time() - t0 < duration and self.breathing_running:
                frac = (time.time() - t0) / duration
                # scale radius from base to base*2
                radius = self.base_radius + (self.base_radius * 1.4) * frac
                after_safe(self, 0, self.draw_circle_radius, radius)
                time.sleep(0.03)
            soft_chime("inhale")
            if TTS_AVAILABLE:
                tts.say("Inhale")

            # Hold
            if hold > 0:
                self.set_canvas_note("Hold — steady")
                t0 = time.time()
                duration = hold
                while time.time() - t0 < duration and self.breathing_running:
                    # subtle pulse
                    radius = self.base_radius * 2.4 + math.sin((time.time()-t0)*2)*2
                    after_safe(self, 0, self.draw_circle_radius, radius)
                    time.sleep(0.05)
                if TTS_AVAILABLE:
                    tts.say("Hold")

            # Exhale: contract
            self.set_canvas_note("Exhale — slow")
            t0 = time.time()
            duration = exhale
            while time.time() - t0 < duration and self.breathing_running:
                frac = (time.time() - t0) / duration
                radius = self.base_radius * 2.4 - (self.base_radius * 1.4) * frac
                after_safe(self, 0, self.draw_circle_radius, radius)
                time.sleep(0.03)
            soft_chime("exhale")
            if TTS_AVAILABLE:
                tts.say("Exhale")

        # ensure UI shows stopped
        after_safe(self, 0, self.update_circle_static)

    def draw_circle_radius(self, radius):
        cx, cy = self.circle_center
        self.canvas.coords(self.circle, cx - radius, cy - radius, cx + radius, cy + radius)

    def set_canvas_note(self, text):
        after_safe(self, 0, lambda: self.canvas.itemconfig(self.canvas_text, text=text))

    def start_micro_meditation(self):
        # Play through short script with optional TTS and slow pacing. Non-blocking.
        def _run():
            for line in MICRO_MEDITATION:
                if not self.winfo_exists():
                    return
                after_safe(self, 0, lambda t=line: self.canvas.itemconfig(self.canvas_text, text=t))
                if TTS_AVAILABLE:
                    tts.say(line)
                time.sleep(4)
            after_safe(self, 0, lambda: self.canvas.itemconfig(self.canvas_text, text="You can rest here a while."))
        threading.Thread(target=_run, daemon=True).start()

    def start_hydration_reminder(self):
        # Ask user to confirm interval and start thread
        try:
            interval = int(self.hydrate_interval_minutes)
        except Exception:
            interval = 30
        messagebox.showinfo("Hydration", f"I'll remind you every {interval} minutes. Press 'I drank water' after you drink.")
        def _loop():
            while True:
                time.sleep(interval * 60)
                if not self.winfo_exists():
                    return
                after_safe(self, 0, lambda: messagebox.showinfo("Hydration Reminder", "Time to drink a little water — small sips."))
                soft_chime("ping")
        threading.Thread(target=_loop, daemon=True).start()

    def ack_hydrated(self):
        # Quick pleasant confirmation
        if TTS_AVAILABLE:
            tts.say("Good. Small sips help.")
        messagebox.showinfo("Thanks", "Good — small sips are helpful. Rest.")

    def start_nap_timer(self):
        minutes = int(self.nap_minutes.get())
        if minutes <= 0:
            messagebox.showerror("Nap Timer", "Please choose a positive number of minutes.")
            return
        if self.nap_timer_thread and self.nap_timer_thread.is_alive():
            messagebox.showinfo("Nap Timer", "A nap timer is already running.")
            return
        def _nap():
            after_safe(self, 0, lambda: self.canvas.itemconfig(self.canvas_text, text=f"Nap started: {minutes} minutes"))
            # gently fade the window to a dim overlay if dim_mode is enabled
            time.sleep(minutes * 60)
            # wake
            after_safe(self, 0, lambda: self.canvas.itemconfig(self.canvas_text, text="Nap complete — wake gently."))
            soft_chime("wake")
            if TTS_AVAILABLE:
                tts.say("Your nap is complete. Wake gently.")
            try:
                messagebox.showinfo("Nap Timer", "Nap complete. Wake gently.")
            except Exception:
                pass
        self.nap_timer_thread = threading.Thread(target=_nap, daemon=True)
        self.nap_timer_thread.start()
        messagebox.showinfo("Nap Timer", f"Nap timer set for {minutes} minutes. Rest calmly.")

    def toggle_dim(self):
        self.dim_mode = not self.dim_mode
        if self.dim_mode:
            self.configure(bg="#2b2b2b")
            self.canvas.configure(bg="#1f1f1f")
            self.canvas.itemconfig(self.circle, fill="#3a6a89")
            self.canvas.itemconfig(self.canvas_text, fill="#e9eef5")
        else:
            self.configure(bg="#f6f7f9")
            self.canvas.configure(bg="#ffffff")
            self.canvas.itemconfig(self.circle, fill="#9dd6ff")
            self.canvas.itemconfig(self.canvas_text, fill="#333")
        # small confirmation
        if TTS_AVAILABLE:
            tts.say("Dim mode toggled")

    def show_stretches(self):
        simple = "\n\n".join(STRETCHES)
        messagebox.showinfo("Stretch prompts (mild)", simple)

    def on_close(self):
        if messagebox.askokcancel("Quit", "Stop Sickness Companion?"):
            try:
                self.destroy()
            except Exception:
                pass
            sys.exit(0)

if __name__ == "__main__":
    app = SicknessCompanion()
    app.mainloop()
