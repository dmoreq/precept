import os
import sys
from pathlib import Path

sys.path[:0] = [os.environ["SHOP_APP_DIR"], str(Path(__file__).parent)]
