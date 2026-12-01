# Chwezi PDF Suite workflow evaluation protocol

**Status:** pre-registration protocol; no human-study outcome is claimed here.
**Owner:** Chwezi PDF Suite evaluation lead
**Version:** 1.0
**Study ID:** `PDF-WF-EVAL-001`

## Purpose and scope

This protocol evaluates whether the current sorter, reviewer, signer and PDF-to-
Markdown workflows improve completion quality and operator effort over the
baseline checkout `37eb1fe`. It is designed for a paired old/new comparison:
the same participant completes matched tasks with both versions, with order
counterbalanced and task fixtures held constant.

Use synthetic PDFs, irreversibly anonymised fixtures, or a separately approved
personal/client corpus with a data owner, consent or other lawful authority,
retention period and deletion record. The automated harness is a separate
engineering measurement and does not establish human usability, category
accuracy or release readiness.

## Reproducible checkouts and automated harness

Run from the candidate checkout. The baseline is the parent of the workflow change.
Use the candidate's locked dependencies and its two benchmark scripts for both versions.
The following PowerShell commands use a new temporary results folder on each invocation.

```powershell
uv sync --locked --extra suite --extra test
$baseline = Join-Path $env:TEMP 'chwezi-study-37eb1fe'
if (!(Test-Path $baseline)) { git worktree add --detach $baseline 37eb1fe }
$records = New-Item -ItemType Directory (Join-Path $env:TEMP ("chwezi-study-" + [guid]::NewGuid()))
$python = ".\.venv\Scripts\python.exe"
foreach ($condition in @("baseline", "candidate")) {
    $target = if ($condition -eq "baseline") { $baseline } else { "." }
    & $python scripts/benchmark_document_workflows.py --project-root $target --repeats 9 --output "$records/$condition-documents.json"
    if ($LASTEXITCODE) { throw "Document benchmark failed for $condition" }
    & $python scripts/benchmark_sorting.py --project-root $target --repeats 5 --output "$records/$condition-sorting.json"
    if ($LASTEXITCODE) { throw "Sorting benchmark failed for $condition" }
}
```

Before comparing runs, verify the recorded revisions, fixture and harness hashes, package
versions and integrity checks. Keep all four JSON files. Each repetition has its own
measurements. Document outputs include wall-clock seconds, traced Python bytes, page
and line counts, input hashes and Markdown hashes. Sorting records the review and move
steps separately and uses a fixed offline classifier for comparing those steps. Categorization
with local rules is a separate condition. Record the machine, available RAM, power mode,
background work, order and warm-up policy. For a new timing study, counterbalance the
order of fresh processes and expand the fixtures in both conditions.

[Document benchmark](../../scripts/benchmark_document_workflows.py) ?
[Sorting benchmark](../../scripts/benchmark_sorting.py) ?
[Synthetic sorting cases](sorting-fixtures.json) ?
[Recorded results and limitations](../audits/2026-12-01-document-workflows.md)

The controlled synthetic cases are:

| Case | Fixture and oracle | Unit |
|---|---|---|
| Signing | 80 same-size pages; every page must be signed; source remains unchanged | seconds/run; pages signed/pages expected |
| PDF→Markdown | 3 pages × 30 lines; Markdown SHA256 must match the approved fixture oracle | seconds/run; peak bytes/run; hash |

These cases measure implementation behaviour only. They do not prove naming
quality, category correctness, accessibility, watch-folder recovery, or human
operator independence.

## Human paired-study design

### Participants and sampling

Define the target operator population before recruitment: document clerks,
library staff, researchers or another named group. Record inclusion/exclusion
criteria, prior PDF-tool experience, language, assistive technology and
training. Do not infer expertise from job title. Use a participant ID unrelated
to name or email.

Suggested settings for pre-registration (the study owner may change them before
recruitment): primary outcome = paired elapsed sorting-task time in seconds;
two-sided alpha = 0.05; target power = 0.80; minimally important difference =
20% of the baseline median; analysis = paired participant differences with a
bootstrap 95% interval; no interim stopping for apparent benefit. These are
proposed settings, not observed facts. Set the sample size from a paired design
calculation before recruitment and record its inputs.

