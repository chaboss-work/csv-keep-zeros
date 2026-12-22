import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import csv_keep_zeros as ckz  # noqa: E402

DATA = """zip,phone,order_id,article,qty,price,name,date
01234,+38111234567,1234567890123456789,12E4,5,1.50,007 Ltd,01/02/2026
10001,+38155555555,,34567,7,0.99,Bond,02/02/2026
"""


def buffer(text=DATA):
    return io.StringIO(text)


class FindTest(unittest.TestCase):
    def test_reasons(self):
        self.assertEqual(ckz.find_text_columns(buffer()), {
            "zip": ["leading zeros"], "phone": ["plus sign"],
            "order_id": ["long ids with empty cells"], "article": ["codes like 12E4"]})

    def test_pandas_really_damages_them(self):
        """If pandas changes its rules, this test tells us the tool is no longer needed."""
        plain = pd.read_csv(buffer())
        self.assertEqual(plain["zip"][0], 1234)
        self.assertEqual(plain["phone"][0], 38111234567)
        self.assertNotEqual(int(plain["order_id"][0]), 1234567890123456789)
        self.assertEqual(plain["article"][0], 120000.0)

    def test_normal_numbers_are_left_alone(self):
        text = "a,b,c,d,e\n0,0.5,-3,1e-5,1234567890123456789\n1,0,4,2.5E+3,2\n"
        self.assertEqual(ckz.find_text_columns(buffer(text)), {})

    def test_text_column_with_zeros_is_not_reported(self):
        self.assertEqual(ckz.find_text_columns(buffer("a\n007\nx\n")), {})

    def test_empty_and_header_only(self):
        self.assertEqual(ckz.find_text_columns(buffer("a,b\n")), {})
        self.assertEqual(ckz.find_text_columns(buffer("a,b\n,\n,\n")), {})

    def test_zero_only_in_a_later_chunk(self):
        old, ckz.CHUNK_ROWS = ckz.CHUNK_ROWS, 2
        try:
            self.assertEqual(ckz.find_text_columns(buffer("a\n1\n2\n3\n04\n")), {"a": ["leading zeros"]})
        finally:
            ckz.CHUNK_ROWS = old


class ReadTest(unittest.TestCase):
    def test_values_survive(self):
        df = ckz.read_csv(buffer())
        self.assertEqual(df["zip"].tolist(), ["01234", "10001"])
        self.assertEqual(df["phone"][0], "+38111234567")
        self.assertEqual(df["order_id"][0], "1234567890123456789")
        self.assertTrue(pd.isna(df["order_id"][1]))
        self.assertEqual(df["article"][0], "12E4")
        self.assertEqual(df["qty"].sum(), 12)
        self.assertAlmostEqual(df["price"].sum(), 2.49)

    def test_same_result_as_pandas_when_nothing_is_wrong(self):
        text = "a,b,c\n1,x,2.5\n2,,3\n"
        pd.testing.assert_frame_equal(ckz.read_csv(buffer(text)), pd.read_csv(buffer(text)))

    def test_your_dtype_wins(self):
        df = ckz.read_csv(buffer(), dtype={"zip": "int64"})
        self.assertEqual(df["zip"][0], 1234)
        self.assertEqual(df["phone"][0], "+38111234567")
        self.assertEqual(ckz.read_csv(buffer(), dtype=str)["qty"][0], "5")

    def test_other_arguments_pass_through(self):
        text = "# note\nzip;n\n01;1,5\n02;2,5\n"
        df = ckz.read_csv(buffer(text), sep=";", decimal=",", skiprows=1, index_col="zip")
        self.assertEqual(df.index.tolist(), ["01", "02"])
        self.assertEqual(df["n"].sum(), 4.0)
        no_header = ckz.read_csv(buffer("01,1\n02,2\n"), header=None)
        self.assertEqual(no_header[0].tolist(), ["01", "02"])
        self.assertEqual(ckz.read_csv(buffer(), usecols=["zip"]).columns.tolist(), ["zip"])
        dates = ckz.read_csv(buffer(), parse_dates=["date"])
        self.assertIn("datetime64", str(dates["date"].dtype))

    def test_bytes_and_path(self):
        self.assertEqual(ckz.read_csv(io.BytesIO(DATA.encode()))["zip"][0], "01234")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.csv"
            path.write_text(DATA, encoding="utf-8")
            self.assertEqual(ckz.read_csv(path)["zip"][0], "01234")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = ckz.main([str(path)])
            self.assertEqual(code, 1)
            self.assertIn("dtype={'zip': 'str'", out.getvalue())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ckz.main([str(Path(folder) / "missing.csv")]), 2)


if __name__ == "__main__":
    unittest.main()
