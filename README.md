# Silicon Breach — Microarchitectural Hardware Security Lab (ACPA Project)

An interactive 4-part computer architecture and hardware security lab built around **real-world microarchitectural vulnerabilities** (no abstractions or kitchen analogies), available both on **GitHub Pages** and as a **native Python/Tkinter desktop suite**.

👉 **[Launch Silicon Breach on GitHub Pages](https://geconn311.github.io/ACPA-Project/)**

## 🚀 Desktop Quickstart (Python 3)

```bash
python main.py
```

Parts transition sequentially upon passing each Section A live lab and Section B hardware verification exam.

---

## 🔒 Strict Sequential Progression (Sections A & B)

Every part enforces **locked progression**:
- **Section A (Live Hardware Lab):** Complete the real-world exploit or pipeline analysis first to unlock Section B.
- **Section B (Hardware Deep Dive & Verification Exam):** Pass the technical architecture checkpoint to unlock the next Part.

---

## 📋 4 Real-World Hardware Security Labs

### 1. Part 1 — OpenSSL Flush+Reload Cache Side-Channel (CVE-2014-0076)
- **Files:** [`Part 1/kitchen_espionage_part1.py`](Part%201/kitchen_espionage_part1.py) | Web Tab 1
- **Scenario:** Multi-tenant cloud host sharing `libcrypto.so` physical DRAM frames via OS page deduplication (KSM).
- **Mechanics:** Zero-spoiler opaque L1 SRAM & DDR4 DRAM grid, animated `clflush` sweeps, `rdtsc` oscilloscope (<80 cyc hit vs. >250 cyc miss), reload side-effect tracking, 19-probe budget, and mandatory Section B exam.

### 2. Part 2 — 5-Stage RISC CPU Pipeline & The Von Neumann Memory Wall
- **Files:** [`Part 2/kitchen_espionage_part2.py`](Part%202/kitchen_espionage_part2.py) | Web Tab 2
- **Scenario:** Profiling a 5-stage in-order RISC datapath (`IF`, `DE`, `EX`, `ME ★`, `WB`) across on-die L1 SRAM (1 cyc), L2 Unified SRAM (3 cyc), and off-chip DDR4 DRAM (5 cyc stall).
- **Mechanics:** Pre-run total stall prediction gate, locked Auto Run until 4 manual steps + interactive `ME` tier interrupt, full 5-stage vector animations with emphasized `ME` stage, and mandatory Section B tier-count exam.

### 3. Part 3 — DDR4 Double-Sided Rowhammer Kernel PTE Takeover
- **Files:** [`Part 3/kitchen_espionage_level3.py`](Part%203/kitchen_espionage_level3.py) | Web Tab 3
- **Scenario:** Unprivileged Linux user process inducing capacitive crosstalk on a <20nm DDR4 DIMM to flip an OS kernel Page Table Entry (PTE) bit into Ring 0.
- **Mechanics:** Even aggressor rows `2–20` (where bits never flip) vs. hidden odd victim rows `7–19` (where bits flip), tight **11-action `tREFI` refresh budget** requiring stride-by-4 search (`4, 8, 12, 16, 20`) and 4 deterministic alternating double-sided hits, plus mandatory Section B PTE exam.

### 4. Part 4 (NEW) — Spectre v1 Bounds-Check Bypass (CVE-2017-5753)
- **Files:** [`Part 4/spectre_v1_lab.py`](Part%204/spectre_v1_lab.py) | Web Tab 4
- **Scenario:** Unprivileged process exploiting a 2-bit Branch History Table (BHT) and out-of-order speculative execution past `if (x < array1_size)` to exfiltrate a 4-nibble Ring 0 kernel secret key.
- **Mechanics:** Saturate the 2-bit BHT (`00 -> 11`), flush `array1_size` + `probe_array[0..15]`, trigger transient out-of-bounds execution & architectural ROB rollback (leaving the L1 cache footprint intact), sweep `rdtsc` histogram to recover all 4 hex nibbles, and pass the Section B mitigations exam (`lfence`, index masking, Site Isolation).
