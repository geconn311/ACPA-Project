import tkinter as tk
from tkinter import messagebox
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

memory = [0] * 20
memory[5] = 12
memory[8] = 18
memory[16] = 25
memory[17] = 40
memory[19] = 64

ones = [1, 5, 8, 12]       # L1 Data Cache (1.0s)
threes = [3, 7, 10, 16]    # L2 Unified Cache (3.0s)
cacheLevel = [
    1 if i in ones
    else 3 if i in threes
    else 5
    for i in range(20)
]

class Instruction:
    def __init__(self, type_op, p1="x", p2="x", p3="x"):
        self.type = type_op
        self.p1 = p1
        self.p2 = p2
        self.p3 = p3
        self.result = None

    def __str__(self):
        if self.type in ["nop", "halt"]:
            return self.type
        parts = [self.type, self.p1, self.p2]
        if self.p3 != "x":
            parts.append(self.p3)
        return " ".join(parts)

nop = Instruction("nop", "x", "x", "x")
halt = Instruction("halt", "x", "x", "x")

class KitchenPipelineGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Silicon Breach — Part 2: 5-Stage RISC CPU Pipeline & Memory Wall")
        self.root.configure(bg="#070b14")

        # Launch maximized
        self.is_fullscreen = False
        try:
            self.root.state('zoomed')
        except Exception:
            self.root.geometry("1400x900")
        self.root.bind("<F11>", self._toggle_fullscreen)
        self.root.bind("<Escape>", self._exit_fullscreen)

        # Load program instructions & compute exact expected latency metrics dynamically
        self.program = self._load_program()
        self.expected_l1, self.expected_l2, self.expected_dram, self.expected_total_latency = self._compute_expected_metrics()
        self._init_cpu_state()

        # Dynamic Canvas & Animation State
        self.canvas_width = 1000
        self.canvas_height = 420
        self.anim_progress = 1.0  # 0.0 -> 1.0 within each cycle animation
        self.is_animating = False
        self.active_storage_tier = None
        self.active_mem_addr = None
        self.active_mem_val = None
        self.stage_events = {
            "if": "Idle",
            "de": "Idle",
            "ex": "Idle",
            "me": "Idle",
            "wb": "Idle",
        }
        self.flash_reg = None

        # --- MAIN TWO-COLUMN LAYOUT: LEFT INSTRUCTIONS SIDEBAR + RIGHT WORKSPACE ---
        workspace = tk.Frame(root, bg="#070b14")
        workspace.pack(fill="both", expand=True)

        # Left Instructions Sidebar Pane (Always Visible — Replaces Briefing Button)
        self.instructions_pane = tk.Frame(workspace, bg="#0f172a", bd=1, relief="solid", width=290)
        self.instructions_pane.pack(side="left", fill="y", padx=(12, 6), pady=10)
        self.instructions_pane.pack_propagate(False)

        tk.Label(
            self.instructions_pane,
            text="📋 PART 2 INSTRUCTIONS",
            bg="#1e293b", fg="#38bdf8", font=("Consolas", 11, "bold"), pady=8
        ).pack(fill="x")

        inst_text_widget = tk.Text(
            self.instructions_pane,
            bg="#0f172a", fg="#e2e8f0", font=("Segoe UI", 9),
            wrap="word", relief="flat", padx=12, pady=10, highlightthickness=0
        )
        inst_text_widget.pack(fill="both", expand=True)
        part2_guide = (
            "🎯 REAL-WORLD SCENARIO\n"
            "Profile a 5-stage in-order RISC processor executing a kernel telemetry load routine across on-die SRAM caches and off-chip DDR4 DRAM.\n\n"
            "⚙️ 5 PIPELINE STAGES\n"
            "• IF (Fetch): Loads next instruction via PC.\n"
            "• DE (Decode): Reads source registers.\n"
            "• EX (Execute): ALU math & effective addr.\n"
            "• ME ★ (Memory Wall): KEY BOTTLENECK! Services `lw` from:\n"
            "   - L1 Data SRAM: 1.0 cyc {1,5,8,12}\n"
            "   - L2 Unified SRAM: 3.0 cyc {3,7,10,16}\n"
            "   - DDR4 DRAM: 5.0 cyc STALL (all others)\n"
            "• WB (Writeback): Commits result via top WB -> DE bus.\n\n"
            "📋 3 STEPS (NO AUTOPLAY SKIP)\n"
            "1. Predict Total Stall\n"
            "   Inspect the Program Queue & Cache Map and lock in your predicted total memory stall delay to unlock stepping.\n\n"
            "2. Manual Step (4x) & ME Check\n"
            "   Step the first 4 cycles manually and identify the storage tier when the first `lw` hits ME.\n\n"
            "3. Unlock Section B\n"
            "   Complete execution to unlock Section B & Part 3."
        )
        inst_text_widget.insert("1.0", part2_guide)
        inst_text_widget.config(state="disabled")

        # Right Main Simulation Area
        main_pane = tk.Frame(workspace, bg="#070b14")
        main_pane.pack(side="right", fill="both", expand=True)

        # --- 1. FULL-WIDTH RESPONSIVE VECTOR CANVAS ---
        self.canvas = tk.Canvas(main_pane, bg="#070b14", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=(6, 14), pady=(8, 4))
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        # Audio Setup (Part 2 Scenario Track: Synchronous CPU Clockwork)
        script_dir = os.path.dirname(os.path.abspath(__file__))
        self.music_on = True
        self.music_path = os.path.join(script_dir, "part2_pipeline.wav")
        if os.path.exists(self.music_path):
            start_bgm(self.music_path)
        bind_button_clicks(self.root)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # --- 2. STATUS HUD ---
        hud_frame = tk.Frame(main_pane, bg="#070b14")
        hud_frame.pack(fill="x", padx=(10, 16), pady=2)

        self.cycle_label = tk.Label(hud_frame, text="Cycle: 0 | Cumulative Memory Delay: 0.0s", bg="#070b14", fg="#facc15", font=("Consolas", 11, "bold"))
        self.cycle_label.pack(side="left")

        self.pred_hud_label = tk.Label(hud_frame, text="Your Pre-Run Prediction: [Not Locked In]", bg="#070b14", fg="#c084fc", font=("Consolas", 10, "bold"))
        self.pred_hud_label.pack(side="left", padx=16)

        self.latency_label = tk.Label(hud_frame, text="Active ME Latency: --", bg="#070b14", fg="#38bdf8", font=("Consolas", 11, "bold"))
        self.latency_label.pack(side="right")

        self.status_label = tk.Label(
            main_pane,
            text="STEP 1: Inspect the Program Queue & Cache Address Map below, then predict Total Memory Execution Delay to unlock the CPU!",
            bg="#070b14", fg="#facc15", font=("Arial", 10, "bold")
        )
        self.status_label.pack(pady=2)

        # --- 3. PRE-RUN PREDICTION & INTERACTIVE GATE BAR ---
        pred_frame = tk.Frame(main_pane, bg="#13102b", bd=1, relief="solid", padx=12, pady=6)
        pred_frame.pack(fill="x", padx=(6, 14), pady=3)

        prog_str = "  |  ".join(str(inst) for inst in self.program if inst != halt)
        tk.Label(
            pred_frame,
            text=f"📜 PROGRAM: {prog_str}",
            bg="#13102b", fg="#38bdf8", font=("Consolas", 9, "bold")
        ).pack(anchor="w")

        pred_row = tk.Frame(pred_frame, bg="#13102b")
        pred_row.pack(fill="x", pady=(4, 0))

        tk.Label(
            pred_row,
            text="🧠 STEP 1 (PREDICT): L1={1,5,8,12} (1s), L2={3,7,10,16} (3s), DRAM=others (5s) -> Total Delay (s):",
            bg="#13102b", fg="#e2e8f0", font=("Consolas", 9, "bold")
        ).pack(side="left")

        self.pred_entry = tk.Entry(pred_row, width=7, font=("Consolas", 10, "bold"))
        self.pred_entry.pack(side="left", padx=8)

        self.btn_lock_pred = tk.Button(
            pred_row, text="🔒 Lock Prediction & Unlock CPU",
            command=self.lock_prediction, bg="#9333ea", fg="white", font=("Arial", 9, "bold"), padx=10
        )
        self.btn_lock_pred.pack(side="left", padx=4)

        # --- 4. PIPELINE STAGES HUD BOXES (ME EMPHASIZED!) ---
        pipe_outer = tk.Frame(main_pane, bg="#0f172a", bd=1, relief="solid", padx=10, pady=5)
        pipe_outer.pack(fill="x", padx=(6, 14), pady=3)

        stages = [
            ("IF", "Instruction Fetch", "fetch", "#0284c7", 1),
            ("DE", "Decode & Regs", "decode", "#d97706", 1),
            ("EX", "Execute ALU", "execute", "#9333ea", 1),
            ("ME ★", "MEMORY ACCESS (BOTTLENECK)", "memory", "#16a34a", 2),
            ("WB", "Write Back", "writeback", "#ca8a04", 1),
        ]

        self.stage_widgets = {}
        self.stage_boxes = {}
        for idx, (abbr, name, attr, col, weight) in enumerate(stages):
            box = tk.Frame(pipe_outer, bg="#111c33", bd=2 if attr == "memory" else 1, relief="solid")
            box.grid(row=0, column=idx, padx=4, pady=2, sticky="nsew")
            pipe_outer.grid_columnconfigure(idx, weight=weight)

            title_lbl = tk.Label(box, text=abbr, bg=col, fg="white", font=("Consolas", 9, "bold"))
            title_lbl.pack(fill="x")

            sub_lbl = tk.Label(box, text=name, bg="#111c33", fg="#cbd5e1" if attr == "memory" else "#64748b", font=("Arial", 7, "bold" if attr == "memory" else "normal"))
            sub_lbl.pack()

            inst_lbl = tk.Label(box, text="nop", bg="#111c33", fg="#94a3b8", font=("Consolas", 10, "bold"))
            inst_lbl.pack(pady=2)

            self.stage_widgets[attr] = inst_lbl
            self.stage_boxes[attr] = (box, title_lbl)

        # --- 5. CONTROLS & ARCHITECTURE REGISTERS ---
        ctrl_frame = tk.Frame(main_pane, bg="#070b14")
        ctrl_frame.pack(fill="x", padx=(6, 14), pady=(4, 10))

        reg_frame = tk.Frame(ctrl_frame, bg="#0f172a", bd=1, relief="solid", padx=10, pady=4)
        reg_frame.pack(side="left")

        tk.Label(reg_frame, text="REGS:", bg="#0f172a", fg="#38bdf8", font=("Consolas", 9, "bold")).pack(side="left", padx=4)
        self.pc_lbl = tk.Label(reg_frame, text="PC: 0", bg="#0f172a", fg="#facc15", font=("Consolas", 10, "bold"))
        self.pc_lbl.pack(side="left", padx=5)
        self.r1_lbl = tk.Label(reg_frame, text="r1: --", bg="#0f172a", fg="white", font=("Consolas", 10))
        self.r1_lbl.pack(side="left", padx=5)
        self.r2_lbl = tk.Label(reg_frame, text="r2: --", bg="#0f172a", fg="white", font=("Consolas", 10))
        self.r2_lbl.pack(side="left", padx=5)
        self.r3_lbl = tk.Label(reg_frame, text="r3: --", bg="#0f172a", fg="white", font=("Consolas", 10))
        self.r3_lbl.pack(side="left", padx=5)

        btn_box = tk.Frame(ctrl_frame, bg="#070b14")
        btn_box.pack(side="right")

        # Anti-Bypass: CPU buttons locked until prediction is submitted; Auto Run stays locked until user manually steps!
        self.btn_step = tk.Button(btn_box, text="⏩ Step Next Cycle", command=self.step_cycle, bg="#0284c7", fg="white", font=("Arial", 10, "bold"), padx=10, state="disabled")
        self.btn_step.pack(side="left", padx=4)

        self.btn_auto = tk.Button(btn_box, text="🔒 Auto Run (Step 4x First)", command=self.toggle_auto_run, bg="#334155", fg="#94a3b8", font=("Arial", 9, "bold"), padx=8, state="disabled")
        self.btn_auto.pack(side="left", padx=4)

        self.btn_reset = tk.Button(btn_box, text="🔄 Reset", command=self.reset_pipeline, bg="#475569", fg="white", font=("Arial", 9, "bold"), padx=8)
        self.btn_reset.pack(side="left", padx=4)

        self.btn_audio = tk.Button(btn_box, text="🔊 Music", command=self.toggle_music, bg="#1e293b", fg="white", font=("Arial", 9, "bold"), padx=8)
        self.btn_audio.pack(side="left", padx=4)

        self.btn_tech = tk.Button(btn_box, text="🔒 Section B", command=self.show_tech_details, bg="#334155", fg="#94a3b8", font=("Arial", 9, "bold"), padx=8, state="disabled")
        self.btn_tech.pack(side="left", padx=4)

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
            self._redraw_pipeline_canvas()

    def _load_program(self):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        prog_path = os.path.join(script_dir, "ACPAtext.txt")
        instructions = []
        if os.path.exists(prog_path):
            with open(prog_path, "r") as f:
                for line in f:
                    parts = line.strip().split()
                    if not parts or parts[0].startswith("#"):
                        continue
                    while len(parts) < 4:
                        parts.append("x")
                    instructions.append(Instruction(parts[0], parts[1], parts[2], parts[3]))
        else:
            instructions = [
                Instruction("lw", "r1", "5", "x"),
                Instruction("lw", "r2", "16", "x"),
                Instruction("lw", "r3", "17", "x"),
                Instruction("add", "r3", "r1", "r2"),
                Instruction("lw", "r1", "8", "x"),
                Instruction("lw", "r2", "19", "x"),
            ]
        instructions.append(halt)
        return instructions

    def _compute_expected_metrics(self):
        l1 = l2 = dram = 0
        total = 0.0
        for inst in self.program:
            if inst.type == "lw":
                try:
                    addr = int(inst.p2)
                    d = cacheLevel[addr]
                    total += d
                    if d == 1:
                        l1 += 1
                    elif d == 3:
                        l2 += 1
                    else:
                        dram += 1
                except (ValueError, IndexError):
                    pass
        return l1, l2, dram, total

    def _init_cpu_state(self):
        self.cycle = 0
        self.pc = 0
        self.r1 = None
        self.r2 = None
        self.r3 = None
        self.fetch = nop
        self.decode = nop
        self.execute = nop
        self.memory = nop
        self.writeback = nop
        self.jumper = 0
        self.completed = False
        self.is_auto = False
        self.prediction_locked = False
        self.predicted_latency = None
        self.manual_steps_taken = 0
        self.cumulative_mem_latency = 0.0
        self.observed_l1 = 0
        self.observed_l2 = 0
        self.observed_dram = 0
        self.mid_checkpoint_passed = False

    def lock_prediction(self):
        """Anti-bypass Step 1: Student must analyze the program and lock in a latency prediction before stepping."""
        raw = self.pred_entry.get().strip()
        try:
            val = float(raw)
            if val < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid Prediction", "Please enter a valid number in seconds (e.g., 15.0) before unlocking the CPU.")
            return

        self.predicted_latency = val
        self.prediction_locked = True
        play_sfx("lock")
        self.pred_entry.config(state="disabled")
        self.btn_lock_pred.config(state="disabled", text="✔ Prediction Locked", bg="#16a34a")
        self.pred_hud_label.config(text=f"Your Prediction: {val:.1f}s (Testing live!)", fg="#34d399")
        self.btn_step.config(state="normal")
        self.status_label.config(
            text="Prediction locked! Manually step the first 4 cycles to watch IF -> DE -> EX -> ME in action before Auto Run unlocks.",
            fg="#38bdf8"
        )
        self._redraw_pipeline_canvas()

    def reset_pipeline(self):
        self.is_auto = False
        self.is_animating = False
        self._init_cpu_state()
        self.active_storage_tier = None
        self.active_mem_addr = None
        self.active_mem_val = None
        self.flash_reg = None
        self.anim_progress = 1.0
        self.stage_events = {k: "Idle" for k in self.stage_events}

        self.pred_entry.config(state="normal")
        self.pred_entry.delete(0, tk.END)
        self.btn_lock_pred.config(state="normal", text="🔒 Lock Prediction & Unlock CPU", bg="#9333ea")
        self.pred_hud_label.config(text="Your Pre-Run Prediction: [Not Locked In]", fg="#c084fc")

        self.cycle_label.config(text="Cycle: 0 | Cumulative Memory Delay: 0.0s")
        self.status_label.config(text="Pipeline reset. Lock in your Total Memory Delay prediction first to unlock stepping!", fg="#facc15")
        self.latency_label.config(text="Active ME Latency: --")
        self.btn_step.config(state="disabled")
        self.btn_auto.config(text="🔒 Auto Run (Step 4x First)", bg="#334155", fg="#94a3b8", state="disabled")
        self._update_hud_labels()
        self._redraw_pipeline_canvas()

    # --- PROCEDURAL VECTOR 5-STAGE RISC PIPELINE RENDERER (ALL-STAGE ANIMATIONS + ME EMPHASIS) ---

    def _redraw_pipeline_canvas(self):
        self.canvas.delete("all")
        W = self.canvas_width
        H = self.canvas_height
        t = self.anim_progress

        # 1. Silicon Wafer Background Grid
        for x in range(0, W, 40):
            self.canvas.create_line(x, 0, x, H, fill="#0d1527", width=1)
        for y in range(0, H, 40):
            self.canvas.create_line(0, y, W, y, fill="#0d1527", width=1)

        # 2. Main Datapath Geometry — Emphasize ME (Memory Access) width!
        top_y = 42
        stage_h = max(116, int(H * 0.43))
        total_w = W - 80
        # Weights: IF=1.0, DE=1.0, EX=1.0, ME=1.45 (Emphasized!), WB=1.0 -> sum = 5.45
        weights = [1.0, 1.0, 1.0, 1.45, 1.0]
        w_sum = sum(weights)
        gap = 18
        usable_w = total_w - 4 * gap

        stage_rects = []
        cur_x = 40
        for wt in weights:
            sw = int(usable_w * (wt / w_sum))
            stage_rects.append((cur_x, sw))
            cur_x += sw + gap

        # Top Writeback Feedback Loop Bus (WB -> DE)
        de_cx = stage_rects[1][0] + stage_rects[1][1] // 2
        wb_cx = stage_rects[4][0] + stage_rects[4][1] // 2
        wb_active = str(self.writeback) not in ["nop", "halt", "x"]
        self.canvas.create_line(
            wb_cx, top_y, wb_cx, top_y - 20, de_cx, top_y - 20, de_cx, top_y,
            fill="#facc15" if wb_active else "#475569", width=3 if wb_active else 1.5, dash=(6, 4)
        )
        self.canvas.create_text((wb_cx + de_cx) // 2, top_y - 30, text="WRITEBACK FEEDBACK BUS: RegWrite (WB -> DE)", fill="#facc15", font=("Consolas", 8, "bold"))

        # Animated WB -> DE feedback packet!
        if wb_active and t < 1.0:
            fb_x = int(wb_cx - (wb_cx - de_cx) * t)
            self.canvas.create_oval(fb_x - 7, top_y - 27, fb_x + 7, top_y - 13, fill="#facc15", outline="#ffffff", width=2)

        # Main Interstage Pipeline Wire
        wire_y = top_y + stage_h // 2
        self.canvas.create_line(20, wire_y, W - 20, wire_y, fill="#1e3a5f", width=4)

        stage_defs = [
            ("IF", "Fetch", str(self.fetch), f"PC: {self.pc}", "#0284c7", "if"),
            ("DE", "Decode", str(self.decode), f"r1:{self.r1 if self.r1 is not None else '--'} r2:{self.r2 if self.r2 is not None else '--'}", "#d97706", "de"),
            ("EX", "Execute ALU", str(self.execute), "ALU Datapath", "#9333ea", "ex"),
            ("ME ★", "MEMORY ACCESS (KEY STAGE)", str(self.memory), f"Addr: {self.active_mem_addr if self.active_mem_addr is not None else '--'} | Delay: {self.active_storage_tier or 0}s", "#16a34a", "me"),
            ("WB", "Writeback", str(self.writeback), f"Commit r3:{self.r3 if self.r3 is not None else '--'}", "#ca8a04", "wb"),
        ]

        for idx, (abbr, name, inst, sub, col, key) in enumerate(stage_defs):
            sx, sw = stage_rects[idx]
            is_active = (inst not in ["nop", "halt", "x"])
            is_me = (key == "me")
            pulse_glow = is_active and (t < 0.95)
            border_col = "#ffffff" if (pulse_glow and int(t * 10) % 2 == 0) else (col if is_active else ("#166534" if is_me else "#334155"))

            # Stage Box
            box_fill = "#071a12" if (is_me and is_active) else ("#0d182d" if is_active else "#090e1a")
            self.canvas.create_rectangle(sx, top_y, sx + sw, top_y + stage_h, fill=box_fill, outline=border_col, width=3 if (is_me and is_active) else (2 if is_active else 1))

            # Header bar
            self.canvas.create_rectangle(sx, top_y, sx + sw, top_y + 26, fill=col if is_active else "#1e293b", outline="")
            self.canvas.create_text(sx + sw // 2, top_y + 13, text=f"{abbr} ({name})", fill="white", font=("Consolas", 9, "bold"))

            # Instruction & Event Readout
            self.canvas.create_text(sx + sw // 2, top_y + 46, text=inst, fill="#facc15" if is_active else "#64748b", font=("Consolas", 11, "bold"))
            self.canvas.create_text(sx + sw // 2, top_y + 66, text=sub, fill="#cbd5e1" if is_active else "#64748b", font=("Consolas", 8))

            # Live Stage Event Pill (Makes EVERY stage's activity unmistakable!)
            evt_txt = self.stage_events.get(key, "Idle")
            evt_bg = "#1e293b" if not is_active else col
            self.canvas.create_rectangle(sx + 8, top_y + stage_h - 26, sx + sw - 8, top_y + stage_h - 6, fill=evt_bg, outline="")
            self.canvas.create_text(sx + sw // 2, top_y + stage_h - 16, text=evt_txt, fill="white" if is_active else "#64748b", font=("Consolas", 8, "bold"))

            # Per-Stage Visual Hardware Animations!
            if key == "if" and is_active:
                # Animated fetch packet entering IF from left edge (I-Cache)
                px = int(sx + 8 + (sw - 16) * t)
                self.canvas.create_oval(px - 6, top_y + 82, px + 6, top_y + 94, fill="#38bdf8", outline="#ffffff", width=1.5)
            elif key == "de" and is_active:
                # Animated register-read signal bar expanding across DE
                bar_w = int((sw - 24) * t)
                self.canvas.create_rectangle(sx + 12, top_y + 82, sx + 12 + bar_w, top_y + 92, fill="#f59e0b", outline="")
            elif key == "ex":
                # Animated Vector ALU Wedge (\___/) pulsing when EX is active
                alu_cx = sx + sw // 2
                alu_cy = top_y + stage_h - 42
                alu_fill = "#a855f7" if (is_active and t < 0.85) else ("#581c87" if is_active else "#1e293b")
                self.canvas.create_polygon(
                    alu_cx - 38, alu_cy - 12,
                    alu_cx + 38, alu_cy - 12,
                    alu_cx + 24, alu_cy + 12,
                    alu_cx - 24, alu_cy + 12,
                    fill=alu_fill, outline="#e9d5ff" if is_active else "#475569", width=2 if is_active else 1
                )
                self.canvas.create_text(alu_cx, alu_cy, text="ALU ⚡" if is_active else "ALU", fill="white", font=("Consolas", 8, "bold"))
            elif key == "me" and is_active:
                # Live ME Stall / Bus Progress Meter inside the emphasized ME box!
                bar_x1, bar_x2 = sx + 14, sx + sw - 14
                bar_y1, bar_y2 = top_y + 78, top_y + 94
                self.canvas.create_rectangle(bar_x1, bar_y1, bar_x2, bar_y2, fill="#090e1a", outline="#334155")
                fill_col = "#22c55e" if self.active_storage_tier == 1 else "#f59e0b" if self.active_storage_tier == 3 else "#ef4444" if self.active_storage_tier == 5 else "#38bdf8"
                self.canvas.create_rectangle(bar_x1 + 2, bar_y1 + 2, bar_x1 + 2 + int((bar_x2 - bar_x1 - 4) * t), bar_y2 - 2, fill=fill_col, outline="")
                if self.active_storage_tier == 5:
                    self.canvas.create_text((bar_x1 + bar_x2) // 2, (bar_y1 + bar_y2) // 2, text="⚠ DRAM MEMORY WALL STALL!", fill="white", font=("Consolas", 8, "bold"))
            elif key == "wb" and is_active:
                # Commit flash indicator
                ring_r = int(6 + 8 * t)
                self.canvas.create_oval(sx + sw // 2 - ring_r, top_y + 88 - ring_r, sx + sw // 2 + ring_r, top_y + 88 + ring_r, outline="#facc15", width=2)

            # Interstage Pipeline Latches + Animated Latch Transfer Arrows
            if idx < 4:
                lx = sx + sw + 3
                self.canvas.create_rectangle(lx, top_y + 12, lx + 12, top_y + stage_h - 12, fill="#1e293b", outline="#38bdf8" if is_active else "#475569")
                latch_names = ["IF/ID", "ID/EX", "EX/ME", "ME/WB"]
                self.canvas.create_text(lx + 6, top_y + stage_h // 2, text=latch_names[idx].replace("/", "\n"), fill="#cbd5e1" if is_active else "#64748b", font=("Consolas", 6, "bold"), justify="center")

        # 3. Storage Hierarchy Interconnect (Bottom 42% of canvas — Strongly Connected to ME!)
        me_sx, me_sw = stage_rects[3]
        mem_stage_cx = me_sx + me_sw // 2
        bottom_y0 = top_y + stage_h + 24
        tier_h = max(84, H - bottom_y0 - 16)
        tier_w = max(180, int((W - 80) / 3))

        # Bus drop from ME to Memory Controller Router
        bus_mid_y = top_y + stage_h + 12
        me_bus_col = "#22c55e" if self.active_storage_tier == 1 else "#f59e0b" if self.active_storage_tier == 3 else "#ef4444" if self.active_storage_tier == 5 else "#16a34a"
        self.canvas.create_line(mem_stage_cx, top_y + stage_h, mem_stage_cx, bus_mid_y, fill=me_bus_col, width=3)
        router_x1 = 40 + (tier_w - 20) // 2
        router_x2 = 40 + 2 * tier_w + (tier_w - 20) // 2
        self.canvas.create_line(router_x1, bus_mid_y, router_x2, bus_mid_y, fill=me_bus_col, width=2.5)

        tiers = [
            ("L1 DATA SRAM (On-Die 32KB)", "1.0 Cycle Hit", "#22c55e", 1, "Addresses: 1, 5, 8, 12  |  Fast On-Die SRAM"),
            ("L2 UNIFIED SRAM (On-Die 512KB)", "3.0 Cycles Hit", "#f59e0b", 3, "Addresses: 3, 7, 10, 16  |  Mid-Level Cache"),
            ("OFF-CHIP DDR4 DRAM (DIMM Bank)", "5.0 Cycles STALL", "#ef4444", 5, "All Other Addresses (17, 19)  |  Memory Wall")
        ]

        active_tier_cx = None
        for tidx, (title, delay, col, t_id, desc) in enumerate(tiers):
            tx = 40 + tidx * tier_w
            tw = tier_w - 20
            tier_cx = tx + tw // 2
            is_tier_active = (self.active_storage_tier == t_id)
            if is_tier_active:
                active_tier_cx = tier_cx

            self.canvas.create_line(tier_cx, bus_mid_y, tier_cx, bottom_y0, fill=col if is_tier_active else "#334155", width=3 if is_tier_active else 1)

            box_bg = "#0a2217" if (is_tier_active and t_id == 1) else "#261907" if (is_tier_active and t_id == 3) else "#2a0b11" if (is_tier_active and t_id == 5) else "#090e1a"
            self.canvas.create_rectangle(tx, bottom_y0, tx + tw, bottom_y0 + tier_h, fill=box_bg, outline=col if is_tier_active else "#334155", width=3 if is_tier_active else 1)
            self.canvas.create_rectangle(tx, bottom_y0, tx + tw, bottom_y0 + 24, fill=col if is_tier_active else "#111c33", outline="")
            self.canvas.create_text(tier_cx, bottom_y0 + 12, text=title, fill="white" if is_tier_active else "#cbd5e1", font=("Consolas", 9, "bold"))
            self.canvas.create_text(tier_cx, bottom_y0 + 42, text=delay, fill=col, font=("Consolas", 10, "bold"))
            self.canvas.create_text(tier_cx, bottom_y0 + 62, text=desc, fill="#cbd5e1" if is_tier_active else "#94a3b8", font=("Consolas", 8))

            if is_tier_active and self.active_mem_addr is not None:
                self.canvas.create_text(tier_cx, bottom_y0 + tier_h - 12, text=f"⚡ FETCHING ADDR {self.active_mem_addr} -> VAL {self.active_mem_val}", fill="#facc15", font=("Consolas", 9, "bold"))

        # Animated Data Packet Traveling Along ME <-> Storage Hierarchy Bus!
        if active_tier_cx is not None:
            # Outbound (0 -> 0.5): ME -> bus -> Tier; Return (0.5 -> 1.0): Tier -> bus -> ME
            if t <= 0.5:
                frac = t / 0.5
                px = int(mem_stage_cx + (active_tier_cx - mem_stage_cx) * frac)
                py = int((top_y + stage_h) + (bottom_y0 + 15 - (top_y + stage_h)) * frac)
            else:
                frac = (t - 0.5) / 0.5
                px = int(active_tier_cx + (mem_stage_cx - active_tier_cx) * frac)
                py = int((bottom_y0 + 15) + ((top_y + stage_h) - (bottom_y0 + 15)) * frac)
            self._draw_thread_token(px, py, me_bus_col)

    def _draw_thread_token(self, cx, cy, col="#0284c7"):
        r = 12
        self.canvas.create_polygon(cx, cy - r, cx + r, cy, cx, cy + r, cx - r, cy, fill=col, outline="#ffffff", width=2, tags="token")
        ir = 5
        self.canvas.create_polygon(cx, cy - ir, cx + ir, cy, cx, cy + ir, cx - ir, cy, fill="#ffffff", outline="", tags="token")

    # --- PIPELINE STEP & ANTI-BYPASS SIMULATION METHODS ---

    def toggle_auto_run(self):
        if not self.prediction_locked or self.manual_steps_taken < 4:
            return
        if self.is_auto:
            self.is_auto = False
            self.btn_auto.config(text="▶ Auto Run", bg="#22c55e", fg="#070b14")
        else:
            self.is_auto = True
            self.btn_auto.config(text="⏸ Pause", bg="#f59e0b", fg="#070b14")
            self._auto_step()

    def _auto_step(self):
        if not self.is_auto or self.completed:
            return
        finished = self.step_cycle()
        if not finished and self.is_auto:
            self.root.after(250, self._auto_step)

    def _ask_mid_pipeline_tier_check(self, addr, actual_delay):
        """Interactive mid-run check when the first lw enters ME: confirms student reads the storage hierarchy."""
        dialog = tk.Toplevel(self.root)
        dialog.title("⚡ Interactive ME Stage Checkpoint")
        dialog.geometry("540x300")
        dialog.configure(bg="#070b14")
        dialog.transient(self.root)
        dialog.grab_set()

        tk.Label(dialog, text="⚡ MEMORY ACCESS (ME) STAGE INTERRUPT!", bg="#0f172a", fg="#facc15", font=("Consolas", 11, "bold"), pady=10).pack(fill="x")
        tk.Label(
            dialog,
            text=f"Instruction `lw` just entered the ME stage targeting Address {addr}.\n"
                 f"Look at the Memory Hierarchy Map on the canvas (L1 / L2 / DRAM).\n"
                 f"Which storage tier will service Address {addr}, and what is its stall delay?",
            bg="#070b14", fg="#e2e8f0", font=("Arial", 10), justify="left", padx=16, pady=10
        ).pack(anchor="w")

        choice = tk.IntVar(value=0)
        tk.Radiobutton(dialog, text="L1 Data SRAM (On-Die) — 1 Cycle Latency", variable=choice, value=1, bg="#070b14", fg="#22c55e", selectcolor="#1e293b", font=("Consolas", 10, "bold")).pack(anchor="w", padx=24, pady=3)
        tk.Radiobutton(dialog, text="L2 Unified SRAM — 3 Cycles Latency", variable=choice, value=3, bg="#070b14", fg="#f59e0b", selectcolor="#1e293b", font=("Consolas", 10, "bold")).pack(anchor="w", padx=24, pady=3)
        tk.Radiobutton(dialog, text="Off-Chip DDR4 DRAM — 5 Cycles STALL", variable=choice, value=5, bg="#070b14", fg="#ef4444", selectcolor="#1e293b", font=("Consolas", 10, "bold")).pack(anchor="w", padx=24, pady=3)

        def check_tier():
            if choice.get() == actual_delay:
                self.mid_checkpoint_passed = True
                messagebox.showinfo("Correct!", f"✔ Exact match! Address {addr} hits that tier with a {actual_delay:.1f}s delay.\nAuto Run is now unlocked for the rest of the trace (you can still step manually!).", parent=dialog)
                dialog.destroy()
            else:
                messagebox.showerror("Try Again", f"Check the Address Map on the bottom of the canvas for Address {addr}!", parent=dialog)

        tk.Button(dialog, text="✔ Verify Storage Tier", command=check_tier, bg="#22c55e", fg="#070b14", font=("Arial", 10, "bold"), padx=12, pady=5).pack(pady=12)
        self.root.wait_window(dialog)

    def _animate_cycle(self, frames=10, step_delay=0.028):
        self.is_animating = True
        for f in range(1, frames + 1):
            self.anim_progress = f / frames
            self._redraw_pipeline_canvas()
            self.root.update()
            time.sleep(step_delay)
        self.anim_progress = 1.0
        self.is_animating = False

    def step_cycle(self):
        if self.completed or self.is_animating:
            return self.completed

        if not self.prediction_locked:
            messagebox.showwarning("Lock Prediction First", "Please enter and lock in your Total Memory Delay prediction before stepping the CPU!")
            return False

        self.cycle += 1
        self.manual_steps_taken += 1
        cycle_msg = f"Cycle {self.cycle}: "
        latency_str = "--"
        self.flash_reg = None

        # Check halt at writeback
        if self.writeback == halt:
            play_sfx("success")
            self.completed = True
            self.is_auto = False
            self.status_label.config(text="Pipeline Complete! Complete Section B Verification to unlock Part 3.", fg="#22c55e")
            self.btn_step.config(state="disabled")
            self.btn_auto.config(state="disabled")
            self.root.after(400, self.on_pipeline_completed)
            return True

        # Reset event descriptions for this cycle
        self.stage_events = {k: "Idle (nop)" for k in self.stage_events}

        # 1. WB Phase: Commit to Register
        if self.writeback.type in ["add", "sub", "and", "or"]:
            if self.writeback.p1 in ["r1", "r2", "r3"]:
                setattr(self, self.writeback.p1, self.writeback.result)
                self.flash_reg = self.writeback.p1
                self.stage_events["wb"] = f"Commit {self.writeback.p1}={self.writeback.result}"
        elif self.writeback.type == "lw":
            self.stage_events["wb"] = f"Retire {self.writeback.p1}"
        elif self.writeback.type == "beq":
            if self.jumper == 1:
                try:
                    self.pc = int(self.writeback.p1) - 1
                except ValueError:
                    pass
            self.jumper = 0
            self.stage_events["wb"] = "Branch Commit"

        # 2. ME Phase: Storage Hierarchy Access (EMPHASIZED!)
        if self.memory.type == "lw":
            try:
                addr = int(self.memory.p2)
                access_delay = cacheLevel[addr]
                val = memory[addr]

                # Interactive mid-pipeline check on the very first ME access!
                if not self.mid_checkpoint_passed and not getattr(self, "_skip_interactive_modals", False):
                    play_sfx("interrupt")
                    self._ask_mid_pipeline_tier_check(addr, access_delay)

                self.active_storage_tier = access_delay
                self.active_mem_addr = addr
                self.active_mem_val = val
                self.cumulative_mem_latency += access_delay

                if access_delay == 1:
                    self.observed_l1 += 1
                    tier_name = "L1 Hit (1.0s)"
                    play_sfx("step_l1")
                elif access_delay == 3:
                    self.observed_l2 += 1
                    tier_name = "L2 Hit (3.0s)"
                    play_sfx("step_l2")
                else:
                    self.observed_dram += 1
                    tier_name = "DRAM STALL (5.0s)"
                    play_sfx("step_dram")

                latency_str = f"{access_delay:.1f}s ({tier_name})"
                self.stage_events["me"] = f"Addr {addr} -> {tier_name}"
                cycle_msg += f"ME fetched addr {addr} [{tier_name}]. "

                if self.memory.p1 in ["r1", "r2", "r3"]:
                    setattr(self, self.memory.p1, val)
            except (ValueError, IndexError):
                pass
        else:
            self.active_storage_tier = None
            self.active_mem_addr = None
            self.active_mem_val = None
            if self.memory.type not in ["nop", "halt"]:
                self.stage_events["me"] = "Bypass (No Mem)"

        # 3. EX Phase: ALU Operations
        if self.execute.type in ["add", "sub", "and", "or", "beq"]:
            s1 = getattr(self, self.execute.p2, 0) or 0
            s2 = getattr(self, self.execute.p3, 0) or 0
            if self.execute.type == "add":
                self.execute.result = s1 + s2
                self.stage_events["ex"] = f"ALU: {s1}+{s2}={self.execute.result}"
            elif self.execute.type == "sub":
                self.execute.result = s1 - s2
                self.stage_events["ex"] = f"ALU: {s1}-{s2}={self.execute.result}"
            elif self.execute.type == "and":
                self.execute.result = s1 & s2
                self.stage_events["ex"] = f"ALU: {s1}&{s2}={self.execute.result}"
            elif self.execute.type == "or":
                self.execute.result = s1 | s2
                self.stage_events["ex"] = f"ALU: {s1}|{s2}={self.execute.result}"
            elif self.execute.type == "beq":
                if s1 - s2 == 0:
                    self.jumper = 1
                self.stage_events["ex"] = f"ALU: cmp {s1}=={s2}"
        elif self.execute.type == "lw":
            self.stage_events["ex"] = f"Addr Gen: #{self.execute.p2}"

        # 4. DE Phase
        if self.decode.type not in ["nop", "halt"]:
            self.stage_events["de"] = f"Decode '{self.decode.type}'"

        # 5. IF Phase label (before shift)
        if self.fetch.type not in ["nop", "halt"]:
            self.stage_events["if"] = f"Fetched '{self.fetch}'"

        # Animate ALL active stages this cycle!
        anim_delay = 0.045 if self.active_storage_tier == 5 else (0.032 if self.active_storage_tier == 3 else 0.022)
        self._animate_cycle(frames=10, step_delay=anim_delay)

        # Advance Pipeline Latches to next cycle
        self.writeback = self.memory
        self.memory = self.execute
        self.execute = self.decode
        self.decode = self.fetch

        if self.pc < len(self.program):
            self.fetch = self.program[self.pc]
            self.pc += 1
            cycle_msg += f"IF fetched '{self.fetch}'."
        else:
            self.fetch = halt
            cycle_msg += "Program ended; fetched 'halt'."

        # Unlock Auto Run after 4 manual steps + interactive ME check
        if self.manual_steps_taken >= 4 and self.btn_auto["state"] == "disabled" and not self.completed:
            self.btn_auto.config(state="normal", text="▶ Auto Run", bg="#22c55e", fg="#070b14")

        self._update_hud_labels(cycle_msg, latency_str)
        self._redraw_pipeline_canvas()

        if self.writeback == halt and self.memory == halt and self.execute == halt:
            self.completed = True
            self.is_auto = False
            self.status_label.config(text="Pipeline Complete: Program halted! Solve Section B Checkpoint to unlock Part 3.", fg="#22c55e")
            self.btn_step.config(state="disabled")
            self.btn_auto.config(state="disabled")
            self.root.after(400, self.on_pipeline_completed)
            return True

        return False

    def _update_hud_labels(self, msg="", latency="--"):
        self.cycle_label.config(text=f"Cycle: {self.cycle} | Cumulative Memory Delay: {self.cumulative_mem_latency:.1f}s")
        if msg:
            self.status_label.config(text=msg)
        self.latency_label.config(text=f"Active ME Latency: {latency}")

        self.pc_lbl.config(text=f"PC: {self.pc}")
        self.r1_lbl.config(text=f"r1: {self.r1 if self.r1 is not None else '--'}", fg="#facc15" if self.flash_reg == "r1" else "white")
        self.r2_lbl.config(text=f"r2: {self.r2 if self.r2 is not None else '--'}", fg="#facc15" if self.flash_reg == "r2" else "white")
        self.r3_lbl.config(text=f"r3: {self.r3 if self.r3 is not None else '--'}", fg="#facc15" if self.flash_reg == "r3" else "white")

        stages_map = {
            "fetch": self.fetch,
            "decode": self.decode,
            "execute": self.execute,
            "memory": self.memory,
            "writeback": self.writeback,
        }
        stage_colors = {
            "fetch": "#0284c7",
            "decode": "#d97706",
            "execute": "#9333ea",
            "memory": "#16a34a",
            "writeback": "#ca8a04",
        }

        for attr, inst in stages_map.items():
            lbl = self.stage_widgets[attr]
            box, title_lbl = self.stage_boxes[attr]
            lbl.config(text=str(inst))
            if inst == nop:
                lbl.config(fg="#64748b")
                title_lbl.config(bg="#334155")
            elif inst == halt:
                lbl.config(fg="#ef4444")
                title_lbl.config(bg="#991b1b")
            else:
                lbl.config(fg="#facc15")
                title_lbl.config(bg=stage_colors.get(attr, "#0284c7"))

    def show_instructions(self):
        msg = (
            "🎯 PART 2 MISSION OBJECTIVE:\n"
            "Predict and verify how a 5-stage RISC CPU pipeline executes instructions and stalls on the Memory Access (ME) stage!\n\n"
            "📋 INTERACTIVE WORKFLOW (NO AUTOPLAY BYPASS!):\n"
            "1. Pre-Run Prediction: Inspect the Program Queue & Cache Address Map (L1=1s, L2=3s, DRAM=5s) and lock in your predicted Total Memory Delay.\n"
            "2. Manual Step & ME Interrupt: Step through the first 4 cycles manually and watch animations across ALL 5 stages (IF, DE, EX, ME, WB). When the first `lw` hits ME, identify its storage tier.\n"
            "3. Section B Verification: After execution halts, verify your exact L1/L2/DRAM access counts, total delay, and Memory Wall analysis to unlock Part 3!"
        )
        messagebox.showinfo("Part 2 - Mission Briefing", msg)

    def show_tech_details(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("🔬 Section B: CPU Pipeline & Memory Wall Deep Dive")
        dialog.geometry("800x600")
        dialog.configure(bg="#070b14")
        dialog.transient(self.root)

        header = tk.Frame(dialog, bg="#0f172a", pady=12)
        header.pack(fill="x")
        tk.Label(header, text="🔬 SECTION B: PIPELINE ARCHITECTURE & MEMORY HIERARCHY", bg="#0f172a", fg="#facc15", font=("Consolas", 12, "bold")).pack()
        tk.Label(header, text="Hardware Datapath, Pipeline Stalls, and the Von Neumann Memory Wall", bg="#0f172a", fg="#cbd5e1", font=("Arial", 9)).pack()

        text_box = tk.Text(dialog, bg="#0f172a", fg="#ecf0f1", font=("Consolas", 10), padx=16, pady=16, wrap="word", relief="flat")
        text_box.pack(fill="both", expand=True, padx=20, pady=12)

        tech_doc = (
            "========================================================================\n"
            " 1. THE 5-STAGE CLASSIC RISC DATAPATH\n"
            "========================================================================\n"
            "Modern microprocessors split instruction execution into discrete pipeline\n"
            "stages separated by interstage register latches (IF/ID, ID/EX, EX/MEM, MEM/WB):\n\n"
            "  [IF]  Instruction Fetch : Program Counter (PC) addresses the Instruction Cache.\n"
            "  [DE]  Instruction Decode: Decodes opcode and reads source registers (rs, rt).\n"
            "  [EX]  Execution (ALU)   : ALU calculates arithmetic or memory effective addresses.\n"
            "  [ME]  Memory Access     : D-Cache / DRAM access for `lw` / `sw` (PRIMARY BOTTLENECK).\n"
            "  [WB]  Writeback         : Routes loaded data or ALU result back to destination register.\n\n"
            "========================================================================\n"
            " 2. MEMORY HIERARCHY LATENCIES & THE MEMORY WALL\n"
            "========================================================================\n"
            "While CPU logic (ALU) runs at 3–5 GHz (~0.25 nanoseconds/cycle),\n"
            "off-chip DRAM takes 50–100+ nanoseconds:\n\n"
            "  • L1 Data Cache   : ~1 - 4 clock cycles    (On-chip SRAM, 32KB)\n"
            "  • L2 Unified Cache: ~10 - 20 clock cycles  (On-chip SRAM, 512KB)\n"
            "  • Off-Chip DRAM   : ~200 - 300+ cycles     (Off-chip DDR4/DDR5 DIMM)\n\n"
            "This massive gap is THE MEMORY WALL. Whenever a `lw` misses L1 and L2 in the\n"
            "ME stage, the pipeline stalls (inserting bubbles) while waiting on the memory bus.\n"
        )
        text_box.insert("1.0", tech_doc)
        text_box.config(state="disabled")

        tk.Button(dialog, text="Close Deep Dive", command=dialog.destroy, bg="#1e293b", fg="white", font=("Arial", 10)).pack(pady=(0, 10))

    def show_interactive_challenge(self):
        """Mandatory Section B checkpoint: student must count tier accesses & compute latency WITHOUT being handed the breakdown."""
        dialog = tk.Toplevel(self.root)
        dialog.title("🎓 Part 2 — Section B Mandatory Checkpoint")
        dialog.geometry("760x580")
        dialog.configure(bg="#070b14")
        dialog.transient(self.root)
        dialog.grab_set()

        header = tk.Frame(dialog, bg="#0f172a", pady=10)
        header.pack(fill="x")
        tk.Label(header, text="🎓 SECTION B MANDATORY CHECKPOINT: MEMORY LATENCY & PIPELINE ANALYSIS", bg="#0f172a", fg="#facc15", font=("Consolas", 11, "bold")).pack()
        pred_summary = f"Your Pre-Run Prediction was {self.predicted_latency:.1f}s." if self.predicted_latency is not None else ""
        tk.Label(header, text=f"{pred_summary} Verify the exact hardware execution breakdown below to unlock Part 3.", bg="#0f172a", fg="#cbd5e1", font=("Arial", 9)).pack()

        content = tk.Frame(dialog, bg="#070b14", padx=22, pady=10)
        content.pack(fill="both", expand=True)

        # Q1: Count accesses per tier + compute total delay (no answer spoiled in prompt!)
        tk.Label(content, text="Question 1 (Memory Hierarchy Access Breakdown):", bg="#070b14", fg="#38bdf8", font=("Consolas", 10, "bold")).pack(anchor="w", pady=(4, 2))
        prog_str = ", ".join(str(inst) for inst in self.program if inst != halt)
        q1_text = (
            f"Executed program: {prog_str}\n"
            "Cache Map: L1={1, 5, 8, 12} (1.0s) | L2={3, 7, 10, 16} (3.0s) | DRAM=all other addresses (5.0s).\n"
            "Enter the exact number of accesses to each tier AND the Total Cumulative Memory Delay:"
        )
        tk.Label(content, text=q1_text, bg="#070b14", fg="#cbd5e1", font=("Consolas", 9), justify="left", wraplength=710).pack(anchor="w", pady=(0, 8))

        counts_row = tk.Frame(content, bg="#070b14")
        counts_row.pack(anchor="w", pady=4)
        tk.Label(counts_row, text="L1 Hits:", bg="#070b14", fg="#22c55e", font=("Consolas", 10, "bold")).pack(side="left")
        e_l1 = tk.Entry(counts_row, width=4, font=("Consolas", 11, "bold"))
        e_l1.pack(side="left", padx=(4, 14))

        tk.Label(counts_row, text="L2 Hits:", bg="#070b14", fg="#f59e0b", font=("Consolas", 10, "bold")).pack(side="left")
        e_l2 = tk.Entry(counts_row, width=4, font=("Consolas", 11, "bold"))
        e_l2.pack(side="left", padx=(4, 14))

        tk.Label(counts_row, text="DRAM Misses:", bg="#070b14", fg="#ef4444", font=("Consolas", 10, "bold")).pack(side="left")
        e_dram = tk.Entry(counts_row, width=4, font=("Consolas", 11, "bold"))
        e_dram.pack(side="left", padx=(4, 14))

        tk.Label(counts_row, text="Total Delay (s):", bg="#070b14", fg="#facc15", font=("Consolas", 10, "bold")).pack(side="left")
        e_total = tk.Entry(counts_row, width=6, font=("Consolas", 11, "bold"))
        e_total.pack(side="left", padx=4)

        # Q2: Memory Wall reasoning
        tk.Label(content, text="Question 2 (Pipeline Bottleneck & Memory Wall):", bg="#070b14", fg="#38bdf8", font=("Consolas", 10, "bold")).pack(anchor="w", pady=(14, 2))
        tk.Label(
            content,
            text="Why did `add r3 r1 r2` incur 0s of storage latency while `lw r2 19` stalled the ME stage for 5.0s?",
            bg="#070b14", fg="#e2e8f0", font=("Arial", 10), wraplength=710, justify="left"
        ).pack(anchor="w", pady=(0, 6))

        q2_var = tk.StringVar(value="")
        opts = [
            ("A", "A) The ALU operates purely on on-chip register file operands inside EX, whereas `lw` missed both on-chip caches (L1 & L2) and had to traverse the off-chip memory bus to DRAM (the Memory Wall)."),
            ("B", "B) The `add` instruction skips both the Fetch (IF) and Writeback (WB) stages entirely."),
            ("C", "C) DRAM is physically faster than L1 SRAM, but the pipeline artificially delays it.")
        ]
        for k, label in opts:
            tk.Radiobutton(content, text=label, value=k, variable=q2_var, bg="#070b14", fg="#cbd5e1", selectcolor="#1e293b",
                           activebackground="#070b14", activeforeground="white", font=("Arial", 9), wraplength=700, justify="left").pack(anchor="w", pady=3)

        def verify_answers():
            try:
                u_l1 = int(e_l1.get().strip())
                u_l2 = int(e_l2.get().strip())
                u_dram = int(e_dram.get().strip())
                u_tot = float(e_total.get().strip())
            except ValueError:
                messagebox.showerror("Error", "Please enter valid numeric values for L1, L2, DRAM counts, and Total Delay.", parent=dialog)
                return

            if (u_l1, u_l2, u_dram) != (self.expected_l1, self.expected_l2, self.expected_dram):
                messagebox.showerror("Counts Incorrect", "Check each `lw` address against L1={1,5,8,12}, L2={3,7,10,16}, and DRAM=others! Remember `add` does not access memory.", parent=dialog)
                return

            if abs(u_tot - self.expected_total_latency) > 0.05:
                messagebox.showerror("Total Delay Incorrect", f"Your counts are right, now check the weighted sum: ({self.expected_l1}×1s) + ({self.expected_l2}×3s) + ({self.expected_dram}×5s).", parent=dialog)
                return

            if q2_var.get() != "A":
                messagebox.showerror("Question 2 Incorrect", "Re-read Question 2 carefully: consider on-chip register ALU execution vs. off-chip DRAM memory access.", parent=dialog)
                return

            messagebox.showinfo(
                "Part 2 Mastered!",
                f"🎉 Outstanding Work!\n\nExact breakdown verified: {self.expected_l1} L1 + {self.expected_l2} L2 + {self.expected_dram} DRAM = {self.expected_total_latency:.1f}s total memory delay.\n\nAdvancing to Part 3 (Double-Sided Rowhammer DRAM Attack)!",
                parent=dialog
            )
            dialog.destroy()
            self.root.destroy()
            self.launch_part_3()

        tk.Button(dialog, text="✔ Verify Answers & Unlock Part 3", command=verify_answers, bg="#22c55e", fg="#070b14", font=("Arial", 11, "bold"), pady=6, padx=14).pack(pady=10)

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

    def on_pipeline_completed(self):
        stop_bgm()
        self.btn_tech.config(state="normal", text="🔬 Section B", bg="#9333ea", fg="white")
        self.show_interactive_challenge()

    def launch_part_3(self):
        stop_bgm()
        part3_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Part 3"))
        part3_script = os.path.join(part3_dir, "Part3.py")
        if os.path.exists(part3_script):
            subprocess.run([sys.executable, part3_script], cwd=part3_dir)
        else:
            messagebox.showerror("Error", f"Could not find Part 3 script at:\n{part3_script}")

if __name__ == "__main__":
    root = tk.Tk()
    app = KitchenPipelineGUI(root)
    root.mainloop()
