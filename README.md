# csv-keep-zeros

Read a CSV with pandas without losing leading zeros, plus signs and long ids.

`pandas.read_csv` turns every column that looks like numbers into numbers. For ids that quietly destroys data:

| In the file | `pd.read_csv` (3.1.2) | `csv_keep_zeros.read_csv` |
|---|---|---|
| `01234` (postal code) | `1234` | `01234` |
| `+38111222333` (phone) | `38111222333` | `+38111222333` |
| `1234567890123456789` in a column with an empty cell | `1234567890123456768` | `1234567890123456789` |
| `12E4` (part number) | `120000.0` | `12E4` |
| `19.90` (price) | `19.9` | `19.9`, still a number |

The usual advice is `dtype=str` for everything, and then you convert the real numbers back by hand. This module looks at the
file first and keeps only the columns that would be damaged as text.

## Use it

Copy [`csv_keep_zeros.py`](csv_keep_zeros.py) into your project. It needs pandas and nothing else.

```python
from csv_keep_zeros import read_csv

df = read_csv("customers.csv")              # takes the usual read_csv arguments
```

Or let it print the `dtype` for your own code, and don't add a dependency at all:

```
python csv_keep_zeros.py customers.csv
```

## Good to know
- The file is read twice: once to look at the text, once by pandas.
- A `dtype` that you pass yourself always wins.
- The answer depends on the data. If next month's file has no leading zeros in a column, that column becomes a number. For
  a job that runs every day, print the `dtype` once and put it into your code.

## Tests
`python -m unittest discover -s tests` (11 tests, checked with pandas 3.1.2 on Python 3.12)

## More Python tools
Free: [python-file-tools](https://github.com/chaboss-work/python-file-tools), a folder organizer and a bulk renamer.
Paid ($9): [Python Automation Starter Pack](https://3d-room.exz.info/p/python-automation-pack) with a CSV cleaner,
an Excel report builder, a duplicate finder and a site monitor.

## License
MIT
