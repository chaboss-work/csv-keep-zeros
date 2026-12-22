#!/usr/bin/env python3
"""csv-keep-zeros: find the CSV columns that pandas silently damages, and read them as text.

    python csv_keep_zeros.py orders.csv        print the columns and a ready dtype={...}

    from csv_keep_zeros import read_csv
    df = read_csv("orders.csv")                same arguments as pandas.read_csv

pandas.read_csv turns a column into numbers as soon as every value looks like one. That loses:
    01234                  -> 1234                  zip codes, article numbers
    +38111234567           -> 38111234567           phone numbers
    1234567890123456789    -> 1234567890123456768   long ids, when the column has an empty cell
Needs pandas 2.0 or newer. MIT license. https://github.com/chaboss-work/csv-keep-zeros
"""
from __future__ import annotations

import argparse
import re
import sys
from typing import Any

import pandas as pd

__version__ = "0.1.0"
NUMBER = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")
LEADING_ZERO = re.compile(r"[+-]?0\d+")
PLUS_SIGN = re.compile(r"\+\d+")
EXPONENT_CODE = re.compile(r"\d+[eE]\d+")      # an article such as 12E4 becomes 120000.0
MAX_EXACT = 2 ** 53                            # above this a float cannot hold every integer
CHUNK_ROWS = 100_000


def _rewind(source: Any) -> None:
    if hasattr(source, "seek"):
        source.seek(0)


def find_text_columns(source: Any, **kwargs: Any) -> dict[Any, list[str]]:
    """Return {column: [reasons]} for the columns read_csv would damage.

    Takes the same arguments as pandas.read_csv. The file is read once, in chunks, as text.
    Columns you already gave a dtype or a converter for are left alone.
    """
    given = kwargs.pop("dtype", None)
    if given is not None and not isinstance(given, dict):
        return {}                              # one dtype for everything: nothing to guess
    skip = set(given or {}) | set(kwargs.get("converters") or {})
    for name in ("chunksize", "iterator", "parse_dates", "date_format", "index_col", "low_memory"):
        kwargs.pop(name, None)

    seen: dict[Any, dict[str, bool]] = {}
    with pd.read_csv(source, dtype=str, chunksize=CHUNK_ROWS, **kwargs) as chunks:
        for chunk in chunks:
            for column in chunk.columns:
                state = seen.setdefault(column, dict.fromkeys(
                    ("text", "zero", "plus", "exponent", "long", "gap", "value"), False))
                if state["text"] or column in skip:
                    continue
                values = chunk[column]
                state["gap"] |= bool(values.isna().any())
                for value in values.dropna().unique():
                    value = str(value).strip()
                    if not NUMBER.fullmatch(value):
                        state["text"] = True   # pandas keeps such a column as text anyway
                        break
                    state["value"] = True
                    state["zero"] |= bool(LEADING_ZERO.fullmatch(value))
                    state["plus"] |= bool(PLUS_SIGN.fullmatch(value))
                    state["exponent"] |= bool(EXPONENT_CODE.fullmatch(value))
                    state["long"] |= value.lstrip("+-").isdigit() and abs(int(value)) > MAX_EXACT
    _rewind(source)

    result: dict[Any, list[str]] = {}
    for column, state in seen.items():
        if state["text"] or not state["value"] or column in skip:
            continue
        reasons = [reason for flag, reason in (
            (state["zero"], "leading zeros"),
            (state["plus"], "plus sign"),
            (state["long"] and state["gap"], "long ids with empty cells"),
            (state["exponent"], "codes like 12E4"),
        ) if flag]
        if reasons:
            result[column] = reasons
    return result


def read_csv(source: Any, **kwargs: Any) -> pd.DataFrame:
    """pandas.read_csv, but the columns from find_text_columns() stay text."""
    columns = find_text_columns(source, **kwargs)
    if columns:
        kwargs["dtype"] = {**dict.fromkeys(columns, str), **(kwargs.get("dtype") or {})}
    return pd.read_csv(source, **kwargs)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="csv-keep-zeros", description=__doc__.split("\n", 1)[0])
    parser.add_argument("files", nargs="+")
    parser.add_argument("--sep", default=",", help='separator; use --sep ";" or --sep "\\t"')
    parser.add_argument("--encoding", default="utf-8")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    code = 0
    for path in args.files:
        try:
            columns = find_text_columns(path, sep=args.sep.replace("\\t", "\t"), encoding=args.encoding)
        except (OSError, ValueError) as error:     # ValueError covers bad encodings and parser errors
            print(f"{path}: cannot read: {error}")
            code = 2
            continue
        if not columns:
            print(f"{path}: OK, pandas reads every column without loss")
            continue
        code = max(code, 1)
        print(f"{path}:")
        for column, reasons in columns.items():
            print(f"  {column}: {', '.join(reasons)}")
        print(f"  dtype={dict.fromkeys(columns, 'str')}")
    return code


if __name__ == "__main__":
    sys.exit(main())
