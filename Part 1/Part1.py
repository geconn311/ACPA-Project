import tkinter as tk
from tkinter import messagebox
import random
import time
import os
import sys
import subprocess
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

class InteractiveKitchen:
    def __init__(self, root):
        self.root = root
        self.root.title("Silicon Breach — Part 1: OpenSSL Flush+Reload Cache Side-Channel (CVE-2014-0076)")
        self.root.configure(bg="#070b14")

        # Launch maximized
        self.is_fullscreen = False
        try:
            self.root.state('zoomed')
        except Exception:
            self.root.geometry("1400x900")
        self.root.bind("<F11>", self._toggle_fullscreen)
        self.root.bind("<Escape>", self._exit_fullscreen)

        # Core Game State (20 shared-library memory addresses 0-19, 6 VIP secrets)
        self.all_ingredients = list(range(20))
        self.secret_ingredients = random.sample(self.all_ingredients, 6)
        # Pre-existing stale cache lines before clflush (teaches WHY Step 1 Flush is essential)
        self.prep_counter = random.sample(self.all_ingredients, 6)
        self.max_probes = 19
        self.probes_remaining = 19
        self.last_probe_info = {"addr": None, "hit": None, "cycles": None, "reloaded": False}

        # Visibility & Discovery State (NO SPOILERS: only probed addresses reveal timing!)
        self.probed_results = {}   # addr -> {"hit": bool, "cycles": int, "reloaded": bool}
        self.cache_flushed = False
        self.victim_triggered = False
        self.flush_sweep_set = -1
        self.dram_cell_bounds = {} # addr -> (x1, y1, x2, y2) for click-to-select

        # Dynamic Canvas Dimensions
        self.canvas_width = 1000
        self.canvas_height = 420
        self.token_norm_x = 0.16
        self.token_norm_y = 0.50

        # --- MAIN TWO-COLUMN LAYOUT: LEFT INSTRUCTIONS SIDEBAR + RIGHT WORKSPACE ---
        workspace = tk.Frame(root, bg="#070b14")
        workspace.pack(fill="both", expand=True)

        # Left Instructions Sidebar Pane (Always Visible — Replaces Briefing Button)
        self.instructions_pane = tk.Frame(workspace, bg="#0f172a", bd=1, relief="solid", width=290)
        self.instructions_pane.pack(side="left", fill="y", padx=(12, 6), pady=10)
        self.instructions_pane.pack_propagate(False)

        tk.Label(
            self.instructions_pane,
            text="📋 PART 1 INSTRUCTIONS",
            bg="#1e293b", fg="#38bdf8", font=("Consolas", 11, "bold"), pady=8
        ).pack(fill="x")

        inst_text_widget = tk.Text(
            self.instructions_pane,
            bg="#0f172a", fg="#e2e8f0", font=("Segoe UI", 9),
            wrap="word", relief="flat", padx=12, pady=10, highlightthickness=0
        )
        inst_text_widget.pack(fill="both", expand=True)
        part1_guide = (
            "🎯 REAL-WORLD SCENARIO\n"
            "You share a multi-tenant cloud host with a TLS server linked to libcrypto.so (OpenSSL). OS page deduplication (KSM) maps both processes to the SAME physical DRAM frames.\n\n"
            "⚙️ HARDWARE ARCHITECTURE\n"
            "• L1 Data SRAM (32KB): On-die hit (<80 cycles)\n"
            "• DDR4 DRAM (Pages 0–19): Off-chip miss (>250 cycles)\n"
            "• Unprobed T-table lines stay OPAQUE until timed via rdtsc!\n\n"
            "📋 4 ATTACK STEPS (UNLOCK SEC B)\n"
            "1. Flush Cache (clflush)\n"
            "   Evicts shared libcrypto.so lines from L1/L2/L3 to DRAM [V=0]. Skipping this leaves stale hits!\n\n"
            "2. Trigger Victim TLS Sign\n"
            "   Victim secretly accesses 6 cryptographic T-table lines, loading them into L1 SRAM.\n\n"
            "3. Probe via rdtsc (19 Budget)\n"
            "   Click any DRAM cell or pick 0–19 & click Time Access:\n"
            "   • <80 cycles = L1 HIT (Victim!)\n"
            "   • >250 cycles = DRAM MISS\n"
            "   Note: Probing a miss reloads it into L1!\n\n"
            "4. Submit & Unlock Section B\n"
            "   Submit all 6 discovered T-table indices to unlock the Section B Hardware Exam & Part 2."
        )
        inst_text_widget.insert("1.0", part1_guide)
        inst_text_widget.config(state="disabled")

        # Right Main Simulation Area
        main_pane = tk.Frame(workspace, bg="#070b14")
        main_pane.pack(side="right", fill="both", expand=True)

        # --- 1. FULL-WIDTH RESPONSIVE VECTOR CANVAS ---
        self.canvas = tk.Canvas(main_pane, bg="#070b14", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=(6, 14), pady=(10, 4))
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.canvas.bind("<Button-1>", self._on_canvas_click)

        # Audio Setup (Part 1 Scenario Track: Side-Channel Forensics Pulse)
        script_dir = os.path.dirname(os.path.abspath(__file__))
        self.music_on = True
        self.music_path = os.path.join(script_dir, "part1_sidechannel.wav")
        if os.path.exists(self.music_path):
            start_bgm(self.music_path)
        bind_button_clicks(self.root)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # --- 2. STATUS HUD ---
        hud_frame = tk.Frame(main_pane, bg="#070b14")
        hud_frame.pack(fill="x", padx=(10, 16), pady=2)

        self.budget_label = tk.Label(hud_frame, text="Probe Budget Remaining: 19 / 19", bg="#070b14", fg="#22c55e", font=("Consolas", 11, "bold"))
        self.budget_label.pack(side="left")

        self.hits_label = tk.Label(hud_frame, text="Discovered Fast Hits (<80 cyc): None yet", bg="#070b14", fg="#facc15", font=("Consolas", 10, "bold"))
        self.hits_label.pack(side="left", padx=18)

        self.timer_label = tk.Label(hud_frame, text="Hardware RDTSC Latency: -- cycles", bg="#070b14", fg="#38bdf8", font=("Consolas", 11, "bold"))
        self.timer_label.pack(side="right")

        self.status_label = tk.Label(
            main_pane,
            text="Step 1: Execute clflush to evict stale shared-page lines from L1/L2/L3 to DRAM, then trigger the victim!",
            bg="#070b14", fg="#facc15", font=("Arial", 10, "bold")
        )
        self.status_label.pack(pady=2)

        # --- 3. ATTACKER CONTROL PANEL ---
        control_frame = tk.Frame(main_pane, bg="#0f172a", bd=1, relief="solid", padx=14, pady=8)
        control_frame.pack(fill="x", padx=(6, 14), pady=5)
        control_frame.grid_columnconfigure(1, weight=1)

        header_frame = tk.Frame(control_frame, bg="#0f172a")
        header_frame.grid(row=0, column=0, columnspan=2, pady=(0, 6), sticky="ew")
        tk.Label(header_frame, text="⚡ PART 1 (SECTION A): FLUSH+RELOAD HARDWARE ATTACK CONSOLE", bg="#0f172a", fg="#38bdf8", font=("Consolas", 11, "bold")).pack(side="left")

        self.btn_audio = tk.Button(header_frame, text="🔊 Audio: ON", command=self.toggle_music, bg="#1e293b", fg="white", font=("Arial", 9, "bold"), bd=1)
        self.btn_audio.pack(side="right", padx=(4, 0))
        self.btn_tech = tk.Button(header_frame, text="🔒 Section B (Clear Sec A First)", command=self.show_tech_details, bg="#334155", fg="#94a3b8", font=("Arial", 9, "bold"), bd=1, state="disabled")
        self.btn_tech.pack(side="right", padx=(4, 0))

        # Phase 1: Flush
        self.btn_flush = tk.Button(control_frame, text="1. Flush Cache (clflush)", command=self.flush_cache, bg="#d97706", fg="white", font=("Arial", 10, "bold"), width=28)
        self.btn_flush.grid(row=1, column=0, pady=3, padx=5, sticky="w")
        tk.Label(
            control_frame,
            text="Executes unprivileged x86 clflush [va] on shared libcrypto.so/KSM pages -> DRAM [V=0].",
            bg="#0f172a", fg="#cbd5e1", font=("Consolas", 9)
        ).grid(row=1, column=1, sticky="w")

        # Phase 2: Victim Execution
        self.btn_victim = tk.Button(control_frame, text="2. Trigger Victim TLS Sign", command=self.trigger_victim, bg="#7c3aed", fg="white", font=("Arial", 10, "bold"), width=28)
        self.btn_victim.grid(row=2, column=0, pady=3, padx=5, sticky="w")
        tk.Label(
            control_frame,
            text="Victim server accesses 6 OpenSSL T-table addresses into L1 SRAM (hidden until probed!).",
            bg="#0f172a", fg="#cbd5e1", font=("Consolas", 9)
        ).grid(row=2, column=1, sticky="w")

        # Phase 3: Probe/Reload
        probe_frame = tk.Frame(control_frame, bg="#0f172a")
        probe_frame.grid(row=3, column=0, pady=3, padx=5, sticky="w")
        tk.Label(probe_frame, text="3. Probe T-Table (0-19):", bg="#0f172a", fg="white", font=("Consolas", 10)).pack(side="left")

        self.probe_spinbox = tk.Spinbox(probe_frame, from_=0, to=19, width=4, font=("Consolas", 11, "bold"))
        self.probe_spinbox.pack(side="left", padx=6)

        self.btn_probe = tk.Button(probe_frame, text="Time Access (rdtsc)", command=self.probe_ingredient, bg="#0284c7", fg="white", font=("Arial", 9, "bold"))
        self.btn_probe.pack(side="left")
        tk.Label(
            control_frame,
            text="Runs mfence; lfence; rdtsc (<80 cyc = L1 Hit, >250 = DRAM Miss). Click any DRAM cell!",
            bg="#0f172a", fg="#cbd5e1", font=("Consolas", 9)
        ).grid(row=3, column=1, sticky="w")

        # Phase 4: Submit Attack
        submit_frame = tk.Frame(main_pane, bg="#070b14")
        submit_frame.pack(fill="x", padx=(10, 16), pady=(2, 10))
        tk.Label(submit_frame, text="6 Recovered T-Table Indices (0-19):", bg="#070b14", fg="white", font=("Consolas", 10, "bold")).pack(side="left")
        self.guess_entry = tk.Entry(submit_frame, width=22, font=("Consolas", 11, "bold"))
        self.guess_entry.pack(side="left", padx=8)
        self.btn_submit = tk.Button(submit_frame, text="SUBMIT ATTACK & ENTER SECTION B", command=self.verify_attack, bg="#22c55e", fg="#070b14", font=("Arial", 10, "bold"), padx=12)
        self.btn_submit.pack(side="left")
        self.btn_reset = tk.Button(submit_frame, text="🔄 Reset Round", command=self.reset_round, bg="#334155", fg="white", font=("Arial", 9, "bold"), padx=10)
        self.btn_reset.pack(side="right")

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
            self._redraw_silicon_canvas()

    def _on_canvas_click(self, event):
        """Allow students to click any DRAM address cell (0-19) to select it for probing."""
        for addr, (x1, y1, x2, y2) in self.dram_cell_bounds.items():
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.probe_spinbox.delete(0, tk.END)
                self.probe_spinbox.insert(0, str(addr))
                self.status_label.config(text=f"Selected physical address {addr} (0x{addr:02x}) — Click 'Time Access (rdtsc)' to measure latency.", fg="#38bdf8")
                break

    # --- PROCEDURAL VECTOR HARDWARE MODEL RENDERER (ZERO SPOILERS) ---

    def _redraw_silicon_canvas(self):
        self.canvas.delete("all")
        self.dram_cell_bounds.clear()
        W = self.canvas_width
        H = self.canvas_height

        # 1. Silicon Wafer Background Grid
        grid_step = 40
        for x in range(0, W, grid_step):
            self.canvas.create_line(x, 0, x, H, fill="#0d1527", width=1)
        for y in range(0, H, grid_step):
            self.canvas.create_line(0, y, W, y, fill="#0d1527", width=1)

        # Section Boundary Coordinates
        cpu_x1, cpu_y1 = 20, 20
        cpu_x2, cpu_y2 = int(W * 0.35), H - 20

        bus_x1, bus_y1 = cpu_x2 + 12, 20
        bus_x2, bus_y2 = int(W * 0.63), H - 20

        ram_x1, ram_y1 = bus_x2 + 12, 20
        ram_x2, ram_y2 = W - 20, H - 20

        # ==============================================================
        # MODEL 1: x86_64 CPU CORE & L1 SRAM DATA CACHE (OBSERVABLE ONLY)
        # ==============================================================
        self.canvas.create_rectangle(cpu_x1, cpu_y1, cpu_x2, cpu_y2, fill="#090e1a", outline="#0284c7", width=2)
        for px in range(cpu_x1 + 10, cpu_x2 - 10, 18):
            self.canvas.create_rectangle(px, cpu_y1 - 4, px + 8, cpu_y1, fill="#eab308", outline="")
            self.canvas.create_rectangle(px, cpu_y2, px + 8, cpu_y2 + 4, fill="#eab308", outline="")

        self.canvas.create_text(cpu_x1 + (cpu_x2 - cpu_x1) // 2, cpu_y1 + 18,
                                text="CPU CORE DIE: L1 DATA SRAM (32KB • 4-SET)", fill="#38bdf8", font=("Consolas", 11, "bold"))

        set_box_y = cpu_y1 + 38
        set_height = max(42, int((cpu_y2 - set_box_y - 65) / 4))

        for s in range(4):
            sy = set_box_y + s * set_height
            # ONLY display tags that the attacker has actually PROBED (zero spoilers!)
            discovered_in_set = sorted(a for a in self.probed_results if a % 4 == s)
            hits_in_set = [a for a in discovered_in_set if self.probed_results[a]["hit"]]
            is_sweeping = (self.flush_sweep_set == s)

            if is_sweeping:
                box_border = "#f97316"
                box_fill = "#431407"
                status_col = "#fb923c"
                status_txt = "[clflush EVICTING...]"
                tags_str = "INVALIDATING SHARED LINE -> DRAM"
                data_col = "#fdba74"
            elif self.cache_flushed and not self.victim_triggered and not discovered_in_set:
                box_border = "#334155"
                box_fill = "#090f1d"
                status_col = "#ef4444"
                status_txt = "[V=0 EVICTED]"
                tags_str = "LINES: [COLD / IN DRAM]"
                data_col = "#64748b"
            elif discovered_in_set:
                box_border = "#22c55e" if hits_in_set else "#475569"
                box_fill = "#0c2340" if hits_in_set else "#0f172a"
                status_col = "#22c55e" if hits_in_set else "#f59e0b"
                status_txt = f"[{len(hits_in_set)} HIT(S) FOUND]" if hits_in_set else "[PROBED: MISS]"
                tag_items = []
                for a in discovered_in_set:
                    if self.probed_results[a]["hit"]:
                        tag_items.append(f"{a}(HIT)")
                    else:
                        tag_items.append(f"{a}(LD)")
                tags_str = "PROBED: " + ", ".join(tag_items)
                data_col = "#facc15" if hits_in_set else "#94a3b8"
            elif self.victim_triggered:
                box_border = "#7c3aed"
                box_fill = "#13102b"
                status_col = "#c084fc"
                status_txt = "[MASKED / OPAQUE]"
                tags_str = "PROBE VIA RDTSC TO INSPECT"
                data_col = "#94a3b8"
            else:
                box_border = "#d97706"
                box_fill = "#1a1408"
                status_col = "#f59e0b"
                status_txt = "[STALE / UNFLUSHED]"
                tags_str = "RUN clflush FIRST!"
                data_col = "#fbbf24"

            self.canvas.create_rectangle(cpu_x1 + 14, sy, cpu_x2 - 14, sy + set_height - 6, fill=box_fill, outline=box_border, width=2 if (is_sweeping or hits_in_set) else 1)
            self.canvas.create_rectangle(cpu_x1 + 18, sy + 4, cpu_x1 + 112, sy + set_height - 10, fill="#111c33", outline="#1e293b")
            self.canvas.create_text(cpu_x1 + 65, sy + (set_height - 6) // 2, text=f"SET {s} [0b{s:02b}]", fill="#38bdf8", font=("Consolas", 9, "bold"))
            self.canvas.create_text(cpu_x1 + 122, sy + (set_height - 6) // 2, text=status_txt, fill=status_col, font=("Consolas", 9, "bold"), anchor="w")
            self.canvas.create_text(cpu_x2 - 18, sy + (set_height - 6) // 2, text=tags_str, fill=data_col, font=("Consolas", 8, "bold"), anchor="e")

        # Core State Badge (never leaks exact counts of unprobed lines)
        if self.cache_flushed and not self.victim_triggered:
            state_col = "#22c55e"
            state_msg = "⚡ L1 STATUS: CLEAN / EVICTED (clflush) — READY FOR VICTIM"
        elif self.victim_triggered:
            found_hits = sum(1 for v in self.probed_results.values() if v["hit"])
            state_col = "#c084fc"
            state_msg = f"⚡ L1 STATUS: VICTIM RAN — {found_hits} / 6 FAST HITS DISCOVERED"
        else:
            state_col = "#f59e0b"
            state_msg = "⚠ L1 STATUS: STALE OS LINES PRESENT — FLUSH CACHE FIRST!"

        self.canvas.create_rectangle(cpu_x1 + 14, cpu_y2 - 42, cpu_x2 - 14, cpu_y2 - 12, fill="#111c33", outline=state_col, width=1.5)
        self.canvas.create_text(cpu_x1 + (cpu_x2 - cpu_x1) // 2, cpu_y2 - 27, text=state_msg, fill=state_col, font=("Consolas", 9, "bold"))

        # ==============================================================
        # MODEL 2: QPI/UPI SYSTEM BUS & RDTSC OSCILLOSCOPE
        # ==============================================================
        bus_trace_y1 = bus_y1 + 22
        bus_trace_y2 = bus_y1 + 32
        self.canvas.create_text(bus_x1 + (bus_x2 - bus_x1) // 2, bus_y1 + 10,
                                text="SHARED PHYSICAL PAGE BUS (QPI/UPI 64B LINE)", fill="#cbd5e1", font=("Consolas", 9, "bold"))
        self.canvas.create_line(cpu_x2, bus_trace_y1, ram_x1, bus_trace_y1, fill="#f59e0b", width=3)
        self.canvas.create_line(cpu_x2, bus_trace_y2, ram_x1, bus_trace_y2, fill="#f59e0b", width=3)

        if self.last_probe_info["addr"] is not None:
            pulse_x = bus_x1 + 40 + (int(self.token_norm_x * (bus_x2 - bus_x1)) % max(1, bus_x2 - bus_x1 - 80))
            self.canvas.create_rectangle(pulse_x - 10, bus_trace_y1 - 3, pulse_x + 10, bus_trace_y2 + 3, fill="#38bdf8", outline="#ffffff", width=1.5)

        # Practical clflush Explainer Banner above Oscilloscope
        info_y1 = bus_trace_y2 + 12
        info_y2 = info_y1 + 44
        self.canvas.create_rectangle(bus_x1 + 10, info_y1, bus_x2 - 10, info_y2, fill="#0c1528", outline="#334155", width=1)
        self.canvas.create_text(bus_x1 + (bus_x2 - bus_x1) // 2, info_y1 + 14,
                                text="HOW FLUSH WORKS: Shared DLL/.so or KSM -> Same Physical RAM Frame", fill="#facc15", font=("Consolas", 8, "bold"))
        self.canvas.create_text(bus_x1 + (bus_x2 - bus_x1) // 2, info_y1 + 31,
                                text="clflush [attacker_va] evicts the victim's shared line across L1/L2/L3!", fill="#94a3b8", font=("Consolas", 8))

        # RDTSC Digital Storage Oscilloscope
        inst_y1 = info_y2 + 10
        inst_y2 = bus_y2 - 12
        self.canvas.create_rectangle(bus_x1 + 10, inst_y1, bus_x2 - 10, inst_y2, fill="#050a14", outline="#0284c7", width=2)

        self.canvas.create_rectangle(bus_x1 + 14, inst_y1 + 4, bus_x2 - 14, inst_y1 + 28, fill="#0f172a", outline="")
        self.canvas.create_text(bus_x1 + 22, inst_y1 + 16, text="⏱ RDTSC HARDWARE LATENCY OSCILLOSCOPE", fill="#38bdf8", font=("Consolas", 9, "bold"), anchor="w")
        self.canvas.create_text(bus_x2 - 22, inst_y1 + 16, text="50 cyc/div", fill="#94a3b8", font=("Consolas", 8), anchor="e")

        grid_top = inst_y1 + 34
        grid_bot = inst_y2 - 14
        grid_w = max(80, (bus_x2 - 20) - (bus_x1 + 20))
        grid_h = max(80, grid_bot - grid_top)

        for gx in range(bus_x1 + 20, bus_x2 - 20, max(30, grid_w // 8)):
            self.canvas.create_line(gx, grid_top, gx, grid_bot, fill="#0f1d33", dash=(2, 4))
        for gy in range(grid_top, grid_bot, max(24, grid_h // 5)):
            self.canvas.create_line(bus_x1 + 20, gy, bus_x2 - 20, gy, fill="#0f1d33", dash=(2, 4))

        thresh_y = grid_top + int(grid_h * 0.48)
        self.canvas.create_line(bus_x1 + 20, thresh_y, bus_x2 - 20, thresh_y, fill="#eab308", dash=(4, 4), width=1.5)
        self.canvas.create_text(bus_x2 - 24, thresh_y - 8, text="THRESHOLD: ~120 CYCLES", fill="#eab308", font=("Consolas", 8, "bold"), anchor="e")

        if self.last_probe_info["addr"] is not None:
            hit = self.last_probe_info["hit"]
            cyc = self.last_probe_info["cycles"]
            reloaded = self.last_probe_info.get("reloaded", False)
            c_col = "#22c55e" if hit else "#ef4444"
            tag = "RELOADED HIT (2nd PROBE!)" if reloaded else ("L1 CACHE HIT" if hit else "DRAM MISS -> RELOADED")
            status_str = f"ADDR {self.last_probe_info['addr']} (0x{self.last_probe_info['addr']:02x}) | {cyc} CYC | {tag}"
            self.canvas.create_text(bus_x1 + (bus_x2 - bus_x1) // 2, grid_top + 16, text=status_str, fill=c_col, font=("Consolas", 9, "bold"))

            wave_baseline = grid_bot - int(grid_h * 0.24)
            wave_x1 = bus_x1 + 25
            wave_x2 = bus_x2 - 25
            mid_x = (wave_x1 + wave_x2) // 2

            if hit:
                self.canvas.create_line(
                    wave_x1, wave_baseline,
                    mid_x - 35, wave_baseline,
                    mid_x - 12, wave_baseline - int(grid_h * 0.40),
                    mid_x + 12, wave_baseline,
                    wave_x2, wave_baseline,
                    fill="#22c55e", width=3
                )
                self.canvas.create_text(mid_x, wave_baseline - int(grid_h * 0.40) - 10, text=f"⚡ FAST SRAM HIT ({cyc} cyc)", fill="#22c55e", font=("Consolas", 9, "bold"))
            else:
                self.canvas.create_line(
                    wave_x1, wave_baseline,
                    mid_x - 85, wave_baseline,
                    mid_x - 55, wave_baseline - int(grid_h * 0.30),
                    mid_x + 55, wave_baseline - int(grid_h * 0.30),
                    mid_x + 85, wave_baseline,
                    wave_x2, wave_baseline,
                    fill="#ef4444", width=3
                )
                self.canvas.create_text(mid_x, wave_baseline - int(grid_h * 0.30) - 10, text=f"⏳ DRAM BUS STALL ({cyc} cyc)", fill="#ef4444", font=("Consolas", 9, "bold"))
        else:
            self.canvas.create_text(bus_x1 + (bus_x2 - bus_x1) // 2, grid_top + 22, text="OSCILLOSCOPE READY: PROBE ANY ADDRESS (0-19)", fill="#facc15", font=("Consolas", 9, "bold"))
            self.canvas.create_text(bus_x1 + (bus_x2 - bus_x1) // 2, grid_top + 42, text="L1 HIT: <80 CYCLES  |  DRAM MISS: >250 CYCLES", fill="#94a3b8", font=("Consolas", 8))
            wave_baseline = grid_bot - int(grid_h * 0.24)
            self.canvas.create_line(bus_x1 + 25, wave_baseline, bus_x2 - 25, wave_baseline, fill="#334155", width=2)

        # ==============================================================
        # MODEL 3: DDR4 PHYSICAL DRAM DIMM MODULE (OBSERVED PROBE MAP)
        # ==============================================================
        self.canvas.create_rectangle(ram_x1, ram_y1, ram_x2, ram_y2, fill="#042f2e", outline="#14b8a6", width=2)
        for px in range(ram_x1 + 12, ram_x2 - 12, 14):
            self.canvas.create_rectangle(px, ram_y2, px + 6, ram_y2 + 6, fill="#eab308", outline="")

        self.canvas.create_text(ram_x1 + (ram_x2 - ram_x1) // 2, ram_y1 + 18,
                                text="SHARED DRAM PAGES (CLICK CELL TO SELECT)", fill="#2dd4bf", font=("Consolas", 10, "bold"))

        grid_x0 = ram_x1 + 16
        grid_y0 = ram_y1 + 38
        cell_w = max(45, int((ram_x2 - ram_x1 - 40) / 5))
        cell_h = max(34, int((ram_y2 - ram_y1 - 60) / 4))

        last_probed_addr = self.last_probe_info.get("addr")

        for i in range(20):
            c = i % 5
            r = i // 5
            cx = grid_x0 + c * cell_w
            cy = grid_y0 + r * cell_h
            x2 = cx + cell_w - 6
            y2 = cy + cell_h - 6
            self.dram_cell_bounds[i] = (cx, cy, x2, y2)

            probe_rec = self.probed_results.get(i)
            is_just_probed = (last_probed_addr == i)

            if probe_rec is None:
                # NEVER spoil unprobed addresses!
                cell_fill = "#090f1d"
                cell_outline = "#334155"
                border_w = 1
                addr_col = "#cbd5e1"
                status_text = "FLUSHED" if (self.cache_flushed and not self.victim_triggered) else "UNPROBED"
                status_col = "#64748b"
            elif probe_rec["hit"]:
                cell_fill = "#064e3b"
                cell_outline = "#facc15" if is_just_probed else "#22c55e"
                border_w = 3 if is_just_probed else 2
                addr_col = "#ffffff"
                status_text = f"HIT {probe_rec['cycles']}c"
                status_col = "#34d399"
            else:
                cell_fill = "#2d0f18"
                cell_outline = "#facc15" if is_just_probed else "#ef4444"
                border_w = 3 if is_just_probed else 1.5
                addr_col = "#fecaca"
                status_text = f"MISS {probe_rec['cycles']}c"
                status_col = "#f87171"

            self.canvas.create_rectangle(cx, cy, x2, y2, fill=cell_fill, outline=cell_outline, width=border_w)
            self.canvas.create_text((cx + x2) // 2, cy + 12, text=f"{i:02d} (0x{i:02x})", fill=addr_col, font=("Consolas", 9, "bold"))
            self.canvas.create_text((cx + x2) // 2, y2 - 12, text=status_text, fill=status_col, font=("Consolas", 8, "bold"))

        # ==============================================================
        # MODEL 4: HARDWARE EXECUTION THREAD TOKEN
        # ==============================================================
        tx = int(W * self.token_norm_x)
        ty = int(H * self.token_norm_y)
        self._draw_thread_token(tx, ty)

    def _draw_thread_token(self, cx, cy):
        r = 15
        self.canvas.create_polygon(cx, cy - r, cx + r, cy, cx, cy + r, cx - r, cy, fill="#0284c7", outline="#38bdf8", width=2, tags="token")
        ir = 7
        self.canvas.create_polygon(cx, cy - ir, cx + ir, cy, cx, cy + ir, cx - ir, cy, fill="#ffffff", outline="", tags="token")
        self.canvas.create_text(cx, cy + r + 11, text="CORE THREAD", fill="#38bdf8", font=("Consolas", 8, "bold"), tags="token")

    # --- ATTACK STATE MACHINE METHODS ---

    def _update_hits_hud(self):
        hits = sorted(a for a, v in self.probed_results.items() if v["hit"])
        if hits:
            self.hits_label.config(text=f"Discovered Fast Hits (<80 cyc): {', '.join(str(x) for x in hits)}", fg="#22c55e")
        else:
            self.hits_label.config(text="Discovered Fast Hits (<80 cyc): None yet", fg="#facc15")

    def flush_cache(self):
        """Phase 1: Execute clflush sweep across all L1/L2/L3 sets -> DRAM [V=0]."""
        play_sfx("flush")
        self._set_ui_state("disabled")
        self.prep_counter.clear()
        self.probed_results.clear()
        self.cache_flushed = True
        self.victim_triggered = False
        self.last_probe_info = {"addr": None, "hit": None, "cycles": None, "reloaded": False}
        self.token_norm_x = 0.16

        for s in range(4):
            self.flush_sweep_set = s
            self._redraw_silicon_canvas()
            self.root.update()
            time.sleep(0.06)

        self.flush_sweep_set = -1
        self._update_hits_hud()
        self._redraw_silicon_canvas()
        self.status_label.config(
            text="clflush Complete: Evicted all 20 shared 64B cache lines across L1/L2/L3 to DRAM [V=0]. Now click '2. Trigger Victim'!",
            fg="#22c55e"
        )
        self.timer_label.config(text="Hardware RDTSC Latency: -- cycles", fg="#38bdf8")
        self._set_ui_state("normal")

    def trigger_victim(self):
        """Phase 2: Victim loads its 6 secret addresses into L1 Data Cache (kept hidden until probed)."""
        play_sfx("victim")
        self._set_ui_state("disabled")
        for item in self.secret_ingredients:
            if item not in self.prep_counter:
                self.prep_counter.append(item)
        self.victim_triggered = True

        # Animate Victim Thread traversing bus to DRAM and back
        for step in range(20):
            self.token_norm_x = 0.16 + (0.80 - 0.16) * (step / 20)
            self._redraw_silicon_canvas()
            self.root.update()
            time.sleep(0.012)

        for step in range(20):
            self.token_norm_x = 0.80 - (0.80 - 0.16) * (step / 20)
            self._redraw_silicon_canvas()
            self.root.update()
            time.sleep(0.012)

        self.token_norm_x = 0.16
        self._redraw_silicon_canvas()
        if not self.cache_flushed:
            self.status_label.config(
                text="⚠ WARNING: You triggered the victim WITHOUT flushing first! Stale cache lines will cause false-positive hits!",
                fg="#ef4444"
            )
        else:
            self.status_label.config(
                text="Victim Executed! 6 secret lines are now cached in L1 SRAM (hidden). Probe addresses (0-19) with rdtsc to find <80 cyc hits!",
                fg="#c084fc"
            )
        self._set_ui_state("normal")

    def _update_budget_hud(self):
        rem = self.probes_remaining
        color = "#22c55e" if rem > 8 else "#f59e0b" if rem > 3 else "#ef4444"
        self.budget_label.config(text=f"Probe Budget Remaining: {rem} / {self.max_probes}", fg=color)

    def reset_round(self):
        self.secret_ingredients = random.sample(self.all_ingredients, 6)
        self.prep_counter = random.sample(self.all_ingredients, 6)
        self.probes_remaining = self.max_probes
        self.probed_results.clear()
        self.cache_flushed = False
        self.victim_triggered = False
        self.flush_sweep_set = -1
        self.last_probe_info = {"addr": None, "hit": None, "cycles": None, "reloaded": False}
        self.token_norm_x = 0.16
        self._update_budget_hud()
        self._update_hits_hud()
        self._redraw_silicon_canvas()
        self.status_label.config(text="Round Reset! Flush cache (clflush) first, then trigger victim and probe via rdtsc.", fg="#facc15")
        self.timer_label.config(text="Hardware RDTSC Latency: -- cycles", fg="#38bdf8")

    def probe_ingredient(self):
        """Phase 3: Measure hardware fetch latency via rdtsc."""
        if self.probes_remaining <= 0:
            self.status_label.config(text="Out of probes! Hardware security monitor flagged access threshold.", fg="#ef4444")
            messagebox.showwarning(
                "Probe Budget Depleted",
                f"You have used all {self.max_probes} probes!\nThe CPU security monitor flagged high cache contention.\n\nThe round has been reset. Flush the cache to retry!"
            )
            self.reset_round()
            return

        try:
            ingredient_id = int(self.probe_spinbox.get())
        except ValueError:
            return

        if ingredient_id not in self.all_ingredients:
            return

        self.probes_remaining -= 1
        self._update_budget_hud()
        self._set_ui_state("disabled")

        prev_rec = self.probed_results.get(ingredient_id)
        was_previously_missed = (prev_rec is not None and not prev_rec["hit"])
        is_hit = ingredient_id in self.prep_counter

        if is_hit:
            play_sfx("hit")
            cycles = random.randint(52, 76)
            self.last_probe_info = {"addr": ingredient_id, "hit": True, "cycles": cycles, "reloaded": was_previously_missed}
            if not was_previously_missed:
                self.probed_results[ingredient_id] = {"hit": True, "cycles": cycles, "reloaded": False}

            if was_previously_missed:
                self.status_label.config(
                    text=f"Probing {ingredient_id} (0x{ingredient_id:02x}): {cycles} cyc — RELOADED HIT! (Your own prior miss loaded it into L1!)",
                    fg="#f59e0b"
                )
            else:
                self.status_label.config(
                    text=f"Probing {ingredient_id} (0x{ingredient_id:02x})... FAST L1 SRAM HIT! ({cycles} cycles) -> Victim accessed this line!",
                    fg="#22c55e"
                )

            # Fast Core Hop Animation
            for _ in range(3):
                self.token_norm_y = 0.50 - 0.06
                self._redraw_silicon_canvas()
                self.root.update()
                time.sleep(0.02)
                self.token_norm_y = 0.50
                self._redraw_silicon_canvas()
                self.root.update()
                time.sleep(0.02)

            self.timer_label.config(text=f"RDTSC: {cycles} cycles - FAST L1 CACHE HIT", fg="#22c55e")
        else:
            play_sfx("miss")
            cycles = random.randint(260, 320)
            self.last_probe_info = {"addr": ingredient_id, "hit": False, "cycles": cycles, "reloaded": False}
            self.probed_results[ingredient_id] = {"hit": False, "cycles": cycles, "reloaded": False}
            self.status_label.config(
                text=f"Probing {ingredient_id} (0x{ingredient_id:02x})... SLOW DRAM MISS! ({cycles} cycles) -> Not accessed by victim (now reloaded into L1).",
                fg="#ef4444"
            )

            # Bus Traversal Animation across to DRAM and back
            for step in range(18):
                self.token_norm_x = 0.16 + (0.80 - 0.16) * (step / 18)
                self._redraw_silicon_canvas()
                self.root.update()
                time.sleep(0.014)

            time.sleep(0.14)

            for step in range(18):
                self.token_norm_x = 0.80 - (0.80 - 0.16) * (step / 18)
                self._redraw_silicon_canvas()
                self.root.update()
                time.sleep(0.014)

            self.token_norm_x = 0.16
            self.timer_label.config(text=f"RDTSC: {cycles} cycles - SLOW OFF-CHIP DRAM MISS", fg="#ef4444")
            # Hardware side-effect: probing a miss reloads the cache line into L1!
            self.prep_counter.append(ingredient_id)

        self._update_hits_hud()
        self._redraw_silicon_canvas()
        self._set_ui_state("normal")

    def verify_attack(self):
        """Phase 4: Verify the student's recovered addresses, then gate Part 2 behind Section B Checkpoint."""
        guess_str = self.guess_entry.get().strip()
        try:
            user_guess = sorted([int(x) for x in guess_str.replace(",", " ").split()])
        except ValueError:
            messagebox.showerror("Error", "Please enter 6 numbers separated by spaces (0-19).")
            return

        if len(user_guess) != 6 or len(set(user_guess)) != 6:
            messagebox.showerror("Error", f"Please enter 6 unique numbers (0-19) separated by spaces (you entered {len(user_guess)}).")
            return

        secret = sorted(self.secret_ingredients)
        if user_guess == secret:
            play_sfx("success")
            self.btn_tech.config(state="normal", text="🔬 Section B: Tech Deep Dive", bg="#9333ea", fg="white")
            self.status_label.config(text="SECTION A CLEARED! Section B is now UNLOCKED — complete the Hardware Exam to unlock Part 2.", fg="#22c55e")
            self.show_section_b_checkpoint(secret)
        else:
            self.status_label.config(text="ACCESS DENIED! Incorrect T-table footprint.", fg="#ef4444")
            messagebox.showerror(
                "Failed",
                "Access Denied.\nThe timing footprint does not match the victim's 6 accessed OpenSSL T-table indices.\nRemember to FLUSH (clflush) first, TRIGGER VICTIM TLS SIGN, and record all first-probe latencies < 80 cycles!"
            )

    def show_section_b_checkpoint(self, secret):
        """Mandatory Section B interactive hardware verification before unlocking Part 2."""
        dialog = tk.Toplevel(self.root)
        dialog.title("🔬 Part 1 — Section B Mandatory Hardware Checkpoint")
        dialog.geometry("780x620")
        dialog.configure(bg="#070b14")
        dialog.transient(self.root)
        dialog.grab_set()

        header = tk.Frame(dialog, bg="#0f172a", pady=12)
        header.pack(fill="x")
        tk.Label(header, text="🔬 SECTION B CHECKPOINT: PRACTICAL FLUSH+RELOAD MECHANICS", bg="#0f172a", fg="#facc15", font=("Consolas", 12, "bold")).pack()
        tk.Label(header, text=f"Section A Cleared! Secret Addresses Recovered: {secret} — Answer 2 hardware questions to unlock Part 2.", bg="#0f172a", fg="#cbd5e1", font=("Arial", 9)).pack()

        content = tk.Frame(dialog, bg="#070b14", padx=22, pady=12)
        content.pack(fill="both", expand=True)

        # Q1: How flushing actually works in practice
        tk.Label(content, text="Question 1 (How Unprivileged Cache Flushing / clflush Works in Practice):", bg="#070b14", fg="#38bdf8", font=("Consolas", 10, "bold")).pack(anchor="w", pady=(4, 2))
        q1_desc = "In a real Linux/Windows system, how can an unprivileged attacker's `clflush` instruction evict a VICTIM process's secret cache line?"
        tk.Label(content, text=q1_desc, bg="#070b14", fg="#e2e8f0", font=("Arial", 10), wraplength=720, justify="left").pack(anchor="w", pady=(0, 6))

        q1_var = tk.StringVar(value="")
        q1_opts = [
            ("A", "A) clflush wipes the entire physical RAM chip across all running processes."),
            ("B", "B) Both processes map a shared library (e.g., OpenSSL/libc) or deduplicated page (KSM) to the SAME physical DRAM frame, so flushing the attacker's virtual address invalidates that physical line for the victim across L1/L2/L3."),
            ("C", "C) The attacker uses clflush with Ring 0 root privileges to overwrite the victim's CPU registers.")
        ]
        for k, txt in q1_opts:
            tk.Radiobutton(content, text=txt, value=k, variable=q1_var, bg="#070b14", fg="#cbd5e1", selectcolor="#1e293b",
                           activebackground="#070b14", activeforeground="white", font=("Arial", 9), wraplength=710, justify="left").pack(anchor="w", pady=2)

        # Q2: Reload side-effect & rdtsc trace
        tk.Label(content, text="Question 2 (Timing Trace & Reload Side-Effect):", bg="#070b14", fg="#38bdf8", font=("Consolas", 10, "bold")).pack(anchor="w", pady=(14, 2))
        q2_desc = (
            "After flushing and letting the victim run, your `rdtsc` probe measures:\n"
            "  • Address 0x02: 292 cycles   |   Address 0x07: 58 cycles   |   Address 0x0B: 274 cycles\n"
            "If you immediately probe Address 0x02 a SECOND time WITHOUT calling `clflush` again, what will happen?"
        )
        tk.Label(content, text=q2_desc, bg="#070b14", fg="#e2e8f0", font=("Consolas", 9), wraplength=720, justify="left").pack(anchor="w", pady=(0, 6))

        q2_var = tk.StringVar(value="")
        q2_opts = [
            ("A", "A) Another slow ~290-cycle DRAM miss, because the victim never used 0x02."),
            ("B", "B) A fast ~60-cycle L1 cache hit (false positive!), because your first probe reloaded 0x02 from DRAM into cache."),
            ("C", "C) The CPU automatically runs clflush after every rdtsc instruction.")
        ]
        for k, txt in q2_opts:
            tk.Radiobutton(content, text=txt, value=k, variable=q2_var, bg="#070b14", fg="#cbd5e1", selectcolor="#1e293b",
                           activebackground="#070b14", activeforeground="white", font=("Arial", 9), wraplength=710, justify="left").pack(anchor="w", pady=2)

        def submit_checkpoint():
            if q1_var.get() != "B":
                messagebox.showerror("Question 1 Incorrect", "Not quite!\nHint: Review how shared libraries (.so/.dll) and KSM map two processes to the same physical DRAM frame.", parent=dialog)
                return
            if q2_var.get() != "B":
                messagebox.showerror("Question 2 Incorrect", "Not quite!\nHint: Reading an address during the Reload phase fetches it from DRAM into cache — that's why Flush+Reload must flush again each round!", parent=dialog)
                return
            messagebox.showinfo(
                "Part 1 Mastered!",
                "🎉 Part 1 (Sections A & B) Complete!\n\nYou extracted the 6 secret addresses AND mastered practical clflush shared-page eviction and rdtsc timing.\n\nLaunching Part 2 (5-Stage RISC CPU Pipeline)!",
                parent=dialog
            )
            dialog.destroy()
            self.root.destroy()
            self.launch_part_2()

        btn_row = tk.Frame(dialog, bg="#070b14")
        btn_row.pack(pady=10)
        tk.Button(btn_row, text="📖 Review Section B Tech Notes", command=self.show_tech_details, bg="#9333ea", fg="white", font=("Arial", 9, "bold"), padx=10, pady=5).pack(side="left", padx=6)
        tk.Button(btn_row, text="✔ Verify & Launch Part 2", command=submit_checkpoint, bg="#22c55e", fg="#070b14", font=("Arial", 10, "bold"), padx=14, pady=5).pack(side="left", padx=6)

    def launch_part_2(self):
        stop_bgm()
        part2_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Part 2"))
        part2_script = os.path.join(part2_dir, "Part2.py")
        if os.path.exists(part2_script):
            subprocess.run([sys.executable, part2_script], cwd=part2_dir)
        else:
            messagebox.showerror("Error", f"Could not find Part 2 script at:\n{part2_script}")

    def toggle_music(self):
        if self.music_on:
            stop_bgm()
            self.music_on = False
            self.btn_audio.config(text="🔇 Music: OFF", bg="#334155")
        else:
            if os.path.exists(self.music_path):
                start_bgm(self.music_path)
            self.music_on = True
            self.btn_audio.config(text="🔊 Music: ON", bg="#1e293b")

    def _on_close(self):
        stop_bgm()
        self.root.destroy()

    def show_instructions(self):
        msg = (
            "🎯 MISSION OBJECTIVE:\n"
            "Extract the 6 secret OpenSSL T-table indices (0–19) using a real Flush+Reload cache side-channel attack!\n\n"
            "⚙️ HARDWARE ARCHITECTURE (NO SPOILERS!):\n"
            "• CPU Core & L1 Cache = 32KB On-Die SRAM (Fast hit: <80 CPU cycles)\n"
            "• DDR4 DRAM = Off-Chip Main Memory (Slow miss: >250 CPU cycles)\n"
            "• Unprobed addresses are HIDDEN — you can only discover what the victim accessed by measuring rdtsc latency!\n\n"
            "📋 4 ATTACK STEPS:\n"
            "1. Flush Cache (clflush): Evicts all shared 64-byte cache lines from L1/L2/L3 to DRAM [V=0].\n"
            "   (Skipping this leaves stale OS lines in L1, causing false positives!)\n"
            "2. Trigger Victim: Victim secretly loads 6 shared addresses into L1 SRAM.\n"
            "3. Probe (rdtsc): Click any DRAM cell or pick 0–19 and time access (19-probe budget!).\n"
            "   • <80 cycles = L1 HIT (Victim used it!)\n"
            "   • >250 cycles = DRAM MISS (Victim did NOT use it — note: your probe reloads it into L1!)\n"
            "4. Submit & Section B: Enter all 6 hits, then pass the Section B Hardware Checkpoint to unlock Part 2!"
        )
        messagebox.showinfo("Part 1 - Mission Briefing & Instructions", msg)

    def show_tech_details(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("🔬 Section B: Hardware Architecture & Flush+Reload Deep Dive")
        dialog.geometry("820x620")
        dialog.configure(bg="#070b14")
        dialog.transient(self.root)

        header = tk.Frame(dialog, bg="#0f172a", pady=12)
        header.pack(fill="x")
        tk.Label(header, text="🔬 SECTION B: FLUSH+RELOAD HARDWARE IMPLEMENTATION", bg="#0f172a", fg="#facc15", font=("Consolas", 12, "bold")).pack()
        tk.Label(header, text="Real Silicon Microarchitecture: clflush, Shared Physical Frames, Evict+Reload, and rdtsc", bg="#0f172a", fg="#cbd5e1", font=("Arial", 9)).pack()

        text_box = tk.Text(dialog, bg="#0f172a", fg="#ecf0f1", font=("Consolas", 10), padx=16, pady=16, wrap="word", relief="flat")
        text_box.pack(fill="both", expand=True, padx=20, pady=12)

        tech_doc = (
            "========================================================================\n"
            " 1. HOW CACHE FLUSHING (clflush) WORKS ON REAL HARDWARE\n"
            "========================================================================\n"
            "In real x86 systems, an unprivileged user process executes:\n\n"
            "      clflush [virtual_address]    (or clflushopt)\n\n"
            "• What clflush actually does at the silicon level:\n"
            "  1. Evicts the 64-byte cache line containing that address from ALL\n"
            "     cache levels (L1 Data, L2, and shared L3/LLC - Last Level Cache).\n"
            "  2. Writes back any dirty data to DRAM and sets Valid bit V = 0.\n"
            "  3. Forces the next load of that physical line to stall on off-chip DRAM.\n\n"
            "• Evict+Reload (When clflush is restricted, e.g., ARM / browsers):\n"
            "  The attacker allocates an 'Eviction Set' — a set of addresses mapping\n"
            "  to the same cache set index. Looping through them triggers the CPU's\n"
            "  hardware LRU replacement policy, pushing the victim's line out to DRAM.\n\n"
            "========================================================================\n"
            " 2. SHARED MEMORY: WHY CAN THE ATTACKER FLUSH THE VICTIM'S DATA?\n"
            "========================================================================\n"
            "Flush+Reload exploits shared read-only physical memory created by:\n"
            "  • Shared Libraries (.so / .dll, e.g., OpenSSL libcrypto AES/RSA tables).\n"
            "  • Kernel Samepage Merging (KSM) / VM memory deduplication.\n"
            "Even though virtual addresses differ, the OS Page Tables map both\n"
            "processes to the EXACT SAME PHYSICAL DRAM FRAME. Flushing the attacker's\n"
            "virtual address invalidates that shared physical cache line for the victim!\n\n"
            "========================================================================\n"
            " 3. HIGH-RESOLUTION TIMING MEASUREMENT (rdtsc & SERIALIZATION FENCES)\n"
            "========================================================================\n"
            "      mfence; lfence;           // Drain store buffer & serialize pipeline\n"
            "      uint64_t t1 = __rdtsc();  // Read CPU Time-Stamp Counter\n"
            "      maccess(target_addr);     // Reload the target cache line\n"
            "      lfence;                   // Ensure load completes before 2nd rdtsc\n"
            "      uint64_t delta = __rdtsc() - t1;\n\n"
            "• Decision Threshold (~120 cycles):\n"
            "  - Cache Hit : ~40 - 80 cycles   -> VICTIM ACCESSED THIS LINE!\n"
            "  - DRAM Miss : ~200 - 350 cycles -> VICTIM DID NOT ACCESS IT\n"
            "    (Caution: your probe itself just reloaded the line into cache!)\n"
        )
        text_box.insert("1.0", tech_doc)
        text_box.config(state="disabled")

        tk.Button(dialog, text="Close Deep Dive", command=dialog.destroy, bg="#1e293b", fg="white", font=("Arial", 10)).pack(pady=(0, 10))

    def _set_ui_state(self, state):
        self.btn_flush.config(state=state)
        self.btn_victim.config(state=state)
        self.btn_probe.config(state=state)
        self.btn_submit.config(state=state)

if __name__ == "__main__":
    root = tk.Tk()
    app = InteractiveKitchen(root)
    root.mainloop()
