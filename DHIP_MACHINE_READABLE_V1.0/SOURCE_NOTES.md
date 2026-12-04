# DHIP v1.0 — provenance and adaptation notes

Author pseudonym: **DHIP_Project**. Package date: **2026-12-04**.

## Source boundary

This package is derived from the three English documents in the user-referenced
ChatGPT conversation **Будущее двух интеллектов**, ID
`6b10b13f-c3cc-83e8-b825-ede44f6b4f81`.

The document bodies were read through the conversation reader and extracted into
`sources/`. Chat UI instructions, surrounding discussion, attachments, account
information, and unrelated messages are not included. No external repository was
used as an authoritative snapshot or independently checked for publication status.

| Source | Message ID | Preserved concepts |
| --- | --- | --- |
| Framework v1.0 | `2dcc7664-890f-43ca-870b-45303663b00d` | Seven falsifiable hypotheses, conceptual dynamics, four trajectories, autonomy and safety conditions |
| Protocol v1.0 | `dd3489b6-abc2-4817-b774-a42e9165cb11` | Ten P identifiers, three selectable modes, ten-step development cycle, six coevolution requirements |
| Benchmark v1.0 | `2df3a033-c812-419e-9ce0-b4c69276d11a` | Ten B identifiers, modules A/B/C, day-7 independent transfer primary endpoint, E_H/E_A, classes 0–4, validity requirements |

Source research citations are reproduced as part of the supplied text. Their
bibliographic details, findings, and relevance have not been independently audited
for this implementation. They are not independent validation of DHIP.

## Engineering additions in this package

JSON layouts, Draft 2020-12 schemas, field names, dependency pins, executable
aggregation rules, missing-data handling, CLI exit codes, tests, and synthetic
fixtures are new engineering interpretations, not verbatim source standards.

B02 uses follow-up means and absolute paired changes rather than an unstable
ratio. B05 separates supplied behavioral scores from self-report. B06 reports
decline and assistance gaps without diagnosing harm. B07 keeps quality, time, and
cost separate. B08 separates mechanisms and model/evaluation-set strata, excludes
context-only results from persistent improvement, and requires explicit flags for
authorization, feedback validation, held-out evaluation, and persistence. Flags
and labels are supplied evidence claims, not independently verified facts.
B09 implements only human interruption performance. B10 reports every supplied
review check. There is no automatic free-text, consent, ethics, or causal evaluator.

The maximum **individual** autonomy drop and independent decline screens are
conservative prototype rules introduced here; they are not validated thresholds
from the Framework or Benchmark. Demo thresholds of 5 points are explicitly
synthetic. Missing thresholds or required observations produce unknown results.
Failing any screen cannot be offset by another metric.

Metric formula strings are declarative contracts with the reference evaluator.
They are never executed with eval. The schema fixes formulas, units, and directions
to the implemented version. Changing calculations requires a coordinated change
to the evaluator, specification, schema, tests, and version policy.

The research classes 0–4 are preserved in the benchmark but never automatically
assigned. This prevents a positive toy difference being presented as reliable
advancement, and prevents untested data being presented as a reliable null effect.

## Instruction and publication boundary

The optional prompt is an interaction strategy, not a mechanism for replacing
base instructions, provider safeguards, or model weights. It grants no external
permissions. Real research, permanent feedback integration, publication, and
account connections require their own appropriate authorization.

This package was prepared locally. No GitHub account was connected, repository
created, commit pushed, or project published by this task. The project author in
new artifact metadata is DHIP_Project; this does not establish account ownership.

## License status

Source Protocol and Benchmark label themselves CC0 1.0 Universal. Framework says
CC0 subject to author confirmation. These statements are preserved as source
data; the package does not infer a completed rights confirmation or choose a new
license on the author's behalf. Before public reuse, the author should reconcile
the repository's existing license with the source documents and new files.

## Implementation references

- [jsonschema validation API](https://python-jsonschema.readthedocs.io/en/stable/validate/): validator, schema checks, and format checks.
- [GitHub repository creation](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository): manual repository setup.
- [GitHub file uploads](https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository): manual upload and review flow.

Documentation was consulted during package preparation; no account access was used.
