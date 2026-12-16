import os
import sys
from contextlib import contextmanager
from decimal import Decimal
from http.client import HTTPException
from pathlib import Path
from urllib.parse import quote

from bitcoin.rpc import JSONRPCError, RawProxy

SATOSHIS_PER_BTC = 100_000_000
LAB_DIR = Path(os.environ.get("LAB_DIR", Path.home() / "bitcoin-regtest-a3"))


def connect(wallet=None):
    cookie = LAB_DIR / "regtest" / ".cookie"
    try:
        auth = cookie.read_text(encoding="ascii").strip()
    except OSError as error:
        raise ValueError(f"Cannot read {cookie}. Start the regtest node and check LAB_DIR.") from error
    port = os.environ.get("LAB_RPC_PORT", "18443")
    endpoint = "/" if wallet is None else f"/wallet/{quote(wallet, safe='')}"
    proxy = RawProxy(service_url=f"http://{auth}@127.0.0.1:{port}{endpoint}", timeout=10)
    if call(proxy, "getblockchaininfo")["chain"] != "regtest":
        raise ValueError("The RPC endpoint must be on regtest.")
    return proxy


def call(proxy, method, *args):
    try:
        return getattr(proxy, method)(*args)
    except JSONRPCError as error:
        raise ValueError(f"{method}: {error.error['message']}") from error
    except (OSError, HTTPException) as error:
        raise ValueError(f"{method}: cannot reach the node or timed out ({error})") from error


def sats(btc):
    if not isinstance(btc, (Decimal, int)):
        raise ValueError("RPC amounts must be Decimal or integer BTC.")
    amount = btc * SATOSHIS_PER_BTC
    whole_satoshis = int(amount)
    if amount != whole_satoshis:
        raise ValueError("Amount contains a fraction of a satoshi.")
    return whole_satoshis


@contextmanager
def report_errors():
    try:
        yield
    except (ValueError, KeyError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1) from error
