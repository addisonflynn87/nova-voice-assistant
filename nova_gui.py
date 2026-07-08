"""
NOVA GUI - Animated holographic interface for NOVA Voice Assistant
Wake-word activated: say "NOVA" to be heard.
"""

import io
import math
import os
import sys
import threading
import tkinter as tk
import wave

import numpy as np
import sounddevice as sd
import speech_recognition as sr

from nova import NOVA

# ── Color Palette ──────────────────────────────────────────────────────────────
BG          = "#050510"
PANEL_BG    = "#07071a"
GRID        = "#090920"
PRIMARY     = "#00d4ff"   # electric cyan  (standby / manual)
DIM         = "#002233"
WAKE_COL    = "#004455"   # dim cyan — passive wake listening
GREEN       = "#00ff88"   # listening
ORANGE      = "#ff8844"   # processing
TEAL        = "#33ffee"   # speaking
TEXT_DIM    = "#223344"
TEXT_MID    = "#556677"
TEXT_BRIGHT = "#99bbcc"
USER_COL    = "#88aaff"
NOVA_COL    = "#00d4ff"
WHITE       = "#ddeeff"

STATE_COLOR = {
    "wake":       WAKE_COL,
    "standby":    PRIMARY,
    "listening":  GREEN,
    "processing": ORANGE,
    "speaking":   TEAL,
}
STATE_LABEL = {
    "wake":       "◌  WAKE WORD ACTIVE",
    "standby":    "●  STANDBY",
    "listening":  "◉  LISTENING",
    "processing": "◎  PROCESSING",
    "speaking":   "◈  SPEAKING",
}


# ── Helpers ────────────────────────────────────────────────────────────────────

def hex_points(cx, cy, r, n=6, offset_deg=-30):
    pts = []
    for i in range(n):
        a = math.radians(i * 360 / n + offset_deg)
        pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
    return pts


def mix(c1: str, c2: str, f: float) -> str:
    f = max(0.0, min(1.0, f))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    return f"#{int(r1+(r2-r1)*f):02x}{int(g1+(g2-g1)*f):02x}{int(b1+(b2-b1)*f):02x}"


# ── Main Application ───────────────────────────────────────────────────────────

class NOVAApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("NOVA  —  Neural Operation & Voice Assistant")
        self.root.geometry("1000x700")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)

        self.state    = "wake"
        self.t        = 0.0
        self.busy     = False
        self.shutdown = threading.Event()

        self._build_ui()
        self.nova = NOVA()
        self._animate()
        threading.Thread(target=self._boot, daemon=True).start()

    # ── UI Layout ─────────────────────────────────────────────────────────────

    def _build_ui(self):
        left = tk.Frame(self.root, bg=BG, width=580)
        left.pack(side=tk.LEFT, fill=tk.Y)
        left.pack_propagate(False)

        self.cv = tk.Canvas(left, width=580, height=700, bg=BG, highlightthickness=0)
        self.cv.pack()
        self._build_face(290, 320)

        tk.Frame(self.root, bg=DIM, width=1).pack(side=tk.LEFT, fill=tk.Y)

        right = tk.Frame(self.root, bg=PANEL_BG)
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        hdr = tk.Frame(right, bg=PANEL_BG, height=50)
        hdr.pack(fill=tk.X)
        hdr.pack_propagate(False)
        tk.Label(hdr, text="CONVERSATION LOG", font=("Courier", 9, "bold"),
                 bg=PANEL_BG, fg=TEXT_MID, padx=16).pack(side=tk.LEFT, pady=17)
        tk.Frame(right, bg=DIM, height=1).pack(fill=tk.X)

        self.chat = tk.Text(
            right, bg=PANEL_BG, fg=TEXT_BRIGHT, font=("Consolas", 11),
            wrap=tk.WORD, state=tk.DISABLED, relief=tk.FLAT,
            padx=14, pady=10, cursor="arrow",
            selectbackground="#001830",
        )
        self.chat.pack(fill=tk.BOTH, expand=True)
        self.chat.tag_configure("lbl",    foreground=TEXT_MID,  font=("Consolas", 8))
        self.chat.tag_configure("user",   foreground=USER_COL,  font=("Consolas", 11, "bold"))
        self.chat.tag_configure("nova",   foreground=NOVA_COL,  font=("Consolas", 11))
        self.chat.tag_configure("system", foreground=TEXT_MID,  font=("Consolas", 10, "italic"))

        tk.Frame(right, bg=DIM, height=1).pack(fill=tk.X)
        ctrl = tk.Frame(right, bg=PANEL_BG, height=88)
        ctrl.pack(fill=tk.X)
        ctrl.pack_propagate(False)

        self.status_lbl = tk.Label(
            ctrl, text="◌  WAKE WORD ACTIVE", font=("Courier", 10, "bold"),
            bg=PANEL_BG, fg=WAKE_COL,
        )
        self.status_lbl.pack(pady=(14, 6))

        self.btn = tk.Button(
            ctrl, text="  ◉  SPEAK  ", font=("Courier", 12, "bold"),
            bg="#001a22", fg=PRIMARY,
            activebackground="#003344", activeforeground=WHITE,
            relief=tk.FLAT, cursor="hand2",
            command=self._on_speak, pady=5, padx=14,
        )
        self.btn.pack()

        self.root.bind("<space>", lambda _: self._on_speak())
        self.root.bind("<Escape>", lambda _: self.on_close())

    # ── Face Construction ─────────────────────────────────────────────────────

    def _build_face(self, cx: int, cy: int):
        self.cx, self.cy = cx, cy
        cv = self.cv

        for x in range(0, 581, 30):
            cv.create_line(x, 0, x, 700, fill=GRID)
        for y in range(0, 701, 30):
            cv.create_line(0, y, 580, y, fill=GRID)

        for r, col in [(185, "#00080f"), (168, "#000e18"), (152, "#001220")]:
            cv.create_oval(cx-r, cy-r, cx+r, cy+r, fill=col, outline="")

        for deg in range(0, 360, 10):
            rad = math.radians(deg)
            r2 = 183 if deg % 90 == 0 else (181 if deg % 30 == 0 else 179)
            cv.create_line(
                cx + 178*math.cos(rad), cy + 178*math.sin(rad),
                cx + r2 *math.cos(rad), cy + r2 *math.sin(rad),
                fill=TEXT_DIM, width=1,
            )

        self.arcs = []
        for i in range(8):
            arc = cv.create_arc(
                cx-170, cy-170, cx+170, cy+170,
                start=i*45, extent=22,
                outline=DIM, width=1.5, style=tk.ARC,
            )
            self.arcs.append(arc)

        self.ring_mid = cv.create_oval(cx-135, cy-135, cx+135, cy+135,
                                       outline=DIM, width=1)

        self.pulse_rings = []
        for r in (110, 95):
            pr = cv.create_oval(cx-r, cy-r, cx+r, cy+r, outline=DIM, width=1)
            self.pulse_rings.append((pr, r))

        self.inner   = cv.create_oval(cx-75, cy-75, cx+75, cy+75,
                                      fill="#001a28", outline=PRIMARY, width=1.5)
        self.hexagon = cv.create_polygon(hex_points(cx, cy, 44),
                                         outline=PRIMARY, fill="#001520", width=1.5)
        self.eye_bg    = cv.create_oval(cx-26, cy-26, cx+26, cy+26,
                                        fill="#002233", outline=PRIMARY, width=1)
        self.eye_iris  = cv.create_oval(cx-15, cy-15, cx+15, cy+15,
                                        fill=PRIMARY, outline="")
        self.eye_pupil = cv.create_oval(cx-6, cy-6, cx+6, cy+6,
                                        fill=WHITE, outline="")
        self.scan = cv.create_line(cx-70, cy, cx+70, cy, fill="", width=1)

        for dx, dy in [(-1,-1),(1,-1),(-1,1),(1,1)]:
            bx, by, s = cx+dx*178, cy+dy*178, 24
            cv.create_line(bx, by, bx+dx*s, by, fill=TEXT_DIM, width=1)
            cv.create_line(bx, by, bx, by+dy*s, fill=TEXT_DIM, width=1)

        for i, lbl in enumerate(["CPU", "NET", "MEM"]):
            yy = cy - 55 + i*28
            cv.create_text(cx-198, yy, text=lbl,  font=("Courier", 7), fill=TEXT_MID, anchor="e")
            cv.create_text(cx-192, yy, text="■■■■□□□", font=("Courier", 8), fill=DIM, anchor="w")
        for i, lbl in enumerate(["API", "STT", "TTS"]):
            yy = cy - 55 + i*28
            cv.create_text(cx+198, yy, text=lbl,  font=("Courier", 7), fill=TEXT_MID, anchor="w")
            cv.create_text(cx+192, yy, text="■■■■■□□", font=("Courier", 8), fill=DIM, anchor="e")

        cv.create_text(cx, cy-208, text="SYS v2.0  ◆  ALL SYSTEMS ONLINE",
                       font=("Courier", 7), fill=TEXT_MID)
        cv.create_text(cx, cy+210, text="N  O  V  A",
                       font=("Courier", 20, "bold"), fill=PRIMARY)
        cv.create_text(cx, cy+238, text="NEURAL OPERATION  &  VOICE ASSISTANT",
                       font=("Courier", 7), fill=TEXT_MID)
        self.face_status = cv.create_text(cx, cy+265, text="◌  WAKE WORD ACTIVE",
                                          font=("Courier", 10, "bold"), fill=WAKE_COL)
        cv.create_text(cx, cy+295, text='say "NOVA" to activate  •  [ SPACE ] manual  •  [ ESC ] exit',
                       font=("Courier", 7), fill=TEXT_DIM)

    # ── Animation ─────────────────────────────────────────────────────────────

    def _animate(self):
        self.t += 0.04
        t  = self.t
        cx, cy = self.cx, self.cy
        col = STATE_COLOR[self.state]

        # Wake state uses a very slow, dim pulse
        if self.state == "wake":
            spd   = 0.4
            pulse = 0.3 + 0.15 * math.sin(t * spd)
        else:
            spd   = {"standby": 0.9, "listening": 2.2, "processing": 0.5, "speaking": 3.0}[self.state]
            pulse = 0.5 + 0.5 * math.sin(t * spd)

        rot = {"wake": 3, "standby": 6, "listening": 22, "processing": 55, "speaking": 38}[self.state]
        for i, arc in enumerate(self.arcs):
            start = (i * 45 + t * rot) % 360
            self.cv.itemconfig(arc, start=start, outline=mix(DIM, col, 0.25 + 0.35*pulse))

        self.cv.itemconfig(self.ring_mid, outline=mix(BG, col, 0.15 + 0.12*pulse))

        for pr, base_r in self.pulse_rings:
            ph = math.sin(t * 1.7 + base_r * 0.05)
            r  = base_r + 7 * ph * pulse
            self.cv.coords(pr, cx-r, cy-r, cx+r, cy+r)
            self.cv.itemconfig(pr, outline=mix(BG, col, 0.1 + 0.18*abs(ph)*pulse))

        self.cv.itemconfig(self.inner,    outline=col)
        self.cv.itemconfig(self.hexagon,  outline=col)
        self.cv.itemconfig(self.eye_bg,   outline=col)
        self.cv.itemconfig(self.eye_iris, fill=col)

        ps = 5 + 3.5 * pulse
        self.cv.coords(self.eye_pupil, cx-ps, cy-ps, cx+ps, cy+ps)

        if self.state in ("listening", "processing"):
            sy = cy + 68 * math.sin(t * 4.5)
            self.cv.coords(self.scan, cx-68, sy, cx+68, sy)
            self.cv.itemconfig(self.scan, fill=mix(BG, col, 0.7))
        else:
            self.cv.itemconfig(self.scan, fill="")

        self.cv.itemconfig(self.face_status, text=STATE_LABEL[self.state], fill=col)

        self.root.after(33, self._animate)

    # ── State (thread-safe) ───────────────────────────────────────────────────

    def set_state(self, state: str):
        self.root.after(0, self._apply_state, state)

    def _apply_state(self, state: str):
        self.state = state
        col = STATE_COLOR[state]
        self.status_lbl.config(text=STATE_LABEL[state], fg=col)
        busy = state not in ("wake", "standby")
        self.btn.config(
            state=tk.DISABLED if busy else tk.NORMAL,
            fg=TEXT_MID if busy else PRIMARY,
        )

    def add_message(self, role: str, text: str):
        self.root.after(0, self._insert, role, text)

    def _insert(self, role: str, text: str):
        self.chat.config(state=tk.NORMAL)
        if role == "user":
            self.chat.insert(tk.END, "\nYou\n", "lbl")
            self.chat.insert(tk.END, text + "\n", "user")
        elif role == "nova":
            self.chat.insert(tk.END, "\nNOVA\n", "lbl")
            self.chat.insert(tk.END, text + "\n", "nova")
        else:
            self.chat.insert(tk.END, f"\n{text}\n", "system")
        self.chat.config(state=tk.DISABLED)
        self.chat.see(tk.END)

    # ── Boot & Wake Word Loop ─────────────────────────────────────────────────

    def _boot(self):
        """Play greeting, then start the wake word loop."""
        msg = (
            "Good day. I am NOVA, your Neural Operation and Voice Assistant. "
            "I am fully online with access to your computer and the internet. "
            "Simply say my name to get my attention, and I will be right with you."
        )
        self.set_state("speaking")
        self.add_message("nova", msg)
        self.nova.speak(msg)
        self.set_state("wake")
        # Start always-on wake word listener
        threading.Thread(target=self._wake_loop, daemon=True).start()

    def _wake_loop(self):
        """
        Continuously records short audio chunks and listens for the word 'nova'.
        When detected, triggers a full conversation turn.
        """
        SAMPLE_RATE      = 16000
        CHUNK_SECS       = 2.5     # length of each passive listening chunk
        ENERGY_THRESHOLD = 220     # ignore chunks quieter than this (pure silence)

        recognizer = self.nova.recognizer

        while not self.shutdown.is_set():
            # Don't compete with an active conversation turn
            if self.busy:
                self.shutdown.wait(0.15)
                continue

            # Record a short chunk
            try:
                frames = sd.rec(
                    int(CHUNK_SECS * SAMPLE_RATE),
                    samplerate=SAMPLE_RATE, channels=1, dtype="int16",
                )
                sd.wait()
            except Exception:
                self.shutdown.wait(0.5)
                continue

            if self.shutdown.is_set():
                break

            # Skip silent chunks (saves STT quota)
            if np.abs(frames).mean() < ENERGY_THRESHOLD:
                continue

            # Convert to WAV buffer for SpeechRecognition
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(SAMPLE_RATE)
                wf.writeframes(frames.tobytes())
            buf.seek(0)

            try:
                with sr.AudioFile(buf) as source:
                    audio_data = recognizer.record(source)
                text = recognizer.recognize_google(audio_data)
            except Exception:
                continue  # nothing heard or STT failed

            # Wake word check
            lower = text.lower()
            if "nova" not in lower:
                continue

            # Extract any command spoken in the same breath ("Nova, what time is it?")
            idx     = lower.find("nova")
            inline  = text[idx + 4:].strip(" ,.-?!")

            if inline:
                # Full command in the same utterance — handle directly
                threading.Thread(
                    target=self._run_inline_command, args=(inline,), daemon=True
                ).start()
            else:
                # Just the wake word — acknowledge and listen for command
                threading.Thread(target=self._turn_from_wake, daemon=True).start()

    def _run_inline_command(self, command: str):
        """Handle a command spoken in the same breath as the wake word."""
        if self.busy:
            return
        self.busy = True
        try:
            self.add_message("user", command)
            self.set_state("processing")
            reply = self.nova.think(command)
            self.set_state("speaking")
            self.add_message("nova", reply)
            self.nova.speak(reply)
        finally:
            self.set_state("wake")
            self.busy = False

    def _turn_from_wake(self):
        """Wake word heard — acknowledge then listen for the full command."""
        if self.busy:
            return
        self.busy = True
        try:
            # Brief acknowledgment
            self.set_state("speaking")
            self.nova.speak("Yes?")

            # Now listen for the actual command
            self.set_state("listening")
            speech = self.nova.listen()

            if not speech:
                self.nova.speak("I didn't catch that.")
                return

            self.add_message("user", speech)
            self.set_state("processing")
            reply = self.nova.think(speech)

            self.set_state("speaking")
            self.add_message("nova", reply)
            self.nova.speak(reply)
        finally:
            self.set_state("wake")
            self.busy = False

    # ── Manual Speak Button ───────────────────────────────────────────────────

    def _on_speak(self):
        """Space / button press — skip the wake word, listen immediately."""
        if self.busy:
            return
        threading.Thread(target=self._turn_manual, daemon=True).start()

    def _turn_manual(self):
        self.busy = True
        try:
            self.set_state("listening")
            speech = self.nova.listen()

            if not speech:
                self.set_state("speaking")
                self.nova.speak("I didn't catch that. Please try again.")
                return

            self.add_message("user", speech)
            self.set_state("processing")
            reply = self.nova.think(speech)

            self.set_state("speaking")
            self.add_message("nova", reply)
            self.nova.speak(reply)
        finally:
            self.set_state("wake")
            self.busy = False

    def on_close(self):
        self.shutdown.set()
        self.root.destroy()


# ── Entry Point ────────────────────────────────────────────────────────────────

def main():
    root = tk.Tk()
    app = NOVAApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
