# ACPA-Project: Kitchen Espionage

An interactive, visual educational suite designed to teach undergraduate computer architecture and microarchitectural security vulnerabilities using an intuitive kitchen hardware analogy paired with in-depth technical hardware deep dives.

The project translates complex hardware concepts—cache side-channel attacks, CPU pipelining with multi-level cache latency, and DRAM disturbance errors—into a multi-level graphical game available both as a **live web app on GitHub Pages** and as a **native Python desktop suite**.

---

## 🌐 Play Live on GitHub Pages (Zero Install)

The entire educational suite is ready to run directly in any web browser with **zero installation or downloads**:

👉 **[Launch Kitchen Espionage on GitHub Pages](https://geconn311.github.io/ACPA-Project/)**

*(To enable on your own repository: Go to `Settings` &rarr; `Pages` &rarr; Source: `Deploy from a branch` &rarr; Select `main` and `/ (root)` &rarr; Save).*

---

## 🚀 Desktop Quickstart & How to Run (Python)

The entire 3-part sequence also runs natively from the workspace root using Python's standard library:

```bash
python main.py
```

*Each level automatically transitions to the next upon completion. Individual parts can also be run directly if desired.*

---

## 🧩 Two-Section Structure: Intuition & Deep Technical Rigor

Every part of Kitchen Espionage is split into two complementary sections:
- **Section A (Kitchen Espionage Analogy):** Visual, gamified simulation where students interact with kitchen storage tiers (Prep Counter, Pantry, Walk-In Freezer) to build intuitive understanding.
- **Section B (Hardware Architecture Deep Dive):** Rigorous technical explanations, assembly/C snippets (`clflush`, `rdtsc`, `mfence`), semiconductor physics (DRAM capacitive coupling), real-world exploit pathways (Page Table Entry overwriting), and interactive critical thinking checkpoints that students must solve.

---

## 🛠️ Technologies & Tools Used

- **Web Deployment:** Pure HTML5 Canvas, modern responsive CSS, and native JavaScript single-page application (`index.html`), optimized for GitHub Pages with zero external dependencies.
- **Desktop GUI:** **Tkinter** (`Canvas`, `PhotoImage`, `messagebox`, `Spinbox`, `Frame`, etc.) using Python 3 standard libraries.
- **Audio Engine:** Background looping playback of the classic Club Penguin Pizza Parlor music (`restaurant_music.mp3`) at 10% volume, with in-game mute and volume controls. Implemented natively in Python via Windows MCI (`ctypes.windll.winmm`) and in the browser via the HTML5 Audio API.
- **Visual Models:** Pure procedural vector hardware diagrams (x86_64 L1 SRAM + RDTSC Oscilloscope + DDR4 DIMM, 5-Stage RISC Datapath with animated pipeline stages, and <20nm DRAM 1T-1C Trench Capacitors + 64-bit PTE Register) with zero image dependencies.

---

## 📋 Detailed Summary of Levels

### 🔪 Part 1: Flush+Reload Cache Side-Channel Attack
- **Desktop File:** [`Part 1/kitchen_espionage_part1.py`](Part%201/kitchen_espionage_part1.py) | **Web Tab:** Part 1
- **Concept:** Timing-based microarchitectural side-channel attack (Flush+Reload).
- **Interactive Hardware Model (Section A — Zero Spoilers):**
  - **L1 Data SRAM (32KB, 4-Set):** Fast on-die cache (<80 CPU cycles). Unprobed lines remain opaque (`[MASKED / OPAQUE]`) until discovered via timing.
  - **DDR4 DRAM (20 Shared Pages, 0–19):** Slow off-chip main memory (>250 CPU cycles). Click any DRAM cell to select it for probing.
  - **RDTSC Oscilloscope:** Displays real-time latency waveforms against a calibrated ~120-cycle threshold and flags reload side-effects if you re-probe a missed address without flushing.
- **Mandatory Hardware Deep Dive & Checkpoint (Section B):**
  - **How 'Clearing the Counter' Works:** Explains unprivileged `clflush [va]` across L1/L2/L3, shared physical DRAM frames (`.so`/`.dll` libraries like OpenSSL and KSM memory deduplication), and **Evict+Reload** LRU eviction sets.
  - **Mandatory Gate:** After extracting all 6 secret addresses within the **19-probe budget**, students must pass 2 technical questions on shared physical frames and the Reload side-effect to unlock Part 2.

---

### ⏱️ Part 2: 5-Stage CPU Pipeline & Cache Latency Simulation
- **Desktop File:** [`Part 2/kitchen_espionage_part2.py`](Part%202/kitchen_espionage_part2.py) | **Web Tab:** Part 2
- **Concept:** Classical RISC 5-stage instruction pipelining and the Von Neumann Memory Wall.
- **Interactive Hardware Model (Section A — No Autoplay Bypass):**
  - **Memory Hierarchy Map:** L1 Cache = `1.0s` (`{1, 5, 8, 12}`), L2 Cache = `3.0s` (`{3, 7, 10, 16}`), Off-Chip DRAM = `5.0s` (all other addresses).
  - **Pre-Run Prediction Gate:** Students must inspect the assembly program (`ACPAtext.txt`) and lock in their predicted **Total Memory Delay** before the CPU controls unlock.
  - **Anti-Autoplay Lock & ME Stage Interrupt:** `Auto Run` remains locked until students manually step 4 cycles and correctly identify the storage tier when the first `lw` hits the emphasized **Memory Access (`ME`)** stage.
  - **Full 5-Stage Animations:** Animates `IF` fetch packets, `DE` register reads, `EX` pulsing ALU wedge, emphasized `ME` round-trip memory bus transfers + DRAM stall meter, and `WB -> DE` golden feedback packets.
- **Mandatory Hardware Deep Dive & Checkpoint (Section B):**
  - To unlock Part 3, students must independently count L1/L2/DRAM accesses (`2 L1 + 1 L2 + 2 DRAM = 15.0s`) and explain why `add` avoids the Memory Wall.

---

### 🔨 Part 3: DRAM Double-Sided Rowhammer Disturbance Attack
- **Desktop File:** [`Part 3/kitchen_espionage_level3.py`](Part%203/kitchen_espionage_level3.py) | **Web Tab:** Part 3
- **Concept:** Physical DRAM electrical disturbance, bit-flips, and Page Table Entry (PTE) privilege escalation.
- **Interactive Hardware Model (Section A — Zero Spoilers & Tight Stride-4 Budget):**
  - **Aggressor Rows (Even: 2–18):** Attacker-accessible rows — bits **never** flip here.
  - **Victim Row (Hidden Odd: 7–17):** OS-protected kernel row holding a sensitive PTE — bits **flip here** when capacitor voltage drops below 0.35V.
  - **Tight 11-Action Refresh Budget (tREFI):** Linear scanning (`2, 4, 6, 8...`) runs out of actions before flipping; students must skip every other even row (**stride-by-4**: `4, 8, 12, 16`) to detect coupling, bracket the victim, and alternate **4 deterministic double-sided hits** (single-sided hammering cannot flip bits).
- **Mandatory Hardware Deep Dive & Checkpoint (Section B):**
  - Clearly distinguishes **Aggressor Rows vs. Victim Row** and details Google Project Zero's **Page Table Entry (PTE)** spraying exploit for Ring 0 arbitrary physical RAM read/write.
  - **Mandatory Gate:** Before Grand Victory, students must deduce the exact flipped odd victim row, confirm where bits flip, and explain PTE privilege escalation.

---

### 🏆 Mission Accomplished & Grand Victory Debrief
Upon clearing Level 3, a celebratory debrief screen celebrates the student's mastery across all three microarchitectural domains, providing options to replay individual levels or restart the entire suite.