Select the sample size from a paired design calculation before data collection.
State the minimally important paired difference, assumed standard deviation or
correlation, alpha, desired power, attrition allowance and whether the test is
confirmatory or exploratory. If no defensible variance estimate exists, run a
small feasibility cohort and label effect estimates imprecise; do not call it a
powered study. Report all enrolled participants, exclusions and missing paired
observations with denominators.

### Counterbalancing and task assignment

Create equivalent task sets A and B with the same difficulty distribution but
different synthetic filenames, categories and document subjects. Randomly
assign participants to `old→new` or `new→old`; record the randomisation seed.
Do not expose the hypothesis or implementation label. Use a washout or distinct
fixture set where memory could affect the second attempt. Keep task order,
instructions, time limits and allowed help identical. Record interruptions,
technical failures and protocol deviations rather than silently removing them.

### Concrete operator tasks

Task S (signing): open the supplied 80-page synthetic PDF, select the default
signature image and all-pages setting, run signing, and confirm that the output
opens and reports 80 signed pages. Success is 80/80 pages, an output file
present and an unchanged source. A missing output, page-count mismatch,
unreadable output or changed source is a failure.

Task M (conversion): convert the supplied 3-page PDF containing 30 lines per
page to Markdown, inspect the output and confirm the expected page/line
structure. The exact oracle is the pre-registered fixture SHA256; a structural
alternative may be scored only if raters approve the rule before recruitment.
A missing output, exception, line loss or hash mismatch fails the exact-oracle
outcome.

Task O (sorting): review the mixed-name batch, accept or edit proposed
categories and names, and apply the reviewed plan. Success requires every
eligible file to reach an approved destination, no source loss or overwrite,
and no unsafe path. A correction is an operator edit after preview; a retry is
a repeated action after an error or timeout. A moderator hint is not a retry.

Give both groups the same desired end state. The baseline desktop app cannot edit and
apply selected preview rows. Before recruitment, either allow ordinary file-manager
corrections in both conditions and include their time, or make completion within the suite
the criterion and record unavailable actions as task failures. Use the same rule for every
participant and report which route each used.

### Sorting task protocol

Each participant receives a batch containing descriptive, opaque, misleading,
duplicate and non-Latin filenames, plus a category template containing valid
alternatives and at least one plausible distractor. The participant must review
proposed destinations and names, correct unsafe or incorrect suggestions, and
apply only the selected results. Capture provider-call count with a mock or
recording in a disposable test harness; no provider call may contain live
document text. Verify that preview→apply does not trigger a second classifier
call, that changed source fingerprints are rejected, and that collisions do not
overwrite an existing file.

Measure from the first task instruction until the participant confirms the
successful result. Record:

- elapsed time in seconds, including pauses and separately excluding declared
  technical interruption;
- task success (all required files in valid destinations, no loss or overwrite);
- correction count, correction type and whether the participant detected it;
- retry count, provider-call count and failed-call count;
- destination naming quality and category accuracy against a pre-registered
  answer key containing valid alternative labels;
- operator independence: completion without moderator intervention, hint count,
  help requests and unexplained actions;
- errors: wrong category, wrong name, duplicate overwrite, missed file, unsafe
  path, privacy disclosure, and unsupported confidence claim.

### Naming and category scoring

Use two independent raters who are blind to version and participant. Raters
receive the source fixture and the approved answer key, not the participant's
identity. A name earns full credit when it preserves the document's identifying
meaning, is portable, does not expose a path or secret, and is distinguishable
from other files. Record exact-match and semantic-quality scores separately.
Allow pre-registered equivalent forms (for example punctuation or word-order
variants); never add alternatives after seeing outcomes. Category accuracy is
`correct destination / eligible files`, where an approved alternative category
is explicitly listed in the key. Report Cohen's kappa or another named
inter-rater statistic, disagreements and adjudication rules. If raters cannot
judge from the supplied evidence, use `not assessable`, not an inferred score.

### Fidelity and failure oracles

For every output, compare source and destination page count, readable text,
metadata required by the task, annotations where applicable, and cryptographic
hashes for unchanged source assets. For Markdown, compare the approved hash or
an independently reviewed structural oracle. Record any rendering or text
loss. Test at least one missing source, changed source, malformed classifier
response, duplicate destination, locked file, provider timeout and watch-file
still-growing case. These are controlled non-production tests; do not fault
inject a live directory.

