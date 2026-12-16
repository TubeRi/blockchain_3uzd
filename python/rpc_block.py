import argparse
import struct

from bitcoin.core import Hash, b2lx

from rpc_common import call, connect, report_errors, sats


def header_bytes(block):
    # RPC hashes are displayed in reverse byte order. The four integers use little-endian.
    return (
        struct.pack("<I", block["version"] & 0xFFFFFFFF)
        + bytes.fromhex(block.get("previousblockhash", "00" * 32))[::-1]
        + bytes.fromhex(block["merkleroot"])[::-1]
        + struct.pack("<III", block["time"], int(block["bits"], 16), block["nonce"])
    )


def main():
    parser = argparse.ArgumentParser(description="Sum all block outputs and independently hash the header.")
    parser.add_argument("blockhash", nargs="?", help="default: current regtest tip")
    args = parser.parse_args()

    rpc = connect()
    blockhash = args.blockhash or call(rpc, "getbestblockhash")
    block = call(rpc, "getblock", blockhash, 2)
    print(f"Block {blockhash} at height {block['height']}, {len(block['tx'])} transactions")
    total = 0
    for tx in block["tx"]:
        subtotal = sum(sats(output["value"]) for output in tx["vout"])
        total += subtotal
        print(f"{tx['txid']}: {subtotal} sat across {len(tx['vout'])} outputs")
    print(f"All outputs: {total} sat (includes change and coinbase).")

    header = header_bytes(block)
    calculated_hash = b2lx(Hash(header))
    raw_header = call(rpc, "getblockheader", blockhash, False)
    print(f"Header ({len(header)} bytes): {header.hex()}")
    print(f"RPC header:         {raw_header}")
    print(f"Calculated SHA256d: {calculated_hash}")
    print(f"RPC block hash:     {block['hash']}")
    if len(header) != 80 or header.hex() != raw_header or calculated_hash != block["hash"]:
        raise ValueError("Header bytes or hash differ from Bitcoin Core.")

    changed = dict(block, nonce=(block["nonce"] + 1) & 0xFFFFFFFF)
    changed_hash = b2lx(Hash(header_bytes(changed)))
    print(f"Changed nonce ({changed['nonce']}): {changed_hash}")
    if changed_hash == calculated_hash:
        raise ValueError("Changing the nonce did not change the hash.")


if __name__ == "__main__":
    with report_errors():
        main()
