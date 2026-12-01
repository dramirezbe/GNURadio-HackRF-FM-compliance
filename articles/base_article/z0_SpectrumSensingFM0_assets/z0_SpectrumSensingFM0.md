---
source: /home/javastral-gcpds/GIT/UNAL/GNURadio-HackRF-FM-compliance/articles/base_article/z0_SpectrumSensingFM0.pdf
sami_version: 0.4.5
---
Authoritative Project Boundary — Current Scope. The project is limited to calibrated screening and technical support to compliance assessment. The system may provide calibrated measurements, monitoring records, quality indicators, uncertainty information, alerts, and other technical evidence to support review by the responsible regulatory personnel. It shall not independently establish formal regulatory compliance or non-compliance.

The complete Compliance-Grade / Conditional Compliance-Grade / MQR / MCC qualification framework is not required by the current project scope and shall not be incorporated as a system requirement. References to that framework in supporting technical sources shall be treated as design or assurance proposals outside the current Requirements Baseline unless a future documented stakeholder-approved scope change explicitly introduces formal compliance-grade measurement certification.

Calibration, traceability, uncertainty or quality characterization, acquisition integrity, measurement-validity checks, hardware limitations, and reviewable technical evidence remain applicable where source-supported and necessary for screening/support. This boundary does not establish any new operational facts or approve additional measurands.

Source role and interpretation. This document supplies supporting technical evidence within the Problem Baseline scope; it cannot expand that scope. Throughout this document, Compliance-Grade, Conditional Compliance-Grade, Measurand Qualification Register (MQR), Measurand Capability Certificate (MCC), and all associated certification, registry, validity, renewal, revocation, independent qualification, and formal-decision eligibility provisions are optional future assurance proposals, not current mandatory system requirements. References to formal regulatory decisions or certification-based state transitions describe that future proposal only, even where mandatory wording is retained. No local procedure, certificate, operator override, or validation result supersedes this boundary.

Compatible technical constraints and qualification evidence remain screening/support guidance, subject to source-supported requirements admission. Calibration certificates and calibration records provide measurement traceability; they do not imply MCC issuance or compliance-grade certification. Broader measurand lists, acquisition products, and reference configurations do not independently expand the current Problem Baseline scope.

Current Requirements-Admission Interpretation. For the current project, only FM channel occupancy and calibrated received power are admitted as required measurement outputs. Alternative acquisition settings, gain strategies, calibration hierarchies, hardwarecapability classifications, and additional measurands described in this document remain candidate implementation or validation evidence unless explicitly admitted into the versioned Requirements Baseline. The current operational baseline uses a deployment-validated sample rate, declared fixed receiver gain with acquisition-integrity checks, and only the minimum calibration/verification necessary for occupancy and calibrated received-power screening. AGC, additional measurands, and certification machinery remain non-baseline unless separately validated and explicitly admitted.

Definition ownership. The acquisition capture plan, estimators, occupancy detector, calibration model, and release rule of the two admitted outputs are defined in 00 sdr sensor design; their validity framework is the Admitted-Output Validity Matrix of z1 SpectrumSensingFM0. Where this document restates either of them differently, those owners prevail.

# SDR-Based Spectrum Monitoring System for FM Broadcast Compliance Assessment

# System Architecture and Design Methodology

- Purpose and Scope. This document specifies the architecture, measurement framework, and processing algorithms for a Software-Defined Radio (SDR) based FM broadcast compliance monitoring system. It is intended for: RF engineers designing and deploying sensor nodes; Regulatory bodies evaluating technical adequacy and metrological traceability; Software developers implementing DSP processing pipelines; System operators responsible for calibration, validation, and evidence archiving.

This document is supporting architecture and measurement guidance, with an optional future assurance framework explicitly outside current scope. The framework addresses the complete monitoring chain with explicit treatment of calibration hierarchy, uncertainty propagation, node health, multi-node coordination, and audit-ready reporting.

- Regulatory Context. The governing jurisdiction for this project is Colombia, under the ANE framework identified in the approved Problem Baseline and 00 sdr sensor design (CNABF / PTNFM within Resoluci´on ANE 105 de 2020 and amendments in force on the Ctx 00 baseline date). The following list provides comparative technical context only; entries other than the ANE instrument do not establish current project applicability, controlling authority, or mandatory limits unless separately admitted through controlled requirements and confirmed external evidence: ANE Resoluci´on 105 (governing project jurisdiction): National regulatory provisions governing FM broadcast technical parameters under the Colombian framework administered by ANE; FCC Part 73 (United States — comparative context only): Technical standards for FM broadcast service, including carrier frequency tolerance, occupied bandwidth, and emission mask requirements; ITU-R BS.412: International technical standards for FM sound broadcasting (supporting technical reference); ISO/IEC 17025: General requirements for the competence of testing and calibration laboratories (supporting reference for measurement traceability and uncertainty evaluation methods; not a current project accreditation requirement).

