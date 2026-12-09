# Silicon Breach — Microarchitectural Hardware Security Lab (ACPA Project)

An interactive 4-part computer architecture and hardware security lab built around **real-world microarchitectural vulnerabilities**, playable immediately in any browser via **GitHub Pages** (zero installation) or locally as a **Python 3 / Tkinter desktop suite** (standard library only — no `pip install` required).

👉 **[Launch Silicon Breach on GitHub Pages](https://geconn311.github.io/ACPA-Project/)**  
🎧 **[Listen to the 5-Minute Audio Introduction (`Recording.mp3`)](Recording.mp3)** ([Direct Download](https://github.com/geconn311/ACPA-Project/raw/main/Recording.mp3))  
📄 **[Read the Final Two-Page Report (`FINAL_REPORT.md`)](FINAL_REPORT.md)**

- **Target Audience:** Undergraduate Computer Architecture / Cybersecurity students
- **Estimated Completion Time:** ~25–35 minutes (all 4 labs + Section B verification exams)
- **Prerequisites:** Modern web browser *or* Python 3.8+ (uses built-in `tkinter` only; zero third-party packages)

---

## 🚀 Independent Setup & Quickstart

### Option A: Browser (Recommended — Zero Setup)
1. Open **[https://geconn311.github.io/ACPA-Project/](https://geconn311.github.io/ACPA-Project/)** (or open `index.html` locally in Chrome, Edge, Firefox, or Safari).
2. Read the persistent **Left Instructions Sidebar** for each lab and complete **Section A (Live Hardware Simulation)** followed by **Section B (Hardware Deep Dive & Verification Exam)** to unlock the next part.
3. Click **🔇 Music** and **🔔 SFX** in the top bar for scenario-matched procedural soundtracks (distinct synth themes for Parts 1–4 & Certification) and hardware/UI sound effects.

### Option B: Native Desktop Suite (Python 3)
```bash
git clone https://github.com/geconn311/ACPA-Project.git
cd ACPA-Project
python main.py
```
`main.py` launches **Part 1** (`Part 1/Part1.py`). Passing each lab's Section A simulation and Section B hardware verification checkpoint automatically advances through `Part 1 -> Part 2 -> Part 3 -> Part 4`. You can also launch any individual lab directly (e.g., `python "Part 3/Part3.py"`).

---

## 🔒 Strict Sequential Progression (Sections A & B)

Every part enforces **locked progression** so students cannot skip labs or bypass core decisions:
- **Section A (Live Hardware Lab):** Complete the hands-on exploit or pipeline analysis first to unlock Section B.
- **Section B (Hardware Deep Dive & Verification Exam):** Pass the architecture checkpoint to unlock the next Part.

---

## 📋 4 Real-World Hardware Security Labs

### 1. Part 1 — OpenSSL Flush+Reload Cache Side-Channel (`CVE-2014-0076`)
- **Files:** [`Part 1/Part1.py`](Part%201/Part1.py) | [`Part 1/part1_sidechannel.wav`](Part%201/part1_sidechannel.wav) | Web Tab 1
- **Scenario:** Multi-tenant cloud host sharing `libcrypto.so` physical DRAM frames via OS page deduplication (KSM).
- **Mechanics:** Zero-spoiler opaque L1 SRAM & clickable DDR4 DRAM grid, animated `clflush` sweeps across L1/L2/L3, `rdtsc` timing oscilloscope (<80 cyc hit vs. >250 cyc miss), reload side-effect tracking, 19-probe budget, and mandatory Section B exam.

### 2. Part 2 — 5-Stage RISC CPU Pipeline & The Von Neumann Memory Wall
- **Files:** [`Part 2/Part2.py`](Part%202/Part2.py) | [`Part 2/ACPAtext.txt`](Part%202/ACPAtext.txt) | [`Part 2/part2_pipeline.wav`](Part%202/part2_pipeline.wav) | Web Tab 2
- **Scenario:** Profiling a 5-stage in-order RISC datapath (`IF`, `DE`, `EX`, `ME ★`, `WB`) across on-die L1 SRAM (1 cyc), L2 Unified SRAM (3 cyc), and off-chip DDR4 DRAM (5 cyc stall).
- **Mechanics:** Pre-run total stall prediction gate, locked Auto Run until 4 manual steps + interactive `ME` storage-tier interrupt, full 5-stage vector animations + `WB -> DE` feedback bus with emphasized `ME` stage, and mandatory Section B tier-count & stall exam (`2 L1 + 1 L2 + 2 DRAM = 15 cyc`).

### 3. Part 3 — DDR4 Double-Sided Rowhammer Kernel PTE Takeover
- **Files:** [`Part 3/Part3.py`](Part%203/Part3.py) | [`Part 3/part3_rowhammer.wav`](Part%203/part3_rowhammer.wav) | Web Tab 3
- **Scenario:** Unprivileged Linux user process inducing capacitive crosstalk on a <20nm DDR4 DIMM to flip an OS kernel Page Table Entry (PTE) U/S bit into Ring 0.
- **Mechanics:** Even aggressor rows `2–20` (where bits never flip) vs. hidden odd victim rows `7–19` (where bits flip), tight **11-action `tREFI` refresh window** requiring stride-by-4 search (`4, 8, 12, 16, 20`) and 4 deterministic alternating double-sided hits, plus mandatory Section B PTE exam.

### 4. Part 4 — Spectre v1 Bounds-Check Bypass (`CVE-2017-5753`)
- **Files:** [`Part 4/Part4.py`](Part%204/Part4.py) | [`Part 4/part4_spectre.wav`](Part%204/part4_spectre.wav) | Web Tab 4
- **Scenario:** Unprivileged process exploiting a 2-bit Branch History Table (BHT) and out-of-order speculative execution past `if (x < array1_size)` to exfiltrate a 4-nibble Ring 0 kernel secret key.
- **Mechanics:** Saturate the 2-bit BHT (`00 -> 11`), flush `array1_size` + `probe_array[0..15]`, trigger transient out-of-bounds execution & architectural ROB rollback (leaving the L1 cache footprint intact), sweep the 16-bar `rdtsc` histogram to recover all 4 hex nibbles, and pass the Section B mitigations exam (`lfence`, index masking, Site Isolation).

---

## 📄 Course Deliverables
- [`Recording.mp3`](Recording.mp3) ([Direct Download](https://github.com/geconn311/ACPA-Project/raw/main/Recording.mp3)) — Five-minute audio introduction to *Silicon Breach*
- [`FINAL_REPORT.md`](FINAL_REPORT.md) — Two-page final project report (Motivation, Design & Implementation, Testing/Revisions/Lessons Learned)
