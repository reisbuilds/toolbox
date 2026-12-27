#!/usr/bin/env python3
"""Runs every test, split across processes. Each test uses its own temp folder, so order doesn't matter."""
import os, subprocess, sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_harness

names = [t.id() for suite in unittest.defaultTestLoader.loadTestsFromModule(test_harness) for t in suite]
n = min(4, os.cpu_count() or 1)
jobs = [subprocess.Popen([sys.executable, "-m", "unittest", *names[i::n]], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for i in range(n)]
failed = 0
for j in jobs:
    out = j.communicate()[0]
    failed += bool(j.returncode)
    print(out if j.returncode else out.strip().splitlines()[-1])
print(f"{len(names)} tests in {n} processes: {'FAILED' if failed else 'all passed'}")
sys.exit(bool(failed))
