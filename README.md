# Assignment 7: Exploring Hash Tables and Their Practical Applications

The deliverable for this assignment is a written paper,
`Assignment7_Hash_Tables.docx` (APA 7 student format). The rest of this repo
is the measurement harness that produced every number quoted in it, so the
claims in the paper are reproducible rather than asserted.

## Contents

| File | Description |
|---|---|
| `Assignment7_Hash_Tables.docx` | The paper: hash function design, collision resolution, and performance under load |
| `hash_tables.py` | Separate chaining, linear probing, and double hashing behind one probe-counting interface, plus good/poor hash functions, with correctness tests |
| `benchmark_load_factor.py` | The two experiments: probes vs. load factor, and probes vs. deletion churn |
| `results_load_factor.csv` | Raw output of experiment 1 |
| `results_churn.csv` | Raw output of experiment 2 |
| `tools/apa.py` | APA 7 formatting helpers for python-docx (title page, headings, tables, hanging-indent references) |
| `tools/make_report.py` | Builds the .docx, reading its figures from the two CSVs |

## Requirements

Python 3.7+ for the harness (standard library only).
`python-docx` is needed only to regenerate the paper.

## How to Run

```bash
# Correctness tests for all three tables, plus the hash function comparison
python hash_tables.py

# Both experiments; prints tables and writes the two CSVs
python benchmark_load_factor.py

# Regenerate the paper from the current CSVs
python tools/make_report.py
```

## What the Harness Measures

A **probe** is one slot inspection, counted the same way for every strategy:
walking one node of a chain costs one probe, and inspecting one slot of an
open-addressing probe sequence costs one probe. Using a single unit lets the
measured averages be compared directly against the classical predictions
(1 + α/2 and 1 + α for chaining; the Knuth linear-probing formulas; the
uniform-hashing formulas for double hashing), which the benchmark prints
side by side.

**Experiment 1** fills a fixed 8,192-slot table to each load factor and
averages 4,000 successful and 4,000 unsuccessful searches. The three
strategies sit within a probe of each other at α = 0.5 and diverge by two
orders of magnitude at α = 0.95.

**Experiment 2** holds α at 0.50 and repeatedly deletes and reinserts, so the
only variable is accumulated tombstones. Chaining is flat; both
open-addressing tables degrade by roughly three orders of magnitude on
unsuccessful search, even though the live entry count never changes.

Table sizes are powers of two so that the multiply-shift hash and the
odd-step double hashing both index correctly; the double-hashing step is
forced odd to stay coprime with the table size, which guarantees the probe
sequence visits every slot.
