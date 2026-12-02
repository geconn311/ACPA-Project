import tkinter as tk
from tkinter import messagebox
import random
import os
import sys
import ctypes

_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)
try:
    from sfx import play_sfx, bind_button_clicks
except Exception:
    def play_sfx(*_a, **_kw): pass
    def bind_button_clicks(*_a, **_kw): pass

def start_bgm(music_path):
    try:
        winmm = ctypes.windll.winmm
        winmm.mciSendStringW('close bgm', None, 0, None)
        cmd = f'open "{music_path}" type mpegvideo alias bgm'
        winmm.mciSendStringW(cmd, None, 0, None)
        winmm.mciSendStringW('setaudio bgm volume to 100', None, 0, None)
        winmm.mciSendStringW('play bgm repeat', None, 0, None)
        winmm.mciSendStringW('setaudio bgm volume to 100', None, 0, None)
    except Exception:
        pass

def stop_bgm():
    try:
        winmm = ctypes.windll.winmm
        winmm.mciSendStringW('stop bgm', None, 0, None)
        winmm.mciSendStringW('close bgm', None, 0, None)
    except Exception:
        pass


class SpectreV1LabGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Silicon Breach — Part 4: Spectre v1 Bounds-Check Bypass (CVE-2017-5753)")
        self.root.configure(bg="#070b14")

        self.is_fullscreen = False
        try:
            self.root.state('zoomed')
        except Exception:
            self.root.geometry("1400x900")
        self.root.bind("<F11>", self._toggle_fullscreen)
        self.root.bind("<Escape>", self._exit_fullscreen)

        self._init_state()
        self.canvas_width = 1000
        self.canvas_height = 420

        # Audio setup (Part 4 Scenario Track: Spectre Speculative Ghost)
        script_dir = os.path.dirname(os.path.abspath(__file__))
        self.music_on = True
        self.music_path = os.path.join(script_dir, "part4_spectre.wav")
        if os.path.exists(self.music_path):
            start_bgm(self.music_path)
        bind_button_clicks(self.root)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # --- MAIN TWO-COLUMN LAYOUT: LEFT INSTRUCTIONS SIDEBAR + RIGHT WORKSPACE ---
        workspace = tk.Frame(root, bg="#070b14")
        workspace.pack(fill="both", expand=True)

        self.instructions_pane = tk.Frame(workspace, bg="#0f172a", bd=1, relief="solid", width=290)
        self.instructions_pane.pack(side="left", fill="y", padx=(12, 6), pady=10)
        self.instructions_pane.pack_propagate(False)

        tk.Label(
            self.instructions_pane,
            text="📋 PART 4 BRIEFING",
            bg="#1e293b", fg="#38bdf8", font=("Consolas", 11, "bold"), pady=8
        ).pack(fill="x")

        inst_txt = tk.Text(
            self.instructions_pane, bg="#0f172a", fg="#e2e8f0", font=("Segoe UI", 9),
            wrap="word", relief="flat", padx=12, pady=10, highlightthickness=0
        )
        inst_txt.pack(fill="both", expand=True)
        inst_txt.insert("1.0", (
            "🎯 REAL-WORLD SCENARIO\n"
            "Exploit Spectre v1 (CVE-2017-5753) against a kernel syscall bounds check:\n"
            "  if (x < arr_size)\n"
            "    y = probe[arr[x] * 64];\n\n"
            "Exfiltrate a hidden 4-hex-nibble kernel secret key (Bytes 0–3) past the bounds check!\n\n"
            "⚙️ TRANSIENT EXECUTION\n"
            "• 2-Bit BHT Predictor: Saturates to 11 (Strongly Taken) after 3 valid calls.\n"
            "• Speculative Window: Flushing arr_size stalls the bounds check on DRAM while the CPU speculatively reads out-of-bounds memory!\n"
            "• Architectural Rollback: Registers roll back, but the L1 cache line probe[secret*64] REMAINS CACHED!\n\n"
            "📋 4-STEP EXPLOIT (PER BYTE 0–3)\n"
            "1. Train BHT (3x) until 11 (Strongly Taken).\n"
            "2. Flush arr_size + probe_array[0..15].\n"
            "3. Fire Speculative OOB Read.\n"
            "4. Reload Sweep (rdtsc) to spot the <80 cyc L1 hit!\n\n"
            "Submit all 4 hex nibbles to unlock Section B & Final Certification!"
        ))
        inst_txt.config(state="disabled")

        # Right Workspace
        main_pane = tk.Frame(workspace, bg="#070b14")
        main_pane.pack(side="right", fill="both", expand=True)

        self.canvas = tk.Canvas(main_pane, bg="#070b14", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=(6, 14), pady=(10, 4))
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        # HUD Bar
        hud_frame = tk.Frame(main_pane, bg="#070b14")
        hud_frame.pack(fill="x", padx=(10, 16), pady=2)

        self.bht_label = tk.Label(hud_frame, text="BHT Counter: 00 (Strongly NT)", bg="#070b14", fg="#facc15", font=("Consolas", 11, "bold"))
        self.bht_label.pack(side="left")

        self.recovered_label = tk.Label(hud_frame, text="Recovered Secret: [ _ , _ , _ , _ ]", bg="#070b14", fg="#22c55e", font=("Consolas", 11, "bold"))
        self.recovered_label.pack(side="left", padx=24)

        self.rob_label = tk.Label(hud_frame, text="ROB State: Idle", bg="#070b14", fg="#c084fc", font=("Consolas", 11, "bold"))
        self.rob_label.pack(side="right")

        self.status_label = tk.Label(
            main_pane,
            text="Step 1: Train the 2-bit BHT predictor 3 times with in-bounds calls (x < 4) until '11 (STRONGLY TAKEN)'!",
            bg="#070b14", fg="#facc15", font=("Arial", 10, "bold")
        )
        self.status_label.pack(pady=2)

        # Control Console
        ctrl_frame = tk.Frame(main_pane, bg="#0f172a", bd=1, relief="solid", padx=14, pady=8)
        ctrl_frame.pack(fill="x", padx=(6, 14), pady=5)

        header_frame = tk.Frame(ctrl_frame, bg="#0f172a")
        header_frame.pack(fill="x", pady=(0, 6))
        tk.Label(header_frame, text="⚡ PART 4 (SECTION A): SPECTRE v1 TRANSIENT EXECUTION ENGINE", bg="#0f172a", fg="#38bdf8", font=("Consolas", 11, "bold")).pack(side="left")

        self.btn_audio = tk.Button(header_frame, text="🔊 Audio: ON", command=self.toggle_music, bg="#1e293b", fg="white", font=("Arial", 9, "bold"), bd=1)
        self.btn_audio.pack(side="right", padx=(4, 0))
        self.btn_tech = tk.Button(header_frame, text="🔒 Section B (Clear Sec A First)", command=self.show_tech_details, bg="#334155", fg="#94a3b8", font=("Arial", 9, "bold"), bd=1, state="disabled")
        self.btn_tech.pack(side="right", padx=(4, 0))

        row1 = tk.Frame(ctrl_frame, bg="#0f172a")
        row1.pack(fill="x", pady=3)
        tk.Label(row1, text="Target Kernel Byte:", bg="#0f172a", fg="white", font=("Consolas", 10)).pack(side="left")
        self.byte_var = tk.StringVar(value="0")
        self.byte_menu = tk.OptionMenu(row1, self.byte_var, "0", "1", "2", "3", command=lambda _: self.select_byte())
        self.byte_menu.config(bg="#1e293b", fg="white", font=("Consolas", 10, "bold"), width=3)
        self.byte_menu.pack(side="left", padx=6)

        self.btn_train = tk.Button(row1, text="1. Train BHT (x<4)", command=self.train_bht, bg="#0284c7", fg="white", font=("Arial", 9, "bold"), padx=8)
        self.btn_train.pack(side="left", padx=4)
        self.btn_flush = tk.Button(row1, text="2. Flush arr_size + Probe[0..15]", command=self.flush_probe, bg="#d97706", fg="white", font=("Arial", 9, "bold"), padx=8)
        self.btn_flush.pack(side="left", padx=4)
        self.btn_spec = tk.Button(row1, text="3. Fire Speculative OOB Read", command=self.trigger_speculative, bg="#7c3aed", fg="white", font=("Arial", 9, "bold"), padx=8)
        self.btn_spec.pack(side="left", padx=4)
        self.btn_reload = tk.Button(row1, text="4. Reload Sweep (rdtsc)", command=self.reload_sweep, bg="#16a34a", fg="white", font=("Arial", 9, "bold"), padx=8)
        self.btn_reload.pack(side="left", padx=4)

        row2 = tk.Frame(main_pane, bg="#070b14")
        row2.pack(fill="x", padx=(10, 16), pady=(2, 10))
        tk.Label(row2, text="Submit 4-Nibble Kernel Secret Key (e.g. A4F2):", bg="#070b14", fg="white", font=("Consolas", 10, "bold")).pack(side="left")
        self.key_entry = tk.Entry(row2, width=10, font=("Consolas", 11, "bold"))
        self.key_entry.pack(side="left", padx=8)
        self.btn_submit = tk.Button(row2, text="✔ SUBMIT KEY & UNLOCK SECTION B", command=self.verify_secret, bg="#22c55e", fg="#070b14", font=("Arial", 10, "bold"), padx=12)
        self.btn_submit.pack(side="left", padx=4)
        self.btn_reset = tk.Button(row2, text="🔄 Reset Exploit", command=self.reset_lab, bg="#334155", fg="white", font=("Arial", 9, "bold"), padx=10)
        self.btn_reset.pack(side="right")

    def _init_state(self):
        self.secret_nibbles = [random.randint(0, 15) for _ in range(4)]
        self.recovered = [None, None, None, None]
        self.selected_byte = 0
        self.bht_state = 0
        self.flushed = False
        self.spec_leaked_nibble = None
        self.sweep_results = None
        self.rob_state = "Idle"

    def _toggle_fullscreen(self, event=None):
        self.is_fullscreen = not self.is_fullscreen
        self.root.attributes('-fullscreen', self.is_fullscreen)
        if not self.is_fullscreen:
            self.root.state('zoomed')

    def _exit_fullscreen(self, event=None):
        if self.is_fullscreen:
            self.is_fullscreen = False
            self.root.attributes('-fullscreen', False)
            self.root.state('zoomed')

    def _on_canvas_resize(self, event):
        if event.width > 200 and event.height > 150:
            self.canvas_width = event.width
            self.canvas_height = event.height
            self._redraw_canvas()

    def _redraw_canvas(self):
        self.canvas.delete("all")
        W, H = self.canvas_width, self.canvas_height
        for x in range(0, W, 40):
            self.canvas.create_line(x, 0, x, H, fill="#0d1527", width=1)
        for y in range(0, H, 40):
            self.canvas.create_line(0, y, W, y, fill="#0d1527", width=1)

        pad = 16
        top_h = int(H * 0.48)
        left_x2 = int(W * 0.48)

        # Left Box: 2-Bit Branch Predictor & ROB
        self.canvas.create_rectangle(pad, pad, left_x2, top_h, fill="#090e1a", outline="#a855f7", width=2)
        self.canvas.create_text(pad + 12, pad + 16, text="2-BIT BRANCH PREDICTOR (BHT) & SPECULATIVE ROB", fill="#c084fc", font=("Consolas", 10, "bold"), anchor="w")

        states = ["00: Strong NT", "01: Weak NT", "10: Weak Taken", "11: STRONG TAKEN"]
        st_w = (left_x2 - pad - 28) / 4
        for i in range(4):
            bx = pad + 10 + i * (st_w + 2)
            by = pad + 30
            act = (self.bht_state == i)
            self.canvas.create_rectangle(bx, by, bx + st_w, by + 32, fill="#14532d" if (act and i == 3) else ("#1e3a8a" if act else "#0f172a"), outline="#22c55e" if (act and i == 3) else ("#38bdf8" if act else "#334155"), width=2 if act else 1)
            self.canvas.create_text(bx + st_w / 2, by + 16, text=states[i], fill="white" if act else "#64748b", font=("Consolas", 8, "bold"))

        gy = pad + 72
        self.canvas.create_rectangle(pad + 10, gy, left_x2 - 10, top_h - 10, fill="#050a14", outline="#334155")
        self.canvas.create_text(pad + 18, gy + 16, text=f"if (x < array1_size [{'EVICTED -> DRAM STALL!' if self.flushed else 'CACHED IN L1'}])", fill="#38bdf8", font=("Consolas", 9, "bold"), anchor="w")
        self.canvas.create_text(pad + 18, gy + 34, text=f"  transient: y = probe_array[kernel_secret[{self.selected_byte}] * 64];", fill="#facc15" if self.spec_leaked_nibble is not None else "#94a3b8", font=("Consolas", 9, "bold"), anchor="w")
        self.canvas.create_text(pad + 18, gy + 52, text=f"ROB Status: {'MISPREDICT ROLLBACK — L1 FOOTPRINT REMAINS!' if self.spec_leaked_nibble is not None else self.rob_state}", fill="#ef4444" if self.spec_leaked_nibble is not None else "#64748b", font=("Consolas", 9, "bold"), anchor="w")

        # Right Box: Kernel Memory Secret Vault
        rx1, rx2 = left_x2 + 12, W - pad
        self.canvas.create_rectangle(rx1, pad, rx2, top_h, fill="#090e1a", outline="#ef4444", width=2)
        self.canvas.create_text(rx1 + 12, pad + 16, text="KERNEL MEMORY SECRET KEY (OUT-OF-BOUNDS • RING 0)", fill="#f87171", font=("Consolas", 10, "bold"), anchor="w")

        bw = (rx2 - rx1 - 36) / 4
        for b in range(4):
            bx = rx1 + 12 + b * (bw + 4)
            by = pad + 34
            bh = top_h - pad - 48
            is_sel = (self.selected_byte == b)
            rec = self.recovered[b]
            self.canvas.create_rectangle(bx, by, bx + bw, by + bh, fill="#064e3b" if rec is not None else ("#2a0b11" if is_sel else "#0f172a"), outline="#facc15" if is_sel else ("#22c55e" if rec is not None else "#334155"), width=2.5 if is_sel else 1.5)
            self.canvas.create_text(bx + bw / 2, by + 16, text=f"Byte {b} (+0x10{b})", fill="#94a3b8", font=("Consolas", 8, "bold"))
            self.canvas.create_text(bx + bw / 2, by + bh * 0.55, text=f"0x{rec:X}" if rec is not None else "🔒 ??", fill="#4ade80" if rec is not None else "#f87171", font=("Consolas", 16, "bold"))
            self.canvas.create_text(bx + bw / 2, by + bh - 12, text="EXFILTRATED" if rec is not None else ("TARGETED" if is_sel else "PROTECTED"), fill="#22c55e" if rec is not None else "#64748b", font=("Consolas", 8, "bold"))

        # Bottom Box: 16-Line Probe Array RDTSC Histogram
        bot_y1, bot_y2 = top_h + 12, H - pad
        self.canvas.create_rectangle(pad, bot_y1, W - pad, bot_y2, fill="#050a14", outline="#0284c7", width=2)
        self.canvas.create_text(pad + 12, bot_y1 + 16, text="L1 COVERT CHANNEL: probe_array[0x0..0xF * 64] — RDTSC RELOAD TIMING HISTOGRAM", fill="#38bdf8", font=("Consolas", 10, "bold"), anchor="w")

        area_y = bot_y1 + 28
        area_h = max(40, bot_y2 - area_y - 24)
        col_w = (W - 2 * pad - 24) / 16
        for i in range(16):
            bx = pad + 12 + i * col_w
            w = col_w - 4
            if self.sweep_results:
                cyc = self.sweep_results[i]
                is_hit = (cyc < 80)
                bh = max(12, int(area_h * min(1.0, cyc / 320.0)))
                self.canvas.create_rectangle(bx, area_y + area_h - bh, bx + w, area_y + area_h, fill="#22c55e" if is_hit else "#334155", outline="#facc15" if is_hit else "", width=2 if is_hit else 0)
                self.canvas.create_text(bx + w / 2, area_y + area_h - bh - 8, text=f"{cyc}c", fill="#4ade80" if is_hit else "#94a3b8", font=("Consolas", 8, "bold"))
            else:
                self.canvas.create_rectangle(bx, area_y + 4, bx + w, area_y + area_h, fill="#0f172a", outline="#1e293b" if self.flushed else "#334155")
            self.canvas.create_text(bx + w / 2, bot_y2 - 10, text=f"0x{i:X}", fill="#facc15" if (self.sweep_results and self.sweep_results[i] < 80) else "#cbd5e1", font=("Consolas", 9, "bold"))

    def _update_hud(self):
        names = ["00 (Strongly NT)", "01 (Weakly NT)", "10 (Weakly Taken)", "11 (STRONGLY TAKEN)"]
        self.bht_label.config(text=f"BHT Counter: {names[self.bht_state]}", fg="#22c55e" if self.bht_state == 3 else "#facc15")
        disp = " , ".join("_" if v is None else f"{v:X}" for v in self.recovered)
        self.recovered_label.config(text=f"Recovered Secret: [ {disp} ]")
        self.rob_label.config(text=f"ROB State: {self.rob_state}")
        self._redraw_canvas()

    def select_byte(self):
        self.selected_byte = int(self.byte_var.get())
        self.flushed = False
        self.spec_leaked_nibble = None
        self.sweep_results = None
        self.rob_state = f"Targeting Byte {self.selected_byte}"
        self.status_label.config(text=f"Targeting Kernel Secret Byte {self.selected_byte}. Train BHT to 11, Flush, Fire OOB Read, then Reload!", fg="#38bdf8")
        self._update_hud()

    def train_bht(self):
        self.bht_state = min(3, self.bht_state + 1)
        play_sfx("train")
        self.rob_state = "BHT Poisoned (11)!" if self.bht_state == 3 else f"Training BHT ({self.bht_state}/3)"
        self.status_label.config(
            text="✅ BHT saturated at 11 (STRONGLY TAKEN)! Next: Step 2 — Flush arr_size & probe_array[0..15]!" if self.bht_state == 3
            else f"Executed in-bounds call (x={self.bht_state}). Keep training BHT until 11 (Strongly Taken)!",
            fg="#22c55e" if self.bht_state == 3 else "#facc15"
        )
        self._update_hud()

    def flush_probe(self):
        self.flushed = True
        play_sfx("flush")
        self.spec_leaked_nibble = None
        self.sweep_results = None
        self.rob_state = "arr_size Evicted (Ready)"
        self.status_label.config(text="✅ Evicted array1_size & probe_array[0..15] via clflush! Next: Step 3 — Fire Speculative OOB Read!", fg="#22c55e")
        self._update_hud()

    def trigger_speculative(self):
        if self.bht_state < 3:
            play_sfx("error")
            messagebox.showwarning("BHT Not Trained", "Train the 2-bit BHT predictor until it reaches 11 (STRONGLY TAKEN) first!")
            return
        if not self.flushed:
            play_sfx("error")
            messagebox.showwarning("No Speculative Window", "array1_size is still cached in L1! Flush it first (Step 2) so the bounds check stalls on DRAM.")
            return
        play_sfx("speculate")
        self.spec_leaked_nibble = self.secret_nibbles[self.selected_byte]
        self.bht_state = 2
        self.rob_state = "Rolled Back (L1 Footprint Live!)"
        self.status_label.config(text=f"⚡ Transient read leaked Byte {self.selected_byte} into L1 cache before ROB rollback! Run Step 4 (Reload Sweep)!", fg="#c084fc")
        self._update_hud()

    def reload_sweep(self):
        if self.spec_leaked_nibble is None:
            play_sfx("error")
            messagebox.showwarning("No Footprint", "Complete Steps 1 -> 2 -> 3 first to leave a transient L1 cache footprint!")
            return
        play_sfx("sweep")
        self.sweep_results = [
            random.randint(48, 68) if i == self.spec_leaked_nibble else random.randint(255, 315)
            for i in range(16)
        ]
        self.recovered[self.selected_byte] = self.spec_leaked_nibble
        hx = f"{self.spec_leaked_nibble:X}"
        self.rob_state = f"Byte {self.selected_byte} = 0x{hx}!"
        if all(v is not None for v in self.recovered):
            full_key = "".join(f"{v:X}" for v in self.recovered)
            self.status_label.config(text=f"🎯 ALL 4 KERNEL BYTES EXFILTRATED ({full_key})! Submit the 4-hex key below to unlock Section B!", fg="#22c55e")
        else:
            self.status_label.config(text=f"💥 RDTSC HIT at probe_array[0x{hx}] ({self.sweep_results[self.spec_leaked_nibble]} cyc)! Kernel Byte {self.selected_byte} = 0x{hx}. Select next byte!", fg="#22c55e")
        self._update_hud()

    def verify_secret(self):
        guess = self.key_entry.get().strip().upper()
        expected = "".join(f"{v:X}" for v in self.secret_nibbles)
        if guess == expected:
            play_sfx("success")
            self.btn_tech.config(state="normal", text="🔬 Section B: Tech Deep Dive", bg="#9333ea", fg="white")
            self.status_label.config(text="SECTION A CLEARED! Section B is now UNLOCKED — complete the Final Exam to earn Certification!", fg="#22c55e")
            self.show_section_b_checkpoint(expected)
        else:
            play_sfx("error")
            messagebox.showerror("Incorrect Secret Key", "Key mismatch! Exfiltrate all 4 kernel secret nibbles (Bytes 0–3) via the 4-step Spectre loop and submit the 4 hex characters.")

    def show_section_b_checkpoint(self, expected_key):
        dialog = tk.Toplevel(self.root)
        dialog.title("🔬 Part 4 — Final Section B Verification Exam")
        dialog.geometry("780x560")
        dialog.configure(bg="#070b14")
        dialog.transient(self.root)
        dialog.grab_set()

        header = tk.Frame(dialog, bg="#0f172a", pady=12)
        header.pack(fill="x")
        tk.Label(header, text="🔬 SECTION B FINAL EXAM: SPECTRE v1 & HARDWARE MITIGATIONS", bg="#0f172a", fg="#facc15", font=("Consolas", 12, "bold")).pack()
        tk.Label(header, text=f"Kernel Secret Exfiltrated: 0x{expected_key} — Pass both questions to earn Silicon Breach Certification!", bg="#0f172a", fg="#cbd5e1", font=("Arial", 9)).pack()

        content = tk.Frame(dialog, bg="#070b14", padx=22, pady=12)
        content.pack(fill="both", expand=True)

        tk.Label(content, text="Question 1 (Why Architectural Rollback Fails to Stop Spectre):", bg="#070b14", fg="#38bdf8", font=("Consolas", 10, "bold")).pack(anchor="w", pady=(4, 2))
        q1_var = tk.StringVar(value="")
        for k, txt in [
            ("A", "A) The CPU completely ignores the bounds check `x < array1_size`."),
            ("B", "B) Architectural rollback discards speculative registers, but does NOT revert microarchitectural L1 cache lines fetched transiently—allowing Flush+Reload (`rdtsc`) recovery."),
            ("C", "C) Speculative execution flips physical DRAM capacitors like Rowhammer.")
        ]:
            tk.Radiobutton(content, text=txt, value=k, variable=q1_var, bg="#070b14", fg="#cbd5e1", selectcolor="#1e293b", activebackground="#070b14", activeforeground="white", font=("Arial", 9), wraplength=710, justify="left").pack(anchor="w", pady=2)

        tk.Label(content, text="Question 2 (Real-World Spectre v1 Mitigation):", bg="#070b14", fg="#38bdf8", font=("Consolas", 10, "bold")).pack(anchor="w", pady=(14, 2))
        q2_var = tk.StringVar(value="")
        for k, txt in [
            ("A", "A) Inserting a serializing speculation barrier (`lfence`) or branchless index masking immediately after the bounds check."),
            ("B", "B) Disabling L1 cache ECC parity checks."),
            ("C", "C) Increasing the DRAM `tREFI` refresh interval from 64ms to 128ms.")
        ]:
            tk.Radiobutton(content, text=txt, value=k, variable=q2_var, bg="#070b14", fg="#cbd5e1", selectcolor="#1e293b", activebackground="#070b14", activeforeground="white", font=("Arial", 9), wraplength=710, justify="left").pack(anchor="w", pady=2)

        def submit():
            if q1_var.get() != "B":
                messagebox.showerror("Q1 Incorrect", "Architectural rollback restores registers, NOT microarchitectural L1 cache state!", parent=dialog)
                return
            if q2_var.get() != "A":
                messagebox.showerror("Q2 Incorrect", "`lfence` speculation barriers and branchless index masking mitigate Spectre v1!", parent=dialog)
                return
            dialog.destroy()
            play_sfx("victory")
            self.show_certification_popup(expected_key)

        btn_row = tk.Frame(dialog, bg="#070b14")
        btn_row.pack(pady=10)
        tk.Button(btn_row, text="📖 Review Section B Notes", command=self.show_tech_details, bg="#9333ea", fg="white", font=("Arial", 9, "bold"), padx=10, pady=5).pack(side="left", padx=6)
        tk.Button(btn_row, text="🏆 Verify & Claim Certification", command=submit, bg="#22c55e", fg="#070b14", font=("Arial", 10, "bold"), padx=14, pady=5).pack(side="left", padx=6)

    def show_tech_details(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("🔬 Section B: Spectre v1 Hardware Architecture & Defenses")
        dialog.geometry("820x580")
        dialog.configure(bg="#070b14")
        dialog.transient(self.root)
        tb = tk.Text(dialog, bg="#0f172a", fg="#ecf0f1", font=("Consolas", 10), padx=16, pady=16, wrap="word", relief="flat")
        tb.pack(fill="both", expand=True, padx=20, pady=12)
        tb.insert("1.0", (
            "========================================================================\n"
            " SPECTRE v1 (CVE-2017-5753): BOUNDS-CHECK BYPASS\n"
            "========================================================================\n"
            "  if (x < array1_size) {               // Stalls on DRAM after clflush!\n"
            "      uint8_t s = array1[x];           // Speculative OOB read!\n"
            "      temp &= probe_array[s * 64];     // Leaves L1 cache footprint!\n"
            "  }\n\n"
            "When `array1_size` arrives from DRAM, the Reorder Buffer (ROB) detects\n"
            "misprediction and squashes all architectural register changes—but L1\n"
            "cache state is NOT rolled back. Flushing+Reloading `probe_array` via\n"
            "`rdtsc` recovers `s`!\n\n"
            "MITIGATIONS:\n"
            "  • `lfence` speculation barriers after bounds checks\n"
            "  • Branchless array index masking (Linux `array_index_nospec`)\n"
            "  • Site Isolation (Chrome/Firefox process separation)\n"
        ))
        tb.config(state="disabled")
        tk.Button(dialog, text="Close", command=dialog.destroy, bg="#1e293b", fg="white", font=("Arial", 10)).pack(pady=(0, 10))

    def show_certification_popup(self, key):
        popup = tk.Toplevel(self.root)
        popup.title("🏆 SILICON BREACH CERTIFICATION EARNED!")
        popup.geometry("660x500")
        popup.configure(bg="#070b14")
        popup.transient(self.root)
        popup.grab_set()
        tk.Label(popup, text="🏆 SILICON BREACH CERTIFICATION 🏆", bg="#0f172a", fg="#facc15", font=("Consolas", 15, "bold"), pady=14).pack(fill="x")
        summary = (
            "ALL 4 MICROARCHITECTURAL SECURITY LABS (SECTIONS A & B) MASTERED:\n\n"
            "✔ PART 1: OpenSSL Flush+Reload Cache Side-Channel (CVE-2014-0076)\n"
            "✔ PART 2: 5-Stage RISC CPU Pipeline & The Von Neumann Memory Wall\n"
            "✔ PART 3: DDR4 Double-Sided Rowhammer Kernel PTE Takeover\n"
            f"✔ PART 4: Spectre v1 Bounds-Check Bypass (Kernel Key 0x{key} Exfiltrated)\n\n"
            "You have mastered cache timing channels, pipeline stalls, physical DRAM\n"
            "fault injection, and speculative execution attacks & defenses."
        )
        tk.Label(popup, text=summary, bg="#070b14", fg="#e2e8f0", font=("Consolas", 10), justify="left", padx=24, pady=20).pack(anchor="w")
        tk.Button(popup, text="Exit Silicon Breach Lab", command=lambda: [stop_bgm(), self.root.destroy()], bg="#22c55e", fg="#070b14", font=("Arial", 11, "bold"), padx=16, pady=6).pack(pady=10)

    def reset_lab(self):
        self._init_state()
        self.byte_var.set("0")
        self.key_entry.delete(0, tk.END)
        self.btn_tech.config(state="disabled", text="🔒 Section B (Clear Sec A First)", bg="#334155", fg="#94a3b8")
        self.status_label.config(text="Lab reset! Step 1: Train BHT 3x until 11 (Strongly Taken)!", fg="#facc15")
        self._update_hud()

    def toggle_music(self):
        if self.music_on:
            stop_bgm()
            self.music_on = False
            self.btn_audio.config(text="🔇 Audio: OFF", bg="#334155")
        else:
            if os.path.exists(self.music_path):
                start_bgm(self.music_path)
            self.music_on = True
            self.btn_audio.config(text="🔊 Audio: ON", bg="#1e293b")

    def _on_close(self):
        stop_bgm()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = SpectreV1LabGUI(root)
    root.mainloop()
