# Silicon Breach: An Interactive Microarchitectural Hardware Security Lab
**ACPA Project — Two-Page Final Report**  
**Live Web Lab:** https://geconn311.github.io/ACPA-Project/ | **Desktop Suite:** `python main.py` (Python 3 standard library)

---

## 1. Motivation and Learning Objective

Modern operating systems rely on virtual memory isolation, kernel/user privilege rings, and memory-safe abstractions to protect secrets across multi-tenant cloud hosts and personal devices. However, decades of performance optimizations in silicon—shared last-level caches, deep pipelined datapaths, high-density sub-20 nm DDR4 DRAM capacitors, and aggressive out-of-order speculative execution—have opened a class of **microarchitectural vulnerabilities** that bypass software-enforced boundaries completely. High-impact attacks such as **Flush+Reload (`CVE-2014-0076`)**, **DDR4 Rowhammer**, and **Spectre v1 (`CVE-2017-5753`)** demonstrate that even bug-free software can leak cryptographic keys or suffer Ring 0 privilege escalation due to underlying physical and architectural side effects.

Despite their importance, undergraduates frequently struggle to connect abstract lecture concepts (cache sets, pipeline stalls, page table entries, and branch predictors) to concrete security exploits. Setting up real microarchitectural attacks on bare-metal hardware is also fragile and hardware-dependent, making it impractical for an independent 30-minute lab session.

**Learning Objective:** After completing *Silicon Breach* (~25–35 minutes), an undergraduate student should be able to:
1. Explain how OS shared-page deduplication (KSM / shared `.so` libraries), `clflush`, and `rdtsc` cycle measurements enable **Flush+Reload** side-channel recovery—and why probing a cache miss alters future measurements (the reload side effect).
2. Analyze a **5-stage RISC CPU pipeline (`IF`, `DE`, `EX`, `ME`, `WB`)**, predict cumulative stall cycles across L1 SRAM, L2 SRAM, and off-chip DRAM, and explain how the Von Neumann **Memory Wall** dominates execution latency.
3. Distinguish attacker-owned **aggressor rows** from inaccessible **victim rows** in **double-sided DDR4 Rowhammer**, apply a bounded search strategy within a `tREFI` refresh window, and explain how flipping a single **Page Table Entry (PTE)** bit escalates privileges to Ring 0.
4. Trace how **Spectre v1** poisons a 2-bit Branch History Table (BHT), executes a transient out-of-bounds read whose architectural state is discarded by the Reorder Buffer (ROB) while its L1 cache footprint persists, and evaluate hardware/software mitigations (`lfence`, index masking, Site Isolation).

---

## 2. Design and Implementation

*Silicon Breach* is implemented as a dual-platform lab: a zero-setup single-file web application (`index.html` hosted on GitHub Pages using HTML5 Canvas vector rendering and a procedural Web Audio API soundtrack engine) paired with a zero-dependency Python 3 / Tkinter desktop suite (`main.py` launching `Part1.py` through `Part4.py`, each with its own synthesized scenario `.wav` track). Both platforms eliminate external image assets in favor of responsive vector hardware models (L1 SRAM die layouts, an `rdtsc` latency oscilloscope, animated 5-stage pipeline latches, a DDR4 1T-1C capacitor & PTE microscope, and a Spectre BHT + 16-bar timing histogram) alongside a persistent left-hand briefing sidebar so instructions remain visible without obscuring controls.

Each of the four sequential labs enforces a **strict locked progression** (`Section A -> Section B -> Next Part`):
- **Part 1 (OpenSSL Flush+Reload):** Students must flush stale OS lines with `clflush`, trigger a victim TLS signature that secretly loads 6 of 20 shared `libcrypto.so` T-table lines, and probe within a 19-probe budget while the L1 sets remain opaque (no spoilers) until measured via `rdtsc`.
- **Part 2 (5-Stage RISC Pipeline & Memory Wall):** Students trace a 6-instruction program (`lw`/`add`) across an animated 5-stage datapath whose `ME` (Memory Access) stage is enlarged 1.45× and wired to L1 (1 cyc), L2 (3 cyc), and DRAM (5 cyc) tiers.
- **Part 3 (DDR4 Double-Sided Rowhammer):** Students can only activate even aggressor rows (`2–20`) inside an **11-action `tREFI` window** to locate and sandwich a hidden OS-protected odd victim row (`7–19`) with four alternating double-sided hits, discharging its capacitor below threshold to flip the PTE `U/S` bit.
- **Part 4 (Spectre v1 Bounds-Check Bypass):** Students train a 2-bit BHT (`00 -> 11`), flush `array1_size` and `probe_array[0..15]`, trigger speculative OOB execution + ROB rollback, and read the 16-bar `rdtsc` histogram to exfiltrate a 4-nibble Ring 0 secret key.

