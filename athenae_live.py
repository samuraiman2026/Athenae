#!/usr/bin/env python3
import tkinter as tk
import json
import os
import re
import time
import random
from PIL import Image, ImageTk

COLORS = {
    "bg_dark":         "#0A0A0A",
    "panel_dark":      "#161616",
    "accent_gold":     "#D4AF37",
    "accent_dim":      "#5A4010",
    "text_silver":     "#A0A0A0",
    "text_white":      "#E0E0E0",
    "code_green":      "#50FA7B",
    "border_grey":     "#252525",
    "stage_active_bg": "#1C1800",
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

# Each philosopher gets their own accent color throughout the UI
PHILOSOPHER_COLORS = {
    "Complexity": "#D4AF37",   # Aristotle — gold
    "Research":   "#4A9EFF",   # Heraclitus — river blue
    "Scope":      "#00CED1",   # Euclid — geometric teal
    "Plan":       "#A855F7",   # Plato — ideal purple
    "Build":      "#50FA7B",   # Pythagoras — code green
    "QA":         "#FF6B35",   # Diogenes — lantern orange
    "Retro":      "#E85D75",   # Epicurus — wine rose
}

_STREAM_LIMIT  = 600
_STREAM_CHUNK  = 8
_STREAM_DELAY  = 12
_CURSOR        = "█"
_NUM_STARS     = 140
_STAR_PALETTE  = ["#FFFFFF", "#D4EAFF", "#FFE4D4", "#D4FFE4", "#BBBBBB", "#888888", "#555555"]
_GLITCH_SEQ    = ["#1A3A1A", "#50FA7B", "#0F2A0F", "#50FA7B", "#1C381C", "#50FA7B"]


class AthenaeLive:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Athenae Live")
        self.root.attributes("-topmost", True)
        self.root.configure(bg=COLORS["bg_dark"])

        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        self.width, self.height = 980, 660
        x = screen_w - self.width - 40
        y = screen_h - self.height - 80
        self.root.geometry(f"{self.width}x{self.height}+{x}+{y}")

        # Runtime state
        self.last_stage    = None
        self.last_output   = ""
        self.last_duration = 0
        self.session_id    = "—"
        self.session_start = None
        self.state_file    = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".athenae_state.json")

        # Streaming state
        self._stream_job  = None
        self._stream_text = ""
        self._stream_pos  = 0

        # Fade state
        self._fade_job = None

        # Finish-close job (cancelled if a new session starts within 5s)
        self._finish_job = None

        # Cursor state
        self._cursor_job     = None
        self._cursor_visible = False

        # Glitch state
        self._glitch_job = None

        # Starfield state
        self._stars            = []
        self._star_canvas_size = (0, 0)

        # Symposium log state
        self._log_entries = []   # list of card Frame widgets
        self._log_wrap    = 460  # updated on canvas resize

        # Pulse state
        self._pulse_on = True

        self._build_ui()
        self.root.withdraw()
        self.root.attributes("-alpha", 0.0)
        self.update_loop()
        self._pulse_loop()
        self._clock_loop()
        self._star_loop()
        self.root.mainloop()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self):
        main = tk.Frame(self.root, bg=COLORS["bg_dark"])
        main.pack(fill="both", expand=True, padx=2, pady=2)

        self._build_left(main)
        self._build_right(main)

    def _build_left(self, parent):
        left = tk.Frame(parent, bg=COLORS["panel_dark"], width=300,
                        highlightbackground=COLORS["border_grey"], highlightthickness=1)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        img_frame = tk.Frame(left, bg=COLORS["panel_dark"], padx=20, pady=30)
        img_frame.pack(side="top", fill="x")

        # Portrait — highlight border updated per philosopher
        self.icon_label = tk.Label(img_frame, bg=COLORS["panel_dark"],
                                   highlightbackground=COLORS["border_grey"],
                                   highlightthickness=0)
        self.icon_label.pack(side="top")

        self.name_label = tk.Label(left, text="", fg=COLORS["accent_gold"],
                                   bg=COLORS["panel_dark"], font=("Optima", 17, "bold"))
        self.name_label.pack(side="top")

        self.role_label = tk.Label(left, text="", fg=COLORS["text_silver"],
                                   bg=COLORS["panel_dark"], font=("Helvetica Neue", 10, "italic"))
        self.role_label.pack(side="top", pady=(4, 16))

        quote_frame = tk.Frame(left, bg=COLORS["panel_dark"], padx=30)
        quote_frame.pack(side="bottom", fill="x", pady=50)

        self.quote_label = tk.Label(quote_frame, text="", fg=COLORS["text_white"],
                                    bg=COLORS["panel_dark"], font=("Baskerville", 12),
                                    wraplength=230, justify="center")
        self.quote_label.pack(side="top")

    def _build_right(self, parent):
        right = tk.Frame(parent, bg=COLORS["bg_dark"])
        right.pack(side="left", fill="both", expand=True)

        # Starfield canvas — created first so pack widgets render in front
        self.stars_canvas = tk.Canvas(right, bg=COLORS["bg_dark"], highlightthickness=0)
        self.stars_canvas.place(x=0, y=0, relwidth=1.0, relheight=1.0)
        self.stars_canvas.bind("<Configure>", self._on_canvas_configure)

        # Bottom elements anchored first (pack processes bottom-to-top)
        self._build_footer(right)
        self._build_symposium_log(right)

        # Top elements
        self._build_pipeline(right)
        tk.Frame(right, bg=COLORS["border_grey"], height=1).pack(fill="x", padx=30, pady=(0, 0))

        # Active speaker area fills the remaining middle space
        self._build_active_area(right)

    def _build_pipeline(self, parent):
        frame = tk.Frame(parent, bg=COLORS["bg_dark"])
        frame.pack(fill="x", padx=30, pady=(18, 10))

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

    def _build_active_area(self, parent):
        frame = tk.Frame(parent, bg=COLORS["bg_dark"])
        frame.pack(fill="both", expand=True)

        # Dynamic speaker label — updates to philosopher name/role when active
        self.speaker_label = tk.Label(
            frame, text="AGENT OUTPUT",
            fg=COLORS["text_silver"], bg=COLORS["bg_dark"],
            font=("Helvetica Neue", 9, "bold"), anchor="w",
        )
        self.speaker_label.pack(anchor="w", padx=30, pady=(10, 6))

        code_frame = tk.Frame(frame, bg=COLORS["bg_dark"])
        code_frame.pack(fill="both", expand=True, padx=(30, 0))

        self.output_text = tk.Text(
            code_frame, fg=COLORS["code_green"], bg=COLORS["bg_dark"],
            font=("Menlo", 11), wrap="word",
            borderwidth=0, highlightthickness=0,
            state="disabled", cursor="arrow",
        )
        self.output_text.tag_configure("cursor", foreground=COLORS["code_green"])

        scrollbar = tk.Scrollbar(code_frame, orient="vertical", command=self.output_text.yview,
                                 width=6, bg=COLORS["bg_dark"], troughcolor=COLORS["bg_dark"],
                                 bd=0, highlightthickness=0)
        self.output_text.config(yscrollcommand=scrollbar.set)
        self.output_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y", padx=4)

    def _build_symposium_log(self, parent):
        log_section = tk.Frame(parent, bg=COLORS["bg_dark"])
        log_section.pack(fill="x", side="bottom")

        # Separator above log
        tk.Frame(log_section, bg=COLORS["border_grey"], height=1).pack(fill="x", pady=(0, 0))

        hdr_row = tk.Frame(log_section, bg=COLORS["bg_dark"])
        hdr_row.pack(fill="x", padx=30, pady=(6, 4))

        tk.Label(hdr_row, text="SYMPOSIUM LOG",
                 fg=COLORS["text_silver"], bg=COLORS["bg_dark"],
                 font=("Helvetica Neue", 8, "bold")).pack(side="left")

        self.log_count_label = tk.Label(hdr_row, text="",
                                         fg=COLORS["accent_dim"], bg=COLORS["bg_dark"],
                                         font=("Menlo", 8))
        self.log_count_label.pack(side="right")

        # Fixed-height scrollable cards area
        log_outer = tk.Frame(log_section, bg=COLORS["bg_dark"], height=170)
        log_outer.pack(fill="x", padx=30, pady=(0, 8))
        log_outer.pack_propagate(False)

        self.log_canvas = tk.Canvas(log_outer, bg=COLORS["bg_dark"], highlightthickness=0)
        log_sb = tk.Scrollbar(log_outer, orient="vertical", command=self.log_canvas.yview,
                               width=6, bg=COLORS["bg_dark"], troughcolor=COLORS["bg_dark"],
                               bd=0, highlightthickness=0)
        self.log_canvas.config(yscrollcommand=log_sb.set)

        self.log_inner = tk.Frame(self.log_canvas, bg=COLORS["bg_dark"])
        self._log_window = self.log_canvas.create_window(0, 0, anchor="nw", window=self.log_inner)

        self.log_inner.bind("<Configure>", self._on_log_configure)
        self.log_canvas.bind("<Configure>", self._on_log_canvas_configure)

        self.log_canvas.pack(side="left", fill="both", expand=True)
        log_sb.pack(side="right", fill="y")

    def _build_footer(self, parent):
        footer = tk.Frame(parent, bg=COLORS["panel_dark"], height=30,
                          highlightbackground=COLORS["border_grey"], highlightthickness=1)
        footer.pack(fill="x", side="bottom")
        footer.pack_propagate(False)

        self.session_label = tk.Label(footer, text="SESSION · —",
                                      fg=COLORS["text_silver"], bg=COLORS["panel_dark"],
                                      font=("Menlo", 9))
        self.session_label.pack(side="left", padx=14, pady=5)

        self.token_label = tk.Label(footer, text="TOKENS · 0",
                                     fg=COLORS["text_silver"], bg=COLORS["panel_dark"],
                                     font=("Menlo", 9))
        self.token_label.pack(side="left", padx=14, pady=5)

        self.elapsed_label = tk.Label(footer, text="ELAPSED  00:00",
                                      fg=COLORS["text_silver"], bg=COLORS["panel_dark"],
                                      font=("Menlo", 9))
        self.elapsed_label.pack(side="right", padx=14, pady=5)

        self.pulse_label = tk.Label(footer, text="● STANDBY",
                                    fg=COLORS["text_silver"], bg=COLORS["panel_dark"],
                                    font=("Menlo", 9, "bold"))
        self.pulse_label.pack(side="left", expand=True)

    # ── Symposium log ─────────────────────────────────────────────────────────

    def _on_log_configure(self, event):
        self.log_canvas.config(scrollregion=self.log_canvas.bbox("all"))

    def _on_log_canvas_configure(self, event):
        self.log_canvas.itemconfig(self._log_window, width=event.width)
        # Reserve space for accent strip (3px) + content padding (16px) + margin
        self._log_wrap = max(100, event.width - 30)

    def _make_excerpt(self, text, maxlen=110):
        text = text.strip()
        text = re.sub(r'[#*`_]+', '', text)
        text = re.sub(r'\n+', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        if len(text) > maxlen:
            return text[:maxlen] + "…"
        return text

    def _add_log_card(self, stage, output, duration=0):
        info  = ORCHESTRATORS.get(stage, {"name": stage, "role": "", "icon": "●", "quote": ""})
        color = PHILOSOPHER_COLORS.get(stage, COLORS["accent_gold"])
        excerpt = self._make_excerpt(output)

        card = tk.Frame(self.log_inner, bg=COLORS["panel_dark"],
                        highlightbackground=COLORS["border_grey"], highlightthickness=1)
        card.pack(fill="x", pady=(0, 3))

        # Philosopher color accent strip on left edge
        tk.Frame(card, bg=color, width=3).pack(side="left", fill="y")

        content = tk.Frame(card, bg=COLORS["panel_dark"], padx=8, pady=5)
        content.pack(side="left", fill="both", expand=True)

        # Header row: icon + name · role — ✓ DONE (duration)
        hdr = tk.Frame(content, bg=COLORS["panel_dark"])
        hdr.pack(fill="x")

        tk.Label(hdr, text=f"{info['icon']}  {info['name'].upper()}",
                 fg=color, bg=COLORS["panel_dark"],
                 font=("Helvetica Neue", 8, "bold")).pack(side="left")
        
        dur_str = f" · {duration:.1f}s" if duration > 0 else ""
        tk.Label(hdr, text=f"  {info['role']}{dur_str}",
                 fg=COLORS["text_silver"], bg=COLORS["panel_dark"],
                 font=("Helvetica Neue", 8)).pack(side="left")
        
        tk.Label(hdr, text="✓  DONE",
                 fg=COLORS["accent_dim"], bg=COLORS["panel_dark"],
                 font=("Menlo", 7)).pack(side="right")

        if excerpt:
            tk.Label(content, text=f'"{excerpt}"',
                     fg="#585858", bg=COLORS["panel_dark"],
                     font=("Menlo", 9), anchor="w", justify="left",
                     wraplength=self._log_wrap).pack(fill="x", pady=(2, 0))

        self._log_entries.append(card)
        n = len(self._log_entries)
        self.log_count_label.config(text=f"{n} of {len(STAGES)}")

        # Scroll to show newest card
        self.log_inner.update_idletasks()
        self.log_canvas.config(scrollregion=self.log_canvas.bbox("all"))
        self.log_canvas.yview_moveto(1.0)

    def _clear_log(self):
        for card in self._log_entries:
            card.destroy()
        self._log_entries.clear()
        self.log_count_label.config(text="")

    # ── Active speaker header ─────────────────────────────────────────────────

    def _update_active_header(self, stage):
        info  = ORCHESTRATORS.get(stage, {"name": "Athenae", "role": "The Symposium", "icon": "🏛️"})
        color = PHILOSOPHER_COLORS.get(stage, COLORS["accent_gold"])
        self.speaker_label.config(
            text=f"{info['icon']}  {info['name'].upper()}  ·  {info['role'].upper()}",
            fg=color,
        )
        self.icon_label.config(highlightbackground=color, highlightthickness=2)

    # ── Starfield + CRT ───────────────────────────────────────────────────────

    def _on_canvas_configure(self, event):
        w, h = event.width, event.height
        if (w, h) == self._star_canvas_size:
            return
        self._star_canvas_size = (w, h)
        self.stars_canvas.delete("all")
        self._draw_vignette(w, h)
        self._init_stars(w, h)
        self._draw_scanlines(w, h)

    def _draw_vignette(self, w, h):
        for stipple, depth in [("gray75", 28), ("gray50", 60), ("gray25", 95)]:
            self.stars_canvas.create_rectangle(0,       0,       w,       depth,  fill="#000000", outline="", stipple=stipple, tags="vignette")
            self.stars_canvas.create_rectangle(0,       h-depth, w,       h,      fill="#000000", outline="", stipple=stipple, tags="vignette")
            self.stars_canvas.create_rectangle(0,       0,       depth,   h,      fill="#000000", outline="", stipple=stipple, tags="vignette")
            self.stars_canvas.create_rectangle(w-depth, 0,       w,       h,      fill="#000000", outline="", stipple=stipple, tags="vignette")

    def _init_stars(self, w, h):
        self._stars = []
        for _ in range(_NUM_STARS):
            x     = random.uniform(0, w)
            y     = random.uniform(0, h)
            size  = random.choice([1, 1, 1, 2])
            speed = random.uniform(0.08, 0.55)
            color = random.choice(_STAR_PALETTE)
            oid   = self.stars_canvas.create_oval(x, y, x + size, y + size,
                                                   fill=color, outline="", tags="star")
            self._stars.append([oid, x, y, speed, size])

    def _draw_scanlines(self, w, h):
        for y in range(0, h, 4):
            self.stars_canvas.create_line(0, y, w, y,
                                           fill="#000000", stipple="gray25", tags="scanline")

    def _star_loop(self):
        w, h = self._star_canvas_size
        if w and h:
            for s in self._stars:
                oid, x, y, speed, size = s
                y = (y + speed) % h
                s[2] = y
                self.stars_canvas.coords(oid, x, y, x + size, y + size)
        self.root.after(50, self._star_loop)

    # ── Pipeline state ────────────────────────────────────────────────────────

    def _update_pipeline(self, active_stage):
        active_idx = STAGES.index(active_stage) if active_stage in STAGES else -1
        for i, stage in enumerate(STAGES):
            lbl = self._stage_labels[stage]
            color = PHILOSOPHER_COLORS.get(active_stage, COLORS["accent_gold"])
            if i < active_idx:
                lbl.config(fg=COLORS["accent_dim"], bg=COLORS["bg_dark"],
                           font=("Helvetica Neue", 8))
            elif i == active_idx:
                lbl.config(fg=color, bg=COLORS["stage_active_bg"],
                           font=("Helvetica Neue", 8, "bold"))
            else:
                lbl.config(fg=COLORS["border_grey"], bg=COLORS["bg_dark"],
                           font=("Helvetica Neue", 8))

    def _reset_pipeline(self):
        for stage in STAGES:
            self._stage_labels[stage].config(fg=COLORS["border_grey"],
                                              bg=COLORS["bg_dark"],
                                              font=("Helvetica Neue", 8))

    # ── Glitch flash ──────────────────────────────────────────────────────────

    def _glitch_flash(self):
        if self._glitch_job:
            self.root.after_cancel(self._glitch_job)
            self._glitch_job = None

        def _step(i=0):
            if i >= len(_GLITCH_SEQ):
                self._glitch_job = None
                return
            self.output_text.config(fg=_GLITCH_SEQ[i])
            self._glitch_job = self.root.after(55, lambda: _step(i + 1))

        _step()

    # ── Streaming text ────────────────────────────────────────────────────────

    def _cancel_cursor(self):
        if self._cursor_job:
            self.root.after_cancel(self._cursor_job)
            self._cursor_job = None
        self._cursor_visible = False

    def _stream_output(self, text):
        self._cancel_cursor()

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
            self._add_cursor()
            return

        remaining = self._stream_text[self._stream_pos:]

        if self._stream_pos >= _STREAM_LIMIT:
            self.output_text.config(state="normal")
            self.output_text.insert(tk.END, remaining)
            self.output_text.see(tk.END)
            self.output_text.config(state="disabled")
            self._stream_pos = len(self._stream_text)
            self._add_cursor()
            return

        chunk = self._stream_text[self._stream_pos:self._stream_pos + _STREAM_CHUNK]
        self.output_text.config(state="normal")
        self.output_text.insert(tk.END, chunk)
        self.output_text.see(tk.END)
        self.output_text.config(state="disabled")
        self._stream_pos += _STREAM_CHUNK

        self._stream_job = self.root.after(_STREAM_DELAY, self._stream_tick)

    def _add_cursor(self):
        self.output_text.config(state="normal")
        self.output_text.insert(tk.END, _CURSOR, "cursor")
        self.output_text.config(state="disabled")
        self._cursor_visible = True
        self._blink_cursor()

    def _blink_cursor(self):
        if not self._cursor_visible:
            return
        current = self.output_text.tag_cget("cursor", "foreground")
        next_color = COLORS["bg_dark"] if current != COLORS["bg_dark"] else COLORS["code_green"]
        self.output_text.tag_configure("cursor", foreground=next_color)
        self._cursor_job = self.root.after(530, self._blink_cursor)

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
                    duration   = data.get("duration", 0)
                    session_id = data.get("session_id", "—")
                    usage      = data.get("token_usage", {"input": 0, "output": 0})

                    if session_id != self.session_id:
                        self.session_id    = session_id
                        self.session_start = time.time()
                        self.session_label.config(
                            text=f"SESSION · {session_id}",
                            fg=COLORS["text_white"]
                        )

                    # Update tokens: calculate rough cost ($0.075/1M in, $0.30/1M out for Flash)
                    total_tokens = usage["input"] + usage["output"]
                    cost = (usage["input"] * 0.075 / 1_000_000) + (usage["output"] * 0.30 / 1_000_000)
                    self.token_label.config(
                        text=f"TOKENS · {total_tokens} (${cost:.4f})",
                        fg=COLORS["text_white"] if total_tokens > 0 else COLORS["text_silver"]
                    )

                    if stage != self.last_stage:

                        self.show_orchestrator(stage, speech, output, duration)
                    elif output and output != self.last_output:
                        self._stream_output(output)
                        self.last_output = output
                        self.last_duration = duration
                else:
                    if self.last_stage:
                        self._show_finished()
            except Exception:
                pass

        self.root.after(500, self.update_loop)

    # ── Finish screen ─────────────────────────────────────────────────────────

    def _show_finished(self):
        """Replace active output with 'Task finished', then auto-close after 5 s."""
        self.last_stage = None  # prevent update_loop from re-triggering

        if self._stream_job:
            self.root.after_cancel(self._stream_job)
            self._stream_job = None
        self._cancel_cursor()

        self.pulse_label.config(text="● COMPLETE", fg=COLORS["accent_gold"])
        self.speaker_label.config(text="✓  SYMPOSIUM COMPLETE", fg=COLORS["accent_gold"])

        self.output_text.tag_configure("finished", foreground=COLORS["accent_gold"])
        self.output_text.config(state="normal")
        self.output_text.delete("1.0", tk.END)
        self.output_text.insert(tk.END, "Task finished.\n\nClosing in 5 seconds…", "finished")
        self.output_text.config(state="disabled")

        for stage in STAGES:
            self._stage_labels[stage].config(
                fg=COLORS["accent_dim"],
                bg=COLORS["bg_dark"],
                font=("Helvetica Neue", 8),
            )

        self._finish_job = self.root.after(5000, self.hide)

    # ── Orchestrator display ──────────────────────────────────────────────────

    def show_orchestrator(self, stage, speech, output="", duration=0):
        # Cancel any pending finish-close if a new session starts within the 5 s window
        if self._finish_job:
            self.root.after_cancel(self._finish_job)
            self._finish_job = None

        # Archive the outgoing philosopher's work to the symposium log
        if self.last_stage and self.last_output:
            self._add_log_card(self.last_stage, self.last_output, self.last_duration)

        info = ORCHESTRATORS.get(stage, {
            "name": "Athenae", "role": "The Symposium", "icon": "🏛️", "quote": ""
        })

        self.name_label.config(text=info["name"].upper())
        self.role_label.config(text=info["role"])
        self.quote_label.config(text=f"\"{info['quote']}\"")

        self._update_pipeline(stage)
        self._update_active_header(stage)

        # Portrait
        img_path = os.path.join(os.path.dirname(__file__), "assets", f"{info['name']}.png")
        if os.path.exists(img_path):
            try:
                img = Image.open(img_path)
                w = 220
                h = int(img.size[1] * (w / img.size[0]))
                img = img.resize((w, h), Image.Resampling.LANCZOS)
                self.photo = ImageTk.PhotoImage(img)
                self.icon_label.config(image=self.photo, text="")
                self.icon_label.image = self.photo
            except Exception:
                self.icon_label.config(text=info["icon"], fg=PHILOSOPHER_COLORS.get(stage, COLORS["accent_gold"]),
                                       font=("Helvetica", 72), image="")
        else:
            self.icon_label.config(text=info["icon"], fg=PHILOSOPHER_COLORS.get(stage, COLORS["accent_gold"]),
                                   font=("Helvetica", 72), image="")

        initial = output if output else speech
        self._glitch_flash()
        self._stream_output(initial)
        self.last_output = output
        self.last_stage  = stage
        self.last_duration = duration
        self.fade_in()

    # ── Window transitions ────────────────────────────────────────────────────

    def fade_in(self):
        if self._fade_job:
            self._fade_job = None
        self.root.deiconify()
        alpha = self.root.attributes("-alpha")
        if alpha < 1.0:
            self.root.attributes("-alpha", min(alpha + 0.1, 1.0))
            self._fade_job = self.root.after(30, self.fade_in)

    def hide(self):
        if self._fade_job:
            self.root.after_cancel(self._fade_job)
            self._fade_job = None
        if self._stream_job:
            self.root.after_cancel(self._stream_job)
            self._stream_job = None
        self._cancel_cursor()
        if self._glitch_job:
            self.root.after_cancel(self._glitch_job)
            self._glitch_job = None
        self.root.withdraw()
        self.root.attributes("-alpha", 0.0)
        self.last_stage    = None
        self.last_output   = ""
        self.session_start = None
        self.session_id    = "—"
        self.session_label.config(text="SESSION · —", fg=COLORS["text_silver"])
        self.elapsed_label.config(text="ELAPSED  00:00", fg=COLORS["text_silver"])
        self._reset_pipeline()
        self._clear_log()
        self.speaker_label.config(text="AGENT OUTPUT", fg=COLORS["text_silver"])
        self.icon_label.config(highlightbackground=COLORS["border_grey"], highlightthickness=0)


if __name__ == "__main__":
    AthenaeLive()
