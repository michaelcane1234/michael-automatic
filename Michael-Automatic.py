import time
import threading
import tkinter as tk
from pynput.mouse import Button, Controller as MouseController, Listener as MouseListener
from pynput.keyboard import Key, Listener as KeyboardListener

class AutoclickerHUD:
    def __init__(self):
        self.mouse = MouseController()
        self.enabled = False
        self.holding_left = False
        self.running = True
        self.ignore_releases = 0
        self.lock = threading.Lock()

        self.cps = 20
        self.slider_max = 60
        self.toggle_key = Key.f8
        self.waiting_for_key = False
        self.syncing_ui = False

        # --- Build Floating Overlay Window ---
        self.root = tk.Tk()
        self.root.title("Click HUD")
        self.root.overrideredirect(True)        # Borderless window
        self.root.attributes("-topmost", True)  # Always hover on top
        self.root.attributes("-alpha", 0.88)    # Slight transparency
        self.root.configure(bg="#18181b")
        self.root.geometry("230x150+30+30")     # Width x Height + X + Y position

        # Close ONLY when Escape is pressed while this HUD window is focused
        self.root.bind("<Escape>", lambda event: self.quit_app())

        # Make window draggable and focusable when clicked
        self.root.bind("<ButtonPress-1>", self.start_move)
        self.root.bind("<B1-Motion>", self.do_move)

        # Header / Drag bar + Close button
        top_bar = tk.Frame(self.root, bg="#27272a", height=24)
        top_bar.pack(fill="x")
        top_bar.bind("<ButtonPress-1>", self.start_move)
        top_bar.bind("<B1-Motion>", self.do_move)

        title_lbl = tk.Label(top_bar, text=" ⚡ AUTO CLICKER", fg="#a1a1aa", bg="#27272a", font=("Segoe UI", 8, "bold"))
        title_lbl.pack(side="left", padx=4)
        title_lbl.bind("<ButtonPress-1>", self.start_move)
        title_lbl.bind("<B1-Motion>", self.do_move)

        close_btn = tk.Button(top_bar, text="✕", command=self.quit_app, bg="#27272a", fg="#ef4444",
                              bd=0, font=("Segoe UI", 9, "bold"), activebackground="#3f3f46", cursor="hand2")
        close_btn.pack(side="right", padx=6)

        # Status Display
        self.status_lbl = tk.Label(self.root, text="DISABLED", fg="#ef4444", bg="#18181b", font=("Segoe UI", 14, "bold"))
        self.status_lbl.pack(pady=(6, 2))

        # CPS Header + Editable Textbox + Slider
        cps_frame = tk.Frame(self.root, bg="#18181b")
        cps_frame.pack(fill="x", padx=12)

        cps_top_row = tk.Frame(cps_frame, bg="#18181b")
        cps_top_row.pack(fill="x")

        tk.Label(cps_top_row, text="Speed:", fg="#e4e4e7", bg="#18181b", font=("Segoe UI", 9)).pack(side="left")

        self.cps_var = tk.StringVar(value=str(self.cps))
        self.cps_entry = tk.Entry(
            cps_top_row, textvariable=self.cps_var, width=5, justify="center",
            bg="#27272a", fg="#e4e4e7", insertbackground="white", bd=0,
            font=("Segoe UI", 9, "bold")
        )
        self.cps_entry.pack(side="left", padx=(6, 4), ipady=1)
        self.cps_entry.bind("<Return>", self.on_entry_commit)
        self.cps_entry.bind("<FocusOut>", self.on_entry_commit)

        tk.Label(cps_top_row, text="CPS", fg="#a1a1aa", bg="#18181b", font=("Segoe UI", 9)).pack(side="left")

        self.cps_slider = tk.Scale(
            cps_frame, from_=1, to=self.slider_max, orient="horizontal", showvalue=False,
            bg="#18181b", fg="#3b82f6", troughcolor="#3f3f46", highlightthickness=0,
            bd=0, sliderrelief="flat", command=self.update_cps_from_slider
        )
        self.cps_slider.set(self.cps)
        self.cps_slider.pack(fill="x", pady=(4, 6))

        # Controls Row (Hotkey + Toggle Button)
        btn_frame = tk.Frame(self.root, bg="#18181b")
        btn_frame.pack(fill="x", padx=12, pady=(2, 8))

        self.key_btn = tk.Button(
            btn_frame, text="Key: F8", command=self.bind_new_key,
            bg="#27272a", fg="#e4e4e7", bd=0, padx=8, pady=3, font=("Segoe UI", 8, "bold"), cursor="hand2"
        )
        self.key_btn.pack(side="left")

        self.toggle_btn = tk.Button(
            btn_frame, text="Toggle", command=self.toggle_enabled,
            bg="#3b82f6", fg="white", bd=0, padx=10, pady=3, font=("Segoe UI", 8, "bold"), cursor="hand2"
        )
        self.toggle_btn.pack(side="right")

        # Start background threads
        threading.Thread(target=self.click_loop, daemon=True).start()
        self.m_listener = MouseListener(on_click=self.on_click)
        self.k_listener = KeyboardListener(on_press=self.on_press)
        self.m_listener.start()
        self.k_listener.start()

    # --- Window Dragging & Focus ---
    def start_move(self, event):
        if event.widget != self.cps_entry:
            self.root.focus_force()
        self._x = event.x
        self._y = event.y

    def do_move(self, event):
        x = self.root.winfo_x() + (event.x - self._x)
        y = self.root.winfo_y() + (event.y - self._y)
        self.root.geometry(f"+{x}+{y}")

    # --- CPS Sync Logic ---
    def update_cps_from_slider(self, val):
        if self.syncing_ui:
            return
        self.cps = int(val)
        self.cps_var.set(str(self.cps))

    def on_entry_commit(self, event=None):
        raw = self.cps_var.get().strip()
        try:
            val = int(raw)
            if val < 1:
                val = 1
        except ValueError:
            val = self.cps  # Revert to previous valid CPS if invalid text

        self.cps = val
        self.cps_var.set(str(self.cps))

        # Update slider without overwriting higher CPS values
        self.syncing_ui = True
        self.cps_slider.set(min(self.cps, self.slider_max))
        self.syncing_ui = False

        if event and event.keysym == "Return":
            self.root.focus_force()  # Unfocus textbox when pressing Enter

    # --- UI Actions ---
    def toggle_enabled(self):
        self.enabled = not self.enabled
        with self.lock:
            self.ignore_releases = 0
            self.holding_left = False
        if self.enabled:
            self.status_lbl.config(text="ENABLED", fg="#22c55e")
        else:
            self.status_lbl.config(text="DISABLED", fg="#ef4444")

    def bind_new_key(self):
        self.waiting_for_key = True
        self.key_btn.config(text="Press key...", bg="#eab308", fg="#18181b")

    def format_key_name(self, key):
        if hasattr(key, "name") and key.name:
            return key.name.upper()
        if hasattr(key, "char") and key.char:
            return key.char.upper()
        return str(key).replace("Key.", "").upper()

    def quit_app(self):
        self.running = False
        self.m_listener.stop()
        self.k_listener.stop()
        self.root.destroy()

    # --- Autoclicker Core Logic ---
    def click_loop(self):
        while self.running:
            if self.enabled and self.holding_left:
                with self.lock:
                    self.ignore_releases += 1
                self.mouse.click(Button.left)
                time.sleep(1.0 / self.cps)
            else:
                time.sleep(0.01)

    def on_click(self, x, y, button, pressed):
        if button == Button.left:
            if not pressed:
                with self.lock:
                    if self.ignore_releases > 0:
                        self.ignore_releases -= 1
                        return
            self.holding_left = pressed

    def on_press(self, key):
        if not self.running:
            return
        if self.waiting_for_key:
            self.toggle_key = key
            self.waiting_for_key = False
            name = self.format_key_name(key)
            self.root.after(0, lambda: self.key_btn.config(text=f"Key: {name}", bg="#27272a", fg="#e4e4e7"))
            return

        if key == self.toggle_key:
            self.root.after(0, self.toggle_enabled)

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    AutoclickerHUD().run()
