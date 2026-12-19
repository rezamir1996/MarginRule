# MarginRule

A stated percentage has to be computed on the base the policy names.

"Gross margin 25 percent" is ambiguous the moment a reader starts dividing. Take revenue of
800,000 and a cost of 600,000. Divided by revenue the answer is 25 percent, which is the true
margin. Divided by cost the answer is 33 percent, which is the markup. Both are arithmetic a
reader can perform, only one of them is what the policy asked for, and the sentence itself
never says which base was used. A report that mixes them is wrong by a factor that grows with
the margin, and nothing in the document looks odd.

So the base is an argument, because the base is the policy's decision and not the document's:

```
check(case_id, text, basis)     basis is revenue or cost
```

One deployment polices a margin policy and a markup policy without a setup transaction.

## What the model does and what code does

The model answers three narrow questions about one numbered document:

1. which sentence states the revenue,
2. which sentence states the cost,
3. which sentence states the percentage.

It never divides, never computes a percentage, never judges whether the number is right.
Everything after the reading is contract code:

| step | code | what it does |
|---|---|---|
| 1 | `_units` | numbers the sentences; a document that cannot be numbered in full is refused, not trimmed |
| 2 | `_figures` | reads whole figures, keeps a leading minus sign, canonicalises `800,000` to `800000` |
| 3 | `_one_figure` | each of the three sentences must hold exactly one usable figure; two figures is `UNUSABLE` |
| 4 | `_rounded_percent` | divides the difference by each base in turn with integer arithmetic only, rounded to a whole percent, half away from zero |
| 5 | `check` | compares the stated percentage with both results and names the base it matches |

## The finding, in one table

| revenue | cost | on revenue | on cost | a policy of revenue calls it |
|---|---|---|---|---|
| 800,000 | 600,000 | 25 | 33 | 25 is `MATCH`, 33 is `WRONG_BASE` |
| 1,000 | 666 | 33 | 50 | 33 is `MATCH` (a rounded margin) |
| 100 | 150 | -50 | -33 | -50 is `MATCH`, a loss |
| 500 | 500 | 0 | 0 | either basis, `actual_of` says `both` |

The same three figures can therefore support two different "correct" percentages. Only the
policy knows which one was asked for, which is why the contract asks.

## Verdicts

| verdict | meaning |
|---|---|
| `MATCH` | the stated percentage equals the one computed on the declared basis |
| `WRONG_BASE` | it equals the one computed on the other basis, so the report used the convention the policy did not ask for |
| `OFF` | it equals neither, so the percentage does not follow from the two figures |
| `NO_FIGURES` | one of the three sentences held no usable figure |
| `UNUSABLE` | the reading could not be turned into sentence numbers, a sentence held two figures, a decimal was found, or the percentage was outside -100 to 100 |

`is_on_basis` is true only for `MATCH`. It is false for every other verdict and for an
unknown case, so a consumer that reads one boolean cannot certify a report whose percentage it
could not place on a base.

## What it refuses, on purpose

It divides whole figures only. A decimal in revenue or cost makes the case `UNUSABLE` instead
of being rounded into an almost right answer. A base of zero leaves that base undefined and
`revenue_of` or `cost_of` returns an empty string rather than a fake percentage. A percentage
outside -100 to 100 is a broken reading. A sentence holding two figures is `UNUSABLE`, not a
guess at which number the author meant.

## Deploy

```
contract file : contracts/margin_rule.py
class name    : MarginRule
constructor   : site_label, 3 to 64 characters
```

## Write method

```
check(case_id: str, text: str, basis: str) -> str
```

`case_id` is 2 to 32 characters of letters, digits, `-`, `_` or `.`, and is written once.
`basis` is `revenue` or `cost`, anything else is `BAD_BASIS`. `text` is 20 to 4000 characters
and 60 sentences at most.

## Read methods

| method | returns |
|---|---|
| `is_on_basis(case_id)` | the single boolean a downstream contract should read |
| `verdict_of(case_id)` | one of the five verdicts, `""` for an unknown case |
| `basis_of(case_id)` | the base the policy asked for |
| `actual_of(case_id)` | the base the document's percentage matches: `revenue`, `cost`, `both` or `""` |
| `stated_of(case_id)` | the percentage exactly as printed |
| `revenue_of(case_id)` | percentage on revenue and the figure behind it, for example `25 r1:800000` |
| `cost_of(case_id)` | percentage on cost and the figure behind it, for example `33 c2:600000` |
| `counts_of(case_id)` | `"25,33,8"`, both percentages and the error against the declared basis |
| `unit_count_of(case_id)` | how many sentences the document was numbered into |
| `unit_text(case_id, n)` | the exact sentence behind a number |
| `text_of(case_id)` | the document as stored |
| `case_count()` / `config()` / `site_name()` | deployment state |

## Honest limits

The percentage is compared as a whole percent, so a document that states 25.4 is read as a
decimal and refused rather than rounded. Only the two bases revenue and cost exist here;
contribution margin on a third base would be `OFF` until the contract knows that base. The
contract divides the figures the model located, so a report whose revenue or cost sits in a
sentence the model did not name is not judged.

## Why this is deterministic

Two validators can word their reading differently and still agree, because what crosses the
boundary is a canonical signal the contract builds itself, `OK:r=1|c=2|p=3`. Disagreement is a
reading that names a different sentence for any of the three slots. Both sides do the same
division afterwards, with integer arithmetic, so the verdict is a pure function of the agreed
reading and the same figures give the same percentage on every machine.

## Test

```
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/prepare_test_sdk.py
.venv/bin/pytest tests/direct -q
```

44 direct mode tests: the rounding, the figure reader, the sign rule, the year rule, a true
margin under its own policy and under the other one, a markup under both policies, a
percentage that follows neither, a loss, a rounded margin, a zero revenue and a zero cost, the
validator accepting an agreeing reading and rejecting four kinds of disagreeing one, every
refusal path, and the views after a check. No network, no Studio, the GenVM runs in memory.

## License

MIT
