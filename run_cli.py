import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.pipeline import execute_full_simulation

if __name__ == "__main__":
    execute_full_simulation(base_dir=BASE_DIR, verbose=True)
