import os

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "slow_timing: wall-clock budget tests; flaky under load, run with HEARSAY_TIMING_TESTS=1")


def pytest_collection_modifyitems(items):
    if os.environ.get("HEARSAY_TIMING_TESTS") == "1":
        return
    skip = pytest.mark.skip(reason="timing test; set HEARSAY_TIMING_TESTS=1")
    for item in items:
        if "slow_timing" in item.keywords:
            item.add_marker(skip)
