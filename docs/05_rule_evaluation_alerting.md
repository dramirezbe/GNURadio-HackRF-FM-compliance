# 05 · Rule Evaluation & Alerting

[Previous: Compliance Measurand Estimation](04_compliance_measurand_estimation.md) · [Pipeline overview](../README.md) · [Next: Reporting & Evidence Archiving](06_reporting_evidence_archiving.md)

One rule, `lab.dev.peak.v1`, detects **sustained high peak FM deviation in the selected station**. It does not scan for stations, identify stations, classify their operating license, or detect legal violations.

## Connections and decisions

```mermaid
flowchart TD
    input["04 · 20 ms measurement window and quality"]
    usable{"Valid window with no index gap?"}
    state{"Alert already active?"}
    high["Inactive · count consecutive peaks at or above 62 kHz"]
    low["Active · count consecutive peaks at or below 55 kHz"]
    unknown["Indeterminate · reset counters and keep internal alert state"]
    raised["Raise on the third qualifying window"]
    cleared["Clear on the second qualifying window"]
    output["06 · Decision with state, reason, and optional event ID"]

    input --> usable
    usable -->|"No"| unknown
    usable -->|"Yes"| state
    state -->|"No"| high
    state -->|"Yes"| low
    high -->|"Three consecutive"| raised
    low -->|"Two consecutive"| cleared
    high -->|"Otherwise keep current state"| output
    low -->|"Otherwise keep current state"| output
    unknown --> output
    raised --> output
    cleared --> output

    classDef decision fill:#FFF6E0,stroke:#E8C36A,color:#1B1F24
    class usable,state decision
```

Only `peak_hz` drives the rule. The other measurands are recorded for diagnosis. The thresholds differ by 7 kHz, and confirmation takes 60 ms to raise and 40 ms to clear after alignment to the window boundaries. A valid window that does not meet the applicable threshold resets its consecutive counter.

## Blocks and failure modes

| Problem | How the graph handles it |
|---|---|
| Single spikes and threshold chatter | The **Embedded Python** rule keeps counters and internal state. A basic **Threshold** block would not enforce persistence or handle invalid windows. |
| Invalid records or gaps | An invalid or missing window breaks persistence and reports `indeterminate` without clearing an active alert. The first record after a gap is used to report the gap, not to advance the rule. Duplicate and out-of-order records are rejected. |
| Fragmented batch records | **File Source (byte)** reads NDJSON. The Python block reconstructs lines across scheduler chunks, rejects a truncated final line, and writes `decisions.ndjson`. |
| Repeated notifications | `raise` and `clear` appear only on state changes. IDs include the session ID, rule ID, trigger window, and action. Continuous mode prints transitions locally and preserves the IQ payload for stage 06. |

The thresholds were chosen for the synthetic fixture, not taken from a broadcast standard. There are no external notifications, legal rule imports, or automatic incident escalation. [Earlier rule design notes](../../rule_evaluation_alerting_issues.md)

## Open in GNU Radio Companion

```bash
./tools/live.py --source dataset --stage 5 --edit
./tools/open_grc.py grc/fm05_rule_evaluation_alerting.grc
```
