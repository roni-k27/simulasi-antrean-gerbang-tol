import os
import sys
import subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Auto-install dependency GUI & Excel jika belum tersedia
try:
    import customtkinter
    from PIL import Image
    import openpyxl
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "customtkinter", "pillow", "openpyxl"])

from app.dashboard import TollGateDashboardApp

if __name__ == "__main__":
    app = TollGateDashboardApp(base_dir=BASE_DIR)
    app.mainloop()
