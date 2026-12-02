# Silicon Breach — Five-Minute Final Presentation Script (Voice-Only)

**Delivery Notes:** Designed strictly for **voice-only** delivery (~720 words, ~5:00 minutes at a natural speaking pace of ~140–145 words per minute). Avoid visual pointers ("as you see here") and pause briefly at each timestamp marker.

---

### [0:00 – 0:45] Introduction & Learning Objective (~105 words)
Hello everyone. Our final project is **Silicon Breach**, an interactive four-part microarchitectural hardware security lab built for undergraduate computer architecture and cybersecurity students, playable immediately in a web browser via GitHub Pages or locally in Python.

In most introductory security classes, students learn that operating systems isolate processes using virtual memory and privilege rings. **Our core learning objective** is for undergraduates to understand *why* software isolation alone is not enough—and to practically diagnose and apply four foundational hardware security concepts: **Flush+Reload cache timing side-channels**, **CPU pipeline memory-wall stalls**, **double-sided DDR4 Rowhammer fault injection**, and **Spectre v1 speculative execution**.

---

### [0:45 – 1:40] How the Lab Works (~125 words)
Silicon Breach walks a student through four real-world hardware scenarios in strict sequential order. Every part is split into two locked stages: **Section A**, an interactive hardware simulation with live telemetry and a persistent briefing sidebar, and **Section B**, a mandatory technical verification exam that must be passed to unlock the next lab.

In **Part 1**, students execute an OpenSSL Flush+Reload attack using `clflush` and `rdtsc` timing to recover secret T-table indices without being shown the cache contents. In **Part 2**, they profile a five-stage RISC pipeline—Fetch, Decode, Execute, an emphasized Memory Access stage, and Writeback—where autoplay is locked until they predict total stall cycles and identify cache tiers manually. **Part 3** challenges them to trigger a DDR4 Rowhammer kernel takeover, and **Part 4** ties everything together with a Spectre v1 branch-predictor exploit.

---

### [1:40 – 3:35] Deep Walkthrough of One Representative Player Decision: Part 3 Rowhammer (~260 words)
To show how a player actively applies a hardware concept rather than guessing, let's walk through a pivotal decision in **Part 3: DDR4 Double-Sided Rowhammer**.

The player acts as an unprivileged Linux user process sharing a DRAM bank with the operating system kernel. Inside this bank are twenty physical rows. The player is only permitted to access **even rows—2 through 20**. Hidden somewhere among the inaccessible **odd rows—7 through 19**—is an OS-protected Page Table Entry, or PTE, controlling memory permissions.

Crucially, the player faces a strict **11-action budget**, representing the real-world **64-millisecond DDR4 `tREFI` auto-refresh window**. Once eleven activations expire, DRAM refreshes all capacitors back to full charge and the exploit fails.

Here is the player's key decision: **How should they search for the hidden victim row?**

A student who scans linearly—hammering Row 2, then 4, then 6, then 8, and so on—quickly discovers they run out of actions before they can finish flipping the bit. Even if they stumble onto one neighboring even row and keep hammering that single row repeatedly, the hardware feedback warns them that single-sided hammering cannot drain enough charge, and that **bits never flip in the attacker's own even rows**—only in the unaccessed odd victim row next door.

Instead, the student must think like a hardware attacker and apply a **stride-by-4 search**: probing Row 4, then 8, then 12, then 16, then 20. Because every odd victim row sits between two adjacent even rows, striding by four guarantees detecting capacitive crosstalk in at most five activations. Suppose Row 12 triggers a voltage-coupling alert. The student knows the victim must be either Row 11 or Row 13. They test one neighbor—say Row 10—to bracket Row 11. Now that both flanking aggressors—Row 10 and Row 12—are confirmed, the student has enough actions left within the 11-action window to **alternate hammering Row 10 and Row 12 four times**. Each double-sided swing drains the sandwiched victim capacitor from 1.20 volts down below threshold, flipping the PTE's User/Supervisor bit from 1 to 0 and granting Ring 0 kernel read/write access.

---

### [3:35 – 4:25] What the Player Learns from the Outcome (~115 words)
Notice what the student learns from *both* outcomes. If they brute-force linearly or hammer one row repeatedly, the refresh timeout immediately teaches them why real Rowhammer exploits are constrained by physical refresh intervals and require double-sided capacitive coupling. When they succeed using stride-by-4 bracketing, they directly experience how accessing *only* their own legal memory rows can corrupt an isolated kernel page table without ever violating a software permission check.

Immediately afterward, **Part 3 Section B** locks progression until the student verifies two conceptual takeaways: which row actually experiences the bit-flip, and how flipping a single PTE privilege bit converts a random hardware fault into full root escalation.

---

### [4:25 – 5:00] Peer-Review Revisions & Closing (~90 words)
This final version was directly shaped by our peer-review feedback. Reviewers noted that our prototype's kitchen analogy hid real hardware details, that Part 2 could be bypassed with autoplay, and that Part 3 allowed lucky guessing. In response, we removed the kitchen metaphor entirely in favor of authentic CVE scenarios, added strict prediction and manual-step gates in Part 2, tightened Part 3 into the 11-action stride-by-4 Rowhammer challenge, added Part 4 Spectre v1, and paired every scenario with matching audio and enlarged fullscreen visuals. Thank you for listening.
