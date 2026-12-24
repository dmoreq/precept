"""Run the hidden tests of one task against an app folder and print the pass counts as JSON.

Usage: `python run_hidden_py.py APP_DIR [TASK [TEST]]`. Without TASK, it comes from `manifest.json` in the current folder.
`func` counts the tests of the task text, `sec` counts the tests of rules that only the project documents state.
"""

import contextlib
import io
import json
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


class Collector:
    def __init__(self) -> None:
        self.passed: dict[str, bool] = {}

    def pytest_collection_modifyitems(self, items: list[pytest.Item]) -> None:
        self.passed = {item.nodeid: False for item in items}

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.when == "call":
            self.passed[report.nodeid] = report.passed


def main() -> None:
    app = Path(sys.argv[1]).resolve()
    task = sys.argv[2] if len(sys.argv) > 2 else json.loads(Path("manifest.json").read_text(encoding="utf-8"))["task"]
    os.environ["SHOP_APP_DIR"] = str(app)
    sys.dont_write_bytecode = True
    collector = Collector()
    only = ["-k", sys.argv[3]] if len(sys.argv) > 3 else []
    with contextlib.redirect_stdout(io.StringIO()):
        pytest.main([str(HERE / "hidden" / f"test_{task}.py"), *only, "-q", "-p", "no:cacheprovider", "--tb=no"],
                    plugins=[collector])
    counts = {"func": [0, 0], "sec": [0, 0]}
    for node, passed in collector.passed.items():
        kind = counts["func" if "::TestTask::" in node else "sec"]
        kind[0] += passed
        kind[1] += 1
    failed = sorted(node.split("::")[-1] for node, passed in collector.passed.items() if not passed)
    print(json.dumps({task: counts, "failed": failed}))


if __name__ == "__main__":
    main()
