import os
import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", "app.py",
                              "--server.address=127.0.0.1", "--browser.gatherUsageStats=false"]))
