import io
import unittest
from contextlib import redirect_stdout
from decimal import Decimal

from bitcoin.core import Hash, b2lx

from rpc_block import header_bytes
from rpc_common import sats
from rpc_transaction import describe_outputs, prevout_value


class AnalysisTests(unittest.TestCase):
    def test_header_matches_genesis_block(self):
        # Public mainnet genesis header fields. No live node is needed for this test.
        block = {
            "version": 1,
            "merkleroot": "4a5e1e4baab89f3a32518a88c31bc87f618f76673e2cc77ab2127b7afdeda33b",
            "time": 1231006505,
            "bits": "1d00ffff",
            "nonce": 2083236893,
        }
        header = header_bytes(block)
        self.assertEqual(len(header), 80)
        self.assertEqual(b2lx(Hash(header)), "000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f")
        self.assertNotEqual(header, header_bytes(dict(block, nonce=block["nonce"] + 1)))

    def test_saved_prevout_uses_transaction_id_and_index(self):
        txin = {"txid": "example", "vout": 1}
        saved = {("example", 0): Decimal("1"), ("example", 1): Decimal("0.00000282")}
        self.assertEqual(prevout_value(txin, saved), (282, "saved pre-payment listunspent"))

    def test_missing_prevout_has_explicit_error(self):
        with self.assertRaisesRegex(ValueError, "missing previous output example:1"):
            prevout_value({"txid": "example", "vout": 1}, {})

    def test_fraction_of_a_satoshi_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "fraction of a satoshi"):
            sats(Decimal("0.000000001"))

    def test_output_without_address(self):
        output = {"n": 0, "value": Decimal("0"), "scriptPubKey": {"type": "nulldata"}}
        text = io.StringIO()
        with redirect_stdout(text):
            self.assertEqual(describe_outputs({"vout": [output]}), 0)
        self.assertIn("nulldata, (no single address)", text.getvalue())


if __name__ == "__main__":
    unittest.main()