Separate observed controls from planned fault cases in the dataset. An observed
control is a normal run with an executed oracle and is marked `pass` or `fail`.
A missing source, changed source, malformed response, duplicate destination,
locked file, provider timeout or growing watch file is a planned failure case
until it has been deliberately executed in the disposable harness; it must not
be reported as an observed defect merely because the code has a branch for it.
For task success, every started, eligible assignment enters the denominator, including
failures, timeouts and abandoned attempts. For a quality metric that requires an output,
record a missing outcome and its reason when no output exists. Record `missing_reason` for an absent
measurement, `not_assessable_reason` when the oracle cannot be judged, and never
encode either state as zero. A denominator is the count of eligible rows after
the pre-registered exclusion rule.

## Analysis plan

The proposed primary outcome is paired sorting-task time. Specify a timeout before
recruitment, report timed-out attempts with their observed durations, and show success
alongside time. Secondary outcomes include task success, correction count, naming
quality, category accuracy, fidelity failures,
provider calls, retries, latency, peak memory and independence. Report paired
participant-level values, median and distribution, not only aggregate means.

For each continuous outcome report the paired difference (new minus old), median
and an uncertainty interval selected before analysis (for example bootstrap
95% interval with the resampling unit as participant). For binary outcomes
report paired discordant counts and an exact paired interval where feasible. For
ordinal ratings report the pre-registered rater model or paired distribution.
Use effect sizes with units and denominators; do not convert a small feasibility
sample into a release claim. Analyse task heterogeneity by fixture type,
document length, filename quality, category ambiguity and participant
experience, with interaction tests labelled exploratory. Do not pool unlike
units or hide failed, timed-out or excluded tasks.

The protocol must define stopping rules, exclusion rules, missing-data handling,
multiple-comparison treatment, and the minimum evidence required for a claim.
Any post-registration change gets a dated amendment and remains identifiable in
the report. No result is considered evidence of production safety without the
separate security, privacy, accessibility, recovery and deployment gates.

## Privacy, consent and governance

Obtain informed consent and explain recording, withdrawal, retention and contact
for concerns. Store participant IDs separately from contact details. Raw screen
recordings, event logs and participant-level observations must remain outside
public Git in an access-controlled study store; publish only the aggregates approved for the study. Do not
capture API keys, document text, personal filenames or screen regions outside
the task. Mock provider calls and redact logs. Set retention and deletion dates
before collection. Human approval, ethics review or institutional requirements
are **NOT ASSESSED** until the responsible owner records them.

## Observation schema

Copy the [blank observation template](workflow-observations.csv) to the private study
store. Append one row per participant × version × task to that copy. Use ISO 8601 timestamps, seconds for
durations, bytes for memory, integer counts for retries/errors/corrections, and
UTF-8 CSV. Empty values mean missing only when `missing_reason` is supplied;
use `not_assessable` for an oracle that cannot be judged. Keep raw event logs
outside the repository and link them by `run_id`.

The CSV header is intentionally blank of observations. It is a data contract,
not a result.

| Field group | Recording convention |
| --- | --- |
| Assignment | Keep `run_id` unique. Record the full Git SHA, task-set ID, fixture ID, assignment order and randomization seed. |
| Time | `elapsed_seconds` includes interruptions. Record their duration separately. Use `latency_seconds` for the operation from button press to completion. |
| Completion and assistance | Encode success, fidelity and independence as 1 or 0 when assessable. Preserve failed, abandoned and timed-out trials. Count hints, help requests and retries separately. |
| Filenames | Keep per-file blinded ratings in the private event record. Each rater scores 1 if the proposed name meets all four criteria above, otherwise 0. Task-level exact match and rater scores are proportions of judged names, from 0 to 1. Record the adjudicated proportion and denominator in the linked event record. |
| Categories | Record the numerator in `category_correct_count` and the denominator in `category_eligible_count`. Their ratio is `category_accuracy`. A denominator of zero gives a missing value. |
| Integrity and errors | Record expected and observed page counts, digest algorithm (SHA-256), and applicable loss, overwrite and wrong-name counts. For inapplicable metrics leave the value empty and identify the group in `not_assessable_reason`. Keep error messages free of paths or document text. |

## Current evidence and gaps

The engineering audit reports machine timings, mocked classifier calls, automated file and
GUI checks, and their scope. Participant completion times, independent naming ratings,
screen-reader usability and performance on representative production corpora still require
collection. Register the final research design and have a methods reviewer assess it before
enrolling participants.
