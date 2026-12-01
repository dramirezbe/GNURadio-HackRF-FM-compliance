# 06 · Reporting & Evidence Archiving

[Previous: Rule Evaluation & Alerting](05_rule_evaluation_alerting.md) · [Pipeline overview](../README.md)

The final stage writes a local report and preserves the **tracked channel IQ** that supported each simulated alert. Clips are not wideband captures. Clear events stay in the decision history and do not create a second clip.

## Connections

```mermaid
flowchart LR
    input["05 · Decision and aligned IQ window"]
    process["Embedded Python archive block"]
    report[("report.json · counts, latest decision, and provenance")]
    trigger{"Raise transition?"}
    context["Collect adjacent pre-event and post-event IQ if available"]
    clips[("SigMF pair · cf32_le · 400 kS/s")]
    hashes["SHA-512 in SigMF metadata and SHA-256 in the report"]
    no_clip["No clip for clear or steady state"]

    input --> process
    process -->|"Periodic or on transition"| report
    process --> trigger
    trigger -->|"Yes"| context
    context --> clips
    clips --> hashes
    hashes --> report
    trigger -->|"No"| no_clip

    classDef data fill:#F3EEFF,stroke:#B9A6F0,color:#1B1F24
    classDef decision fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    class report,clips data
    class trigger decision
```

## Continuous and batch behavior

| Concern | Continuous pipeline | Batch pipeline |
|---|---|---|
| Connect evidence to the alert | Carries aligned IQ in PMT messages and saves the triggering window. | Reads `decisions.ndjson` using **File Source (byte)**. The Python archive block seeks into `channel.c64` using the trigger sample index. |
| Preserve context | Adds up to 20 ms before and after the trigger when windows are adjacent and in the same replay cycle. It does not include loop-boundary windows as context. | Uses available samples before and after the trigger and records the exact context lengths. |
| Integrity and partial writes | Replaces the JSON report atomically. Clip hashes are stored in metadata and the report. | Builds `archive.partial/`, writes `SHA256SUMS`, then renames the completed directory to `archive/`. |
| Retention | Keeps up to 24 clips per session and 100 recent transitions in the report. Previous session folders are not automatically removed. | Keeps all raised-event clips from the finite run. Also copies the available source metadata, tracking, measurement, and decision records. |

The continuous report updates roughly once a second and on transitions. It stores an inferred rate from processed windows, not a measurement of USB traffic. Hashes help detect changed files but do not provide a digital signature, trusted timestamp, or immutable chain of custody. [SigMF annotations](https://sigmf.org/#annotations-array)

## Clip indices

For a batch alert, let `s` be the trigger index, `N = 8,000` the window size, and `L` the number of channel samples.

```text
left  = max(0, s - N)
right = min(L, s + 2N)
clip  = channel[left:right]
annotation sample_start = s - left
annotation sample_count = N
```

The annotation uses a sample index within the clip. It does not assert an RF timestamp in UTC. For continuous evidence, the same trigger-relative annotation starts after the samples from the previous window, if that window was eligible to be included.

## Open or verify

```bash
./tools/live.py --source dataset --stage 6 --edit
./tools/open_grc.py grc/fm06_reporting_evidence.grc

# Verify a completed batch archive
(cd runs/demo/archive && sha256sum -c SHA256SUMS)
```
