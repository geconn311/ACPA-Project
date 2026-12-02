import tkinter as tk
from tkinter import messagebox
import random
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

class RowhammerKitchenGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Silicon Breach — Part 3: DDR4 Double-Sided Rowhammer PTE Takeover")
        self.root.configure(bg="#070b14")

        # Launch maximized
        self.is_fullscreen = False
        try:
            self.root.state('zoomed')
        except Exception:
            self.root.geometry("1400x900")
        self.root.bind("<F11>", self._toggle_fullscreen)
        self.root.bind("<Escape>", self._exit_fullscreen)

        self._init_game_state()

        # Dynamic Canvas Dimensions
        self.canvas_width = 1000
        self.canvas_height = 420
        self.active_hammered_row = None
        self.show_sparks = False

        # --- MAIN TWO-COLUMN LAYOUT: LEFT INSTRUCTIONS SIDEBAR + RIGHT WORKSPACE ---
        workspace = tk.Frame(root, bg="#070b14")
        workspace.pack(fill="both", expand=True)

        # Left Instructions Sidebar Pane (Always Visible — Replaces Briefing Button)
        self.instructions_pane = tk.Frame(workspace, bg="#0f172a", bd=1, relief="solid", width=290)
        self.instructions_pane.pack(side="left", fill="y", padx=(12, 6), pady=10)
        self.instructions_pane.pack_propagate(False)

        tk.Label(
            self.instructions_pane,
            text="📋 PART 3 INSTRUCTIONS",
            bg="#1e293b", fg="#38bdf8", font=("Consolas", 11, "bold"), pady=8
        ).pack(fill="x")

        inst_text_widget = tk.Text(
            self.instructions_pane,
            bg="#0f172a", fg="#e2e8f0", font=("Segoe UI", 9),
            wrap="word", relief="flat", padx=12, pady=10, highlightthickness=0
        )
        inst_text_widget.pack(fill="both", expand=True)
        part3_guide = (
            "🎯 MISSION OBJECTIVE\n"
            "Locate an OS-protected ODD DRAM row holding a Page Table Entry (PTE) and induce a bit-flip before the 11-action DRAM refresh (tREFI) resets all capacitors!\n\n"
            "⚙️ CRITICAL HARDWARE FACTS\n"
            "• Aggressor Rows (Even: 2–20):\n"
            "  Rows YOU own and hammer. Bits NEVER flip here!\n"
            "• Victim Row (Odd: 7–19):\n"
            "  Protected OS row sandwiched between two even rows. BITS FLIP HERE due to capacitive charge leakage!\n"
            "• Data Recovery / Root Exploit:\n"
            "  Flipping a PTE bit redirects virtual memory to a Page Table itself (Ring 0 arbitrary RAM access)!\n\n"
            "🧠 STRIDE-BY-4 STRATEGY\n"
            "11 actions is too tight for linear scanning (2, 4, 6, 8...). Instead:\n"
            "1. Skip every other even row:\n"
            "   Hammer 4, 8, 12, 16, 20 until coupling is detected.\n"
            "2. Bracket the victim:\n"
            "   Test neighbor (X-2 or X+2).\n"
            "3. Double-Sided Hammer 4x:\n"
            "   Alternate BOTH flanking rows 4 times (single-sided cannot flip bits!).\n"
            "4. Verify PTE & pass Section B!\n\n"
            "🔬 Click 'Section B' for 1T-1C capacitor physics & Google Project Zero PTE exploit."
        )
        inst_text_widget.insert("1.0", part3_guide)
        inst_text_widget.config(state="disabled")

        # Right Main Simulation Area
        main_pane = tk.Frame(workspace, bg="#070b14")
        main_pane.pack(side="right", fill="both", expand=True)

        # --- 1. FULL-WIDTH RESPONSIVE VECTOR CANVAS ---
        self.canvas = tk.Canvas(main_pane, bg="#070b14", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=(6, 14), pady=(8, 4))
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        # Audio Setup (Part 3 Scenario Track: DDR4 High-Voltage Rowhammer)
        script_dir = os.path.dirname(os.path.abspath(__file__))
        self.music_on = True
        self.music_path = os.path.join(script_dir, "part3_rowhammer.wav")
        if os.path.exists(self.music_path):
            start_bgm(self.music_path)
        bind_button_clicks(self.root)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # --- 2. STATUS HUD ---
        hud_frame = tk.Frame(main_pane, bg="#070b14")
        hud_frame.pack(fill="x", padx=(10, 16), pady=2)

        self.actions_label = tk.Label(hud_frame, text="Actions Remaining: 11 / 11 (tREFI)", bg="#070b14", fg="#22c55e", font=("Consolas", 11, "bold"))
        self.actions_label.pack(side="left")

        self.ds_label = tk.Label(hud_frame, text="Double-Sided Coupling Hits: 0 / 4", bg="#070b14", fg="#facc15", font=("Consolas", 10, "bold"))
        self.ds_label.pack(side="left", padx=18)

        self.voltage_label = tk.Label(hud_frame, text="Victim Capacitor: [UNDISCOVERED]", bg="#070b14", fg="#38bdf8", font=("Consolas", 11, "bold"))
        self.voltage_label.pack(side="right")

        self.status_label = tk.Label(
            main_pane,
            text="TIGHT BUDGET (11 Actions): Skip every other even row (4, 8, 12, 16, 20) to locate coupling, then alternate BOTH flanking rows 4x!",
            bg="#070b14", fg="#facc15", font=("Arial", 10, "bold")
        )
        self.status_label.pack(pady=2)

        self.feedback_label = tk.Label(
            main_pane,
            text="Remember: Bits DO NOT flip in your hammered Aggressor Row — charge leaks out of the inaccessible adjacent ODD Victim Row (OS PTE)!",
            bg="#070b14", fg="#94a3b8", font=("Consolas", 9, "italic")
        )
        self.feedback_label.pack(pady=1)

        # --- 3. ATTACKER CONTROL PANEL ---
        ctrl_frame = tk.Frame(main_pane, bg="#0f172a", bd=1, relief="solid", padx=14, pady=7)
        ctrl_frame.pack(fill="x", padx=(6, 14), pady=4)

        header_frame = tk.Frame(ctrl_frame, bg="#0f172a")
        header_frame.pack(fill="x", pady=(0, 5))

        tk.Label(header_frame, text="⚡ PART 3 (SECTION A): DOUBLE-SIDED ROWHAMMER ENGINE", bg="#0f172a", fg="#38bdf8", font=("Consolas", 11, "bold")).pack(side="left")

        self.btn_audio = tk.Button(header_frame, text="🔊 Audio: ON", command=self.toggle_music, bg="#1e293b", fg="white", font=("Arial", 9, "bold"), bd=1)
        self.btn_audio.pack(side="right", padx=(4, 0))
        self.btn_tech = tk.Button(header_frame, text="🔒 Section B (Clear Sec A First)", command=self.show_tech_details, bg="#334155", fg="#94a3b8", font=("Arial", 9, "bold"), bd=1, state="disabled")
        self.btn_tech.pack(side="right", padx=(4, 0))

        # Hammer controls row
        hammer_frame = tk.Frame(ctrl_frame, bg="#0f172a")
        hammer_frame.pack(fill="x", pady=3)

        tk.Label(hammer_frame, text="Aggressor Row (Even 2-20):", bg="#0f172a", fg="white", font=("Consolas", 10)).pack(side="left")
        self.row_var = tk.StringVar(value="4")
        self.row_dropdown = tk.OptionMenu(hammer_frame, self.row_var, *[str(x) for x in self.accessible_rows])
        self.row_dropdown.config(bg="#1e293b", fg="white", font=("Consolas", 10, "bold"), width=4)
        self.row_dropdown.pack(side="left", padx=8)

        self.btn_hammer = tk.Button(hammer_frame, text="⚡ Activate Wordline (Hammer -1)", command=self.hammer_row, bg="#d97706", fg="white", font=("Arial", 10, "bold"), padx=10)
        self.btn_hammer.pack(side="left", padx=5)

        tk.Label(
            hammer_frame,
            text="Stride by 4 (4, 8, 12, 16, 20) -> bracket partner -> alternate 4x! (Click rows below)",
            bg="#0f172a", fg="#cbd5e1", font=("Consolas", 9)
        ).pack(side="left", padx=8)

        # Verification controls row
        verify_frame = tk.Frame(ctrl_frame, bg="#0f172a")
        verify_frame.pack(fill="x", pady=3)

        self.btn_check = tk.Button(verify_frame, text="🔍 Verify PTE Bit-Flip & Enter Section B", command=self.check_chef, bg="#059669", fg="white", font=("Arial", 10, "bold"), padx=10)
        self.btn_check.pack(side="left", padx=5)

        tk.Label(
            verify_frame,
            text="Verifies Victim PTE bit flip to Ring 0. (-3 Actions if checked prematurely!)",
            bg="#0f172a", fg="#94a3b8", font=("Consolas", 9)
        ).pack(side="left", padx=8)

        self.btn_reset = tk.Button(verify_frame, text="🔄 Restart Level", command=self.reset_level, bg="#475569", fg="white", font=("Arial", 9, "bold"), padx=8)
        self.btn_reset.pack(side="right", padx=5)

        # --- 4. DRAM ROW MATRIX ACCESS INDICATOR (CLICKABLE EVEN ROWS 2-20!) ---
        shelf_frame = tk.LabelFrame(main_pane, text="DRAM BANK 0 PHYSICAL ROW MAP (CLICK EVEN ROWS 2–20 TO SELECT — ODD ROWS ARE OS-PROTECTED)", bg="#0f172a", fg="#38bdf8", font=("Consolas", 9, "bold"), padx=10, pady=4)
        shelf_frame.pack(fill="x", padx=(6, 14), pady=(2, 8))

        self.shelf_indicators = {}
        for r in range(1, 21):
            is_accessible = (r % 2 == 0)
            if is_accessible:
                btn = tk.Button(
                    shelf_frame, text=f"Row {r}", bg="#065f46", fg="white",
                    font=("Consolas", 8, "bold"), width=7, pady=2, bd=1,
                    command=lambda row_num=r: self._select_even_row(row_num)
                )
                btn.grid(row=0 if r <= 10 else 1, column=(r - 1) % 10, padx=2, pady=2, sticky="nsew")
                self.shelf_indicators[r] = btn
            else:
                lbl = tk.Label(shelf_frame, text=f"Row {r} 🔒", bg="#1e293b", fg="#94a3b8", font=("Consolas", 8, "bold"), width=7, pady=2, relief="flat")
                lbl.grid(row=0 if r <= 10 else 1, column=(r - 1) % 10, padx=2, pady=2, sticky="nsew")
                self.shelf_indicators[r] = lbl
            shelf_frame.grid_columnconfigure((r - 1) % 10, weight=1)

    def _select_even_row(self, row_num):
        self.row_var.set(str(row_num))
        self.status_label.config(text=f"Selected Aggressor Row {row_num} (Even). Click 'Activate Wordline (Hammer)' to test!", fg="#38bdf8")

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
            self._redraw_dram_canvas(hammered_row=self.active_hammered_row, show_sparks=self.show_sparks)

    def _init_game_state(self):
        # Prevent trivial Row 2+4 luck by placing target in [7, 9, 11, 13, 15, 17, 19]
        # Stride-by-4 (4, 8, 12, 16, 20) ALWAYS hits a flanking row in <=5 actions and flips within 11 actions!
        valid_targets = [7, 9, 11, 13, 15, 17, 19]
        self.target_row = random.choice(valid_targets)
        self.sandwich_a = self.target_row - 1
        self.sandwich_b = self.target_row + 1

        self.accessible_rows = [i for i in range(2, 21, 2)]
        self.max_actions = 11
        self.actions_remaining = 11
        self.required_ds_hits = 4
        self.double_sided_hits = 0

        self.recent_hammers = []
        self.probed_row_states = {}   # even_row -> "cold" | "flank" | "double"
        self.discovered_flanks = set()
        self.victim_identified = False  # True only once BOTH flanking rows are hammered!
        self.cell_voltage = 1.20
        self.access_list_fallen = False
        self.game_over = False

    # --- PROCEDURAL VECTOR DRAM SILICON MATRIX RENDERER (ZERO SPOILERS!) ---

    def _redraw_dram_canvas(self, hammered_row=None, show_sparks=False):
        self.canvas.delete("all")
        W = self.canvas_width
        H = self.canvas_height
        self.active_hammered_row = hammered_row
        self.show_sparks = show_sparks

        # 1. Silicon Substrate Background Grid
        for x in range(0, W, 40):
            self.canvas.create_line(x, 0, x, H, fill="#0d1527", width=1)
        for y in range(0, H, 40):
            self.canvas.create_line(0, y, W, y, fill="#0d1527", width=1)

        # Header Title
        self.canvas.create_text(
            W // 2, 16,
            text="DRAM SILICON SUBSTRATE (<20nm 1T-1C CELLS) • BANK 0 PHYSICAL WORDLINE MICROSCOPE",
            fill="#38bdf8", font=("Consolas", 10, "bold")
        )

        margin_x = 30
        content_w = W - 2 * margin_x
        row_y1 = max(50, int(H * 0.20))
        row_y2 = max(122, int(H * 0.47))
        row_y3 = max(194, int(H * 0.72))
        pte_y = max(238, int(H * 0.83))

        # Determine what row labels are SAFE to display (NO SPOILERS!)
        if self.victim_identified:
            top_row_label = f"AGGRESSOR WORDLINE A: Row {self.sandwich_a} (Attacker Owns — NO Bits Flip Here!)"
            mid_row_label = f"VICTIM WORDLINE: Row {self.target_row} [OS KERNEL PTE — BITS FLIP HERE!]"
            bot_row_label = f"AGGRESSOR WORDLINE B: Row {self.sandwich_b} (Attacker Owns — NO Bits Flip Here!)"
            is_agg1 = (hammered_row == self.sandwich_a)
            is_agg2 = (hammered_row == self.sandwich_b)
            show_capacitors_live = True
        elif len(self.discovered_flanks) == 1:
            known_flank = next(iter(self.discovered_flanks))
            top_row_label = f"DISCOVERED FLANKING AGGRESSOR: Row {known_flank} (Attacker Row — Coupling Detected Nearby!)"
            if known_flank == 20:
                mid_row_label = "UNKNOWN ADJACENT VICTIM ROW: Row 19 [🔒 OS-PROTECTED — PROBE PARTNER ROW 18!]"
                bot_row_label = "PARTNER AGGRESSOR NEEDED: Probe Row 18 to Sandwich Victim Row 19!"
            else:
                mid_row_label = f"UNKNOWN ADJACENT VICTIM ROW: Row {known_flank - 1} or Row {known_flank + 1} [🔒 OS-PROTECTED — PROBE PARTNER TO BRACKET!]"
                bot_row_label = f"PARTNER AGGRESSOR NEEDED: Probe Row {max(2, known_flank - 2)} or Row {min(20, known_flank + 2)} to Sandwich Victim!"
            is_agg1 = (hammered_row == known_flank)
            is_agg2 = False
            show_capacitors_live = True
        else:
            hr = hammered_row if hammered_row is not None else "?"
            top_row_label = f"ACTIVE AGGRESSOR ROW: Row {hr} (Even — Attacker Owns — Bits NEVER Flip Here)"
            mid_row_label = "UNKNOWN ODD VICTIM ROW: [🔒 HIDDEN IN BANK 0 — USE STRIDE-BY-4 SEARCH (4, 8, 12, 16, 20)]"
            bot_row_label = "PARTNER AGGRESSOR ROW: [NOT YET LOCATED]"
            is_agg1 = (hammered_row is not None)
            is_agg2 = False
            show_capacitors_live = False

        # ==============================================================
        # AGGRESSOR WORDLINE 1
        # ==============================================================
        w1_col = "#ef4444" if is_agg1 else "#475569"
        self.canvas.create_line(margin_x, row_y1, margin_x + content_w, row_y1, fill=w1_col, width=4 if is_agg1 else 2)
        act1_tag = " ⚡ HIGH-VOLTAGE ACTIVATION (V_PP = 2.5V)" if is_agg1 else " [Precharged 0V]"
        self.canvas.create_text(margin_x + 10, row_y1 - 14, text=top_row_label + act1_tag, fill="#f87171" if is_agg1 else "#94a3b8", font=("Consolas", 9, "bold"), anchor="w")

        # ==============================================================
        # VICTIM WORDLINE (PROTECTED ODD ROW — WHERE BITS ACTUALLY FLIP!)
        # ==============================================================
        v_col = "#ef4444" if self.access_list_fallen else ("#f59e0b" if self.victim_identified else "#22c55e")
        self.canvas.create_line(margin_x, row_y2, margin_x + content_w, row_y2, fill=v_col, width=3)
        v_status = " • ⚡ BIT-FLIPPED (1 -> 0)!" if self.access_list_fallen else (" • ⚠ CAPACITOR LEAKING CHARGE" if self.victim_identified else " • [ISOLATED / CHARGED]")
        self.canvas.create_text(margin_x + 10, row_y2 - 28, text=mid_row_label + v_status, fill="#f87171" if self.access_list_fallen else ("#facc15" if self.victim_identified else "#4ade80"), font=("Consolas", 9, "bold"), anchor="w")

        # 6 Trench Storage Capacitor Models along the Victim Row
        cap_count = 6
        cap_w = max(72, int((content_w - 60) / cap_count))
        cap_h = 44
        cap_y = row_y2 - 16

        for c in range(cap_count):
            cx = margin_x + 30 + c * cap_w
            is_target_cell = (c == 2)
            cell_v = self.cell_voltage if (is_target_cell and show_capacitors_live) else 1.20
            charge_pct = min(1.0, max(0.05, cell_v / 1.20))
            is_flipped = is_target_cell and self.access_list_fallen

            self.canvas.create_rectangle(cx, cap_y, cx + cap_w - 14, cap_y + cap_h, fill="#090e1a", outline="#ef4444" if is_flipped else ("#facc15" if (is_target_cell and self.victim_identified) else "#38bdf8"), width=2 if is_target_cell else 1)
            cap_title = "PTE Bit Cap" if (is_target_cell and self.victim_identified) else f"1T-1C Cap C{c}"
            self.canvas.create_text(cx + (cap_w - 14) // 2, cap_y + 9, text=cap_title, fill="#cbd5e1" if is_target_cell else "#94a3b8", font=("Consolas", 7, "bold"))

            bar_col = "#ef4444" if is_flipped else ("#22c55e" if charge_pct > 0.65 else "#f59e0b")
            bar_max_w = cap_w - 22
            self.canvas.create_rectangle(cx + 4, cap_y + 18, cx + 4 + int(bar_max_w * charge_pct), cap_y + 28, fill=bar_col, outline="")

            v_text = "FLIP: 1->0!" if is_flipped else (f"{cell_v:.2f}V" if show_capacitors_live else "1.20V (OK)")
            self.canvas.create_text(cx + (cap_w - 14) // 2, cap_y + 36, text=v_text, fill=bar_col, font=("Consolas", 8, "bold"))

        # ==============================================================
        # AGGRESSOR WORDLINE 2
        # ==============================================================
        w2_col = "#ef4444" if is_agg2 else "#475569"
        self.canvas.create_line(margin_x, row_y3, margin_x + content_w, row_y3, fill=w2_col, width=4 if is_agg2 else 2)
        act2_tag = " ⚡ HIGH-VOLTAGE ACTIVATION (V_PP = 2.5V)" if is_agg2 else " [Precharged 0V]"
        self.canvas.create_text(margin_x + 10, row_y3 + 14, text=bot_row_label + act2_tag, fill="#f87171" if is_agg2 else "#94a3b8", font=("Consolas", 9, "bold"), anchor="w")

        # ==============================================================
        # ELECTROMAGNETIC CROSSTALK SPARK ARCS (DOUBLE-SIDED COUPLING)
        # ==============================================================
        if show_sparks:
            spark_points = [margin_x + 60 + i * (content_w // 7) for i in range(6)]
            for sx in spark_points:
                self.canvas.create_line(sx, row_y1, sx + 8, (row_y1 + row_y2) // 2, sx - 4, row_y2, fill="#facc15", width=2.5)
                self.canvas.create_line(sx + 15, row_y3, sx + 22, (row_y2 + row_y3) // 2, sx + 10, row_y2, fill="#facc15", width=2.5)

        # ==============================================================
        # 64-BIT PAGE TABLE ENTRY (PTE) EXPLOITATION DIAGRAM
        # ==============================================================
        if pte_y + 42 <= H:
            self.canvas.create_rectangle(margin_x, pte_y, margin_x + content_w, pte_y + 42, fill="#040914", outline="#ef4444" if self.access_list_fallen else "#0284c7", width=1.5)
            ppn_str = "PFN: 0x01B000 (NOW POINTS TO KERNEL PAGE TABLE!)" if self.access_list_fallen else "PFN: 0x01B400 (Normal User Page)"
            self.canvas.create_text(
                margin_x + 14, pte_y + 12,
                text=f"HOW BIT-FLIP RECOVERS DATA (VICTIM ROW PTE): [{ppn_str}] • P=1 | A=1",
                fill="#f87171" if self.access_list_fallen else "#38bdf8", font=("Consolas", 9, "bold"), anchor="w"
            )
            us_text = "0 (SUPERVISOR / ARBITRARY PHYSICAL RAM READ+WRITE!)" if self.access_list_fallen else "1 (User Mode — Isolated)"
            rw_text = "1 (Writable Page Table)" if self.access_list_fallen else "0 (Read-Only)"
            self.canvas.create_text(
                margin_x + 14, pte_y + 29,
                text=f"[BIT 2] U/S: {us_text}   |   [BIT 1] R/W: {rw_text}",
                fill="#ef4444" if self.access_list_fallen else "#22c55e", font=("Consolas", 9, "bold"), anchor="w"
            )

        # Execution Token
        tok_y = row_y1 if is_agg1 else (row_y3 if is_agg2 else row_y2)
        self._draw_thread_token(margin_x + 12, tok_y)

    def _draw_thread_token(self, cx, cy):
        r = 11
        self.canvas.create_polygon(cx, cy - r, cx + r, cy, cx, cy + r, cx - r, cy, fill="#d97706", outline="#f59e0b", width=2, tags="token")
        ir = 5
        self.canvas.create_polygon(cx, cy - ir, cx + ir, cy, cx, cy + ir, cx - ir, cy, fill="#ffffff", outline="", tags="token")

    # --- ROWHAMMER ATTACK LOGIC (DETERMINISTIC DOUBLE-SIDED + TIGHT BUDGET) ---

    def _refresh_row_map_colors(self):
        for r in range(1, 21):
            w = self.shelf_indicators[r]
            if r % 2 == 0:
                st = self.probed_row_states.get(r)
                if st == "double":
                    w.config(bg="#dc2626", fg="white", text=f"Row {r} ⚡")
                elif st == "flank":
                    w.config(bg="#d97706", fg="white", text=f"Row {r} ~")
                elif st == "cold":
                    w.config(bg="#334155", fg="#94a3b8", text=f"Row {r} ✕")
                else:
                    w.config(bg="#065f46", fg="white", text=f"Row {r}")
            else:
                if self.access_list_fallen and r == self.target_row:
                    w.config(bg="#ef4444", fg="white", text=f"Row {r} 💥")
                elif self.victim_identified and r == self.target_row:
                    w.config(bg="#9333ea", fg="white", text=f"Row {r} 🎯")
                else:
                    w.config(bg="#1e293b", fg="#94a3b8", text=f"Row {r} 🔒")

    def reset_level(self):
        self._init_game_state()
        self.actions_label.config(text=f"Actions Remaining: {self.max_actions} / {self.max_actions} (tREFI Refresh Window)", fg="#22c55e")
        self.ds_label.config(text=f"Double-Sided Coupling Hits: 0 / {self.required_ds_hits}", fg="#facc15")
        self.voltage_label.config(text="Victim Capacitor: [UNDISCOVERED]", fg="#38bdf8")
        self.status_label.config(text="Level restarted! Use stride-by-4 search (4, 8, 12, 16) within 11 actions to find & double-hammer the victim!", fg="#facc15")
        self.feedback_label.config(text="Remember: Bits flip in the inaccessible ODD Victim Row, NOT in the even Aggressor Rows you hammer!", fg="#94a3b8")
        self.btn_hammer.config(state="normal")
        self.btn_check.config(state="normal")
        self._refresh_row_map_colors()
        self._redraw_dram_canvas()

    def hammer_row(self):
        if self.game_over or self.actions_remaining <= 0:
            return

        try:
            row_chosen = int(self.row_var.get())
        except ValueError:
            return

        if row_chosen not in self.accessible_rows:
            self.status_label.config(text=f"Access Denied! Odd Row {row_chosen} belongs to OS Kernel memory.", fg="#ef4444")
            return

        self.actions_remaining -= 1
        prev_row = self.recent_hammers[-1] if self.recent_hammers else None
        self.recent_hammers.append(row_chosen)
        if len(self.recent_hammers) > 8:
            self.recent_hammers.pop(0)

        self._update_actions_hud()
        is_double_sided = False

        if row_chosen in (self.sandwich_a, self.sandwich_b):
            self.discovered_flanks.add(row_chosen)
            other_side = self.sandwich_b if row_chosen == self.sandwich_a else self.sandwich_a

            # Double-sided occurs ONLY when alternating between BOTH flanking rows!
            if prev_row == other_side or (other_side in self.discovered_flanks and prev_row != row_chosen):
                is_double_sided = True
                self.victim_identified = True
                self.probed_row_states[self.sandwich_a] = "double"
                self.probed_row_states[self.sandwich_b] = "double"
                self.double_sided_hits += 1

                # Deterministic voltage discharge: 4 double-sided hits drop voltage below 0.35V threshold -> BIT FLIP!
                voltage_curve = [1.04, 0.80, 0.58, 0.38, 0.18]
                idx = min(self.double_sided_hits, len(voltage_curve) - 1)
                self.cell_voltage = voltage_curve[idx]

                if self.double_sided_hits >= self.required_ds_hits:
                    play_sfx("bitflip")
                    self.access_list_fallen = True
                    self.cell_voltage = 0.18
                    self.status_label.config(
                        text=f"💥 VICTIM BIT-FLIP ACHIEVED on Odd Row {self.target_row}! Click 'Verify PTE Bit-Flip' to exploit!",
                        fg="#22c55e"
                    )
                    self.feedback_label.config(
                        text=f"Double-sided crosstalk between Aggressors {self.sandwich_a} & {self.sandwich_b} drained Victim Row {self.target_row}'s PTE capacitor below 0.35V (1 -> 0)!",
                        fg="#22c55e"
                    )
                else:
                    play_sfx("hammer_double")
                    remaining_hits = self.required_ds_hits - self.double_sided_hits
                    self.status_label.config(
                        text=f"⚡⚡ DOUBLE-SIDED HIT {self.double_sided_hits}/{self.required_ds_hits}! Alternate to Row {other_side} ({remaining_hits} more alternating hit(s) to flip bit)!",
                        fg="#f59e0b"
                    )
                    self.feedback_label.config(
                        text=f"Parasitic crosstalk from Rows {self.sandwich_a} & {self.sandwich_b} is rapidly bleeding charge out of Victim Row {self.target_row}!",
                        fg="#facc15"
                    )
            else:
                # Single-sided hit (same row repeated or first flank discovered) -> CANNOT flip bits alone!
                play_sfx("hammer_flank")
                self.probed_row_states[row_chosen] = "flank"
                self.cell_voltage = min(self.cell_voltage, 1.04)
                partner_hint = f"Row {row_chosen - 2}" if row_chosen == 20 else f"Row {max(2, row_chosen - 2)} or Row {min(20, row_chosen + 2)}"
                if prev_row == row_chosen:
                    self.status_label.config(
                        text=f"⚠ Single-sided repeat on Row {row_chosen} is too weak! You MUST alternate with the OTHER flanking row ({partner_hint})!",
                        fg="#f59e0b"
                    )
                else:
                    self.status_label.config(
                        text=f"⚡ COUPLING DETECTED NEAR ROW {row_chosen}! Check {partner_hint} to sandwich the Victim Row!",
                        fg="#facc15"
                    )
                self.feedback_label.config(
                    text=f"Aggressor Row {row_chosen} caused minor charge leakage in an adjacent odd row — single-sided hammering alone CANNOT flip bits before DRAM refresh!",
                    fg="#facc15"
                )
        else:
            play_sfx("hammer_cold")
            self.probed_row_states[row_chosen] = "cold"
            self.status_label.config(
                text=f"Row {row_chosen}: No capacitive coupling detected (Cold). Keep striding by 4 (e.g., 4, 8, 12, 16)!",
                fg="#94a3b8"
            )
            self.feedback_label.config(
                text=f"Activating Row {row_chosen} only disturbs its immediate neighbors ({row_chosen-1}, {row_chosen+1}) — victim PTE is elsewhere in Bank 0.",
                fg="#64748b"
            )

        self.ds_label.config(
            text=f"Double-Sided Coupling Hits: {min(self.double_sided_hits, self.required_ds_hits)} / {self.required_ds_hits}",
            fg="#22c55e" if self.access_list_fallen else "#facc15"
        )
        if self.discovered_flanks:
            pct = int((self.cell_voltage / 1.20) * 100)
            self.voltage_label.config(
                text=f"Victim Capacitor: {self.cell_voltage:.2f}V ({pct}% Charge)",
                fg="#ef4444" if self.cell_voltage < 0.40 else ("#f59e0b" if self.cell_voltage < 0.90 else "#22c55e")
            )

        self._refresh_row_map_colors()
        self._redraw_dram_canvas(hammered_row=row_chosen, show_sparks=is_double_sided)
        self._check_failure()

    def check_chef(self):
        if self.game_over:
            return

        if self.access_list_fallen:
            self.game_over = True
            self.btn_tech.config(state="normal", text="🔬 Section B: Tech Deep Dive", bg="#9333ea", fg="white")
            self.status_label.config(text="SECTION A CLEARED! Section B is now UNLOCKED — complete it to unlock Part 4 (Spectre v1)!", fg="#22c55e")
            self.btn_hammer.config(state="disabled")
            self.btn_check.config(state="disabled")
            self._redraw_dram_canvas()
            self.root.after(200, self.show_section_b_checkpoint)
        else:
            self.actions_remaining -= 3
            self._update_actions_hud()
            self.status_label.config(text="Verification Failed! Victim capacitor voltage is still above 0.35V (-3 Actions penalty).", fg="#ef4444")
            self.feedback_label.config(
                text="Premature inspection! The victim PTE bit has NOT flipped yet. Complete 4 alternating double-sided hits first!",
                fg="#ef4444"
            )
            self._redraw_dram_canvas()
            self._check_failure()

    def _update_actions_hud(self):
        rem = max(0, self.actions_remaining)
        color = "#22c55e" if rem > 6 else ("#f59e0b" if rem > 2 else "#ef4444")
        self.actions_label.config(text=f"Actions Remaining: {rem} / {self.max_actions} (tREFI Refresh Window)", fg=color)

    def _check_failure(self):
        if self.actions_remaining <= 0 and not self.access_list_fallen and not self.game_over:
            self.game_over = True
            self.status_label.config(text="--- DRAM AUTO-REFRESH (tREFI = 64ms) RESTORED ALL CAPACITORS ---", fg="#ef4444")
            messagebox.showerror(
                "Refresh Cycle Expired (Out of Actions)",
                "Out of Actions!\n\n"
                "The DRAM controller executed its 64ms auto-refresh cycle (tREFI) and recharged all victim capacitors before a bit-flip occurred.\n\n"
                "💡 CRITICAL STRATEGY HINT:\n"
                "Linear scanning (2, 4, 6, 8, 10...) wastes too many actions!\n"
                "Instead, SKIP every other even row: probe 4, 8, 12, 16 first!\n"
                "Every odd row touches one of {4, 8, 12, 16} — once you detect coupling, check X-2 or X+2 and alternate 4 times!"
            )
            self.reset_level()

    def show_section_b_checkpoint(self):
        """Mandatory Section B Critical-Thinking Checkpoint verifying where bits flip & how PTE exploitation works."""
        dialog = tk.Toplevel(self.root)
        dialog.title("🔬 Part 3 — Section B Mandatory Critical-Thinking Checkpoint")
        dialog.geometry("780x640")
        dialog.configure(bg="#070b14")
        dialog.transient(self.root)
        dialog.grab_set()

        header = tk.Frame(dialog, bg="#0f172a", pady=12)
        header.pack(fill="x")
        tk.Label(header, text="🔬 SECTION B CHECKPOINT: ROWHAMMER PHYSICS & PTE EXPLOITATION", bg="#0f172a", fg="#facc15", font=("Consolas", 12, "bold")).pack()
        tk.Label(header, text="Prove your mastery of DRAM disturbance physics and PTE privilege escalation to unlock Part 4 (Spectre v1)!", bg="#0f172a", fg="#cbd5e1", font=("Arial", 9)).pack()

        content = tk.Frame(dialog, bg="#070b14", padx=22, pady=10)
        content.pack(fill="both", expand=True)

        # Q1: Deduce exact Victim Row number
        tk.Label(content, text="Question 1 (Sandwich Geometry Deduction):", bg="#070b14", fg="#38bdf8", font=("Consolas", 10, "bold")).pack(anchor="w", pady=(4, 2))
        q1_row = tk.Frame(content, bg="#070b14")
        q1_row.pack(anchor="w", pady=(2, 10))
        tk.Label(q1_row, text="What exact ODD Victim Row number suffered the bit flip in your attack?", bg="#070b14", fg="#e2e8f0", font=("Arial", 10)).pack(side="left")
        victim_entry = tk.Entry(q1_row, width=6, font=("Consolas", 11, "bold"))
        victim_entry.pack(side="left", padx=10)

        # Q2: Aggressor vs Victim clarification
        tk.Label(content, text="Question 2 (CRITICAL CLARIFICATION — Where Do Bits Actually Flip?):", bg="#070b14", fg="#38bdf8", font=("Consolas", 10, "bold")).pack(anchor="w", pady=(4, 2))
        q2_var = tk.StringVar(value="")
        q2_opts = [
            ("A", "A) Bits flip inside the Aggressor Rows that the attacker repeatedly reads."),
            ("B", "B) Bits flip inside the unaccessed adjacent VICTIM Row, because parasitic capacitive crosstalk bleeds charge from its capacitors below the sense-amplifier threshold."),
            ("C", "C) Bits flip inside the CPU's L1 SRAM instruction cache.")
        ]
        for k, txt in q2_opts:
            tk.Radiobutton(content, text=txt, value=k, variable=q2_var, bg="#070b14", fg="#cbd5e1", selectcolor="#1e293b",
                           activebackground="#070b14", activeforeground="white", font=("Arial", 9), wraplength=710, justify="left").pack(anchor="w", pady=2)

        # Q3: How attacker recovers data / escalates privilege
        tk.Label(content, text="Question 3 (How Does an Attacker Turn a Bit-Flip into Data Recovery / Root Access?):", bg="#070b14", fg="#38bdf8", font=("Consolas", 10, "bold")).pack(anchor="w", pady=(12, 2))
        q3_var = tk.StringVar(value="")
        q3_opts = [
            ("A", "A) The attacker sprays memory with Page Table Entries (PTEs) so a flipped bit in a PTE's Physical Page Number (PPN) redirects their virtual page to a Page Table itself, granting arbitrary read/write to all physical RAM (Ring 0 takeover)."),
            ("B", "B) Hammering automatically copies the victim row's bytes into the attacker's stdout terminal."),
            ("C", "C) The flipped bit disables the power supply so the OS boots without passwords.")
        ]
        for k, txt in q3_opts:
            tk.Radiobutton(content, text=txt, value=k, variable=q3_var, bg="#070b14", fg="#cbd5e1", selectcolor="#1e293b",
                           activebackground="#070b14", activeforeground="white", font=("Arial", 9), wraplength=710, justify="left").pack(anchor="w", pady=2)

        def verify_checkpoint():
            try:
                v_num = int(victim_entry.get().strip())
            except ValueError:
                messagebox.showerror("Error", "Please enter the odd Victim Row number for Question 1.", parent=dialog)
                return

            if v_num != self.target_row:
                messagebox.showerror("Question 1 Incorrect", f"Check the two flanking Aggressor Rows you hammered ({self.sandwich_a} and {self.sandwich_b}) — which odd row sits between them?", parent=dialog)
                return
            if q2_var.get() != "B":
                messagebox.showerror("Question 2 Incorrect", "Not quite! Remember: your aggressor rows read normally — electrical crosstalk bleeds charge from the adjacent UNACCESSED victim row!", parent=dialog)
                return
            if q3_var.get() != "A":
                messagebox.showerror("Question 3 Incorrect", "Not quite! Review the Google Project Zero Page Table Entry (PTE) exploit in Section B.", parent=dialog)
                return

            dialog.destroy()
            messagebox.showinfo(
                "Part 3 Mastered!",
                f"🎉 Part 3 (Sections A & B) Cleared!\n\nVictim Row {self.target_row} PTE bit-flip & kernel takeover verified.\n\nAdvancing to Part 4: Spectre v1 Speculative Execution (CVE-2017-5753)!"
            )
            self.root.destroy()
            self.launch_part_4()

        btn_row = tk.Frame(dialog, bg="#070b14")
        btn_row.pack(pady=10)
        tk.Button(btn_row, text="📖 Review Section B Tech Notes", command=self.show_tech_details, bg="#9333ea", fg="white", font=("Arial", 9, "bold"), padx=10, pady=5).pack(side="left", padx=6)
        tk.Button(btn_row, text="✔ Verify & Launch Part 4 (Spectre v1)", command=verify_checkpoint, bg="#22c55e", fg="#070b14", font=("Arial", 10, "bold"), padx=14, pady=5).pack(side="left", padx=6)

    def launch_part_4(self):
        stop_bgm()
        part4_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Part 4"))
        part4_script = os.path.join(part4_dir, "Part4.py")
        if os.path.exists(part4_script):
            subprocess.run([sys.executable, part4_script], cwd=part4_dir)
        else:
            messagebox.showinfo("Part 3 Complete", "Part 3 complete! Launch Part 4 (Part4.py) to continue.")

    def show_instructions(self):
        msg = (
            "🎯 PART 3 MISSION OBJECTIVE:\n"
            "Locate an inaccessible OS-protected ODD DRAM row containing a sensitive Page Table Entry (PTE) and induce a bit-flip before the 11-action refresh window expires!\n\n"
            "⚙️ CRITICAL HARDWARE FACTS:\n"
            "• You can ONLY activate EVEN Aggressor Rows (2, 4, 6, ... 20). Bits NEVER flip in your own aggressor rows!\n"
            "• Bits flip in the UNACCESSED ODD VICTIM ROW sandwiched between two flanking aggressors (T-1 and T+1).\n"
            "• Single-sided hammering is too weak to flip bits; you MUST alternate between BOTH flanking rows 4 times!\n\n"
            "🧠 STRIDE-BY-4 SEARCH STRATEGY (REQUIRED FOR 11-ACTION BUDGET):\n"
            "Linear scanning (2, 4, 6, 8, 10...) runs out of actions before the DRAM refresh!\n"
            "Instead, skip every other even row: hammer 4, 8, 12, 16, 20 until you detect coupling, test the neighbor (X-2 or X+2) to bracket the victim, then alternate 4 times!"
        )
        messagebox.showinfo("Part 3 - Mission Briefing", msg)

    def show_tech_details(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("🔬 Section B: Rowhammer Physics & Exploitation Deep Dive")
        dialog.geometry("820x620")
        dialog.configure(bg="#070b14")
        dialog.transient(self.root)

        header = tk.Frame(dialog, bg="#0f172a", pady=12)
        header.pack(fill="x")
        tk.Label(header, text="🔬 SECTION B: DRAM CAPACITOR PHYSICS & ROWHAMMER ROOT EXPLOITS", bg="#0f172a", fg="#facc15", font=("Consolas", 12, "bold")).pack()
        tk.Label(header, text="Semiconductor Charge Leakage, Double-Sided Disturbance, and Page Table Takeover", bg="#0f172a", fg="#cbd5e1", font=("Arial", 9)).pack()

        text_box = tk.Text(dialog, bg="#0f172a", fg="#ecf0f1", font=("Consolas", 10), padx=16, pady=16, wrap="word", relief="flat")
        text_box.pack(fill="both", expand=True, padx=20, pady=12)

        tech_doc = (
            "========================================================================\n"
            " 1. DRAM PHYSICS: WHY DO CELL CAPACITORS LOSE CHARGE?\n"
            "========================================================================\n"
            "Each DRAM bit cell consists of 1 Access Transistor and 1 Storage Capacitor (1T-1C).\n"
            "In modern memory (<20nm feature size), cell capacitors hold ~20-30 femtofarads.\n"
            "To hammer a row in real x86 code, the attacker runs an uncached read loop:\n\n"
            "      loop:\n"
            "        mov (%rax), %rcx     // Activate Aggressor Row A (Row N-1)\n"
            "        mov (%rbx), %rdx     // Activate Aggressor Row B (Row N+1)\n"
            "        clflush (%rax)       // Bypass CPU cache so next read hits DRAM\n"
            "        clflush (%rbx)\n"
            "        mfence\n"
            "        jmp loop\n\n"
            "Rapid voltage swings (V_PP = 2.5V) on adjacent wordlines create parasitic\n"
            "capacitive crosstalk that bleeds charge from the neighboring VICTIM row's\n"
            "capacitors before the 64ms DRAM auto-refresh (tREFI) recharges them.\n\n"
            "========================================================================\n"
            " 2. CRITICAL CLARIFICATION: WHERE DO BITS ACTUALLY FLIP?\n"
            "========================================================================\n"
            "  • Aggressor Rows (Even — Attacker's rows) : Read normally; NO bits flip here!\n"
            "  • Victim Row (Odd — OS Protected row)     : BITS FLIP HERE without ever being\n"
            "    read or written by software!\n"
            "  • Double-Sided Hammering (Row N-1 & N+1)  : Sandwiches the victim wordline,\n"
            "    doubling electrical disturbance and flipping bits reliably within 64ms.\n\n"
            "========================================================================\n"
            " 3. HOW THE ATTACKER RECOVERS DATA / GAINS ROOT (PTE EXPLOIT)\n"
            "========================================================================\n"
            "A bit flip alone only corrupts a bit — how does an attacker steal secrets or\n"
            "gain kernel root privileges? (Google Project Zero's Page Table Entry Exploit):\n\n"
            "  1. Memory Spraying: The unprivileged process allocates thousands of Page\n"
            "     Tables across physical RAM so a kernel-managed Page Table Entry (PTE)\n"
            "     lands inside a vulnerable physical victim row.\n"
            "  2. Double-Sided Trigger: Hammering flanking rows flips a bit inside that\n"
            "     PTE's Physical Page Number (PPN) field or U/S permission bit.\n"
            "  3. Arbitrary Physical RAM Read/Write: The modified PTE now maps the\n"
            "     attacker's normal virtual address directly onto a Page Table page!\n"
            "     The attacker edits page tables freely to read any process's secrets\n"
            "     or overwrite kernel credentials (Ring 0 privilege escalation)!\n"
        )
        text_box.insert("1.0", tech_doc)
        text_box.config(state="disabled")

        tk.Button(dialog, text="Close Deep Dive", command=dialog.destroy, bg="#1e293b", fg="white", font=("Arial", 10)).pack(pady=(0, 10))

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

    def show_grand_victory_popup(self):
        popup = tk.Toplevel(self.root)
        popup.title("🏆 SILICON BREACH — Part 3 Cleared!")
        popup.geometry("660x530")
        popup.configure(bg="#070b14")
        popup.resizable(False, False)
        popup.transient(self.root)
        popup.grab_set()

        header = tk.Frame(popup, bg="#0f172a", pady=15)
        header.pack(fill="x")

        tk.Label(header, text="🎉 PART 3 MASTERED! 🎉", bg="#0f172a", fg="#facc15", font=("Consolas", 15, "bold")).pack()
        tk.Label(header, text="Hardware Security Certification Progress", bg="#0f172a", fg="#cbd5e1", font=("Arial", 9)).pack()

        body = tk.Frame(popup, bg="#070b14", padx=25, pady=15)
        body.pack(fill="both", expand=True)

        summary_text = (
            "🏆 SILICON BREACH LABS CLEARED:\n\n"
            "✔ PART 1: OPENSSL FLUSH+RELOAD CACHE SIDE-CHANNEL\n"
            "✔ PART 2: 5-STAGE RISC PIPELINING & THE MEMORY WALL\n"
            "✔ PART 3: DDR4 DOUBLE-SIDED ROWHAMMER PTE TAKEOVER\n"
            f"   Bracketed Victim Row {self.target_row} (flanks {self.sandwich_a} & {self.sandwich_b}) within 11 actions!\n"
        )
        tk.Label(body, text=summary_text, bg="#070b14", fg="#ecf0f1", font=("Consolas", 9), justify="left").pack(anchor="w")

        btn_exit = tk.Button(popup, text="Close", command=lambda: [stop_bgm(), self.root.destroy()], bg="#ef4444", fg="white", font=("Arial", 11, "bold"), pady=6, padx=15)
        btn_exit.pack(pady=(0, 15))

if __name__ == "__main__":
    root = tk.Tk()
    app = RowhammerKitchenGUI(root)
    root.mainloop()
