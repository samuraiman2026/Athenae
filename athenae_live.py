#!/usr/bin/env python3
import tkinter as tk
import json
import os
import time
from PIL import Image, ImageTk

COLORS = {
    "bg_dark":         "#0A0A0A",
    "panel_dark":      "#161616",
    "accent_gold":     "#D4AF37",
    "accent_dim":      "#5A4010",   # completed stage
    "text_silver":     "#A0A0A0",
    "text_white":      "#E0E0E0",
    "code_green":      "#50FA7B",
    "border_grey":     "#252525",
    "stage_active_bg": "#1C1800",   # dark gold tint behind active node
    "pulse_bright":    "#50FA7B",
    "pulse_dim":       "#1A5C2A",
}

STAGES = ["Complexity", "Research", "Scope", "Plan", "Build", "QA", "Retro"]

ORCHESTRATORS = {
    "Complexity": {"name": "Aristotle", "role": "The Classifier",   "icon": "🧐", "quote": "Logic is the beginning of wisdom, not the end."},
    "Research":   {"name": "Heraclitus","role": "The Investigator", "icon": "🔍", "quote": "You cannot step into the same river twice."},
    "Scope":      {"name": "Euclid",    "role": "The Surveyor",     "icon": "📐", "quote": "There is no royal road to geometry."},
    "Plan":       {"name": "Plato",     "role": "The Architect",    "icon": "🏛️", "quote": "The beginning is the most important part of the work."},
    "Build":      {"name": "Pythagoras","role": "The Builder",      "icon": "⚙️", "quote": "Number is the ruler of forms and ideas."},
    "QA":         {"name": "Diogenes",  "role": "The Cynic",        "icon": "🪔", "quote": "I am looking for an honest man."},
    "Retro":      {"name": "Epicurus",  "role": "The Evaluator",    "icon": "🍷", "quote": "Not what we have, but what we enjoy, constitutes our abundance."},
}

# How many characters to stream before dumping the rest instantly
_STREAM_LIMIT = 600
_STREAM_CHUNK  = 8    # chars per tick
_STREAM_DELAY  = 12   # ms per tick


