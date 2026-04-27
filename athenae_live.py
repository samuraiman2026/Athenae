#!/usr/bin/env python3
import tkinter as tk
from tkinter import font
import json
import os
import time
from PIL import Image, ImageTk

# High-end Color Palette
COLORS = {
    "bg_dark": "#0A0A0A",      # Deep Ebony
    "panel_dark": "#161616",   # Charcoal
    "accent_gold": "#D4AF37",  # Ancient Gold
    "text_silver": "#A0A0A0",  # Muted Silver
    "text_white": "#E0E0E0",   # Soft White
    "code_green": "#50FA7B",   # Emerald (Dracula-style)
    "border_grey": "#252525",  # Subtle Border
}

# philosopher mapping with quotes and metadata
ORCHESTRATORS = {
    "Complexity": {"name": "Aristotle", "role": "The Classifier", "icon": "🧐", "quote": "Logic is the beginning of wisdom, not the end."},
    "Research":   {"name": "Thales",    "role": "The Investigator", "icon": "🔍", "quote": "Searching the depths of the existing code to find its origin."},
    "Scope":      {"name": "Parmenides","role": "The Boundary Maker", "icon": "🏛️", "quote": "The only thing that exists is being itself."},
    "Plan":       {"name": "Plato",     "role": "The Architect", "icon": "📐", "quote": "The beginning is the most important part of the work."},
    "Build":      {"name": "Archimedes","role": "The Engineer", "icon": "⚙️", "quote": "Give me a place to stand, and I will move the earth."},
    "QA":         {"name": "Socrates",  "role": "The Questioner", "icon": "🐝", "quote": "The unexamined code is not worth running."},
    "Retro":      {"name": "Epicurus",  "role": "The Evaluator", "icon": "🍷", "quote": "Not what we have, but what we enjoy, constitutes our abundance."},
}

PYTHON_CODE_SNIPPET = """import os
import sys
import time

def run_timer(seconds):
    try:
        seconds = int(seconds)
        while seconds > 0:
            print(f"Remaining: {seconds} seconds", end="\\r")
            time.sleep(1)
            seconds -= 1
        print("\\nTime's up!")
    except ValueError:
        print("Invalid input. Please enter a number.")

def analyze_workspace(path):
    print(f"Analyzing {path}...")
    for root, dirs, files in os.walk(path):
        for file in files:
            if file.endswith(".py"):
                print(f"  Found Python file: {file}")

if __name__ == "__main__":
    analyze_workspace(".")
    user_input = input("Enter time in seconds: ")
    run_timer(user_input)

# [SYSTEM] Initializing Analysis Engine...
# [INFO] Repository: /Users/pranjalmahna/Documents/Athenae
# [DEBUG] indexing metadata...
# [PROGRESS] ████████████████████ 100%
# [SUCCESS] Core graph constructed.
"""

