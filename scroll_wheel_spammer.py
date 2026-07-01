import ctypes
import ctypes.wintypes
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk


user32 = ctypes.WinDLL("user32", use_last_error=True)

ULONG_PTR = getattr(ctypes.wintypes, "ULONG_PTR", ctypes.c_size_t)

WHEEL_DELTA = 120
INPUT_MOUSE = 0
MOUSEEVENTF_WHEEL = 0x0800
POLL_MS = 10
RESERVED_BIND_KEYS = {0x09, 0x10, 0x11, 0x12, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5}


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ULONG_PTR),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("union", INPUT_UNION)]


user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.SendInput.argtypes = [ctypes.c_uint, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = ctypes.c_uint


VK_NAMES = {
    0x08: "Backspace",
    0x09: "Tab",
    0x0D: "Enter",
    0x10: "Shift",
    0x11: "Ctrl",
    0x12: "Alt",
    0x13: "Pause",
    0x14: "Caps Lock",
    0x1B: "Esc",
    0x20: "Space",
    0x21: "Page Up",
    0x22: "Page Down",
    0x23: "End",
    0x24: "Home",
    0x25: "Left",
    0x26: "Up",
    0x27: "Right",
    0x28: "Down",
    0x2C: "Print Screen",
    0x2D: "Insert",
    0x2E: "Delete",
    0x5B: "Left Win",
    0x5C: "Right Win",
    0x60: "Numpad 0",
    0x61: "Numpad 1",
    0x62: "Numpad 2",
    0x63: "Numpad 3",
    0x64: "Numpad 4",
    0x65: "Numpad 5",
    0x66: "Numpad 6",
    0x67: "Numpad 7",
    0x68: "Numpad 8",
    0x69: "Numpad 9",
    0x6A: "Numpad *",
    0x6B: "Numpad +",
    0x6D: "Numpad -",
    0x6E: "Numpad .",
    0x6F: "Numpad /",
    0x90: "Num Lock",
    0x91: "Scroll Lock",
    0xA0: "Left Shift",
    0xA1: "Right Shift",
    0xA2: "Left Ctrl",
    0xA3: "Right Ctrl",
    0xA4: "Left Alt",
    0xA5: "Right Alt",
}

for i in range(1, 25):
    VK_NAMES[0x6F + i] = f"F{i}"


def key_name(vk_code):
    if vk_code in VK_NAMES:
        return VK_NAMES[vk_code]
    if 0x30 <= vk_code <= 0x39 or 0x41 <= vk_code <= 0x5A:
        return chr(vk_code)
    return f"VK {vk_code}"


def send_wheel(clicks):
    data = ctypes.c_long(clicks * WHEEL_DELTA).value
    event = INPUT(
        type=INPUT_MOUSE,
        union=INPUT_UNION(
            mi=MOUSEINPUT(
                dx=0,
                dy=0,
                mouseData=data,
                dwFlags=MOUSEEVENTF_WHEEL,
                time=0,
                dwExtraInfo=0,
            )
        ),
    )
    sent = user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(event))
    if sent != 1:
        raise ctypes.WinError(ctypes.get_last_error())


def is_key_down(vk_code):
    return bool(user32.GetAsyncKeyState(int(vk_code)) & 0x8000)


class ScrollSpammerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Scroll Wheel Spammer")
        self.root.resizable(False, False)

        self.forward_key = tk.IntVar(value=0x26)
        self.backward_key = tk.IntVar(value=0x28)
        self.speed = tk.DoubleVar(value=20.0)
        self.mode = tk.StringVar(value="hold")
        self.status = tk.StringVar(value="Idle")
        self.forward_label = tk.StringVar()
        self.backward_label = tk.StringVar()
        self.speed_value = 20.0
        self.mode_value = "hold"

        self.capture_target = None
        self.active_direction = 0
        self.toggle_direction = 0
        self.last_forward_down = False
        self.last_backward_down = False
        self.running = True
        self.lock = threading.Lock()
        self.worker_error = None

        self._build_ui()
        self._refresh_key_labels()

        self.scroll_thread = threading.Thread(target=self._scroll_loop, daemon=True)
        self.scroll_thread.start()
        self.root.bind_all("<KeyPress>", self._capture_keypress)
        self.root.after(POLL_MS, self._poll_keys)

        self.root.protocol("WM_DELETE_WINDOW", self._close)

    def _build_ui(self):
        container = ttk.Frame(self.root, padding=16)
        container.grid(row=0, column=0, sticky="nsew")

        ttk.Label(container, text="Speed").grid(row=0, column=0, sticky="w")
        speed_frame = ttk.Frame(container)
        speed_frame.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(4, 14))
        ttk.Scale(
            speed_frame,
            variable=self.speed,
            from_=1,
            to=120,
            orient="horizontal",
            command=self._on_speed_scale,
        ).grid(row=0, column=0, sticky="ew")
        speed_frame.columnconfigure(0, weight=1)

        self.speed_entry = ttk.Entry(speed_frame, width=7)
        self.speed_entry.grid(row=0, column=1, padx=(10, 0))
        self.speed_entry.bind("<Return>", self._read_speed_entry)
        self.speed_entry.bind("<FocusOut>", self._read_speed_entry)
        ttk.Label(speed_frame, text="steps/s").grid(row=0, column=2, padx=(6, 0))

        ttk.Label(container, text="Forward").grid(row=2, column=0, sticky="w")
        ttk.Button(container, textvariable=self.forward_label, command=lambda: self._capture("forward")).grid(
            row=3, column=0, sticky="ew", pady=(4, 12)
        )

        ttk.Label(container, text="Backward").grid(row=2, column=1, sticky="w", padx=(12, 0))
        ttk.Button(container, textvariable=self.backward_label, command=lambda: self._capture("backward")).grid(
            row=3, column=1, sticky="ew", padx=(12, 0), pady=(4, 12)
        )

        mode_frame = ttk.LabelFrame(container, text="Binding mode", padding=10)
        mode_frame.grid(row=4, column=0, columnspan=2, sticky="ew")
        ttk.Radiobutton(mode_frame, text="Hold", variable=self.mode, value="hold", command=self._on_mode_change).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Radiobutton(mode_frame, text="Toggle", variable=self.mode, value="toggle", command=self._on_mode_change).grid(
            row=0, column=1, sticky="w", padx=(16, 0)
        )

        ttk.Label(container, textvariable=self.status).grid(row=5, column=0, columnspan=2, sticky="w", pady=(12, 0))

        container.columnconfigure(0, weight=1, minsize=150)
        container.columnconfigure(1, weight=1, minsize=150)
        self._sync_speed_entry()

    def _on_speed_scale(self, _value):
        with self.lock:
            self.speed_value = max(1.0, min(120.0, float(self.speed.get())))
        self._sync_speed_entry()

    def _sync_speed_entry(self):
        if self.speed_entry.focus_get() == self.speed_entry:
            return
        self.speed_entry.delete(0, tk.END)
        self.speed_entry.insert(0, f"{self.speed.get():.0f}")

    def _read_speed_entry(self, _event=None):
        try:
            value = float(self.speed_entry.get())
        except ValueError:
            value = self.speed.get()
        self.speed.set(max(1, min(120, value)))
        with self.lock:
            self.speed_value = float(self.speed.get())
        self._sync_speed_entry()

    def _refresh_key_labels(self):
        self.forward_label.set(key_name(self.forward_key.get()))
        self.backward_label.set(key_name(self.backward_key.get()))

    def _capture(self, target):
        self.capture_target = target
        self._reset_state()
        self.status.set(f"Press a key in this window for {target}...")

    def _capture_keypress(self, event):
        if not self.capture_target:
            return
        vk_code = int(event.keycode)
        if vk_code in RESERVED_BIND_KEYS:
            self.capture_target = None
            self.status.set("Idle")
            messagebox.showwarning(
                "Scroll Wheel Spammer",
                "That key is reserved by Windows shortcuts. Pick a regular key instead.",
            )
            return
        other_key = self.backward_key.get() if self.capture_target == "forward" else self.forward_key.get()
        if vk_code == other_key:
            self.capture_target = None
            self.status.set("Idle")
            messagebox.showwarning("Scroll Wheel Spammer", "Forward and backward need different keys.")
            return
        if self.capture_target == "forward":
            self.forward_key.set(vk_code)
        else:
            self.backward_key.set(vk_code)
        self.capture_target = None
        self._reset_state()
        self._refresh_key_labels()
        self.status.set("Idle")
        return "break"

    def _poll_keys(self):
        self._process_worker_error()
        if not self.running:
            return
        if self.capture_target:
            self.root.after(POLL_MS, self._poll_keys)
            return

        forward_down = is_key_down(self.forward_key.get())
        backward_down = is_key_down(self.backward_key.get())
        if self.mode_value == "hold":
            self._update_hold_state(forward_down, backward_down)
        else:
            self._update_toggle_state(forward_down, backward_down)
        self.last_forward_down = forward_down
        self.last_backward_down = backward_down
        self.root.after(POLL_MS, self._poll_keys)

    def _process_worker_error(self):
        if not self.worker_error:
            return
        self._reset_state()
        self.status.set("Stopped after a mouse input error")
        messagebox.showerror("Scroll Wheel Spammer", str(self.worker_error))
        self.worker_error = None

    def _update_hold_state(self, forward_down, backward_down):
        with self.lock:
            if forward_down and not backward_down:
                self.active_direction = 1
            elif backward_down and not forward_down:
                self.active_direction = -1
            elif forward_down and backward_down:
                if not self.last_forward_down:
                    self.active_direction = 1
                elif not self.last_backward_down:
                    self.active_direction = -1
            else:
                self.active_direction = 0
            direction = self.active_direction
        self._set_status_for_direction(direction)

    def _update_toggle_state(self, forward_down, backward_down):
        with self.lock:
            if forward_down and not self.last_forward_down:
                self.toggle_direction = 0 if self.toggle_direction == 1 else 1
            if backward_down and not self.last_backward_down:
                self.toggle_direction = 0 if self.toggle_direction == -1 else -1
            direction = self.toggle_direction
        self._set_status_for_direction(direction)

    def _set_status_for_direction(self, direction):
        if direction > 0:
            self.status.set("Scrolling forward")
        elif direction < 0:
            self.status.set("Scrolling backward")
        else:
            self.status.set("Idle")

    def _reset_state(self):
        with self.lock:
            self.active_direction = 0
            self.toggle_direction = 0
            self.last_forward_down = False
            self.last_backward_down = False
        self.status.set("Idle")

    def _on_mode_change(self):
        with self.lock:
            self.mode_value = self.mode.get()
        self._reset_state()

    def _scroll_loop(self):
        next_scroll = time.perf_counter()
        while self.running:
            try:
                with self.lock:
                    direction = self.active_direction if self.mode_value == "hold" else self.toggle_direction
                    steps_per_second = max(1.0, float(self.speed_value))
                interval = 1.0 / steps_per_second

                if direction:
                    now = time.perf_counter()
                    if now >= next_scroll:
                        send_wheel(direction)
                        next_scroll = now + interval
                    else:
                        time.sleep(min(0.01, next_scroll - now))
                else:
                    next_scroll = time.perf_counter()
                    time.sleep(0.02)
            except OSError as exc:
                self.running = False
                self.worker_error = exc

    def _close(self):
        self.running = False
        self.root.destroy()


def main():
    try:
        root = tk.Tk()
        ScrollSpammerApp(root)
        root.mainloop()
    except Exception as exc:
        messagebox.showerror("Scroll Wheel Spammer", str(exc))


if __name__ == "__main__":
    main()
