# EducationData

A local, dependency-free Python CLI for tracking education outcomes over time
and exploring learning knowledge graph relationships. Use it for Virginia
Standards of Learning (SOL) results by division and school, Virginia
longitudinal outcomes, or other public datasets.

## Data preparation

Download public data from the publisher (for example, the
[Virginia Department of Education](https://www.doe.virginia.gov/)) and convert
it to UTF-8 CSV using the schemas below. The CLI does **not** download data or
automatically interpret publisher-specific files; no datasets are bundled.
Check the publisher's definitions and licensing before comparing or sharing
data. Use consistent identifiers, year formats, metrics, and dimensions across
years; changing definitions, suppressed values, and missing records can make
comparisons misleading. The tool does not calculate rates or infer missing data.

### Outcomes CSV

Required columns: `dataset,year,metric,value,source`. Optional columns:
`division,school,subgroup,dimensions`.

- `dataset` identifies the dataset; `year` is a reporting year or school-year
  label such as `2023-24`. Results are sorted lexicographically by year.
- `division` and `school` are stable identifiers or names, kept as text (so
  leading zeroes are preserved). Leave both empty for statewide observations,
  or leave only `school` empty for division-level observations. A school
  requires a division.
- `metric` identifies the outcome, and `subgroup` identifies the population.
  Use the optional `dimensions` JSON object for distinctions such as subject,
  grade, cohort, or unit. Omit it or leave it empty for `{}`.
- `value` is stored verbatim as text, including suppression markers. It must
  not be empty; use the publisher's marker or an explicit missing-value label.
  `source` is a required citation or URL for the observation.

The following example is **synthetic**, not actual SOL data:

```csv
dataset,year,division,school,metric,subgroup,dimensions,value,source
SOL,2022-23,01,001,pass rate,all,"{""subject"":""reading"",""grade"":3}",75,example source
SOL,2023-24,01,001,pass rate,all,"{""subject"":""reading"",""grade"":3}",suppressed,example source
```

An observation is identified by dataset, year, division, school, metric,
subgroup, and dimensions. Reimporting the same key replaces its value and
source; use separate datasets or dimensions for genuinely distinct measures.
An invalid row rolls back the entire import.

### Knowledge graph CSV

Use required columns `subject,predicate,object,source`, where the first three
fields identify an edge and `source` provides its provenance. Identifiers are
plain text and should be consistent across files. The same edge may have
multiple sources; importing an identical edge and source again is harmless.
This is a simple edge store, not an ontology or automatic graph construction.

## Usage

Python 3 and SQLite are required; no third-party packages are needed. From the
repository directory:

```sh
python3 education_data.py --db education.db import-outcomes outcomes.csv
python3 education_data.py --db education.db outcomes --dataset SOL --division 01 --school 001
python3 education_data.py --db education.db outcomes --dataset longitudinal --metric completion
python3 education_data.py --db education.db import-edges graph.csv
python3 education_data.py --db education.db edges --node algebra
```

Queries output JSON. Outcome filters are exact matches and can also include
`--year`, `--metric`, and `--subgroup`; omit filters to list all observations.
An empty `--school ""` selects observations without a school. Edge lookup
returns incoming and outgoing edges for an exact node identifier; omit `--node`
to list all edges. Use `--help` on any command for its options.

Run the focused tests with `python3 -m unittest -v`.