class AthenaeLive:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Athenae Live")
        self.root.attributes("-topmost", True)
        self.root.configure(bg=COLORS["bg_dark"])

        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        self.width, self.height = 960, 620
        x = screen_w - self.width - 40
        y = screen_h - self.height - 80
        self.root.geometry(f"{self.width}x{self.height}+{x}+{y}")

        # Runtime state
        self.last_stage    = None
        self.last_output   = ""
        self.session_id    = "—"
        self.session_start = None
        self.state_file    = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".athenae_state.json")

        # Streaming state
        self._stream_job  = None
        self._stream_text = ""
        self._stream_pos  = 0

        # Pulse state
        self._pulse_on = True

        self._build_ui()
        self.update_loop()
        self._pulse_loop()
        self._clock_loop()
        self.root.mainloop()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self):
        main = tk.Frame(self.root, bg=COLORS["bg_dark"])
        main.pack(fill="both", expand=True, padx=2, pady=2)

        self._build_left(main)
        self._build_right(main)

    def _build_left(self, parent):
        left = tk.Frame(parent, bg=COLORS["panel_dark"], width=340,
                        highlightbackground=COLORS["border_grey"], highlightthickness=1)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        img_frame = tk.Frame(left, bg=COLORS["panel_dark"], padx=30, pady=40)
        img_frame.pack(side="top", fill="x")

        self.icon_label = tk.Label(img_frame, bg=COLORS["panel_dark"],
                                   highlightbackground=COLORS["accent_gold"], highlightthickness=0)
        self.icon_label.pack(side="top")

        self.name_label = tk.Label(left, text="", fg=COLORS["accent_gold"],
                                   bg=COLORS["panel_dark"], font=("Optima", 18, "bold"))
        self.name_label.pack(side="top")

        self.role_label = tk.Label(left, text="", fg=COLORS["text_silver"],
                                   bg=COLORS["panel_dark"], font=("Helvetica Neue", 11, "italic"))
        self.role_label.pack(side="top", pady=(4, 20))

        quote_frame = tk.Frame(left, bg=COLORS["panel_dark"], padx=40)
        quote_frame.pack(side="bottom", fill="x", pady=60)

        self.quote_label = tk.Label(quote_frame, text="", fg=COLORS["text_white"],
                                    bg=COLORS["panel_dark"], font=("Baskerville", 13),
                                    wraplength=260, justify="center")
        self.quote_label.pack(side="top")

    def _build_right(self, parent):
        right = tk.Frame(parent, bg=COLORS["bg_dark"])
        right.pack(side="left", fill="both", expand=True)

        # Stage pipeline at top
        self._build_pipeline(right)

        # Thin gold separator
        tk.Frame(right, bg=COLORS["border_grey"], height=1).pack(fill="x", padx=30, pady=(0, 10))

        # Output header
        tk.Label(right, text="AGENT OUTPUT", fg=COLORS["text_silver"],
                 bg=COLORS["bg_dark"], font=("Helvetica Neue", 9, "bold")).pack(anchor="w", padx=30, pady=(0, 6))

        # Footer anchored before code area so expand=True fills the gap between them
        self._build_footer(right)

        # Code / output area
        code_frame = tk.Frame(right, bg=COLORS["bg_dark"])
        code_frame.pack(fill="both", expand=True, padx=(30, 0), pady=(0, 0))

        self.output_text = tk.Text(
            code_frame, fg=COLORS["code_green"], bg=COLORS["bg_dark"],
            font=("Menlo", 11), wrap="word",
            borderwidth=0, highlightthickness=0,
            state="disabled", cursor="arrow",
        )
        scrollbar = tk.Scrollbar(code_frame, orient="vertical", command=self.output_text.yview,
                                 width=8, bg=COLORS["bg_dark"], troughcolor=COLORS["bg_dark"],
                                 bd=0, highlightthickness=0)
        self.output_text.config(yscrollcommand=scrollbar.set)
        self.output_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y", padx=5)

    def _build_pipeline(self, parent):
        frame = tk.Frame(parent, bg=COLORS["bg_dark"])
        frame.pack(fill="x", padx=30, pady=(20, 10))

        self._stage_labels = {}
        for i, stage in enumerate(STAGES):
            lbl = tk.Label(frame, text=stage.upper(),
                           fg=COLORS["border_grey"], bg=COLORS["bg_dark"],
                           font=("Helvetica Neue", 8), padx=6, pady=3)
            lbl.pack(side="left")
            self._stage_labels[stage] = lbl

            if i < len(STAGES) - 1:
                tk.Label(frame, text="→", fg=COLORS["border_grey"],
                         bg=COLORS["bg_dark"], font=("Helvetica Neue", 8)).pack(side="left")

    def _build_footer(self, parent):
        footer = tk.Frame(parent, bg=COLORS["panel_dark"], height=32,
                          highlightbackground=COLORS["border_grey"], highlightthickness=1)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)

        self.session_label = tk.Label(footer, text="SESSION · —",
                                      fg=COLORS["text_silver"], bg=COLORS["panel_dark"],
                                      font=("Menlo", 9))
        self.session_label.pack(side="left", padx=16, pady=6)

        self.elapsed_label = tk.Label(footer, text="ELAPSED  00:00",
                                      fg=COLORS["text_silver"], bg=COLORS["panel_dark"],
                                      font=("Menlo", 9))
        self.elapsed_label.pack(side="right", padx=16, pady=6)

        self.pulse_label = tk.Label(footer, text="● STANDBY",
                                    fg=COLORS["text_silver"], bg=COLORS["panel_dark"],
                                    font=("Menlo", 9, "bold"))
        self.pulse_label.pack(side="left", expand=True)

    # ── Pipeline state ────────────────────────────────────────────────────────

    def _update_pipeline(self, active_stage):
        active_idx = STAGES.index(active_stage) if active_stage in STAGES else -1
        for i, stage in enumerate(STAGES):
            lbl = self._stage_labels[stage]
            if i < active_idx:
                lbl.config(fg=COLORS["accent_dim"], bg=COLORS["bg_dark"],
                           font=("Helvetica Neue", 8))
            elif i == active_idx:
                lbl.config(fg=COLORS["accent_gold"], bg=COLORS["stage_active_bg"],
                           font=("Helvetica Neue", 8, "bold"))
            else:
                lbl.config(fg=COLORS["border_grey"], bg=COLORS["bg_dark"],
                           font=("Helvetica Neue", 8))

    def _reset_pipeline(self):
        for stage in STAGES:
            self._stage_labels[stage].config(fg=COLORS["border_grey"],
                                              bg=COLORS["bg_dark"],
                                              font=("Helvetica Neue", 8))

    # ── Streaming text ────────────────────────────────────────────────────────

    def _stream_output(self, text):
        if self._stream_job:
            self.root.after_cancel(self._stream_job)
            self._stream_job = None

        self._stream_text = text.strip()
        self._stream_pos  = 0

        self.output_text.config(state="normal")
        self.output_text.delete("1.0", tk.END)
        self.output_text.config(state="disabled")

        self._stream_tick()

    def _stream_tick(self):
        if self._stream_pos >= len(self._stream_text):
            self._stream_job = None
            return

        remaining = self._stream_text[self._stream_pos:]

        # Past the live-stream limit — dump the rest instantly
        if self._stream_pos >= _STREAM_LIMIT:
            self.output_text.config(state="normal")
            self.output_text.insert(tk.END, remaining)
            self.output_text.see(tk.END)
            self.output_text.config(state="disabled")
            self._stream_pos = len(self._stream_text)
            return

        chunk = self._stream_text[self._stream_pos:self._stream_pos + _STREAM_CHUNK]
        self.output_text.config(state="normal")
        self.output_text.insert(tk.END, chunk)
        self.output_text.see(tk.END)
        self.output_text.config(state="disabled")
        self._stream_pos += _STREAM_CHUNK

        self._stream_job = self.root.after(_STREAM_DELAY, self._stream_tick)

    # ── Pulse & clock loops ───────────────────────────────────────────────────

    def _pulse_loop(self):
        if self.last_stage:
            self._pulse_on = not self._pulse_on
            color = COLORS["pulse_bright"] if self._pulse_on else COLORS["pulse_dim"]
            self.pulse_label.config(text="● ACTIVE", fg=color)
        else:
            self.pulse_label.config(text="● STANDBY", fg=COLORS["text_silver"])
        self.root.after(700, self._pulse_loop)

    def _clock_loop(self):
        if self.session_start:
            elapsed = int(time.time() - self.session_start)
            m, s = divmod(elapsed, 60)
            self.elapsed_label.config(text=f"ELAPSED  {m:02d}:{s:02d}",
                                      fg=COLORS["text_white"])
        self.root.after(1000, self._clock_loop)

    # ── Main update loop ──────────────────────────────────────────────────────

    def update_loop(self):
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r") as f:
                    data = json.load(f)

                if data.get("active"):
                    stage      = data.get("stage", "")
                    speech     = data.get("speech", "")
                    output     = data.get("output", "")
                    session_id = data.get("session_id", "—")

                    # New session → reset timer
                    if session_id != self.session_id:
                        self.session_id    = session_id
                        self.session_start = time.time()
                        self.session_label.config(
                            text=f"SESSION · {session_id}",
                            fg=COLORS["text_white"]
                        )

                    if stage != self.last_stage:
                        self.show_orchestrator(stage, speech, output)
                    elif output and output != self.last_output:
                        self._stream_output(output)
                        self.last_output = output
                else:
                    if self.last_stage:
                        self.hide()
            except Exception:
                pass

        self.root.after(500, self.update_loop)

    # ── Orchestrator display ──────────────────────────────────────────────────

    def show_orchestrator(self, stage, speech, output=""):
        info = ORCHESTRATORS.get(stage, {
            "name": "Athenae", "role": "The Symposium", "icon": "🏛️", "quote": ""
        })

        self.name_label.config(text=info["name"].upper())
        self.role_label.config(text=info["role"])
        self.quote_label.config(text=f"\"{info['quote']}\"")

        self._update_pipeline(stage)

        # Portrait
        img_path = os.path.join(os.path.dirname(__file__), "assets", f"{info['name']}.png")
        if os.path.exists(img_path):
            try:
                img = Image.open(img_path)
                w = 240
                h = int(img.size[1] * (w / img.size[0]))
                img = img.resize((w, h), Image.Resampling.LANCZOS)
                self.photo = ImageTk.PhotoImage(img)
                self.icon_label.config(image=self.photo, text="")
                self.icon_label.image = self.photo
            except Exception:
                self.icon_label.config(text=info["icon"], fg=COLORS["accent_gold"],
                                       font=("Helvetica", 80), image="")
        else:
            self.icon_label.config(text=info["icon"], fg=COLORS["accent_gold"],
                                   font=("Helvetica", 80), image="")

        initial = output if output else speech
        self._stream_output(initial)
        self.last_output = output
        self.last_stage  = stage
        self.fade_in()

    # ── Window transitions ────────────────────────────────────────────────────

    def fade_in(self):
        self.root.deiconify()
        alpha = self.root.attributes("-alpha")
        if alpha < 1.0:
            self.root.attributes("-alpha", min(alpha + 0.1, 1.0))
            self.root.after(30, self.fade_in)

    def hide(self):
        self.root.withdraw()
        self.root.attributes("-alpha", 0.0)
        self.last_stage    = None
        self.session_start = None
        self.session_id    = "—"
        self.session_label.config(text="SESSION · —", fg=COLORS["text_silver"])
        self.elapsed_label.config(text="ELAPSED  00:00", fg=COLORS["text_silver"])
        self._reset_pipeline()


if __name__ == "__main__":
    AthenaeLive()
