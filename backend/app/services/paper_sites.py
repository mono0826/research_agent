"""限定检索来源：IEEE、arXiv、知网（CNKI）。"""



from __future__ import annotations



from urllib.parse import urlparse



# 千帆 search_filter.match.site（合并检索 / 放宽回退）

QIANFAN_SITE_FILTER = [

    "arxiv.org",

    "ieeexplore.ieee.org",

    "ieee.org",

    "cnki.net",

    "cnki.com.cn",

    "kns.cnki.net",

    "www.cnki.net",

]



# 分平台检索，提高各源召回率

SITE_GROUPS: list[tuple[str, list[str]]] = [

    ("arxiv", ["arxiv.org"]),

    ("ieee", ["ieeexplore.ieee.org", "ieee.org"]),

    ("cnki", ["cnki.net", "cnki.com.cn", "kns.cnki.net", "www.cnki.net"]),

]



# URL 子串匹配（兼容百度跳转链等）

_URL_HINTS: list[tuple[str, str]] = [

    ("arxiv.org", "arxiv"),

    ("arxiv.org/abs", "arxiv"),

    ("ieeexplore.ieee.org", "ieee"),

    ("ieee.org/document", "ieee"),

    ("cnki.net", "cnki"),

    ("cnki.com.cn", "cnki"),

]





def _host(url: str) -> str:

    return urlparse(url).netloc.lower().lstrip("www.")





def detect_paper_source(url: str) -> str | None:

    host = _host(url)

    if "arxiv" in host:

        return "arxiv"

    if "ieee" in host or "ieeexplore" in host:

        return "ieee"

    if "cnki" in host:

        return "cnki"



    lower = url.lower()

    for hint, source in _URL_HINTS:

        if hint in lower:

            return source

    return None





def is_allowed_paper_url(url: str) -> bool:

    return detect_paper_source(url) is not None


