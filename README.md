# Grounded or not

Give it a reference document and an AI answer. It splits the answer into claims and says which ones the document supports.

It uses only the Python standard library (3.9 or newer). There is nothing to install, no API key and no model call.

## Try it live

https://user-projects.github.io/grounded-or-not/

The page runs the same Python files in the browser with Pyodide, so the first load takes a few seconds.

## Run it

Run all example cases:

```
python -m grounded
```

Run the tests:

```
python -m unittest -v
```

Check your own answer:

```
python -m grounded check --reference cases/policy.txt --answer "Unused items can be returned within 60 days."
```

Optional flags: `--answer-file` reads the answer from a file, `--require "some fact"` flags a fact the answer left out, and `--json` prints JSON.

The exit code is 0 when the answer is grounded and nothing required is missing, 1 when it is not, and 2 for bad input.

## Verdicts

| Claim verdict | Meaning |
| --- | --- |
| supported | One reference sentence contains every key term and number in the claim |
| partial | A reference sentence covers at least half of it; the extra words are listed |
| unsupported | No reference sentence covers it |
| contradicted | Same topic, but a number differs or one side says "not" |
| off_topic | Shares no terms or numbers with the reference |
| not_a_claim | A greeting, courtesy or question, shown but not scored |

| Overall verdict | Rule |
| --- | --- |
| grounded | Every claim is supported |
| partly_grounded | Some support, some gaps, no contradiction |
| not_grounded | Any contradiction, or no support at all |

## How it works

1. Split the reference into sentences and the answer into claims. A sentence with two full statements joined by "and" becomes two claims.
2. Reduce each one to key terms, numbers with units, and negated words. "Five business days" and "5 business days" match, and so do "refunded" and "refunds".
3. Compare each claim with every reference sentence and keep the best match as evidence.

A claim must match a single sentence, so it cannot collect support from unrelated parts of the policy. One extra word is enough to lose "supported", because a false "supported" is the most harmful mistake here.

## Cases

The cases are in `cases/cases.json` and share `cases/policy.txt`. There is one supported, one not supported and one in between. Three more cover a contradiction, an off-topic answer and a left-out fact.

## Where it gets it wrong

These wrongly pass as supported. Each one is in the tests as an expected failure:

- **Swapped roles:** "We pay for return shipping" passes, although the policy says customers pay.
- **Dropped conditions:** "Orders ship free within the United States" passes without the $50 minimum.
- **Reused words:** "Damaged items can be returned" passes because those words appear in the return shipping sentence.

It can also be too strict. "You can send things back for a month" is marked off topic, because it shares no words with the policy. "Refunds are not issued in cash" is marked contradicted, although the policy never mentions cash.

## What I would change

I would add an entailment model as a second step for claims that pass the word check. It would judge meaning, which is what all three known mistakes need. I would first label a larger set of real answers, so I could measure whether it reduces false "supported" verdicts.

## Layout

```
grounded/text.py       splitting, stemming, numbers, negation
grounded/checker.py    claim and overall verdicts
grounded/cases.py      loads the example cases
grounded/cli.py        command line
cases/                 policy and example cases
tests/                 tests and known mistakes
index.html             live page
```