For each deployment, the applicable regulatory basis shall be explicitly identified in the system configuration, measurement procedure, and reporting policy. All reported measurands, screening comparison outcomes, and technical assessments shall be traceable to the governing rule set, the calibration state of the measurement chain, and the documented processing and decision procedure used to produce the result.[<sup>1</sup>](#page-2-0)

#### 1. FM Measurement Catalogue and Traceability Requirements

For SDR-based FM broadcast monitoring, a measurand is a defined physical or derived quantity reported by the monitoring system. Within the current Requirements Baseline, calibrated received power and channel occupancy are the only required measurement outputs. The broader quantities catalogued below are retained as candidate or supporting technical definitions and do not become current project requirements unless explicitly admitted through a controlled baseline revision.

- Primary Compliance Measurands: Primary compliance measurands are those used directly to assess technical conformity under the applicable regulatory framework. They may include: carrier frequency or frequency offset relative to the assigned channel, evaluated against the jurisdiction-, service-, and station-class-specific carrier-frequency departure tolerance T<sup>f</sup> established by the applicable controlled regulatory profile; calibrated received power or spectral power at a defined reference plane within the observation bandwidth (accuracy governed by PWR-001 in the Requirements Baseline and measured with the estimator defined in 00 sdr sensor design; no separate target is set here); field strength, when supported by antenna-factor characterization and end-to-end calibration of the receive chain (±3.5 dB); occupied bandwidth and related spectral-containment indicators; adjacent-channel leakage or out-of-band emission level; modulation-related quantities, including peak deviation and, where required, multiplex power; channel occupancy over time, including persistence metrics derived from a documented detection rule.
- Secondary Observables: Secondary observables support interpretation, diagnosis, and audit review. They shall not be treated as standalone formal compliance determinations in the current project. They may include: demodulated audio excerpts; baseband or multiplex spectrum snapshots; spectrograms and time-frequency visualizations;

<span id="page-2-0"></span><sup>1</sup>Throughout this document, the key words "shall", "shall not", "should", "should not", and "may" are to be interpreted as described in RFC 2119 [?]. The force of "shall" is subject to the Authoritative Project Boundary: future assurance provisions are not current project obligations.

- anomaly scores or classifier outputs produced by statistical or machine-learning methods.
- Measurement Conditions, Metadata, and Traceability: Each reported measurand shall be stored together with its measurement conditions and associated metadata, including observation bandwidth, center frequency, sample rate, receiver gain state, antenna configuration, reference plane, calibration state, calibration record identifier, site identifier, timestamp reference, and processing-software version. For derived quantities, the processing method, averaging interval, uncertainty characterization, decision rule, and applicable regulatory threshold shall also be recorded to support verification, reproducibility, inter-node comparison, and technical review.

Table [1](#page-4-0) is a technical catalogue. For the current project, only the calibrated-receivedpower and channel-occupancy rows are admitted required outputs; all other rows remain candidate/supporting quantities pending explicit requirements admission. The table retains their operational definitions, units, estimation methods, calibration dependencies, reporting cadence, and reference context for future evaluation.

Classification Framework: Optional future assurance proposal — outside current scope. The certification and formal-decision provisions in this passage are retained as a future design proposal only. Their use of "shall", "mandatory", "normative", or eligibility conditions specifies the proposed framework, not current project obligations. Adoption requires the documented stakeholder-approved scope change stated in the Authoritative Project Boundary; calibration or validation alone does not activate that framework. The capability-classification obligation itself is part of this optional future framework and is not a current system requirement unless explicitly admitted through that scope change. The SDR monitoring system shall classify each measurand based on hardware-constrained measurement quality. This classification dictates permissible regulatory use and defines required validation, calibration, and uncertainty characterization.

Four capability classes are defined:

- Compliance-Grade. The measurand may be used directly to support formal regulatory compliance determinations, provided that all calibration, validation, and uncertainty requirements specified in this document are satisfied. The hardware platform, processing implementation, and end-to-end measurement chain have been validated to meet the applicable regulatory tolerance and uncertainty limits.
- Screening-Grade. The measurand may be used for anomaly detection, event screening, situational awareness, or preliminary assessment, but it shall not be used as the sole basis for a formal non-compliance determination without corroboration from a compliancegrade measurement or independent validation. Screening-grade measurements may trigger alerts, operator review, or deployment of higher-capability instrumentation, and may supply technical evidence for personnel review, without independently establishing formal compliance or non-compliance.

<span id="page-4-0"></span>

| Measurand                          | Symbol             | Definition                                                                                                                           | Units       | Estimation method                                                                                      | Calibration dency                                                                                                           | deperiodic interval          | Reporting interval                                                                                              | Compliance reference |
|------------------------------------|--------------------|--------------------------------------------------------------------------------------------------------------------------------------|-------------|--------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------|------------------------------|-----------------------------------------------------------------------------------------------------------------|----------------------|
| Carrier frequency error            | $\Delta f_c$       | Difference between the estimated channel center frequency and the assigned frequency of the monitored FM station.                    | Hz          | Spectral peak, centroid, or model-based estimation referenced to the node frequency standard.          | High; depends on frequency-reference accuracy, offset calibration, and drift compensation (*).                              | Periodic and event-triggered | Assigned-frequency tolerance specified by the applicable regulator or station license.                          |                      |
| Calibrated received power          | $P_{\text{rx}}(B)$ | Power measured at a defined receiver reference plane over a stated bandwidth $B$ after gain-state and frequency-response correction. | dBm or dBμV | PSD estimation followed by integration over the defined analysis bandwidth after receiver calibration. | High; requires gain calibration, front-end response correction, and a documented reference plane.                           | Periodic                     | Site- or policy-specific threshold; suitable for compliance use only when the reference plane is defined.       |                      |
| Field strength                     | $E$                | Electric field strength at the monitoring antenna location, inferred from the calibrated receive chain and antenna factor.           | dBμV/m      | Conversion from calibrated received level using antenna factor, cable loss, and front-end corrections. | Very high; valid only when antenna factor and end-to-end chain calibration are available.                                   | Periodic                     | Applicable field-strength rule, coordination criterion, or service-limit criterion adopted by the jurisdiction. |                      |
| Occupied bandwidth                 | $B_{\text{occ}}$   | Width of the frequency band containing a specified percentage of the total integrated mean emission power.                           | kHz         | Direct $\beta\%$ occupied-bandwidth measurement on the recorded spectrum.                              | Moderate; depends on frequency-response flatness, RBW/FFT configuration, and interference control within the analysis span. | Periodic                     | Occupied-bandwidth or spectral-containment rule defined by the governing standard or license condition.         |                      |
| Adjacent-channel / out-of-band emi |                    |                                                                                                                                      |             |                                                                                                        |                                                                                                                             |                              |                                                                                                                 |                      |

Table1:OperationaldefinitionofprincipalFMcompliancemeasurands.Here,β%occupiedbandwidthdenotestheminimumfrequencyintervalcontainingβ%ofthetotalintegratedmeanemissionpower.Carrier-frequencyerrorshallbereportedasacompliancemeasurandonlywhenthenodefrequencyreferencehasbeenvalidatedbyatraceablecalibrationprocedureorbyanexternaldisciplinedreference.

- Conditional Compliance-Grade. The measurand is potentially capable of reaching Compliance-Grade status on the deployed hardware platform, but the required qualification has not yet been completed or certified. This class is a qualification state, not a formaldecision-eligible state. Records acquired while the measurand remains Conditional Compliance-Grade shall have the same regulatory-use restrictions as Screening-Grade records. The measurand shall transition to Compliance-Grade only after all mandatory requirements in the applicable Measurand Qualification Register (MQR) entry have been independently validated and a valid Measurand Capability Certificate (MCC) has been issued for the applicable hardware and configuration. These preconditions belong only to the optional future certification proposal; they are not current project requirements.[<sup>2</sup>](#page-5-0)
- Unsupported. The measurand cannot be reliably estimated with the deployed hardware configuration. The output shall be suppressed by the Capability Validation & Suppression Gate defined in Section 4 and flagged UNSUPPORTED in the measurement record. Attempting to measure an unsupported quantity may produce outputs that are numerically valid but metrologically meaningless or systematically biased beyond correction; such outputs shall not be released.

Measurand Qualification Register and MCC Contract Optional future assurance proposal — outside current scope. The certification and formal-decision provisions in this passage are retained as a future design proposal only. Their use of "shall", "mandatory", "normative", or eligibility conditions specifies the proposed framework, not current project obligations. Adoption requires the documented stakeholder-approved scope change stated in the Authoritative Project Boundary; calibration or validation alone does not activate that framework.

For every measurand classified as Conditional Compliance-Grade, the system shall maintain a controlled Measurand Qualification Register (MQR). The MQR shall provide the authoritative qualification contract for transition to Compliance-Grade status.

For each applicable measurand, the MQR shall identify at minimum:

 measurand identifier and applicable hardware configuration; required calibration state and calibration records; required hardware augmentation, where applicable; required validation or characterization procedure; applicable acceptance criterion or a reference to the controlled procedure defining that criterion; maximum permissible measurement uncertainty, or a reference to the governing regulatory profile defining that limit;

<span id="page-5-0"></span><sup>2</sup>While the above standard classes exist for professional equipment, this ad hoc class is suitable for low-cost SDR boards with several limitations.

 required evidence artifacts; validation result; validation authority or responsible technical role; validity interval or re-evaluation condition; and conditions requiring suspension or revocation of the qualification.

A Measurand Capability Certificate (MCC) shall be issued only when all mandatory requirements in the applicable MQR entry have been demonstrated as satisfied. The MCC shall contain at minimum:

 unique MCC identifier; measurand identifier; hardware platform and configuration identifier; applicable MQR revision; supporting calibration and validation record identifiers; authorized transition to Compliance-Grade; issue date and validity state; expiry or re-evaluation condition, where applicable; and issuing or approving technical role.

If any mandatory qualification requirement is not demonstrated, expires, becomes invalid, or is affected by a configuration change requiring revalidation, the MCC shall not authorize Compliance-Grade use. New measurement records acquired while qualification is invalid shall be classified as Conditional Compliance-Grade or Screening-Grade according to the applicable MQR state and shall remain ineligible for formal compliance decisions until qualification is restored.

Metadata Requirements for Capability-Dependent Reporting For current screening, retain hardware/configuration, calibration, uncertainty/quality, augmentation, and processing metadata. Certification-class and MCC fields below apply only to the optional future assurance proposal; no MQR or MCC is required for screening.

Every reported measurand shall include in its metadata record:

 Capability class, only when the optional future assurance proposal is active, Hardware platform identifier and configuration (ADC resolution, gain state, reference source),

 Applicable calibration/verification state and calibration record identifier; calibration tier(s) only when the optional three-tier hierarchy is used, Measurand Capability Certificate identifier, only when the optional future assurance proposal is active, Measurement uncertainty or, for current screening, the applicable uncertainty/quality characterization or disclaimer, Any hardware augmentation applied (external GPSDO, LNA, filter), Software version and processing-method identifier.

Current screening records shall be flagged in all reports and databases as FOR SCREENING ONLY and shall be identified as screening/support evidence in any assessment summary; no override or independent validation authorizes a formal system determination within current scope.

Uncertainty Budget and Reporting For current calibrated screening and technical support, uncertainty or quality characterization shall be retained where source-supported and necessary to interpret the admitted measurement outputs; this does not activate the formaldecision uncertainty framework below or require the optional three-tier calibration hierarchy. Under the optional future assurance proposal, each measurand entering the formal compliance-decision path shall be accompanied by a documented uncertainty evaluation in accordance with the Guide to the Expression of Uncertainty in Measurement (GUM) [?], traceable to the calibration and validation records applicable to that measurand and configuration.

The detailed uncertainty classification, uncertainty-aware formal compliance decisions, and re-evaluation requirements in the Uncertainty Budget Contract and Compliance Decision Logic Contract defined below apply only to that optional future formal-decision path.

# 2. System-Level Requirements for SDR-Based Monitoring Architectures

- Reconfigurability and Flexibility: The SDR platform shall support changes in signalprocessing parameters and admitted monitoring objectives without hardware redesign. Functions required by the current Requirements Baseline shall be implemented in software to permit controlled adaptation and integration of validated processing methods. Demodulation, extension to adjacent bands, and other functions tied to non-admitted measurands or objectives remain candidate capabilities unless explicitly admitted. Any software or firmware change affecting measurement outputs shall be documented, version-controlled, and revalidated.
- Cost and Deployability: The monitoring node shall be economically deployable at scale while preserving the performance required for regulatory use. Low-cost SDR hardware and embedded processing platforms may be used, provided they do not compromise frequency accuracy, calibration validity, or operational reliability. The final architecture shall be justified on the basis of both technical adequacy and total deployment cost.

- Remote Monitoring and Data Transport: The system shall support remote transmission of measurement metadata, system-health information, and authorized derived products to a centralized server through IP-based networks. The architecture shall support continuous or scheduled delivery, local buffering during link outages, and reliable upload upon reconnection. Data products, transport rates, retention policies, and latency constraints shall be defined according to the monitoring mission, legal requirements, and available network capacity.
- Cybersecurity and Access Control: Data in transit shall be protected using authenticated encryption, and stored records shall be protected according to the system security policy. Administrative and operator access shall be controlled through authenticated and authorized mechanisms. Audit logs shall record configuration changes, software updates, user actions, and remotely triggered monitoring operations.
- Multi-Channel Monitoring Capacity: The DSP pipeline shall support concurrent processing of the admitted FM channel occupancy and calibrated received-power outputs across multiple FM broadcast channels within the instantaneous observation bandwidth and tuning constraints of the SDR front-end and processing platform. The minimum sustained concurrent channel count shall be established through benchmarking on the deployment hardware. Validation shall document processor utilization, memory consumption, storage throughput, end-to-end latency, and the maximum sustainable channel count without sample loss or measurement degradation.
- Measurement Integrity, Calibration, and Traceability: The monitoring architecture shall preserve the metrological integrity of all reported measurands. The receive chain, including antenna, RF front-end, SDR, timing reference, and processing stages, shall support calibration, periodic verification, documented uncertainty, and reproducible performance across deployed nodes. All reported measurands, screening comparisons, alerts, and archived evidence shall be traceable to the acquisition record, receiver configuration, timing reference, calibration state, processing configuration, uncertainty characterization, and applicable regulatory rule. Any change affecting the measurement chain shall require revalidation of the corresponding calibration and reporting functions.

For current occupancy and calibrated received-power screening, the mandatory calibration contract is limited to: a defined received-power reference plane; amplitude correction appropriate to frequency and the active fixed-gain state; calibration/verification identity and validity state; acquisition-integrity checks including clipping; a validated occupancy detection/noise-floor procedure; and periodic verification sufficient to detect material drift. The three-tier hierarchy below is retained only as an optional organizational model for broader or future measurement objectives and is not a current project requirement.

- Tier 1: Primary (Laboratory) Calibration. Each monitoring node shall undergo initial end-to-end calibration in a controlled laboratory environment, traceable to national or international standards. This calibration shall establish the absolute accuracy of the measurement reference plane, typically the antenna port, and shall characterize

frequency response, power accuracy, linearity, and relevant environmental sensitivities. A unique calibration certificate and electronic calibration record shall be maintained for each node.

- Tier 2: Secondary (Field) Verification. Each node shall undergo periodic in situ verification to confirm that performance remains within acceptable limits relative to the primary calibration state. This procedure may use an internal reference source or a stable external signal. It need not re-establish absolute traceability, but shall provide a reliable check against predefined warning and alarm limits. Failure shall trigger a maintenance alert and suspend compliance use until resolved.
- Tier 3: Relative (Channel) Calibration. For measurements that do not require absolute power accuracy, a relative calibration across the observation bandwidth shall be maintained to control gain and phase distortion in spectral measurements. This calibration may be implemented through equalization filters, pilot-based methods, or passband characterization established during primary calibration.

# 3. Functional Decomposition of the Monitoring System

The architecture resulting from these design considerations is summarized in Figure ??, which identifies the principal hardware and software components and their interconnections.

- RF Front-End (Hardware Layer): The monitoring node employs a SDR receiver as the antenna-coupled RF front end for operation in the VHF-II broadcast band (87.5– 108 MHz). This stage captures incident RF energy, tunes the band of interest, and produces digitized complex baseband samples for downstream processing. A VHF-II antenna interfaces to the SDR input, and an LNA may be added when required to compensate for feedline loss or weak received signals. The suitability of this front end is governed by instantaneous bandwidth, dynamic range, frequency-reference accuracy and stability, noise figure, and gain configuration, since these parameters bound the fidelity of derived compliance measurands.
- Signal Acquisition and Digitization: The SDR streams raw complex baseband (I/Q) samples to the embedded host processor through a high-speed USB interface. These samples represent the instantaneous tuned observation bandwidth and permit simultaneous inspection of multiple contiguous FM broadcast channels within a single acquisition window, reducing the need for sequential retuning. The selected sample rate shall be validated on the target platform to ensure sustained operation without dropped samples, taking into account USB throughput, host buffering, and processing load.
- Software Processing Engine: The software processing engine implements the end-to-end DSP pipeline for FM broadcast compliance monitoring. Its functions may include spectrum estimation, channelization, carrier detection, demodulation, occupancy assessment, feature extraction, alarm generation, and compliance-metric evaluation. The primary output of this layer is not user-traffic recovery, but reported measurands, decision outcomes, and supporting evidence suitable for regulatory review.

- Data Management and Reporting Layer: Processed outputs shall be stored in a structured backend using time-stamped records and associated metadata, including frequency, site, station identifier, measurement type, and screening comparison status. This layer supports historical trend analysis, event review, audit-ready report generation, controlled remote access through an API and monitoring dashboard, and automated notifications when predefined thresholds are exceeded in accordance with the operational monitoring policy.

### 4. Node-Level DSP Pipeline for FM Compliance Monitoring

The compliance monitoring pipeline transforms raw complex baseband observations into reported measurands, decision outcomes, and supporting evidence. However, the technical rigor of such a pipeline implementation is often challenged by the hardware-software interface.

The principal processing stages are shown in Fig. [1](#page-10-0) and described below.

![](z0_SpectrumSensingFM0_assets/_page_10_Diagram_4.jpeg)

<span id="page-10-0"></span>Figure 1: Implemented SDR-based FM broadcast compliance monitoring pipeline. Raw I/Q samples are processed through six stages, from wideband acquisition and conditioning to reporting and evidence archiving, to enable automated regulatory assessment.

- Wideband Acquisition & Conditioning: Raw I/Q samples are acquired from the SDR front end together with receiver-configuration and timing metadata. This stage establishes the wideband observation used by all downstream analyses.

Its principal functions are:

- Hardware configuration: initialization of SDR operating parameters, including center frequency, sample rate, gain state, and front-end amplification settings; Sample streaming: transfer of raw complex baseband samples from the SDR device to the embedded host processor through the USB interface; Buffer management: temporary storage and flow control to reduce the risk of sample loss during sustained acquisition; Metadata association: tagging of captured data with timing, configuration, and calibration-state information; Signal conditioning: preliminary preparation of the wideband observation, including DC-offset mitigation, optional digital frequency translation, and other conditioning steps required before channelization and spectral analysis.
- Channelization, Isolation & Tracking: The conditioned wideband observation is analyzed to detect active FM broadcast channels within the monitored span. Detected channels are isolated and tracked over time to support stable downstream measurement.

Its principal functions are:

- Wideband spectral survey: estimation of spectral content over the monitored band to identify candidate FM emissions and their approximate center frequencies and occupied regions; Channel detection: application of detection criteria to distinguish active broadcast channels from noise, interference, or spurious responses; Channel isolation: extraction of individual FM channels through digital channelization, filtering, and frequency selection; Frequency tracking: monitoring of the spectral position of each detected channel to compensate for drift, tuning offsets, or minor carrier variations; Persistence assessment: evaluation of channel continuity and temporal presence to support occupancy estimation, event detection, and stable downstream demodulation.
- Optional Per-Channel Demodulation & Identification: When separately admitted for a measurement objective or used for non-required diagnostic support, an isolated FM channel may be demodulated to recover the signal products needed for modulation analysis. Auxiliary identification functions may be used to support station recognition, event attribution, or diagnostic interpretation, but they do not constitute current required measurement outputs. Its principal functions are: FM demodulation: conversion of each isolated RF channel into its corresponding baseband representation for subsequent compliance analysis; Composite baseband recovery: extraction of the FM multiplex signal components relevant to deviation analysis, pilot detection, stereo-related features, and other modulation-dependent measurements; Baseband conditioning: preparation of the recovered signal through filtering, normalization, and related operations required by the adopted estimation methods; Auxiliary station identification: use of identifying signal characteristics, such as spectral signatures, pilot structure, metadata cues, or program-dependent features, to support station recognition and event attribution; Secondary feature classification: optional classification of non-primary signal attributes for diagnostic interpretation, anomaly screening, or evidentiary support.
- Compliance Measurand Estimation: For each monitored channel, the system computes the operationally defined measurands admitted by the current Requirements Baseline. In current scope, calibrated received power and channel occupancy are the required estimation outputs; the remaining estimator functions listed below (excluding Result association, which applies to each reported measurand) are candidate modules and shall remain inactive unless their corresponding measurand is explicitly admitted. The available estimation functions are:

- Carrier-frequency estimation: determination of channel center frequency and its deviation relative to the assigned broadcast frequency, referenced to the adopted frequency standard and calibration state; Power-related estimation: computation of calibrated received power, spectral power, or other amplitude-related quantities at the defined reference plane, subject to the applicable gain and frequency-response corrections; Bandwidth and spectral-containment estimation: evaluation of occupied bandwidth and related spectral-containment indicators from the recorded spectrum using the adopted analysis bandwidth and decision rule; Adjacent- and out-of-band emission analysis: measurement of spectral leakage or emission level in adjacent-channel and out-of-band regions relative to the in-band reference level or other stated compliance reference; Modulation-related estimation: extraction of deviation-based and multiplex-related quantities from the demodulated baseband or composite signal; Occupancy estimation: determination of channel occupancy over time using the documented detection rule, observation window, and revisit strategy; Result association: association of each reported measurand with the relevant processing configuration, averaging interval, calibration state, and metadata.
- Capability Validation & Suppression Gate: In current scope this stage determines screening eligibility or suppression. The formal-decision branch and MCC checks below belong only to the optional future assurance proposal and are inactive in the current project. It is the capability and suppression gate for non-admitted measurands. For the two admitted outputs, the disposition is derived from the validity state assigned by the Admitted-Output Validity Matrix of z1 SpectrumSensingFM0: SCREENING ONLY when that state is VALID or QUALIFIED, and SUPPRESSED when it is INVALID or NOT EVALUABLE. The gate adds no independent criteria for them.

For current screening, the gate shall evaluate, at minimum:

 calibration validity; uncertainty or quality-characterization availability, where applicable; receiver gain-state metadata; measurement-specific validation prerequisites; reference-lock and timing state, where relevant; and all active suppression flags.

Under the optional future assurance proposal, the gate shall additionally evaluate capability class and MCC validity, when applicable.

Each suppression flag shall have a defined producer, set condition, clear condition, scope, and regulatory consequence. The minimum suppression-flag registry is:

- UNSUPPORTED Set when an admitted measurand cannot be reliably produced with the deployed hardware/configuration under its applicable measurement contract. The affected output shall be suppressed from current screening release. Under the optional future assurance proposal, the same condition also excludes the record from formal compliance decision processing and array-level formal fusion. The flag may be cleared for subsequent measurements only after the applicable measurement capability has been revalidated.
- GAIN STATE MISSING Set when the receiver gain state required to establish the measurement gain state is absent, unknown, or not traceable to the acquisition record. The flag shall suppress affected amplitude-dependent measurands from current screening release and, under the optional future assurance proposal, from formal compliance use. It shall be cleared only for a measurement record acquired with valid gain-state metadata or otherwise recovered under a controlled procedure that demonstrates equivalent traceability.
- HARMONIC UNVERIFIED Set when harmonic, image, intermodulation, or related receivergenerated-response validation is required by the applicable MQR entry, regulatory profile, or controlled site-validation procedure but has not been demonstrated as current and valid. The flag shall apply only to the measurands and operating conditions for which that validation is a mandatory prerequisite. It shall be cleared only after the required validation has been successfully completed and the supporting record has been associated with the affected hardware/configuration state.

The gate shall produce exactly one processing disposition:

- FORMAL DECISION ELIGIBLE Optional future state only; unavailable in current scope even if the proposed eligibility conditions are satisfied.
- SCREENING ONLY The record remains technically useful for screening, alerting, diagnosis, or corroboration but is not eligible for a formal compliance determination.
- SUPPRESSED One or more conditions make release or regulatory use of the measurand invalid under the applicable capability or measurement contract.

The processing disposition and all active flags shall be stored with the measurement record and shall be consumed by both the Decision Logic stage and the Array-Level Coordination stage. A later correction to system state shall not silently change the recorded disposition of an earlier measurement; any re-evaluation shall be explicitly versioned and traceable.

- Decision Logic & Alerting: The estimated measurands are compared against applicable regulatory limits, license conditions, or monitoring rules. When threshold exceedances or anomalous conditions are detected, the system generates alerts and records the supporting decision context.

The decision layer shall distinguish between formal-compliance eligibility and screening/alert eligibility.

No current-project record is eligible for an independent formal compliance decision. Under the optional future assurance proposal only, formal eligibility would additionally require all of the following conditions:

- 1. its recorded capability class is Compliance-Grade;
- 2. when Compliance-Grade status was reached through the Conditional Compliance-Grade qualification path, the associated MCC is current, valid, applicable to the recorded hardware/configuration, and identified in the measurement metadata;
- 3. all calibration and validation records required for that capability state are current;
- 4. the applicable uncertainty evaluation is available;
- 5. the governing regulatory threshold and decision rule are resolvable; and
- 6. no unresolved suppressive flag applies to the measurement record.

A Conditional Compliance-Grade or Screening-Grade record shall not by itself enter the formal compliance-decision path. Such records may enter the screening and alerting path for anomaly detection, operator review, corroboration requests, or deployment of higher-capability instrumentation.

An Unsupported record shall be excluded from formal compliance decision logic, arraylevel formal fusion, and regulatory reporting, and shall carry the UNSUPPORTED state.

The term Supported shall not be used as a capability class. The canonical capability classes are Compliance-Grade, Conditional Compliance-Grade, Screening-Grade, and Unsupported.

Its principal functions are:

 Compliance-rule matching: comparison of each estimated measurand against the applicable thresholds, license requirements, or monitoring criteria; Decision logic execution: application of the adopted decision rules to classify the screening comparison as within limit, outside limit, uncertain, or requiring further review, without establishing formal compliance or non-compliance; Threshold exceedance detection: identification of events in which one or more measurands depart from their permitted range; Anomaly handling: processing of abnormal system or signal conditions that merit operator attention even when a formal violation is not established; Alert generation: creation of notifications, warning flags, or event markers for operator review; Decision-context recording: storage of supporting measurands, timestamps, processing parameters, rule set, and relevant metadata required to justify the alert or compliance decision.

For current screening, the rule evaluation stage shall apply the adopted screening or alert rule associated with the applicable threshold, license condition, or monitoring criterion. Its output shall remain a screening comparison or alert and shall not establish formal compliance or non-compliance.

Only under the optional future formal-decision path shall a measurand be evaluated using the uncertainty-aware decision rule identified by the applicable controlled regulatory profile. If that future-path profile does not uniquely identify an authorized decision rule, no formal compliance conclusion shall be issued and the result shall be classified as UNABLE TO CONCLUDE.

- Reporting & Evidence Archiving: The final stage stores reported results, selected signal products, and decision records in a structured backend for later retrieval, review, and audit.

Its principal functions are:

 Measurement persistence: storage of reported measurands, decision outcomes, and associated metadata in a structured backend; Evidence preservation: retention of selected supporting artifacts, such as PSD estimates, spectrograms, demodulated excerpts, and event-linked channel records; Compliance reporting: generation of summaries, station-level assessment records, and historical trend outputs suitable for operational monitoring and formal review; Alert-log management: archival of alert histories, event markers, severity levels, and operator-facing notifications; Controlled access and retrieval: provision of structured mechanisms for querying, visualizing, and exporting stored results in accordance with the monitoring policy and access-control model.

The uncertainty-aware treatment of formal compliance decisions is specified in the Compliance Decision Logic Contract below.

Uncertainty Budget Contract The detailed formal-decision budget contract below is optional future assurance. Its uncertainty contributors, calibration evidence, coverage information, and re-evaluation triggers remain useful screening/support guidance; current screening does not require an MQR or MCC.

Every measurand entering the formal compliance-decision path shall have an associated measurement uncertainty evaluation appropriate to the reported result and the governing measurement procedure.

The uncertainty record shall identify at minimum:

 measurand and measurement result; relevant uncertainty contributors; standard uncertainty assigned to each contributor; treatment of correlation, where applicable;

 combined standard uncertainty uc; coverage factor k, where expanded uncertainty is used; expanded uncertainty U = kuc, or the alternative uncertainty quantity explicitly required by the governing procedure; coverage interpretation associated with the reported uncertainty; calibration and validation records supporting the uncertainty components; uncertainty-budget revision; and conditions requiring re-evaluation.

The applicable regulatory profile, MQR entry, or controlled measurement procedure shall identify any maximum allowable uncertainty, required coverage convention, and re-evaluation interval applicable to the regulatory decision. A measurement shall not enter the formal compliance-decision path when the required uncertainty evaluation is absent, expired, invalidated by configuration change, or incompatible with the applicable measurement procedure.

Re-evaluation of the uncertainty budget shall also be required when a material change occurs in the receiver chain, calibration state, reference source, processing implementation, measurement procedure, or another contributor capable of changing the uncertainty result.

Compliance Decision Logic Contract Optional future assurance proposal — outside current scope. The certification and formal-decision provisions in this passage are retained as a future design proposal only. Their use of "shall", "mandatory", "normative", or eligibility conditions specifies the proposed framework, not current project obligations. Adoption requires the documented stakeholder-approved scope change stated in the Authoritative Project Boundary; calibration or validation alone does not activate that framework.

Each formal compliance decision shall record at minimum:

 measured value x; applicable reference value or limit T; reported uncertainty quantity U or the uncertainty quantity required by the selected decision rule; applicable regulatory profile and rule identifier; limit type; decision-rule version; and final decision state.

The canonical formal decision states are COMPLIANT, NON COMPLIANT, UNCERTAIN, and UNABLE TO CONCLUDE.

The controlled regulatory profile shall select the decision rule authorized for each measurand. If the criterion, limit, required uncertainty quantity, or decision rule cannot be uniquely resolved, the result shall be UNABLE TO CONCLUDE; no compliance conclusion shall be inferred from an undefined criterion.

The following guard-band rule, identified as GB-01, is available when explicitly selected by the applicable regulatory profile or controlled measurement procedure.

Upper-limit criterion. For a requirement of the form x ≤ T:

$$x + U \leq T \Rightarrow \text{COMPLIANT}, \quad x - U > T \Rightarrow \text{NON\_COMPLIANT},$$

with all remaining cases classified as UNCERTAIN.

Lower-limit criterion. For a requirement of the form x ≥ T:

$$x - U \geq T \Rightarrow \text{COMPLIANT}, \quad x + U < T \Rightarrow \text{NON\_COMPLIANT},$$

with all remaining cases classified as UNCERTAIN.

Two-sided deviation criterion. For a requirement of the form |x − xref| ≤ T:

$$|x - x_{\text{ref}}| + U \leq T \Rightarrow \text{COMPLIANT},$$

$$|x - x_{\text{ref}}| - U > T \Rightarrow \text{NON\_COMPLIANT},$$

with all remaining cases classified as UNCERTAIN.

An UNCERTAIN result shall not be converted to COMPLIANT or NON COMPLIANT solely because the uncertainty interval is considered small. A later formal decision may be issued only after additional valid evidence or a repeated measurement satisfies the selected decision rule.

When another decision rule is required by regulation, licence condition, measurement standard, or approved controlled procedure, that rule shall take precedence over GB-01. The regulatory profile shall identify the rule unambiguously, and the decision record shall retain its identifier and revision.

# 5. Array-Level Coordination for Distributed Regulatory Monitoring

Current array operation provides aggregated screening measurements and technical evidence. All formal regulatory conclusions, formal fusion eligibility, and certification-dependent states in this section belong only to the optional future assurance proposal. Timing, calibration, health, consistency, and evidence controls remain relevant to reliable screening aggregation. In a distributed regulatory monitoring deployment, the sensor array shall be treated as a coordinated measurement system rather than as a collection of independent SDR nodes. Each node may acquire, preprocess, and estimate local measurands independently, but any array-level conclusion shall be formed only after the participating nodes have been brought into a common calibration, timing, reference, and health framework. This layer is necessary to ensure that multi-node conclusions remain technically comparable, metrologically defensible, and auditable under regulatory review.

- Inter-node calibration. Each node shall retain the calibration and verification records applicable to the measurands admitted for joint use. The optional primary, field, and relative calibration hierarchy may be used only when separately adopted; it is not required for current screening. The array shall additionally maintain an inter-node calibration model that quantifies residual differences between nodes for the measurands intended for joint use. This model shall include, at minimum, frequency-reference offset, gain bias, passband-shape deviation, timestamp offset, and any site-dependent correction needed to compare measurements across locations. Inter-node calibration shall be verified periodically using a shared reference signal, a transportable reference source, or a controlled over-the-air reference transmission. Array-level screening aggregation shall use only nodes whose residual mismatch remains within predefined acceptance limits for the relevant measurand.
- Timing alignment. All nodes contributing to common event detection, occupancy estimation, or corroborated compliance decisions shall operate against a common time base traceable to UTC or another approved reference. Timestamp uncertainty, holdover behavior, synchronization-loss state, and timing-validation results shall be recorded in metadata. For array processing, observations shall be aligned to a documented common epoch and window definition, with explicit tolerance on allowable inter-node skew. If the required timing tolerance is exceeded, the affected node may continue local monitoring, but it shall be excluded from time-critical multi-node conclusions until synchronization is restored.
- Common reference distribution. The array shall distribute or derive a common frequency and time reference appropriate to the target measurement class. For carrier-frequency compliance, the use of a disciplined external reference shall be preferred where the node-local oscillator is otherwise insufficiently stable for the required tolerance. The reference architecture shall specify the reference source, distribution method, holdover strategy, fault detection, and the procedure followed when a node loses reference lock. Any measurement obtained during reference loss shall be flagged according to its impact on metrological validity and may be downgraded to screening-only use where required.
- Sensor health coordination. The array management layer shall continuously supervise node health using both hardware and measurement-quality indicators. These shall include SDR connectivity, sample-loss status, gain state, clipping, DC contamination, I/Q residuals, thermal alarms, storage availability, network reachability, calibration validity, synchronization state, and reference-lock state. Health supervision shall classify each node as at least one of the following: operational for screening/support, degraded, or unavailable (formal compliance-use states belong only to the future assurance proposal). Array-level conclusions shall only use nodes whose health state is compatible with the uncertainty and decision rule of the associated measurand.
- Cross-node consistency checks. When multiple nodes observe the same licensed emission or event, the system shall perform cross-node consistency analysis before reporting an aggregated screening observation for personnel review. The consistency checks shall compare jointly used admitted measurands after correcting for known site, antenna,

and propagation differences. At minimum, current screening should evaluate consistency of event time, occupancy declaration, and calibrated received power when jointly used; carrier-frequency, spectral, modulation, or other indicators apply only when their corresponding measurands have been admitted. Persistent disagreement beyond the documented uncertainty or quality limits shall trigger the outcome selected by the documented screening aggregation rule: exclusion of the outlying node, classification of the event as uncertain, or escalation for operator review. Under the optional future assurance proposal, formal fusion shall use the applicable AFP conflict-resolution rule. Cross-node agreement shall strengthen confidence, but disagreement shall never be silently averaged away.

– Contribution of multiple nodes to one regulatory conclusion. Optional future assurance proposal — outside current scope. The certification and formal-decision provisions in this passage are retained as a future design proposal only. Their use of "shall", "mandatory", "normative", or eligibility conditions specifies the proposed framework, not current project obligations. Adoption requires the documented stakeholder-approved scope change stated in the Authoritative Project Boundary; calibration or validation alone does not activate that framework.

In current scope, aggregation and cross-node consistency support personnel review only. The formal AFP eligibility, corroboration count, and formal decision-state mapping below do not authorize a current regulatory determination. Array-level regulatory conclusions shall be produced only under a controlled Array Fusion Profile (AFP). The AFP provides the measurand-specific parameters and deterministic fusion function required by the fusion contract defined here.

For each measurand eligible for array-level fusion, the AFP shall identify at minimum:

 measurand identifier and AFP revision; eligibility requirements for participating nodes; whether the measurand is fusible or shall remain node-local; minimum number of independent eligible nodes Nmin; maximum permitted observation-time separation ∆tmax; required synchronization accuracy; uncertainty-compatibility criterion; inter-node calibration residual-mismatch acceptance limits, or a controlled reference defining those limits; site-, antenna-, propagation-, or geometry-dependent corrections, where required; corroboration rule; deterministic mapping from admissible node-level decision states and consistency outcomes to exactly one array-level fusion state; conflict-resolution rule; and numerical weighting method, if numerical estimate fusion is authorized.

No array-level formal regulatory conclusion shall be issued for a measurand unless a valid AFP entry exists for that measurand. Absence of a valid AFP shall produce the array-level state UNABLE TO CONCLUDE and shall not be interpreted as evidence of compliance or non-compliance.

A node result shall be eligible to contribute to an array-level formal decision only when:

- 1. the local processing disposition is FORMAL DECISION ELIGIBLE;
- 2. the node calibration state is current;
- 3. the node synchronization state satisfies the applicable AFP requirement;
- 4. no unresolved suppressive flag applies;
- 5. the local uncertainty result is valid; and
- 6. all measurand-specific AFP eligibility requirements are satisfied.

Screening-only records may be archived as supporting evidence but shall not contribute to the minimum corroboration count Nmin for a formal array-level compliance determination.

Let N<sup>e</sup> denote the number of eligible nodes remaining after application of the AFP eligibility, temporal-alignment, correction, and uncertainty-compatibility requirements. If N<sup>e</sup> < Nmin, the array shall not issue a formal fused compliance conclusion and shall record INSUFFICIENT CORROBORATION.

If N<sup>e</sup> ≥ Nmin, the array shall apply the deterministic fusion mapping identified by the AFP. The mapping shall return exactly one of the following states: COMPLIANT, NON COMPLIANT, UNCERTAIN, UNABLE TO CONCLUDE, or INSUFFICIENT CORROBORATION. The AFP shall define the treatment of mixed or conflicting node-level states explicitly; conflicting evidence shall not be silently averaged into a definitive compliance conclusion.

Where numerical estimate fusion is authorized, weighting shall be performed only according to the weighting method explicitly identified in the AFP. No implicit weighting based solely on node count, received signal level, or implementation convenience shall be used.

The fused decision record shall preserve the AFP identifier and revision, participating and excluded nodes, exclusion reasons, local decision states, calibration states, synchronization states, uncertainties, applicable corrections, weighting values where applicable, consistency-check result, and final fusion state.

- Array-level traceability and evidence. Every aggregated screening observation, and any future formal fused decision, shall preserve the full chain of evidence linking the array result to the underlying node records. The archived record shall identify the participating nodes, their calibration states, synchronization states, health states, local uncertainties or quality information, aggregation or fusion weights where applicable, consistency-check outcomes, and the aggregation- or fusion-rule version used to form the final result. This ensures that the array result remains auditable and can be reconstructed during technical or legal review.

- Degraded-mode operation. The framework shall explicitly distinguish between full array operation and degraded array operation. Loss of one node, loss of common reference, excessive timing skew, or calibration expiry shall not necessarily halt all monitoring, but it shall automatically restrict which measurement classes remain valid. In degraded mode, the system may continue screening, situational awareness, or evidence collection, while suspending array-level compliance determinations that depend on the missing capability.

## Areas requiring review

### Page 5: table

![Original table from page 5](z0_SpectrumSensingFM0_assets/_sami_review_page_5_1.png)

PDF text layer:

```text
governing
tolerance
applicable
compliance
reference
or
adopted
or
rule
attenuation
or
under
the
thresh
offset
pro
de-
rule,
regulator,
condition.
license.
and
level.
by
reference
field-strength
monitoring
criterion,
deviation
stated
established
policy-specific
rule
definition
criterion
spectral-containment
Occupied-bandwidth
reference
the
the
station
Assigned-frequency
jurisdiction.
license
policy.
the
the
or
for
the
multiplex-power
defined.
by
when
Emission-mask
Compliance
suitable
for
by
coordination
adopted
adopted
service-limit
by
or
or
Occupancy
monitoring
Applicable
Applicable
and
rule
evaluated
regulator
standard
only
specified
is
or
defined
cedure.
the
region
cision
plane
Site-
rule
old;
use
the
by
with
event
event-
sum
sum
Reporting
Windowed
triggered
triggered
interval
estimate
Periodic
Periodic
Periodic
Periodic
Periodic
periodic
Rolling
mary
mary
and
and
only
on
compensation
and
reference
and
on
interference
and
on
accu
cal
re
calibra
flat
config
analy
dynamic
front
spec
de
de
con
calibration,
calibration,
estimation,
depen
depends
depends
factor
linearity,
gain
front-end
on
composite-baseband
calibration,
frequency-reference
correction,
valid
depends
and
frequency-response
the
logic.
available.
validation,
RBW/FFT
chain
depends
calibration.
requires
documented
requires
within
antenna
linearity,
Calibration
and
decision
offset
high;
end-to-end
modulator
noise-floor
Moderate;
Moderate;
drift
ditioning.
threshold
ibration,
span.
uration,
are
control
viation
dency
sponse
plane.
range
High;
High;
High;
High;
when
Very
ness,
racy,
tion
and
and
tral
end
). ∗
sis
a
(
frequency
by
or
defined
front-end
to
followed
and
or
over
windows
refer
re
re
fac
occupied
measurement
peak
prede
measurement
strategy.
method.
relative
calibrated
spectrum.
followed
after
centroid,
antenna
estimation
detection
estimation
energy- ,
or
in
method
the
observation
revisit
integration
carrier.
bandwidth
evaluation
and
demodulation
node
bands
adopted
calibration.
using
over
estimation
from
multiplex-power
recorded
peak,
% β
loss,
defined
feature-based
the
deviation
Estimation
model-based
assigned
Threshold- ,
corrections.
level
offset
Conversion
integration
bandwidth
cable
standard.
the
to
repeated
envelope
Spectral
Spectral
analysis
the
a
Direct
ceived
ceiver
enced
using
fined
PSD
with
FM
tor,
the
on
by
or
or
or
V/m µ
adopted
metric
Units
V
MPX
other
dBm
dBm
kHz,
dBr,
µ
kHz
dBc
dB
dB
Hz
%
of
a
a
frequency
defined
frequency-response
the
band
mean
in
out-of-band
relative
level
receiver
where
multiplex-related
derived
is
esti
gain
in
re
percent
fre
de
inter
factor.
to
over
channel
frequency
location,
signal.
calibrated
or
according
measured
at
rule.
station.
instantaneous
after
observation
reference
integrated
the
frequency
baseband
plane
and,
antenna
either
strength
a
specified
calibrated
quantity
detection
center
composite
the
at
B
between
or
antenna
FM
deviation
assigned
bandwidth
reference
occupied
reported
measured
which
adjacent-channel
the
level
in-band
power.
plane.
and
total
channel
the
the
monitored
FM
field
a
a
documented
from
Definition
modulation
monitoring
the
and
chain
of
modulated
correction.
containing
during
Maximum
of
Difference
the
the
Emission
reference
required,
emission
Fraction
the
declared
Electric
receiver
regions,
quency
the
Width
mated
stated
Power
of
at
ferred
state
ceive
from
and
age
the
val
to
or
Symbol
∆ f max ,
( ) P B rx
P MPX
L OOB
,
B occ
L adj
∆ f c
T
E
O
deviation
fre
re
band
/
multiplex
indica
occu
time
strength
level
power
Measurand
error
out-of-band
over
Calibrated
Adjacent
Occupied
emission
Channel
channel
Carrier
quency
related
ceived
pancy
width
Field
Peak
tor
/
```