class AthenaeLive:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Athenae Live")
        self.root.attributes("-topmost", True)
        self.root.configure(bg=COLORS["bg_dark"])
        
        # Position at bottom right
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        self.width, self.height = 960, 620
        self.root.geometry(f"{self.width}x{self.height}+{screen_width-self.width-40}+{screen_height-self.height-80}")
        
        # Main Container
        self.main_frame = tk.Frame(self.root, bg=COLORS["bg_dark"])
        self.main_frame.pack(fill="both", expand=True, padx=2, pady=2)
        
        # Left Panel (Fixed Profile Column)
        self.left_panel = tk.Frame(self.main_frame, bg=COLORS["panel_dark"], width=340, 
                                   highlightbackground=COLORS["border_grey"], highlightthickness=1)
        self.left_panel.pack(side="left", fill="y")
        self.left_panel.pack_propagate(False)

        # Image Container (with subtle frame)
        self.img_frame = tk.Frame(self.left_panel, bg=COLORS["panel_dark"], padx=30, pady=40)
        self.img_frame.pack(side="top", fill="x")
        
        self.icon_label = tk.Label(self.img_frame, bg=COLORS["panel_dark"], 
                                   highlightbackground=COLORS["accent_gold"], highlightthickness=0)
        self.icon_label.pack(side="top")

        # Name Label (Gold, Serif)
        self.name_label = tk.Label(self.left_panel, text="", fg=COLORS["accent_gold"], bg=COLORS["panel_dark"], 
                                   font=("Optima", 18, "bold"))
        self.name_label.pack(side="top")

        # Role Label (Muted Silver, Italic)
        self.role_label = tk.Label(self.left_panel, text="", fg=COLORS["text_silver"], bg=COLORS["panel_dark"], 
                                   font=("Helvetica Neue", 11, "italic"))
        self.role_label.pack(side="top", pady=(4, 20))

        # Quote Label (Soft White, Elegant)
        self.quote_container = tk.Frame(self.left_panel, bg=COLORS["panel_dark"], padx=40)
        self.quote_container.pack(side="bottom", fill="x", pady=60)
        
        self.quote_label = tk.Label(self.quote_container, text="", fg=COLORS["text_white"], bg=COLORS["panel_dark"], 
                                   font=("Baskerville", 13), wraplength=260, justify="center")
        self.quote_label.pack(side="top")

        # Right Panel (Code & Progress Column)
        self.right_panel = tk.Frame(self.main_frame, bg=COLORS["bg_dark"])
        self.right_panel.pack(side="left", fill="both", expand=True)

        # Header (Small, Uppercase)
        self.header_label = tk.Label(self.right_panel, text="ANALYSIS PROGRESS", fg=COLORS["text_silver"], 
                                     bg=COLORS["bg_dark"], font=("Helvetica Neue", 9, "bold"))
        self.header_label.pack(anchor="w", padx=30, pady=(30, 15))

        # Code Container
        self.code_container = tk.Frame(self.right_panel, bg=COLORS["bg_dark"])
        self.code_container.pack(fill="both", expand=True, padx=(30, 0), pady=(0, 10))

        self.output_text = tk.Text(self.code_container, fg=COLORS["code_green"], bg=COLORS["bg_dark"], 
                                   font=("Menlo", 11), wrap="none",
                                   borderwidth=0, highlightthickness=0,
                                   state="disabled", cursor="arrow",
                                   padx=0, pady=0)
        
        self.scrollbar = tk.Scrollbar(self.code_container, orient="vertical", command=self.output_text.yview,
                                      width=8, bg=COLORS["bg_dark"], troughcolor=COLORS["bg_dark"], bd=0, highlightthickness=0)
        self.output_text.config(yscrollcommand=self.scrollbar.set)
        
        self.output_text.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y", padx=5)
        
        # Bottom Bar
        self.bottom_bar = tk.Frame(self.right_panel, bg=COLORS["bg_dark"], height=30)
        self.bottom_bar.pack(fill="x", side="bottom")
        self.cursor_label = tk.Label(self.bottom_bar, text="█", fg=COLORS["code_green"], bg=COLORS["bg_dark"], font=("Menlo", 12))
        self.cursor_label.pack(side="left", padx=30, pady=(0, 20))

        self.last_stage = None
        self.last_output = ""
        self.state_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".athenae_state.json")
        
        # Initialize
        self.update_output(PYTHON_CODE_SNIPPET)
        self.update_loop()
        self.root.mainloop()

    def update_loop(self):
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r") as f:
                    data = json.load(f)
                
                if data.get("active"):
                    stage = data.get("stage", "Research")
                    speech = data.get("speech", "")
                    output = data.get("output", "")
                    if stage != self.last_stage:
                        self.show_orchestrator(stage, speech, output)
                    else:
                        if output:
                            self.update_output(PYTHON_CODE_SNIPPET + "\n" + output)
                else:
                    self.hide()
            except:
                pass
        
        self.root.after(500, self.update_loop)

    def update_output(self, output):
        if not output or output == self.last_output:
            return

        self.output_text.config(state="normal")
        self.output_text.delete("1.0", tk.END)
        self.output_text.insert(tk.END, output.strip())
        self.output_text.see(tk.END)
        self.output_text.config(state="disabled")
        self.last_output = output

    def show_orchestrator(self, stage, speech, output=""):
        info = ORCHESTRATORS.get(stage, {"name": "Athenae", "role": "The Symposium", "icon": "🏛️", "quote": ""})
        self.name_label.config(text=info["name"].upper())
        self.role_label.config(text=info["role"])
        self.quote_label.config(text=f"\"{info['quote']}\"")
        
        full_output = PYTHON_CODE_SNIPPET
        if output:
            full_output += "\n" + output
        self.update_output(full_output)
        
        img_path = os.path.join(os.path.dirname(__file__), "assets", f"{info['name']}.png")
        if os.path.exists(img_path):
            try:
                pil_img = Image.open(img_path)
                target_width = 240
                w_percent = (target_width / float(pil_img.size[0]))
                h_size = int((float(pil_img.size[1]) * float(w_percent)))
                pil_img = pil_img.resize((target_width, h_size), Image.Resampling.LANCZOS)
                self.photo = ImageTk.PhotoImage(pil_img)
                self.icon_label.config(image=self.photo, text="")
                self.icon_label.image = self.photo
            except Exception as e:
                self.icon_label.config(text=info["icon"], fg=COLORS["accent_gold"], font=("Helvetica", 80), image="")
        else:
            self.icon_label.config(text=info["icon"], fg=COLORS["accent_gold"], font=("Helvetica", 80), image="")

        self.last_stage = stage
        self.fade_in()

    def fade_in(self):
        self.root.deiconify()
        alpha = self.root.attributes("-alpha")
        if alpha < 1.0:
            self.root.attributes("-alpha", alpha + 0.1)
            self.root.after(30, self.fade_in)

    def hide(self):
        self.root.withdraw()
        self.root.attributes("-alpha", 0.0)
        self.last_stage = None


    def fade_in(self):
        self.root.deiconify()
        alpha = self.root.attributes("-alpha")
        if alpha < 1.0:
            self.root.attributes("-alpha", alpha + 0.1)
            self.root.after(30, self.fade_in)

    def hide(self):
        self.root.withdraw()
        self.root.attributes("-alpha", 0.0)
        self.last_stage = None

if __name__ == "__main__":
    AthenaeLive()
