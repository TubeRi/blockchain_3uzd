import argparse
import io
import json
from decimal import Decimal
from pathlib import Path

from bitcoin.core import CTransaction, Hash, b2lx

from rpc_common import call, connect, report_errors, sats

LEGACY_TX = Path(__file__).with_name("data") / "alice_legacy.hex"


def prevout_value(txin, saved_prevouts):
    outpoint = (txin["txid"], txin["vout"])
    if outpoint in saved_prevouts:
        return sats(saved_prevouts[outpoint]), "saved pre-payment listunspent"
    if "prevout" in txin:
        return sats(txin["prevout"]["value"]), "getrawtransaction verbosity 2"
    raise ValueError(f"missing previous output {outpoint[0]}:{outpoint[1]}; supply its saved listunspent data")


def describe_outputs(decoded, recipient=None):
    total = 0
    found = False
    for output in decoded["vout"]:
        script = output["scriptPubKey"]
        amount = sats(output["value"])
        total += amount
        address = script.get("address", "(no single address)")
        is_payment = address == recipient and amount == 100_000_000
        found = found or is_payment
        label = " (1 BTC payment)" if is_payment else ""
        print(f"Output {output['n']}: {amount} sat, {script['type']}, {address}{label}")
    if recipient and not found:
        raise ValueError("No 1 BTC output pays the supplied recipient address.")
    return total


def compare_serialization(label, decoded, raw_hex):
    raw = bytes.fromhex(raw_hex)
    tx = CTransaction.deserialize(raw)
    stripped = io.BytesIO()
    tx.stream_serialize(stripped, include_witness=False)
    base = stripped.getvalue()
    txid = b2lx(Hash(base))
    wtxid = b2lx(Hash(raw))
    weight = 3 * len(base) + len(raw)
    vsize = (weight + 3) // 4
    print(f"\n{label}")
    print(f"txid:  {txid}\nwtxid: {wtxid}")
    print(f"Base: {len(base)} B, size: {len(raw)} B, weight: {weight} WU, vsize: {vsize} vB")
    for index, txin in enumerate(decoded["vin"]):
        script_sig = txin["scriptSig"]["hex"] or "(empty)"
        witness = ", ".join(txin.get("txinwitness", [])) or "(none)"
        print(f"Input {index} scriptSig: {script_sig}\nInput {index} witness: {witness}")
    calculated = (txid, wtxid, len(raw), weight, vsize)
    reported = tuple(decoded[key] for key in ("txid", "hash", "size", "weight", "vsize"))
    if calculated != reported:
        raise ValueError(f"{label}: IDs or sizes disagree with Bitcoin Core.")
    print("IDs and sizes match Bitcoin Core.")


def main():
    parser = argparse.ArgumentParser(description="Report a confirmed regtest payment and compare it with legacy bytes.")
    parser.add_argument("txid")
    parser.add_argument("blockhash")
    parser.add_argument("--sender-wallet", default="MIF")
    parser.add_argument("--recipient", help="expected 1 BTC destination address")
    parser.add_argument("--prevouts", type=Path, help="saved listunspent JSON from before the payment")
    args = parser.parse_args()

    rpc = connect()
    raw = call(rpc, "getrawtransaction", args.txid, False, args.blockhash)
    decoded = call(rpc, "decoderawtransaction", raw)
    if any("coinbase" in txin for txin in decoded["vin"]):
        raise ValueError("A coinbase has no spend inputs, so this fee formula does not apply.")

    saved = {}
    if args.prevouts:
        try:
            rows = json.loads(args.prevouts.read_text(encoding="utf-8-sig"), parse_float=Decimal)
        except OSError as error:
            raise ValueError(f"Cannot read prevouts file {args.prevouts}: {error}") from error
        saved = {(row["txid"], row["vout"]): row["amount"] for row in rows}
    detailed = call(rpc, "getrawtransaction", args.txid, 2, args.blockhash)
    print(f"Payment in block {args.blockhash}")
    total_in = 0
    for txin in detailed["vin"]:
        amount, source = prevout_value(txin, saved)
        print(f"Input {txin['txid']}:{txin['vout']}: {amount} sat ({source})")
        total_in += amount

    total_out = describe_outputs(decoded, args.recipient)
    fee = total_in - total_out
    if fee < 0:
        raise ValueError("Outputs exceed inputs. Check the saved prevout amounts.")
    wallet_tx = call(connect(args.sender_wallet), "gettransaction", args.txid)
    if "fee" not in wallet_tx:
        raise ValueError("The wallet has no fee field. Supply the sending wallet.")
    wallet_fee = sats(wallet_tx["fee"])
    print(f"Fee: {total_in} - {total_out} = {fee} sat")
    print(f"Sender wallet fee: {wallet_fee} sat")
    if fee != abs(wallet_fee):
        raise ValueError("Calculated fee differs from the wallet fee magnitude.")
    print(f"Fee rate: {Decimal(fee) / decoded['vsize']:.2f} sat/vB")

    compare_serialization("Regtest payment", decoded, raw)
    legacy_hex = LEGACY_TX.read_text(encoding="ascii").strip()
    legacy = call(rpc, "decoderawtransaction", legacy_hex)
    compare_serialization("Legacy example", legacy, legacy_hex)
    print("The txid hashes stripped bytes; the wtxid hashes all bytes. A legacy transaction has no witness to strip.")


if __name__ == "__main__":
    with report_errors():
        main()
