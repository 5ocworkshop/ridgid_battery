# <FILE>src/ridgid_battery/orc_logging_setup.py</FILE> - <DESC>Central stdlib logging configuration with per-module levels.</DESC>
# <VERS>VERSION: 0.1.0</VERS>
# <WCTX>Slice 1 (scan).</WCTX>
# <CLOG>Created stderr logging setup; RIDGID_LOG=module=LEVEL,... overrides per module.</CLOG>
import logging
import os
import sys


def setup_logging(*, verbose: bool) -> None:
    """INFO by default (DEBUG with --verbose); RIDGID_LOG='pkg.mod=DEBUG,...' tunes modules."""
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        stream=sys.stderr,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        force=True,
    )
    for item in filter(None, os.environ.get("RIDGID_LOG", "").split(",")):
        name, _, level = item.partition("=")
        logging.getLogger(name.strip()).setLevel(level.strip().upper() or "DEBUG")


# <FILE>src/ridgid_battery/orc_logging_setup.py</FILE> - <DESC>Central stdlib logging configuration with per-module levels.</DESC>
# <VERS>END OF VERSION: 0.1.0</VERS>