**Key Design Choice Supporting the Learning Objective — Anti-Bypass, Prediction-First & Budget-Constrained Mechanics:**  
Rather than letting students passively click through animations or brute-force solutions, every lab gates progress behind an applied architectural decision. In Part 2, **Auto Run is locked** until the student first computes and locks a pre-run total stall prediction (`2 L1 + 1 L2 + 2 DRAM = 15 cycles`), steps manually through four clock cycles to observe `IF -> DE -> EX -> ME`, and correctly answers an interactive mid-run interrupt identifying which memory tier services the active `lw` address in `ME`. Similarly, in Part 3, tightening the refresh budget to **11 actions across even rows `2–20`** makes naive linear scanning mathematically impossible in worst-case placements, compelling students to reason about DRAM adjacency and invent a **stride-by-4 search (`4, 8, 12, 16, 20`)** followed by double-sided bracketing. Combined with mandatory Section B verification checkpoints, students cannot advance without demonstrating conceptual mastery.

---

## 3. Testing, Revisions, and Lessons Learned

Peer-review testing of our initial prototype uncovered five core weaknesses, all of which drove major architectural revisions:

| Peer-Review Finding | Revision Implemented | Retest Observation |
| :--- | :--- | :--- |
| **Surface-level kitchen analogy** obscured real hardware mechanics (how cache flushing, shared memory, and bit-flips work practically). | Removed all kitchen/chef metaphors completely; rebuilt every lab around real-world CVEs (`CVE-2014-0076`, Memory Wall, DDR4 PTE Rowhammer, and new **Part 4 Spectre v1**), replacing restaurant music with four scenario-matched procedural soundtracks. | Students interact directly with `clflush`, KSM, `rdtsc`, 1T-1C capacitors, PTE bits, and 2-bit BHT states without needing to translate back from an analogy. |
| **Part 2 autoplay bypass & sparse animations** let reviewers finish without understanding the CPU pipeline. | Locked Auto Run behind a pre-run stall prediction + 4 manual steps + interactive `ME` tier check; added distinct vector animations to all 5 stages (`IF`, `DE`, `EX` ALU, `ME` progress/bus, `WB -> DE` feedback) and enlarged `ME` by 1.45×. | Automated end-to-end tests confirmed Auto Run stays disabled until all three gates pass; every cycle now visibly animates across all active stages. |
| **Part 3 ambiguity & lucky guessing** (unclear whether bits flip in attacker or victim row; linear scanning could get lucky; Row `20` missing from options). | Added Row `20` (`2–20` even aggressors, `7–19` odd victims), explicitly labeled *"Bits NEVER Flip Here"* vs. *"OS Kernel PTE — BITS FLIP HERE"*, enforced 4 alternating double-sided hits, and tightened the `tREFI` window to 11 actions. | Retesting confirmed linear scans exhaust the 11-action budget while stride-by-4 (`4, 8, 12, 16, 20`) + bracketing + 4 alternating hits succeeds deterministically across every victim row `7–19`. |
| **Need for deeper technical reinforcement** (suggestion to split into Section A gameplay + Section B technical depth). | Implemented strict **Section A -> Section B -> Next Part** locking across all four labs with required technical checkpoint exams and `localStorage` persistence. | Verified that skipping to Parts 2–4 or Section B is blocked until prior hands-on objectives and exams are passed. |
| **Usability & deployment issues** discovered during live retesting (small canvas text on fullscreen ultra-wide monitors, stale GitHub Pages caching, and broken Python launcher paths after renaming files to `Part1.py`–`Part4.py`). | Capped `main` width (`1680px`), raised canvas height (`clamp(540px, 64vh, 780px)`), added width-responsive `fnt()` scaling, replaced popup briefing with a persistent left sidebar, removed the redundant Fullscreen button, and fixed all Python transition paths and `README.md`. | End-to-end Node DOM/Canvas verification and Python `py_compile` + Windows MCI audio checks all passed with zero errors. |

**Kept Design Choice (With Rationale):** While reviewers asked for deeper bare-metal realism, we intentionally kept *Silicon Breach* as a **controlled, deterministic visual simulator** rather than requiring students to compile C exploits on a vulnerable Linux VM. Real Flush+Reload, Rowhammer, and Spectre exploits are noisy, CPU-stepping dependent, and often mitigated on student laptops; deterministic hardware telemetry guarantees every undergraduate can set up and complete all four labs independently within a single 30-minute session while still applying the exact underlying microarchitectural reasoning.

**Lessons Learned:** The largest takeaway from peer review and retesting was that *visual polish alone does not guarantee learning*—if a shortcut like autoplay or brute-force scanning exists, learners will naturally take it. Designing tight physical constraints (`tREFI` budgets, opaque cache state, reload side effects, and pre-run predictions) turned the simulation itself into the teacher.
