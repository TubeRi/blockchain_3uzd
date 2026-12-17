import base64
import json
import os
import sys
from contextlib import contextmanager
from decimal import Decimal
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from urllib.parse import quote

SATOSHIS_PER_BTC = 100_000_000
LAB_DIR = Path(os.environ.get("LAB_DIR", Path.home() / "bitcoin-regtest-a3"))


def connect(wallet=None):
    cookie = LAB_DIR / "regtest" / ".cookie"
    try:
        auth = cookie.read_text(encoding="ascii").strip()
    except OSError as error:
        raise ValueError(f"Cannot read {cookie}. Start the regtest node and check LAB_DIR.") from error
    port = int(os.environ.get("LAB_RPC_PORT", "18443"))
    endpoint = "/" if wallet is None else f"/wallet/{quote(wallet, safe='')}"
    proxy = (port, endpoint, base64.b64encode(auth.encode("ascii")).decode("ascii"))
    if call(proxy, "getblockchaininfo")["chain"] != "regtest":
        raise ValueError("The RPC endpoint must be on regtest.")
    return proxy


def call(proxy, method, *args):
    port, endpoint, credentials = proxy
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": args})
    connection = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request("POST", endpoint, body, {
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/json",
        })
        response = connection.getresponse()
        payload = response.read()
    except (OSError, HTTPException) as error:
        raise ValueError(f"{method}: cannot reach the node or timed out ({error})") from error
    finally:
        connection.close()

    try:
        reply = json.loads(payload, parse_float=Decimal)
    except (ValueError, UnicodeError) as error:
        raise ValueError(f"{method}: unexpected RPC response (HTTP {response.status})") from error
    if reply.get("error"):
        raise ValueError(f"{method}: {reply['error']['message']}")
    return reply["result"]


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
