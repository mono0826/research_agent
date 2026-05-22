"""应用日志配置：让 pipeline / stream / crew 的 INFO 在终端可见。"""



from __future__ import annotations



import logging

import sys





def setup_logging(level: int = logging.INFO) -> None:

    logging.basicConfig(

        level=level,

        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",

        datefmt="%H:%M:%S",

        stream=sys.stderr,

        force=True,

    )

    for noisy in ("httpx", "httpcore", "openai", "urllib3"):

        logging.getLogger(noisy).setLevel(logging.WARNING)


