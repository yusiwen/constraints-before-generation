<!-- status: draft -->

# Chapter 18　Running It in Production

> **Thesis**: Bad samples flowing back, a review process for ontology patches, a growing regression set, and the hardest question of all: who is allowed to change the ontology.
>
> **Deliverable**: Three columns for a patch review, three buckets for a bad sample, and a permission table

## After launch there are only two events

Once it is running, an ontology changes in two ways only: **somebody proposes changing it** (a patch), or **the data contains something it does not cover** (a bad sample). This chapter turns both into computable quantities — six candidate patches and four real anomaly shapes, all run by one module.

The baseline first: 400 real records, constraints C1–C5, policy `refuse + mark_uncertain`, giving **400 admitted and 0 refused**. Not one real record is refused. That is neither good nor bad news; it means **nothing in this corpus is wrong enough to refuse, and every problem here is a "should be flagged"**. That sentence determines every number that follows.

## A patch review looks at three columns

| Column | How it is computed | Why it |
|---|---|---|
| **newly caught** | of the 40 injected faults, those this patch catches and C1–C5 let through | no catch, no benefit |
| **newly flagged** | of the 400 real records, those clean before and flagged now | the flag is the entire cost |
| **flag rate** | newly flagged ÷ 400 | compared against chapter 20's 0.60 |

The rule is written before the numbers arrive, in a fixed order, first match wins:

1. flag rate > **0.60** → reject: the constraint describes the data, not a defect;
2. flag rate > **0.05** → a person decides; the numbers only bound the cost;
3. newly caught > 0 and flag rate ≤ 0.05 → accept;
4. otherwise → reject: nothing caught and nothing gained.

The 0.60 is chapter 20's judgement value reused, because both say the same thing: **a constraint that fires constantly on real data is firing on the shape of the data.**

## Where patches come from

Three sources, of very different quality, and the review should ask which one a patch came from.

**A production complaint.** Somebody says "our supplier is missing from the list". Such a report arrives with a specific LEI and a specific moment, and it is the most valuable input there is — **it carries a reproducible failure sample**, which is the hardest cell of chapter 4's six tests to fill. A patch written from a complaint is usually the kind that arrives with all four fields.

**An audit finding.** An external reviewer turns up a batch of inconsistent fields and asks for an explanation. This input carries a batch identifier but no single sample, so it tends to become a very broad constraint — **P1's 42% flag rate below is the typical shape of such a patch**: it describes a real pattern, the pattern holds across the whole corpus, and flagging it leaves nobody able to read the output.

**A model suggestion.** A candidate rule from chapter 7's pipeline. It has high volume, low individual value, and — unlike a complaint — **it brings no reproducible sample**, so it fails the provenance gate by construction. That does not make the model useless; it makes its output **a candidate, not a patch**. The step between the two is precisely somebody going to find a sample.

What all three share: **only the first arrives with a regression case.** So one practical operational choice is to **keep a direct channel for complaints and require the reporter to attach the record**. That does more for patch quality than any review process.

## The provenance gate: four fields before any number

A patch must arrive with four things: **author, rationale, evidence span, regression diff**. Miss one and its numbers need not be read — this is the chapter's only judgement made without looking at a number, and it blocks one specific failure: **a patch that has numbers and no argument is the patch nobody will be able to retract a year later.**

Six candidates:

| Patch | new catch | new flag | flag rate | missing | numeric verdict |
|---|---|---|---|---|---|
| P1 renewal date ≥ update date | 0 | 168 | **42.00%** | regression_diff | needs_review |
| P2 jurisdiction must be an ISO 3166 code | 0 | 2 | 0.50% | regression_diff | **reject** |
| P3 no alias may normalise to empty | 0 | 78 | **19.50%** | none | needs_review |
| P4 alias longer than 200 chars | 0 | 0 | 0.00% | all four | **reject** |
| P5 LAPSED registration with ACTIVE entity | 0 | 172 | **43.00%** | author, span, regression_diff | needs_review |
| P6 creation date after update date | 0 | 0 | 0.00% | all four | **reject** |

**Numeric outcome: accept 0 / needs_review 3 / reject 3; five of six fail the provenance gate.**

That distribution is itself the finding, and it is neither good nor bad news:

- **The two 0% patches catch nothing** (P4, P6). They are not wrong, they are unrewarded — the corpus contains no overlong alias and no creation date after an update. **The cost of such a patch is not false positives, it is maintenance.**
- **The three between 19% and 43% fire on the shape of the data** (P1, P3, P5). All sit below 0.60, so the rule says needs_review rather than reject — **the rule leaves a place for a human decision without pretending to make it**.
- **The only patch with all four fields is P3** (empty alias key), and it is also the only one that came from this book's measurements: chapter 9 found 92 empty alias rows, chapter 14 measured 183 copy entries and 93 entities sharing the empty key. **The other five have "it looks wrong" or nothing at all in the rationale field.**

