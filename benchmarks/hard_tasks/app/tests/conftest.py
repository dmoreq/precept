import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shop import catalog, open_shop


@pytest.fixture
def shop(tmp_path):
    shop = open_shop(str(tmp_path / "shop.db"), clock=lambda: 1_780_000_000)
    catalog.add_product(shop, "mug", "Mug", 1200, stock=10)
    catalog.add_product(shop, "tee", "T-shirt", 2500, stock=5)
    catalog.add_coupon(shop, "TEN", 1000, max_uses=2)
    yield shop
    shop.db.close()
