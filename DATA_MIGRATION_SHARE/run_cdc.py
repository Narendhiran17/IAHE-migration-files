"""
Root Wrapper for run_cdc.py.
Delegates to DATA MIGRATION/run_cdc.py.
"""
import sys
import os

script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "DATA MIGRATION", "run_cdc.py")
with open(script_path, "r", encoding="utf-8") as f:
    code = f.read()

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "DATA MIGRATION"))
exec(compile(code, script_path, "exec"))