**The newly-caught column is zero across the board**, which deserves its own sentence: of the 40 injected faults, 24 are refused and 16 marked uncertain, so **not one is "admitted clean"** — no patch can rescue a fault because none was missed. That is not a coincidence, it follows from how the injection set was built: chapter 16's five fault kinds are **written one per constraint in C1–C5**, so the set tests whether the constraints you wrote catch things, **never whether there is a constraint you did not write**. **To measure a coverage hole you need a fault that was not built from your constraints.**

## Bad samples flowing back: three buckets

Bad samples arriving in production are not injected faults; they are the corpus's own shape. There are four here, and the routing is decided mechanically by the existing layer:

| Shape | Records | refused | admitted but flagged | admitted clean | bucket |
|---|---|---|---|---|---|
| renewal date before update date | 168 | 0 | 168 | 0 | flagged by **another** constraint |
| alias normalises to empty | 78 | 0 | 53 | **25** | mixed |
| LAPSED registration, ACTIVE entity | 172 | 0 | 172 | 0 | flagged by another constraint |
| jurisdiction outside ISO 3166 | 2 | 0 | 1 | **1** | mixed |

420 sample-shapes in total, **covering 197 distinct records** (one record can belong to several shapes): 394 admitted but flagged, **26 admitted clean**, 0 refused.

The three buckets mean different things and call for different actions:

1. **Already refused** — caught as it stands; that is a regression case, not a problem;
2. **Admitted but flagged** — a constraint fired and the policy only marked it uncertain: an **execution hole** (should this be an error), not an ontology hole;
3. **Admitted clean** — **no constraint covers it**, and only this bucket can justify "add a constraint". Only 26 records land here (25 empty-alias, 1 jurisdiction), and they are exactly what P3 and P2 correspond to.

The "flagged by another constraint" cell deserves attention: all 168 renewal-date records **are flagged**, but they are flagged by C4/C5, not because of the renewal date — **they happen to have other defects too.** So P1's 42% does not mean those 168 records are covered by that constraint: **a flag has a reason, and the reason may not be the one you are testing.** That is why routing has to be done properly: **using "is it flagged" as a proxy for "is it covered by this constraint" gives an entirely wrong answer.**

## The daily shift: one line

Chapter 15's ledger has thirteen lines and chapter 20 says a monthly review needs three. **The daily shift needs one, plus an explanation**:

> **Did any record move from "admitted" to "uncertain" today that was admitted yesterday.**

That line is the **only observation that lets you catch your own mistake on the day it happens**. Flag rate, false positives and catch counts are computed per batch; only verdict drift is per-record and visible same-day. The reason is plain: **a record moving from admitted to uncertain means somebody changed something today** — a constraint, a threshold, a data source, a normaliser. The person on shift need not decide which; they record the diff and push it to whoever made the change.

That line also settles something usually left unsaid: **the shift watches the change, not the error rate.** A system sitting permanently at a 20% flag rate is stable; a system that jumps from 3% to 20% has changed today regardless of whether 20% is inside the threshold. **A threshold tells you when to stop; a change tells you when to ask.**

## How the regression set grows

Every accepted patch adds its hitting records to the regression set. That set is currently **40 injected faults** (chapter 16's five kinds); P3, if accepted, adds **93** (chapter 14's empty-key entity count), taking it from 40 to 133. The value of the rule is that it binds "accepting a patch" and "leaving evidence" into one act — **accept means record; no record, no accept.**

One more discipline: **the regression set only grows.** A patch that stops an old regression case from being caught is not a definition change, it is a **regression**. Chapter 13's rule — a definition change gets its own ledger line — becomes a mechanical consequence here.

## One constant that may not be changed

The chapter has three rules, two thresholds and six predicates. One thing is **deliberately not a threshold**: the four fields of the provenance gate.

The reason: thresholds can be tuned, fields cannot be dropped. **A patch with numbers and no argument should be sent back whatever its numbers look like** — because the argument is not part of the rule, it is **the basis for retraction**. A year later, when somebody asks why this constraint was added, `span` and `rationale` are the only cells that answer; `newly_caught: 0, flag_rate: 0.02` cannot.

