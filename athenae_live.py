#!/usr/bin/env python3
import tkinter as tk
from tkinter import font
import json
import os
import time

# philosopher mapping
ORCHESTRATORS = {
    "Complexity": {"name": "Aristotle", "role": "The Classifier"},
    "Research":   {"name": "Thales",    "role": "The Investigator"},
    "Scope":      {"name": "Parmenides","role": "The Boundary Maker"},
    "Plan":       {"name": "Plato",     "role": "The Architect"},
    "Build":      {"name": "Archimedes","role": "The Engineer"},
    "QA":         {"name": "Socrates",  "role": "The Questioner"},
    "Retro":      {"name": "Epicurus",  "role": "The Evaluator"},
}

class AthenaeLive:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Athenae Live")
        self.root.overrideredirect(True) # borderless
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.0) # start transparent
        
        # Position at bottom right
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        self.width, self.height = 300, 150
        self.root.geometry(f"{self.width}x{self.height}+{screen_width-self.width-20}+{screen_height-self.height-60}")
        
        self.frame = tk.Frame(self.root, bg="#1a1a1a", highlightbackground="#d4af37", highlightthickness=2)
        self.frame.pack(fill="both", expand=True)
        
        self.name_label = tk.Label(self.frame, text="", fg="#d4af37", bg="#1a1a1a", font=("Cinzel", 18, "bold"))
        self.name_label.pack(pady=(15, 0))
        
        self.role_label = tk.Label(self.frame, text="", fg="#ffffff", bg="#1a1a1a", font=("Helvetica", 12, "italic"))
        self.role_label.pack()
        
        self.status_label = tk.Label(self.frame, text="THINKING...", fg="#888888", bg="#1a1a1a", font=("Courier", 10))
        self.status_label.pack(pady=(10, 0))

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
                    if stage != self.last_stage:
                        self.show_orchestrator(stage)
                else:
                    self.hide()
            except:
                pass
        self.root.after(500, self.update_loop)

    def show_orchestrator(self, stage):
        info = ORCHESTRATORS.get(stage, {"name": "Athenae", "role": "The Mind"})
        self.name_label.config(text=info["name"].upper())
        self.role_label.config(text=info["role"])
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
