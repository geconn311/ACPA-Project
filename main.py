"""
Silicon Breach (ACPA Project) — Main Desktop Launcher
Runs Part 1 (Part 1/Part1.py).
Completing each lab (Sections A & B) automatically advances:
  Part 1 -> Part 2 -> Part 3 -> Part 4
"""
import os
import sys
import subprocess

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    part1_dir = os.path.join(base_dir, "Part 1")

    part1_script = os.path.join(part1_dir, "Part1.py")
    if not os.path.exists(part1_script):
        print(f"Error: Could not find Part 1 script in: {part1_dir}")
        sys.exit(1)

    subprocess.run([sys.executable, part1_script], cwd=part1_dir)

if __name__ == "__main__":
    main()