This also explains why the gate and the numeric verdict are computed separately rather than folded into one score: **scores cancel out** — a very low flag rate with no evidence would be rescued by the total, and that is exactly the most dangerous kind (low false positives + no rationale = a constraint nobody questions and nobody dares delete).

## Who may change the ontology: the permission table

| Action | Who | What it needs | Machine-enforceable |
|---|---|---|---|
| propose a patch | anyone | all four fields | yes (the provenance gate) |
| change a threshold constant | maintainer | before, after, reason | partly (review) |
| accept a patch (add a constraint) | maintainer + one consumer | the three columns + the regression diff | partly |
| raise severity (warn → error) | maintainer only | the matching cell in chapter 12's 16-cell matrix | **no**: pure judgement |
| delete a constraint | maintainer only, two people | why it can stop being protected | **no** |

The last column is where this chapter is honest: **only the first row of four is mechanical**, the rest rely on review. So the table is not a declaration, it is **a division of labour** — it tells each person which step they may take alone and which step must be blocked by somebody else.

One operational rule: **downgrading is easy, upgrading is hard.** Moving a constraint from error to warn needs one word from the maintainer (a downgrade blocks less, and the risk is visible); moving it to error takes the full review, because it starts refusing data and must not be quietly changed back. The asymmetry is deliberate — **it makes the irreversible direction the harder one.**

## The review function

<!-- code: cbg/operations.py#review_patch -->
```python
def review_patch(result: dict) -> str:
    """The numbers' own conclusion, independent of whether the patch arrived with an argument.

    Kept separate from the provenance gate on purpose: a patch can be well argued and still be
    describing the data, and a patch can be arithmetically harmless and still lack a reason.
    """
    if result["flag_rate"] > FLAG_RATE_THRESHOLD:
        return "reject: the constraint describes the data, not a defect"
    if result["flag_rate"] > CHURN_THRESHOLD:
        return "needs_review: a person decides, the numbers only bound the cost"
    if result["newly_caught"] > 0:
        return "accept: closes a gap at negligible churn"
    return "reject: no fault caught and nothing to gain"
```

Two things worth naming. **The provenance gate is not in here** — it has a veto, but it is a different gate; keeping them apart in code is what lets you look at the numbers without the argument, and at the argument without the numbers. **Every return value carries a reason**, because review outcomes get pasted into minutes, and the two characters "reject" explain nothing six months later.

## A common form of decay

One last shape that this chapter's three numbers predict: **constraints accumulate, the flag rate climbs, and eventually nobody reads the output.**

The start is usually sound: every patch has a reason, has evidence, and sits below 0.60, so each one passes. But flag rates **add** — this chapter's three candidates (42%, 19.5%, 43%) are each inside the threshold, and accepting all three would flag far more than half the corpus. **No single patch is answerable for that total**, because the review looks at one patch at a time.

Two plain remedies:

1. **Compute the total before accepting one**: ask whether "current flag rate + this patch's newly flagged" crosses the threshold, rather than looking only at the delta;
2. **Every accepted patch must retire or downgrade another**: turn "conservation of total" into a rule, so each new constraint forces somebody to find an old one to give way. The rule does not guarantee the right choice; it guarantees **the total cannot creep upward**.

That also answers the most uncomfortable cell in "who may change the ontology": **deleting a constraint needs a reason as much as adding one** — and a system where nobody is allowed to delete will only grow one way. Chapter 20's 0.60 threshold is, in the end, a gate on exactly that growth.

## Run it yourself

```bash
python3 -m cbg.operations --out runs/18-operations    # six patches, three columns, three buckets
```

Artefacts in `runs/18-operations/`: `metrics.json` and `report.md` (three columns and a verdict per patch, the provenance gap, the bucket distribution of the four real anomaly shapes).

Porting it, replace the six predicates in `patches()` with your candidate constraints and `anomalies()` with your real anomaly shapes — **the three-column arithmetic and the rule order stay.**

## Exercises

**One, judgement.** P3 (no alias may normalise to empty) has all four fields, a 19.50% flag rate, and a numeric verdict of needs_review. Suppose you accept it at warn severity. Flagging 78 records is 195 per thousand; if all of them enter the review queue, `review_load_per_1000` goes from 430 to 625 — **above chapter 20's threshold of 500**. How would you decide warn or error? If it is warn, who absorbs those 195?

**Two, hands-on.** Fill in P1's `regression_diff` with `"+168 cases"` in `patches()`, rerun, and see whether its verdict changes. Then set `FLAG_RATE_THRESHOLD` to 0.40 and rerun, recording how the six verdicts move. Finally answer: **with the threshold moved from 0.60 to 0.40, which patch changes verdict? Is that the threshold working, or the rule working?**
