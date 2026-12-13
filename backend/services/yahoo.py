"""
Optional workaround for running yfinance behind a VPN.

yfinance downloads through curl_cffi. Behind some VPNs its own DNS resolver
times out, and so does the newest Chrome TLS fingerprint. With
YAHOO_VPN_WORKAROUND=1 (set in backend/.env) Yahoo hosts are resolved by the
operating system instead, and the Safari fingerprint is used.
"""
from __future__ import annotations

import os
import socket
import sys

from dotenv import load_dotenv

load_dotenv()

_HOSTS = ("query1.finance.yahoo.com", "query2.finance.yahoo.com", "fc.yahoo.com",
          "finance.yahoo.com", "guce.yahoo.com", "consent.yahoo.com")
_applied = False


def apply_vpn_workaround() -> None:
    """Make yfinance create its sessions with the workaround. No-op unless enabled."""
    global _applied
    if _applied or os.getenv("YAHOO_VPN_WORKAROUND") != "1":
        return
    from curl_cffi import CurlOpt, requests
    import yfinance

    pinned = []
    for host in _HOSTS:
        try:
            ip = socket.getaddrinfo(host, 443, socket.AF_INET)[0][4][0]
        except OSError:
            continue
        pinned.append(f"{host}:443:{ip}")

    def new_session():
        return requests.Session(impersonate="safari", curl_options={CurlOpt.RESOLVE: pinned})

    # yf.download() builds a fresh default session on every call, so passing one
    # in once is not enough: replace the factory everywhere yfinance imported it.
    for name, module in list(sys.modules.items()):
        if name.split(".")[0] == yfinance.__name__ and hasattr(module, "new_session"):
            module.new_session = new_session
    _applied = True
