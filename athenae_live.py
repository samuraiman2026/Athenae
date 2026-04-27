#!/usr/bin/env python3
import tkinter as tk
from tkinter import font
import json
import os
import time
from PIL import Image, ImageTk

# philosopher mapping with emojis
ORCHESTRATORS = {
    "Complexity": {"name": "Aristotle", "role": "The Classifier", "icon": "🧐"},
    "Research":   {"name": "Thales",    "role": "The Investigator", "icon": "🔍"},
    "Scope":      {"name": "Parmenides","role": "The Boundary Maker", "icon": "🏛️"},
    "Plan":       {"name": "Plato",     "role": "The Architect", "icon": "📐"},
    "Build":      {"name": "Archimedes","role": "The Engineer", "icon": "⚙️"},
    "QA":         {"name": "Socrates",  "role": "The Questioner", "icon": "🐝"},
    "Retro":      {"name": "Epicurus",  "role": "The Evaluator", "icon": "🍷"},
}

class AthenaeLive:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Athenae Live")
        self.root.overrideredirect(True) # borderless
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.0) # start transparent
        
        # Position at bottom right - wider for speech
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        self.width, self.height = 450, 280
        self.root.geometry(f"{self.width}x{self.height}+{screen_width-self.width-20}+{screen_height-self.height-60}")
        
        self.frame = tk.Frame(self.root, bg="#1a1a1a", highlightbackground="#d4af37", highlightthickness=2)
        self.frame.pack(fill="both", expand=True)
        
        # Left Side: Image/Icon + Output
        self.left_frame = tk.Frame(self.frame, bg="#1a1a1a")
        self.left_frame.pack(side="left", padx=20, fill="y")

        self.icon_label = tk.Label(self.left_frame, text="", fg="#d4af37", bg="#1a1a1a", font=("Helvetica", 64))
        self.icon_label.pack(side="top", pady=(20, 0))

        self.output_label = tk.Label(self.left_frame, text="", fg="#00ff00", bg="#1a1a1a", 
                                     font=("Courier", 8), wraplength=120, justify="center")
        self.output_label.pack(side="top", pady=(10, 10))
        
        # Right Side: Content
        self.text_frame = tk.Frame(self.frame, bg="#1a1a1a")
        self.text_frame.pack(side="left", fill="both", expand=True, padx=(0, 20))

        self.name_label = tk.Label(self.text_frame, text="", fg="#d4af37", bg="#1a1a1a", font=("Cinzel", 18, "bold"))
        self.name_label.pack(anchor="w", pady=(20, 0))
        
        self.role_label = tk.Label(self.text_frame, text="", fg="#aaaaaa", bg="#1a1a1a", font=("Helvetica", 10, "italic"))
        self.role_label.pack(anchor="w")
        
        # Speech Bubble / Commentary
        self.speech_label = tk.Label(self.text_frame, text="", fg="#ffffff", bg="#2a2a2a", 
                                     font=("Georgia", 11), wraplength=250, justify="left",
                                     padx=10, pady=10)
        self.speech_label.pack(anchor="w", pady=(15, 0), fill="x")

        self.last_stage = None
        self.state_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".athenae_state.json")
        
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
                        # Update output even if stage is same
                        self.update_output(output)
                else:
                    self.hide()
            except:
                pass
        self.root.after(500, self.update_loop)

    def update_output(self, output):
        if not output:
            self.output_label.config(text="")
            return
        
        # Take a snippet of the output
        snippet = output.strip()
        if len(snippet) > 120:
            snippet = snippet[:117] + "..."
        self.output_label.config(text=snippet)

    def show_orchestrator(self, stage, speech, output=""):
        info = ORCHESTRATORS.get(stage, {"name": "Athenae", "role": "The Symposium", "icon": "🏛️"})
        self.name_label.config(text=info["name"].upper())
        self.role_label.config(text=info["role"])
        self.speech_label.config(text=speech)
        self.update_output(output)
        
        # Attempt to load image if it exists
        img_path = os.path.join(os.path.dirname(__file__), "assets", f"{info['name']}.png")
        if os.path.exists(img_path):
            try:
                # Use Pillow for high-quality resizing
                pil_img = Image.open(img_path)
                # Resize to fit (150x150)
                pil_img = pil_img.resize((150, 150), Image.Resampling.LANCZOS)
                self.photo = ImageTk.PhotoImage(pil_img)
                self.icon_label.config(image=self.photo, text="")
                self.icon_label.image = self.photo # CRITICAL: Keep reference
            except Exception as e:
                print(f"Error loading image: {e}")
                self.icon_label.config(text=info["icon"], image="")
        else:
            self.icon_label.config(text=info["icon"], image="")

        self.last_stage = stage
        self.fade_in()

    def fade_in(self):
        alpha = self.root.attributes("-alpha")
        if alpha < 0.9:
            self.root.attributes("-alpha", alpha + 0.1)
            self.root.after(30, self.fade_in)

    def hide(self):
        self.root.attributes("-alpha", 0.0)
        self.last_stage = None

if __name__ == "__main__":
    AthenaeLive()
