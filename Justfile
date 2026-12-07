# <FILE>Justfile</FILE> - <DESC>Canonical project commands shared by local runs and CI.</DESC>
# <VERS>VERSION: 0.2.0</VERS>
# <WCTX>Web dashboard slice.</WCTX>
# <CLOG>Added dashboard and dashboard-serve recipes.</CLOG>

default: check

fmt:
    uv run ruff format .

fmt-check:
    uv run ruff format --check .

lint:
    uv run ruff check .

typecheck:
    uv run mypy

test:
    uv run pytest

check: fmt-check lint typecheck test

audit:
    uv run --with pip-audit pip-audit

# Compile the Windows BLE helper (needs C: mounted; see steering/INTENTIONS.md).
build:
    uv run ridgid-battery build-helper

dashboard:
    uv run ridgid-battery dashboard

dashboard-serve:
    uv run ridgid-battery dashboard --serve

# <FILE>Justfile</FILE> - <DESC>Canonical project commands shared by local runs and CI.</DESC>
# <VERS>END OF VERSION: 0.2.0</VERS>
