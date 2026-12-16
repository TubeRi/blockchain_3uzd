from datetime import datetime, timezone

from rpc_common import call, connect, report_errors


def main():
    rpc = connect()
    chain = call(rpc, "getblockchaininfo")
    network = call(rpc, "getnetworkinfo")
    print(f"Observed (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    for key in ("chain", "blocks", "headers", "initialblockdownload"):
        print(f"{key}: {chain[key]}")
    print(f"Version: {network['version']} ({network['subversion']})")
    print(f"Peers: {call(rpc, 'getconnectioncount')}")
    print("An isolated regtest node can have zero peers and old blocks; it only advances when we mine.")


if __name__ == "__main__":
    with report_errors():
        main()
