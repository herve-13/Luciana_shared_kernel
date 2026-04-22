from __future__ import annotations

import logging


def configure_logging() -> None:
    root = logging.getLogger()
    if getattr(root, "_chatfriends_logging_configured", False):
        return

    root.setLevel(logging.INFO)
    for handler in list(root.handlers):
        root.removeHandler(handler)

    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    )

    root.addHandler(console)
    root._chatfriends_logging_configured = True
