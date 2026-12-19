# MarginRule evidence

Everything below was read back from the deployed contract on GenLayer Studio, not copied
from a local run.

## Deployment

```
contract address : 0xb5d8cde6AB1f4288cAAD6CC7c12D7A45AF385d09
owner            : 0x74b60694EfBBCF6B5F78240Ed61139282b4C17A9
class name       : MarginRule
constructor arg  : site_label = pricing
deploy tx        : 0xa3778832be12450c36423b102268eb573480e8c9ca81ed9f97a9ea78d68d2546
status           : FINALIZED
```

The calldata decodes to `args -> ["pricing"]`. The contract code stored with the transaction
is 21361 bytes with CRLF line endings, which is the repository file 20811 bytes plus one
carriage return per line and minus the final newline. Content is the same code the direct
mode tests run against.

## State right after deployment

```
site_name()  -> pricing
config()     -> pricing|0 cases
case_count() -> 0
```

## Three checks, three verdicts, one policy

Each check was a separate write transaction from the owner account, every one of them with
`basis` set to `revenue`, and each one is FINALIZED.

| case | tx | stated | verdict | `is_on_basis` | basis | actual | on revenue | on cost | counts |
|---|---|---|---|---|---|---|---|---|---|
| `n1` | `0xa3e4971f698ff4d3985c453ab529b708625666e1dd270c899bd12bff3378fcfc` | `25` | `MATCH` | `true` | `revenue` | `revenue` | `25` | `33` | `25,33,0` |
| `n2` | `0xccd9f78d1059751db5db2bed696d237db12fed575efeb9a8469f220b30b91d85` | `33` | `WRONG_BASE` | `false` | `revenue` | `cost` | `25` | `33` | `25,33,8` |
| `n3` | `0x5ec2728e3fbea552153c75ad6f44e0dc5d82df25d722b227511da840df599456` | `40` | `OFF` | `false` | `revenue` | `""` | `25` | `33` | `25,33,15` |

### The three documents differ by one number

```
n1: Group revenue for the year was 800,000. Cost of sales was 600,000.
    Gross margin came to 25 percent.

n2: Group revenue for the year was 800,000. Cost of sales was 600,000.
    Gross margin came to 33 percent.

n3: Group revenue for the year was 800,000. Cost of sales was 600,000.
    Gross margin came to 40 percent.
```

Revenue and cost are identical in all three. Only the percentage changes, and the verdict
changes with it, because the contract computes both percentages itself:

```
revenue_of(n1) -> 25|r1:800000
cost_of(n1)    -> 33|c2:600000
```

Nothing in this text was produced by a model. The model named three sentence numbers, and the
contract did the division, the rounding and the comparison.

### Why `n2` is the interesting one

`33` is not a wrong number. It is a correct number computed on the wrong base. The report says
margin, the policy asked for revenue, and the figure is the markup.

```
verdict_of(n2)  -> WRONG_BASE
actual_of(n2)   -> cost
counts_of(n2)   -> 25,33,8
unit_text(n2,3) -> gross margin came to 33 percent
```

A reviewer who only checked "does 33 appear somewhere" would have passed it. The contract
names the base instead, and the boolean a consumer reads stays false.

### Why `n3` is `OFF`

`40` matches neither base: not the 25 computed on revenue, not the 33 computed on cost. It is
a percentage that does not follow from the two figures it claims to summarise, and the error
against the declared basis is stored, `15` percentage points.

### Deployment state after the three checks

```
case_count() -> 3
config()     -> pricing|3 cases
```

All three cases are stored separately with their own declared basis, their own stated
percentage and the two computed percentages, so a later reader can re-derive every verdict
from the chain alone.

## How to reproduce

Reads, no transaction:

```
python scripts/read_state.py 0xb5d8cde6AB1f4288cAAD6CC7c12D7A45AF385d09 verdict_of n2
python scripts/read_state.py 0xb5d8cde6AB1f4288cAAD6CC7c12D7A45AF385d09 actual_of n2
python scripts/read_state.py 0xb5d8cde6AB1f4288cAAD6CC7c12D7A45AF385d09 revenue_of n2
python scripts/read_state.py 0xb5d8cde6AB1f4288cAAD6CC7c12D7A45AF385d09 cost_of n2
python scripts/read_state.py 0xb5d8cde6AB1f4288cAAD6CC7c12D7A45AF385d09 config
```

The contract is also readable in the explorer with no script, at
`https://explorer-studio.genlayer.com/address/0xb5d8cde6AB1f4288cAAD6CC7c12D7A45AF385d09`.

Any of the three transactions can be verified independently at
`https://explorer-studio.genlayer.com/tx/<hash>`.

## Deterministic boundary

The model reading is not the compared value. Both leader and validators run the same prompt,
each builds its own canonical signal from what it located, `OK:r=1|c=2|p=3`, and only that
string crosses the boundary. A validator that names a different sentence for any of the three
slots, or a reading that should be `UNUSABLE`, rejects.

The division itself never involves a model. `_rounded_percent` uses integer arithmetic with
half rounding away from zero, so two machines that agree on the figures agree on the
percentage to the last digit. Two validators can word their reading differently and still
produce the same verdict.

## Local checks on the same files

```
44 passed in 1.18s            pytest tests/direct -q
Lint passed (3 checks)        genvm-lint check contracts/margin_rule.py
No type errors found          genvm-lint typecheck contracts/margin_rule.py
Methods: 15 (14 view, 1 write)
```

Repository files at the time of the run: `contracts/margin_rule.py` 20811 bytes,
`tests/direct/test_margin_rule.py` 15857 bytes, both ASCII only.
