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
        # Removed overrideredirect(True) to allow standard window controls
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 1.0) # Start fully visible
        
        # Position at bottom right - wider for speech
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        self.width, self.height = 900, 560
        self.root.geometry(f"{self.width}x{self.height}+{screen_width-self.width-40}+{screen_height-self.height-80}")
        
        self.frame = tk.Frame(self.root, bg="#1a1a1a", highlightbackground="#d4af37", highlightthickness=2)
        self.frame.pack(fill="both", expand=True)
        
        # Left Side: Image/Icon + Output
        self.left_frame = tk.Frame(self.frame, bg="#1a1a1a")
        self.left_frame.pack(side="left", padx=40, fill="y")

        self.icon_label = tk.Label(self.left_frame, text="", fg="#d4af37", bg="#1a1a1a", font=("Helvetica", 128))
        self.icon_label.pack(side="top", pady=(40, 0))

        self.output_frame = tk.Frame(self.left_frame, bg="#1a1a1a")
        self.output_frame.pack(side="top", pady=(20, 20), fill="both", expand=True)

        self.output_text = tk.Text(self.output_frame, fg="#00ff00", bg="#1a1a1a", 
                                   font=("Courier", 16, "bold"), wrap="word",
                                   width=25, height=8, borderwidth=0, highlightthickness=0,
                                   state="disabled", cursor="arrow")
        
        self.scrollbar = tk.Scrollbar(self.output_frame, orient="vertical", command=self.output_text.yview,
                                      width=10, bg="#1a1a1a", troughcolor="#1a1a1a", bd=0, highlightthickness=0)
        self.output_text.config(yscrollcommand=self.scrollbar.set)
        
        self.output_text.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        
        # Right Side: Content
        self.text_frame = tk.Frame(self.frame, bg="#1a1a1a")
        self.text_frame.pack(side="left", fill="both", expand=True, padx=(0, 40))

        self.name_label = tk.Label(self.text_frame, text="", fg="#d4af37", bg="#1a1a1a", font=("Cinzel", 14, "bold"))
        self.name_label.pack(anchor="w", pady=(40, 0))
        
        self.role_label = tk.Label(self.text_frame, text="", fg="#aaaaaa", bg="#1a1a1a", font=("Helvetica", 10, "italic"))
        self.role_label.pack(anchor="w")
        
        # Speech Bubble / Commentary
        self.speech_label = tk.Label(self.text_frame, text="", fg="#ffffff", bg="#2a2a2a", 
                                     font=("Georgia", 10), wraplength=450, justify="left",
                                     padx=20, pady=20)
        self.speech_label.pack(anchor="w", pady=(30, 0), fill="x")

        self.last_stage = None
        self.last_output = ""
        self.output_time = 0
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
                        self.update_output(output)
                else:
                    self.hide()
            except:
                pass
        
        # Transience: Clear output if it's been more than 8 seconds
        if self.output_time and (time.time() - self.output_time > 8):
            self.output_text.config(state="normal")
            self.output_text.delete("1.0", tk.END)
            self.output_text.config(state="disabled")
            self.output_time = 0

        self.root.after(500, self.update_loop)

    def update_output(self, output):
        if not output:
            self.output_text.config(state="normal")
            self.output_text.delete("1.0", tk.END)
            self.output_text.config(state="disabled")
            self.last_output = ""
            self.output_time = 0
            return
        
        if output == self.last_output:
            return

        # Update the text widget
        self.output_text.config(state="normal")
        self.output_text.delete("1.0", tk.END)
        self.output_text.insert(tk.END, output.strip())
        self.output_text.see(tk.END) # Auto-scroll to bottom
        self.output_text.config(state="disabled")

        self.last_output = output
        self.output_time = time.time()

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
                # Resize to fit (300x300)
                pil_img = pil_img.resize((300, 300), Image.Resampling.LANCZOS)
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
