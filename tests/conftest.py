import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# Sample videos (not in git): set TS_SAMPLE_DIR or put them in ./input
SAMPLE_DIR = os.environ.get("TS_SAMPLE_DIR", os.path.join(ROOT, "input"))
