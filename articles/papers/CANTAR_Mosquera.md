---
source: /home/javastral-gcpds/Downloads/design-SDR-2021-current/2508.18020v2.pdf
sami_version: 0.3.8
---
# BLADE ANTENNA-SDR SYSTEM PROTOTYPE FOR THE CANTAR GLOBAL 21-CM EXPERIMENT: SIMULATIONS, MEASUREMENTS, AND IN-SITU RESULTS

Felipe P. Mosquera1,4, Julian Rodriguez-Ferreira<sup>1</sup> , Efr´en Acevedo<sup>1</sup> , Oscar Restrepo2,4, David Gonz´alez<sup>1</sup> , & Germ´an Chaparro3,4

# RESUMEN

Presentamos el dise˜no y pruebas de un prototipo de radiotelescopio de baja frecuencia para el experimento CANTAR (Colombian Antarctic Telescope for 21-cm Absorption during Reionization). El sistema opera entre 100–200 MHz, y combina una antena blade dipolo, inspirada en el dise˜no de EDGES-HB, con un receptor basado en radio definido por software (SDR). Reportamos simulaciones de impedancia y cromaticidad del haz de la antena, junto con pruebas de desempe˜no de varios SDRs (Limenet Mini, Ettus E310, USRP2920). Un amplificador de bajo ruido de dos etapas reduce la temperatura del sistema, permitiendo observaciones sensibles a la emisi´on de primer plano. Estimaciones radiom´etricas indican que es posible alcanzar sensibilidad sub-mK con 1000 h de integraci´on. Este prototipo es parte de la infraestructura emergente en Colombia para cosmolog´ıa de 21 cm, con campa˜nas planeadas en sitios de bajo RFI en los Andes Colombianos y la Ant´artida.

# ABSTRACT

We present the design and initial testing of a low-frequency radio telescope prototype developed for the CANTAR (Colombian Antarctic Telescope for 21-cm Absorption during Reionization) experiment. Operating from 100 to 200 MHz, the system integrates a blade dipole antenna inspired by the EDGES high-band design with a software-defined radio (SDR) receiver. We report simulations of antenna impedance and beam chromaticity, along with SDR performance tests (Limenet Mini, Ettus E310, USRP2920). A dual-stage low-noise amplifier reduces system temperature, enabling foreground-sensitive observations. Radiometric estimates suggest sub-mK sensitivity is achievable with 1000 h of integration. This prototype forms part of Colombia's emerging infrastructure for 21-cm cosmology, with deployments planned in low-RFI sites in the Colombian Andes and Antarctica.

Key Words: cosmology: observations — dark ages, reionization, first stars — instrumentation: detectors — instrumentation: miscellaneous — radio continuum: general — site testing

# 1. INTRODUCTION

The redshifted 21-cm line of neutral hydrogen provides a unique observational window into the thermal and ionization history of the early universe. In particular, measurements of the global (sky-averaged) 21-cm signal can probe the Cosmic Dawn and the Epoch of Reionization (EoR) (Barkana & Loeb 2005; Furlanetto et al. 2006; Mozdzen et al. 2016). During this period, the first luminous sources coupled the hydrogen spin temperature to the kinetic temperature of the gas via the Wouthuysen-Field effect, producing an absorption signature

<sup>1</sup>Escuela de Ingenier´ıas El´ectrica, Electr´onica y Telecomunicaciones. Universidad Industrial de Santander,Universidad Industrial de Santander, Bucaramanga, Colombia.

<sup>2</sup>Universidad ECCI, Bogot´a, Colombia.

<sup>3</sup>Grupo de F´ısica y Astrof´ısica Computacional, FACOM, Universidad de Antioquia, Medell´ın, Colombia.

<sup>4</sup>Fundaci´on para el Desarrollo de la Radioastronom´ıa y Tecnolog´ıas Aplicadas - FUDARTA, Bogot´a, Colombia.

in the 21-cm line against the cosmic microwave background (CMB) (Costa et al. 2018). The frequency range corresponding to this evolution lies between approximately 40 and 200 MHz for redshifts 6 ≤ z ≤ 30 (Bharadwaj & Ali 2004), with an amplitude of ∼100–200 mK and width of ∼10 MHz, depending on the astrophysical heating history.

This signal is embedded in a sky dominated by bright galactic synchrotron emission and extragalactic foregrounds that are several orders of magnitude stronger (∼ 10<sup>3</sup> −10<sup>4</sup> K). Its detection demands tight control over instrumental systematics, including beam chromaticity, impedance mismatches, and thermal gain variations (Bowman et al. 2009; Bernardi et al. 2016; Monsalve et al. 2017; Cheng et al. 2018; Restrepo et al. 2023). The controversial EDGES detection of an absorption feature at 78 MHz (Bowman et al. 2018), with an amplitude exceeding theoretical expectations, has renewed interest in independent validation and motivated a new generation of experiments (Monsalve et al. 2024).

Most global 21-cm efforts use single-element radiometers with fixed analog backends. These include EDGES, SARAS (Singh et al. 2018), PRIZM (Philip et al. 2019), REACH (de Lera Acedo et al. 2022), BIGHORNS (Sokolowski et al. 2015). Though differing in calibration approach, antenna type, and beam chromaticity control, they share the goal of suppressing spectral structure in the instrument response. Interferometric arrays such as HERA (DeBoer et al. 2017), LEDA (Price et al. 2018), and LOFAR (Ghara et al. 2025) pursue complementary spatially resolved 21-cm measurements.

In this context, we present the design and initial testing of a modular, low-frequency radio telescope prototype developed at the Universidad Industrial de Santander (UIS). The system combines a blade dipole antenna, modeled after the EDGES high-band design, with a reconfigurable software-defined radio (SDR)–based receiver chain.

Unlike purpose-built analog backends, SDRs provide flexibility and rapid prototyping capabilities in radio science applications, but raise concerns about spectral fidelity due to ADC resolution, phase noise, clock instability, and internal filtering (Feng et al. 2021; Ragoomundun & Beeharry 2019; Keller et al. 2015). One aim of this work is to quantify these limitations and assess whether SDRs can serve as viable alternatives for radiometer-based 21-cm cosmology when combined with analog filtering and appropriate calibration strategies.

We also present electromagnetic simulations of the antenna, including S<sup>11</sup> and beam chromaticity analysis, as well as in situ measurements of gain, sensitivity, and linearity for different SDR devices. We evaluate the dynamic range and noise temperature of the system under different preamplifier configurations and explore its response to controlled input signals. Although this prototype does not yet attempt sky signal extraction, it establishes a path toward future foreground characterization and calibration campaigns.

This prototype is the first instrument developed under the CANTAR initiative (Colombian Antarctic Telescope for 21-cm Absorption during Reionization), a long-term effort to design, test, and deploy low-frequency radiometers for global signal studies in low-RFI environments. CANTAR combines electromagnetic modeling and optimization with the development of novel analog and digital systems. It also features a robust Bayesian signal extraction and validation pipeline, along with comprehensive site testing. Future deployments are planned for high-altitude locations in the Colombian Andes, as well as in Antarctica as part of the Programa Radioastron´omico Ant´artico Colombiano (PRAC).

This paper is structured as follows. Section 2 describes the system architecture, including the antenna design, SDR receiver configuration, and measurement setup. Section 3 presents the results from electromagnetic simulations, SDR performance tests, and in-situ measurements. In Section 4, we discuss the comparison between simulations and measurements, and assess the prototype's performance relative to other 21-cm experiments. Section 5 outlines future work and Section 6 summarizes our main findings and conclusions.

#### 2. METHODS

#### 2.1. System Requirements

The design of the prototype system presented here is guided by constraints common to global 21-cm signal experiments like suppressing spectral structure in the system response and achieving wideband impedance matching. While the antenna does not require high spatial resolution, it must provide maximum gain at zenith and maintain a return loss better than 10 dB, gain between 10-30 dB, and a noise figure below 4 dB (Restrepo et al. 2023). Table 1 summarizes the relevant characteristics of comparable global signal experiments.

At frequencies below 100 MHz, ionospheric refraction and absorption add further spectral complexity. These effects are not directly addressed in this study, but must be accounted for in future long-duration deployments (Mora et al., in prep).

### 2.2. Role of SDR Technology

Software-defined radios (SDRs) provide a reconfigurable, low-cost backend with tunable sampling rates, bandwidths, and gain. Despite their widespread use in RFI monitoring and radiometry (Keller et al. 2015; Vacaliuc et al. 2011), SDRs remain underused in global 21-cm experiments due to their limited dynamic range, internal filtering stages, and susceptibility to quantization and clock drift artifacts.

In this work, we evaluate two commercially available SDRs—the LimeNet Mini and Ettus E310—under conditions relevant for low-frequency radiometry. Both support open-source tools (GNU Radio, UHD) and are capable of tuning across the 100–200 MHz range. We assess the suitability of each device through controlled signal injection, focusing on gain linearity, spectral flatness, and noise floor stability.

#### 2.3. Radiotelescope System Description

Our prototype follows a modular design that combines a broadband blade dipole antenna, a flexible analog front end, and an SDR-based digital receiver. While the antenna and ground plane geometry are inspired by the EDGES high-band system, our implementation introduces SDR-based signal processing and open-source data acquisition, allowing rapid reconfiguration and field deployment.

The system comprises three main subsystems: (1) a blade antenna mounted over a wire-mesh ground plane; (2) an analog front end including a balun and cascaded LNAs; and (3) a digital backend based on commercial SDRs, with acquisition scripts tailored for the platform in use. A system diagram is shown in Figure 1.

Fig. 1. Subsystems of the radiotelescope to be validated.

### 2.3.1. Antenna and Ground Plane

The antenna is a single-polarization blade dipole, constructed from two aluminum plates mounted above a reflective ground plane. Its geometry is based on the high-band design used in the EDGES experiment, optimized for the 100–200 MHz frequency range following the Particle Swarm Optimization (PSO) scheme in (Restrepo et al. 2023). The dipole elements measure 62.5×48.1 cm and are positioned 52 cm above the ground, supported by a polystyrene structure chosen for its low dielectric constant and ease of fabrication (see Figure 2).

TABLE 1 COMPARISON BETWEEN 21-CM COSMOLOGY EXPERIMENTS

| System   | Frequency                                               |
|----------|---------------------------------------------------------|
| range    | (MHz)                                                   |
|          | Use of                                                  |
|          | Calibration scheme                                      |
| SARAS2   | 40-200 spheric monopole no coupled noise source         |
| EDGES    | 100-200                                                 |
|          | blade yes antenna and noise source                      |
| BIGHORNS | 70-200 cone log-spiral yes antenna and reference source |
| SCI-HI   | 40-130 hibiscus yes                                     |
|          | antenna, 50 and 100 Ohms                                |
|          | loads and short terminal                                |
| LEDA     | 40-85                                                   |
|          | antenna and noise                                       |
|          | source commutation combined                             |
|          | with cross-correlation                                  |
|          | of other antennas                                       |
| MIST     | 40-125 blade dipole yes reference source calibration    |
|          | and soil calibration                                    |

Fig. 2. 100-200 MHz blade antenna. Schematic of the antenna (left), blade antenna in-situ at P´aramo de Berl´ın (right).

The ground plane consists of a central 1.3×1 m aluminum sheet, extended using wire mesh panels to a final area of 5×5 m. While initial simulations used only the solid plate, all measurements were performed with the full extended plane, minimizing edge diffraction and reducing ground reflection systematics. Although this ground configuration is relatively modest compared to those used in experiments targeting precision spectral calibration, it represents a practical compromise for a prototyping phase.

A Roberts (or Collins) balun (Rogers 2012) connects the balanced dipole to the unbalanced coaxial transmission line. This balun consists of two copper tubes and a sliding tuning plate, which allows for mechanical adjustment of the electrical length and impedance match. By varying the tuner height, the resonant frequency and bandwidth of the antenna can be shifted. A metal enclosure was added to suppress common-mode currents along the feed structure. The output port is a standard SMA connector located at the balun base.

# 2.3.2. Receiver Architecture and SDR Integration

The receiver chain is built around commercially available SDR hardware. The primary units evaluated in this study were the LimeNet Mini, Ettus E310, and USRP 2920. These were selected for their support of GNU Radio integration, their capacity to digitize signals within the 100–200 MHz band, and their configurability in terms of gain, bandwidth, and sampling parameters. Each SDR was tested under controlled signal injection to characterize its linearity, sensitivity, and spectral response.

The analog front end includes one or two stages of low-noise amplification, depending on configuration, with optional filtering. Tests were performed using commercially available Mini-Circuits LNAs (ZX60-P103LN+) and bias tees. Additional filtering stages are being developed to reduce out-of-band RFI and suppress system gain variation near the band edges. Different gain settings were explored to assess the interplay between amplifier noise temperature, SDR quantization effects, and system linearity.

## 2.4. Signal Processing and Software Architecture

The digital processing pipeline was implemented using GNU Radio. A base flowgraph was constructed with SDR source blocks, configurable gain and bandwidth parameters, and a file sink for raw data output. Each acquisition consists of a set of overlapping frequency windows, each spanning 16 MHz, stitched together to cover the full 100–212 MHz band. The overlap between adjacent windows allows for the detection and removal of edge artifacts due to digital filtering.

Python scripts were written to parse the raw binary output, assign frequencies, and construct power spectra for each band segment. The software supports flexible gain averaging and FFT configurations. Optional real-time smoothing using Savitzky–Golay filters was implemented as a testbed for future RFI rejection and dynamic compression strategies. Although the data processing was performed offline for the results presented here, the pipeline supports near-real-time visualization, useful for system monitoring and on-site deployment.

Preliminary data are stored in structured directories organized by acquisition date and SDR type. The system is compatible with both Linux-based embedded platforms (as in the case of the Ettus E310 and LimeNet Mini) and external laptops interfaced via USB or Ethernet. All acquisition routines were designed to be portable and easily adapted to other SDR models or front-end configurations<sup>5</sup> .

Two software packages were built, one for use with the Limenet mini (lime eor) and the other for the Ettus E310 (etus eor). Each main folder contains the same file structure but is configured for each SDR. Taking the Ettus folder as an example, it contains three files with .py extension and two folders, "data" and "graphics".

The data acquisition and processing workflow relies on a set of Python scripts developed around GNU Radio's flowgraph outputs. Figure 3 shows a diagram of the implemented software architecture. Three main scripts structure the pipeline:

- python graficas 2.py is the auto-generated script produced by GNU Radio based on the implemented flowgraph. It defines the SDR configuration, sampling parameters, and data sinks for binary output.
- dataGNU.py processes the binary output produced by the SDR. It extracts the center frequency (typically 108 MHz) and defines the sampling rate (16 MS/s), resulting in a 16 MHz display bandwidth with an FFT size of 6144. The script parses the raw .bin file using numpy, reshapes the data into power spectra, and generates frequency-calibrated plots. Frequency axes, power scaling, and display parameters are set programmatically, enabling batch visualization of spectral segments.
- tomaDatosRFI.py automates the full-band acquisition by iterating over six center frequencies to cover the 100–212 MHz range in overlapping 16 MHz windows. For each window, the script generates spectrum plots and stores them in timestamped subdirectories. It also creates a .txt file with the raw numerical data for post-processing. At the end of each run, the center frequency is reset to 108 MHz for consistency. A companion script, multiplesTomasRFI.py, allows for repeated acquisitions over configurable time intervals for monitoring RFI variability.

<sup>5</sup>The algorithms were developed by Ronal Sebastian Buitrago Parra, Yeison Andr´es Quiroga Malambo, Brayan Nicolas Suarez Mongui and Felipe P. Mosquera.

![](2508.18020v2_assets/_page_5_Diagram_2.jpeg)

Fig. 3. Software architecture using GNU Radio.

# 2.5. Antenna simulations

We performed electromagnetic simulations of the antenna using Ansys HFSS to characterize its reflection coefficient (S11) and beam chromaticity across the 100–200 MHz band. The model geometry matched the constructed blade dipole described in the previous section, including the feed gap, plate dimensions, and elevation above the ground plane. Chromaticity was evaluated in the principal planes ϕ = 0◦ and ϕ = 90◦ , consistent with the expected sky coverage.

To reduce computational complexity, the simulated ground plane was limited to the central 1.3 m × 1.0 m aluminum sheet, excluding the full 5 m × 5 m wire mesh used in the physical system. This simplification may introduce minor discrepancies in the low-frequency edge of the band, where the extent of the ground plane has greater impact on impedance and beam structure.

The simulations were used to guide balun tuner optimization and to establish baseline expectations for matching and spectral smoothness, informing both mechanical construction and post-fabrication calibration strategies.

## 3. RESULTS

This section presents the system-level performance metrics derived from the simulated and measured components, including antenna S-parameters, chromaticity, effective antenna area, source brightness temperature, and total system noise temperature under various preamplifier configurations. We also present the experimental validation of the antenna and receiver subsystems, including in-situ measurements of the antenna impedance response, laboratory tests of SDR performance, and gain characterization of the low-noise amplifiers (LNAs). Finally we evaluate the response of the SDR receivers in terms of linearity and noise levels.

# 3.1. S<sup>11</sup> Response

The reflection coefficient S<sup>11</sup> was simulated for five different balun tuner heights, varying the effective electrical length of the antenna feed. These heights, ranging from 7.5 to 42.5 cm above the balun base, were selected to explore tuning effects across the 100–200 MHz band (see Table 2). The frequency range where S<sup>11</sup> < −10 dB was taken as the operational bandwidth in each case. Figure 4 illustrates the behavior of the blade antenna iterating between different heights of the balun tuner.

The results show that lower balun heights favor a flatter response near 100 MHz, while higher heights shift the resonance toward the upper band edge. The widest matched bandwidth was obtained at 32.5 cm, with S<sup>11</sup> < −10 dB across 100–170 MHz. Peak reflection minima reached values below −25 dB in several configurations, indicating good impedance match in those regions. These trends informed the selection of tuner heights during measurements (see Section 5).

![](2508.18020v2_assets/_page_6_Figure_4.jpeg)

Fig. 4. S<sup>11</sup> simulations for the blade antenna considering 5 balun heights.

TABLE 2 BLADE ANTENNA S<sup>11</sup> PARAMETER SIMULATION RESULTS.

| Quantity                       | 7.5cm  | 12.5cm | 22.5cm | 32.5cm | 45.5cm |
|--------------------------------|--------|--------|--------|--------|--------|
| Minimum frequency @-10dB (MHz) | 100    | 100    | 100    | 100    | 145    |
| Maximum frequency @-10dB (MHz) | 147    | 150    | 157    | 170    | 200    |
| Bandwidth (BW) (MHz)           | 447    | 50     | 57     | 70     | 55     |
| Minimum gain (dB)              | -16.85 | -17.98 | -21.25 | -28.54 | -27.24 |
| Frequency @ min. gain (MHz)    | 122    | 123    | 130    | 139    | 169    |

### 3.2. Beam Chromaticity

To assess beam chromaticity, far-field gain patterns were simulated as a function of frequency at a fixed balun height of 22.5 cm. Cuts at ϕ = 0◦ and ϕ = 90◦ were extracted over the 100–200 MHz range. Results of the chromaticity simulations for the blade antenna (with balun) are presented in Figure 5. The chromatic response was characterized by tracking the gain variation at each elevation angle as a function of frequency and calculating the differential gain relative to a fixed reference frequency.

In both planes, the antenna exhibits reduced chromatic variation at zenith and increased variation near the horizon, as expected. For ϕ = 0◦ , the gain variation below 20◦ elevation exceeds 3 dB over the band, while at higher elevations it remains relatively flat. For ϕ = 90◦ , the behavior is broadly similar, with the smoothest region occurring between 60◦ and zenith. These results are consistent with expectations for a blade dipole and suggest that the antenna is sufficiently stable for beam modeling and calibration, especially if zenith-pointing observations are prioritized (Restrepo et al. 2023).

![](2508.18020v2_assets/_page_7_Figure_2.jpeg)

Fig. 5. Blade antenna chromaticity simulation for a balun height @ 22.5 cm. Gain change for the ϕ = 0◦ (left) and ϕ = 90◦ (right) planes.

Table 3 summarizes the simulated bandwidth and reflection minima for each balun tuner height. While the simulations neglect ground screen extensions and lossy soil effects, they provide a useful reference for interpreting the measured response and guiding balun adjustments during field deployment.

TABLE 3 SIMULATED S<sup>11</sup> PARAMETERS FOR DIFFERENT BALUN HEIGHTS.

| Parameter Min freq. @ S 11 < − 10 dB Max freq. @ S 11 < − 10 dB | 7.5 cm (MHz) 100 (MHz) 147 | 12.5 cm 100 150 | 22.5 cm 100 157 | 32.5 cm 100 170 | 42.5 cm 145 200 |
|-----------------------------------------------------------------|----------------------------|-----------------|-----------------|-----------------|-----------------|
| Bandwidth (MHz)                                                 | 47                         | 50              | 57              | 70              | 55              |
| Min S 11 (dB)                                                   | − 16 85                    | − 17 98         | − 21 25         | − 28 54         | − 27 24         |
| Freq. @ Min S 11 (MHz)                                          | 122                        | 123             | 130             | 139             | 169             |

#### 3.3. System Characterization Measurements

We conducted system characterization measurements with the goal of quantifying system behavior across the 100–200 MHz band and identifying configurations that minimize instrumental contributions to the overall system temperature.

#### 3.3.1. Antenna Reflection Measurements

The antenna reflection coefficient S<sup>11</sup> was measured on-site at the P´aramo de Berl´ın using a Keysight Field-Fox N9914A vector network analyzer (VNA) operating from 30 kHz to 6.5 GHz. As in the simulations, five balun tuner heights were tested to evaluate the impact of electrical length on the impedance match. Figure 2 shows the antenna design.

Figure 6 shows the measured S<sup>11</sup> curves for the different balun heights. The results are summarized in Table 4, which includes the matched frequency range (S<sup>11</sup> < −10 dB), total bandwidth, minimum reflection, and the frequency of minimum return loss.

The measured bandwidths and reflection minima show good agreement with the HFSS simulations, with minor shifts attributable to real ground conditions and the extended mesh ground plane not included in the simulation model. The deepest match was achieved at 32.5 cm, consistent with simulation predictions.

![](2508.18020v2_assets/_page_8_Figure_2.jpeg)

Fig. 6. S<sup>11</sup> VNA measurements considering different balun tuner heights.

TABLE 4 MEASURED S<sup>11</sup> PARAMETERS FOR DIFFERENT BALUN TUNER HEIGHTS.

| Parameter Min freq. @ S 11 < − 10 dB Max freq. @ S 11 < − 10 dB | 7.5 cm (MHz) 112 (MHz) 145 | 12.5 cm 112 149 | 22.5 cm 111 158 | 32.5 cm 111 166 | 45.5 cm 117 179 |
|-----------------------------------------------------------------|----------------------------|-----------------|-----------------|-----------------|-----------------|
| Bandwidth (MHz)                                                 | 33                         | 37              | 47              | 55              | 62              |
| Min S 11 (dB)                                                   | − 15 81                    | − 16 50         | − 19 72         | − 41 91         | − 28 45         |
| Freq. @ Min S 11 (MHz)                                          | 126                        | 124             | 124             | 126             | 161             |

## 3.3.2. SDR Linearity and Sensitivity

To evaluate the dynamic range and sensitivity of the SDR receivers, we performed controlled signal injection tests using a calibrated RF signal generator (Marconi 2023A, maximum additional uncertainty in standard configuration: 0.5 dB) and a spectrum analyzer (R&S ZVL6) (level measurement uncertainty: <0.5 dB). Figure 7 shows the SDR measurement setup. Three SDRs were tested: LimeNet Mini, Ettus E310, and USRP 2920. Two measurement sets were conducted: one probing linearity across frequency at fixed input power, and another probing sensitivity at fixed frequency with varying input level.

![](2508.18020v2_assets/_page_8_Diagram_8.jpeg)

Fig. 7. Setup for SDR measurements.

For the linearity test, a −30 dBm tone was swept from 100 to 200 MHz in 1 MHz steps. The SDRs were configured with zero gain to reflect default field operation. All devices exhibited monotonic response across the band, though with different overall gain scaling. The Ettus E310 showed the most stable and consistent output, while the LimeNet Mini exhibited higher variability and a significantly elevated noise floor.

For sensitivity, a 150 MHz tone was injected at power levels from −30 to −130 dBm. Each SDR was tested across gain settings from 0 to 60 dB. The LimeNet Mini showed detection thresholds around −60 dBm at 0 dB gain, improving to about −90 dBm at 30 dB. The E310 demonstrated lower detection thresholds across the board, reliably detecting signals as low as −110 dBm at moderate gain settings. The USRP 2920 offered the best raw sensitivity but showed compression artifacts at high gain. Figures 8, 9 show the results of these measurements.

![](2508.18020v2_assets/_page_9_Figure_4.jpeg)

Fig. 8. SDRs linearity response. Limenet mini, Ettus E310 and USRP2920 linearity response @ gain=0, injecting -30 dBm and varying the frequency between 100 and 200 MHz.

These results indicate that while all three SDRs are suitable for exploratory measurements, careful gain calibration and noise floor characterization are essential, especially when seeking stability at millikelvin scales.

## 3.3.3. LNA Gain Characterization

The analog front-end amplification chain employs Mini-Circuits ZX60-P103LN+ LNAs. To quantify gain and spectral flatness, we measured the forward transmission parameter (S21) of both single and cascaded LNA configurations using the FieldFox VNA. Figure 10 shows the LNA response (level measurement uncertainty: <0.5 dB).

A single amplifier exhibited flat gain of approximately 24.5 dB from 50 to 100 MHz, decreasing gradually to 23.0 dB at 200 MHz. The cascaded pair delivered a combined gain of 49.5 dB at 100 MHz, tapering to about 47.6 dB at 200 MHz. This decline reflects the specified performance and is consistent with the manufacturer's datasheet.

The measurements confirm that the amplifier stages introduce minimal spectral structure over the band of interest and are suitable for use with moderate gain SDRs. Nonetheless, future configurations will incorporate bandpass filters to suppress out-of-band noise and mitigate gain compression near strong RFI sources.

### 3.4. Antenna performance metrics

## 3.4.1. Effective Area and Source Temperature

The antenna gain was estimated from HFSS simulations to be approximately 7 dBi at zenith near 150 MHz, corresponding to a linear gain of G = 5.01. The effective area A<sup>e</sup> at this frequency is then given by

![](2508.18020v2_assets/_page_10_Figure_2.jpeg)

Fig. 9. SDRs sensitivity response. Limenet mini (top-left), Ettus E310 (top-right) and USRP2920 (bottom) sensitivity response @ SDR gain = 0, injecting 150 MHz and varying the RF level between −30 and −120 dBm.

$$A_e = \frac{\lambda^2 G}{4\pi} = \frac{(2 \text{ m})^2 \cdot 5.01}{4\pi} \approx 1.59 \text{ m}^2, \quad (1)$$

where λ = c/ν is the wavelength at 150 MHz.

To estimate the system response to a strong known radio source, we consider the quiet Sun, which has a flux density of 1.24 × 10<sup>6</sup> Jy at 150 MHz. The corresponding antenna temperature is

$$T_{\text{src}} = \frac{A_e}{2k} \cdot S = \frac{1.59}{2k} \cdot 1.24 \times 10^{-20} \text{ W m}^{-2} \text{ Hz}^{-1} \approx 716 \text{ K}. \quad (2)$$

This value provides a consistency check for radiometric calibration and detection threshold estimates.

# 3.4.2. System Temperature Estimates

We estimate the total system temperature Tsys under three scenarios: (1) without a preamplifier, (2) using the current preamplifier (two cascaded ZX60-P103LN+ amplifiers), and (3) a proposed preamplifier chain including filtering stages. The Friis equation was used to compute the equivalent noise temperature of the system, incorporating cable losses, amplifier gains, and manufacturer-specified noise figures.

In all cases, the antenna temperature was assumed to be Tant = 300 K, based on ITU-R P.372-7 and accounting for both galactic noise and moderate terrestrial RFI contributions at 200 MHz.

![](2508.18020v2_assets/_page_11_Figure_2.jpeg)

Fig. 10. Pre-amplifiers LNA S<sup>21</sup> response. S<sup>21</sup> response of the current pre-amplifier LNA ZX60-P103LN+, testing one LNA (top) and testing two-serial LNAs (bottom).

#### 3.4.3. System Behavior without Preamplifier

Without any preamplification, the signal is passed through 30 m of LMR400 coaxial cable (∼1.5 dB loss) to the SDR receiver. Figure 11 illustrates a conceptual diagram of the subsystems to calculate the overall temperature of the system. In this case, no pre-amplifier was considered. To determine the system temperature without a pre-amplifier, we considered the contributions of both the cable and the receiver. The 100-foot LMR400 cable exhibited a gain of -1.5 dB (linear gain of 0.993), a noise figure of 1.5 dB, and a temperature of 119.36 K. The Ettus E310 receiver had a noise figure of 8 dB and a temperature of 1539.776 K. For an Ettus E310 receiver with an 8 dB noise figure, the total system temperature is:

| $T_{\text{sys}} = T_{\text{ant}} + T_{\text{rx}} \approx 300 \text{ K} + 1370 \text{ K} = 1670 \text{ K},$ | (3) |
|------------------------------------------------------------------------------------------------------------|-----|
|------------------------------------------------------------------------------------------------------------|-----|

indicating that cable attenuation and receiver noise dominate in this configuration.

![](2508.18020v2_assets/_page_11_Diagram_8.jpeg)

![](2508.18020v2_assets/_page_11_Picture_9.jpeg)

Fig. 11. Front-end block diagram (without pre-amplifier).

Table 5 presents the results of the calculations for the system, considering that TREF is the temperature of the receiver (all stages except the antenna), TANT is the temperature of the antenna, TSY S is the temperature of the system, NF the noise figure, and F is the noise factor.

#### 3.4.4. System Behavior With Current Preamplifier

The existing analog front end includes two cascaded ZX60-P103LN+ amplifiers (each with 23 dB gain and 1.2 dB NF), along with bias tees and short interconnects. Figure 12 presents a schematic of the current preamplifier stages and Table 6 illustrates the following parameters: component model, gain (linear and in dB), noise figure (dB), and temperature (K). Accounting for cable loss and gain distribution, the estimated system temperature reduces significantly:

| $T_{\text{sys}} \approx 300 \text{ K} + 153 \text{ K} = 453 \text{ K},$ | (4) |
|-------------------------------------------------------------------------|-----|
|-------------------------------------------------------------------------|-----|

with an equivalent noise figure of approximately 4.1 dB.

Table 7 presents the results for the current pre-amplifier in terms of the TRX, TANT , TSY S, NF, and F.

TABLE 5 SYSTEM TEMPERATURE AND NOISE FIGURE RESULTS (WITHOUT PRE-AMPLIFIER)

| Parameter          |      | Value         |     |
|--------------------|------|---------------|-----|
| Antenna Effective  | area | 1.5947        | m 2 |
| Source temperature |      | (Sun) 716.459 | K   |
| T                  | RX   | 1669.99       | K   |
| T                  | ANT  | 300           | K   |
| T                  | SYS  | 1969.99       | K   |
| NF                 |      | 8.917         | dB  |
|                    | F    | 7.79          |     |

Fig. 12. Front-end block diagram (current pre-amplifier).

# 3.4.5. System Behavior With Proposed Filtered Preamplifier

The proposed configuration adds high- and low-pass filters to suppress out-of-band power and improve gain flatness. Two ZX60-33LNR-S+ amplifiers, each with 24.7 dB gain and 1.1 dB NF, are combined with Mini-Circuits SHP-20+ and SLP-250+ filters. These filters restrict the frequencies adjacent to those of interest (between 100 and 200 MHz) (see Figure 13). This architecture is based on the pre-amplification stage used in the MIST and MINI-MIST projects (Restrepo et al. 2020). The resulting system temperature is further reduced:

| $T_{\text{sys}} \approx 300 \text{ K} + 143 \text{ K} = 443 \text{ K},$ | (5) |
|-------------------------------------------------------------------------|-----|
|-------------------------------------------------------------------------|-----|

with an overall noise figure of 4.0 dB. This improvement is modest in absolute terms, but important for achieving higher dynamic range and minimizing foreground leakage in the final power spectrum. The values obtained for the system temperature estimation parameters are presented in Table 8. Table 7 shows the results of the calculations of the system temperature using a pre-amplifier.

![](2508.18020v2_assets/_page_12_Diagram_9.jpeg)

![](2508.18020v2_assets/_page_12_Picture_10.jpeg)

Fig. 13. Front-end block diagram (proposed pre-amplifier).

### 3.5. SDR Sensitivity and Linearity Comparison

Three SDR receivers were evaluated using signal injection tests: the LimeNet Mini, Ettus E310, and USRP 2920. Each device showed distinct noise floors and gain characteristics, largely due to differences in ADC architecture and internal filtering. Figure 14 shows the response of each device to a fixed 150MHz tone at varying RF input levels, measured at receiver gain settings of 0dB and 30 dB.

The Ettus E310 exhibited the lowest noise floor (−108.5 dB) and the most linear response, closely matching the reference spectrum analyzer. The USRP 2920 performed comparably in sensitivity but showed early onset

TABLE 6

SYSTEM TEMPERATURE ESTIMATION PARAMETERS (CURRENT PRE-AMPLIFIER)

| Component              | Reference       | G (dB) | G (linear) | NF (dB) | T (K)    |
|------------------------|-----------------|--------|------------|---------|----------|
| Cable1 ( T 1 , G 1 )   | 086-2SM+ × 2 in | -0.03  | 0.993      | 0.03    | 2.01     |
| Bias tee ( T 2 , G 2 ) | ZFBT-4R2GW-FT   | -0.6   | 0.871      | 0.6     | 42.96    |
| LNA1 ( T 3 , G 3 )     | ZX60-P103LN+    | 23     | 199.526    | 1.2     | 92.92    |
| LNA2 ( T 4 , G 4 )     | ZX60-P103LN+    | 23     | 199.526    | 1.2     | 92.92    |
| Cable3 ( T 5 , G 5 )   | LMR400 × 100 ft | -1.5   | 0.993      | 1.5     | 119.36   |
| Receiver ( T 6 )       | Ettus E310      | –      | –          | 8       | 1539.776 |

TABLE 7

SYSTEM TEMPERATURE AND NOISE FIGURE RESULTS (CURRENT PRE-AMPLIFIER)

| Parameter          |      | Value         |     |
|--------------------|------|---------------|-----|
| Antenna Effective  | area | 1.5947        | m 2 |
| Source temperature |      | (sun) 716.459 | K   |
| T                  | RX   | 153.27        | K   |
| T                  | ANT  | 300           | K   |
| T                  | SYS  | 453.27        | K   |
| NF                 |      | 4.09          | dB  |
|                    | F    | 2.56          |     |

of gain compression. The LimeNet Mini, although functional, had a significantly higher noise floor (−78 dB) and poorer spectral stability.

The optimal operating gain for each SDR was determined by sweeping gain settings from 0 to 60dB. For the LimeNet, the best tradeoff between distortion and sensitivity occurred at 30dB; for the E310, it was 20dB; and for the USRP, 0dB. These values provide guidance for system configuration during sky measurements and influence preamplifier design, particularly for minimizing total system temperature.

Tests involving fixed RF power and swept frequency confirmed that the USRP 2920 delivered the most spectrally flat and consistent output, especially at high input levels. The E310 showed slightly more variation but maintained acceptable linearity.

![](2508.18020v2_assets/_page_13_Figure_12.jpeg)

Fig. 14. SDRs sensitivity comparison: Limenet mini, Ettus E310 and USRP2920 @ gain = 0 dB (left) and @ gain = 30 dB (right), injecting 150 MHz and varying the RF level between −30 and −120 dBm.

TABLE 8

SYSTEM TEMPERATURE ESTIMATION PARAMETERS (PROPOSED PRE-AMPLIFIER)

| Component |     |   |   |   |     |     |     | Reference      | G (dB)     | G (linear) | NF (dB) | T (K)    |
|-----------|-----|---|---|---|-----|-----|-----|----------------|------------|------------|---------|----------|
| Cable1    | (   | T | 1 | , | G   | 1   | )   | 086-2SM+ ×     | 2 in -0.03 | 0.993      | 0.03    | 2.01     |
| Bias      | tee | ( | T | 2 | , G |     | 2 ) | ZFBT-4R2GW-FT  | -0.6       | 0.871      | 0.6     | 42.96    |
| LNA1      | (   | T | 3 | , | G   | 3   | )   | ZX60-33LNR-S+  | 24.7       | 295.121    | 1.1     | 83.592   |
| Filter1   | (   | T | 4 | , | G   | 4   | )   | SHP-20+        | -0.13      | 0.971      | 0.13    | 8.812    |
| Cable2    | (   | T | 5 | , | G   | 5   | )   | 086-2SM+ ×     | 2 in -0.03 | 0.993      | 0.03    | 2.01     |
| LNA2      | (   | T | 6 | , | G   | 6   | )   | ZX60-33LNR-S+  | 24.7       | 295.121    | 1.1     | 83.592   |
| Filter2   | (   | T | 7 | , | G   | 7   | )   | SLP-250+       | -0.27      | 0.94       | 0.27    | 18.601   |
| Cable3    | (   | T | 8 | , | G   | 8   | )   | LMR400 × 100ft | -1.5       | 0.993      | 1.5     | 119.36   |
| Receiver  |     |   |   | ( | T   | 9 ) |     | Ettus E310     | –          | –          | 8       | 1539.776 |

TABLE 9

SYSTEM TEMPERATURE AND NOISE FIGURE RESULTS (PROPOSED PRE-AMPLIFIER)

| Parameter          |      | Value         |     |
|--------------------|------|---------------|-----|
| Antenna Effective  | area | 1.5947        | m 2 |
| Source temperature |      | (sun) 716.459 | K   |
| T                  | RX   | 143.32        | K   |
| T                  | ANT  | 300           | K   |
| T                  | SYS  | 443.32        | K   |
| NF                 |      | 4.02          | dB  |
|                    | F    | 2.53          |     |

### 3.6. System Integration and In-Situ Measurements

The complete system (antenna, transmission line, preamplifier, and SDR) was deployed for initial sky testing at the P´aramo de Berl´ın. The preamplifier followed the configuration discussed above, and the Ettus E310 was used as the receiver, configured with 0 dB gain. The software setup, including FFT and averaging parameters, followed the definitions in Section 3.3.

Figure 15 show the measured spectra across the full 100–212MHz band, segmented into seven overlapping 16 MHz windows. The response follows expectations based on previous component-level tests. Signal and noise are amplified together, underscoring the need for filtering stages to suppress out-of-band contributions.

To explore real-time data processing, we implemented a Savitzky–Golay filter with three levels of averaging. Figure 16 shows filtered spectra with low (9-point polynomial), medium (6-point), and high (3-point) smoothing. Although computationally intensive, such averaging is useful for reducing data volume and identifying persistent spectral features in near-real time.

Each full-band acquisition, including averaged and unaveraged spectra and raw data files, required approximately 52.6 MB of storage. This metric informs future hardware and data management planning, especially as the system evolves toward longer integration times and field campaigns.

As a supplementary outcome of the project, six bilingual technical manuals were produced. These include guides for VNA calibration, dipole simulation in HFSS, and blade antenna modeling. The documentation is stored on the internal servers of the Universidad Industrial de Santander Research Groups E3T and RadioGIS for institutional access and training.

![](2508.18020v2_assets/_page_15_Figure_2.jpeg)

Fig. 15. In-situ RFI measurements considering the following frequency ranges: 100-116 MHz, 132-148 MHz, 148-164 MHz, 164-180 MHz, 180-196 MHz and 196-212 MHz. The 116-132 MHz measurements are presented in the following figure.

## 4. DISCUSSION

#### 4.1. Implications for Sky Measurements

The system temperature values in Table 10 set practical limits on sensitivity for drift-scan observations. For integration times of several hours and moderate sky averaging, a noise floor of a few kelvin RMS per MHz bin is expected. While this is far from the 10–100 mK target required for direct detection of the global 21-cm signal, it is sufficient for characterizing foreground structure, verifying instrument stability, and developing calibration techniques.

![](2508.18020v2_assets/_page_16_Figure_2.jpeg)

Fig. 16. In-situ RFI measurements with high averaging (top), medium averaging (middle) and low averaging (bottom), considering a frequency range between 116 and 132 MHz.

Further reduction of system temperature would require either cryogenic front-end amplification or the use of differential radiometric techniques. These system temperature values (see Table 11) set practical limits on sensitivity for drift-scan observations. For the integration times estimated below, a noise floor of a few kelvin RMS per MHz bin is expected. While this is far from the 10–100 mK target required for direct detection of the global 21-cm signal, it is sufficient for characterizing foreground structure, verifying instrument stability, and developing calibration techniques before the next stage of observations with optimized antennas.

#### 4.2. Radiometric Sensitivity and Detection Thresholds

To assess the theoretical sensitivity of the system in the context of global 21-cm signal detection, we apply the radiometer equation:

$$\Delta T = \frac{T_{\text{sys}}}{\sqrt{B} t}, \quad (6)$$

where ∆T is the RMS thermal noise, Tsys is the system temperature, B is the bandwidth, and t is the integration time. Using the best-performing configuration described in Section 6, we adopt a measured system temperature of Tsys ≈ 443 K, representative of the filtered dual-stage preamplifier design.

Assuming a bandwidth of 1 MHz—sufficient to resolve the broad absorption feature predicted for the global 21-cm signal—and a total integration time of 1000 hours, the thermal noise limit is:

$$\Delta T = \frac{443}{\sqrt{10^6 \times 3.6 \times 10^6}} \approx 0.23 \text{ mK}. \quad (7)$$

TABLE 10

## SUMMARY OF SYSTEM TEMPERATURE AND NOISE PERFORMANCE FOR THREE RECEIVER CONFIGURATIONS.

|          | Configuration | T SYS (K) | NF (dB) | F (linear) |
|----------|---------------|-----------|---------|------------|
| No       | preamplifier  | 1670      | 8.9     | 7.79       |
| Current  | preamplifier  | 453       | 4.1     | 2.56       |
| Filtered | preamplifier  | 443       | 4.0     | 2.53       |

This result indicates that, under ideal observing conditions and assuming perfect calibration and system stability, the instrument is thermally capable of detecting signals at the sub-millikelvin level. Since the anticipated global 21-cm signal during the Cosmic Dawn has an amplitude on the order of 100 mK, the current system—at least from a thermal noise perspective—is sufficiently sensitive. For comparison, the HERA experiment used a similar integration time of 94 nights to place stringent upper limits on the 21 cm power spectrum during reionization, reaching sensitivities sufficient to rule out a broad class of cold IGM models (Facchinetti et al. 2024).

However, practical detection of the 21-cm signal requires suppression of instrumental systematics and astrophysical foregrounds to below the ∼10 mK level. In this context, beam chromaticity, gain instability, and calibration drift represent dominant challenges. Achieving effective signal recovery will require robust absolute calibration schemes, improved spectral smoothness, and potentially differencing or switching techniques to isolate sky signal from instrumental response.

The present sensitivity benchmark demonstrates that the system is capable of contributing to foreground characterization and site stability studies, and may serve as a viable platform for future calibrated global signal experiments. However, a useful future step in characterizing the system's long-term performance will be to conduct an Allan variance analysis of the radiometric output. This test provides a direct measure of the stability and noise behavior of the full analog and digital signal chain over varying integration times. This will give a measure of the timescale beyond which systematics such as temperature drift, gain fluctuations, or ADC clock instabilities begin to dominate over thermal noise, thus limiting the effective integration time. Performing this test in controlled laboratory conditions will help determine whether the final prototype can achieve the ∼ 1000-hour integrations required for global 21-cm signal detection, and will inform both hardware improvements and calibration strategies prior to field deployment.

## 4.3. Comparison Between Simulations vs. Measurements

Here we address the consistency between simulation and measurement in terms of impedance match and gain, and assess receiver performance in terms of sensitivity, noise floor, and linearity. To do this we compare the S<sup>11</sup> response of the blade antenna across five balun tuner heights (VNA temperature stability: 0.05 dB/°C). Table 11 summarizes the key quantities from simulation and measurement, including the bandwidth defined by the −10dB threshold, the frequency of minimum reflection, and the peak return loss. Table 11 illustrates the numeric values of this comparison. The full comparison is shown in Figure 17.

At low balun heights (7.5 and 12.5cm), simulations and measurements agree well, with the reflection minimum shifting by only 4 and 1MHz, respectively. As the balun height increases, the discrepancy becomes more noticeable. At 22.5, 32.5, and 45.5cm, the measured S<sup>11</sup> minima occur at lower frequencies than in simulation by 6, 13, and 8MHz, respectively.

The comparison between simulated and measured S<sup>11</sup> parameters shows in both the frequency of minimum reflection and the bandwidth. The modest but consistent deviations between simulations and measurements are likely due to limitations in the simulation setup. The HFSS model used a reduced ground plane (1.3x1.0 m aluminum sheet) to limit computational load, while the measured system includes a 5×5m wire mesh extension, which affects impedance matching—particularly at the lower end of the frequency band.

In addition, the simulations assume ideal material properties and perfectly symmetrical structures, whereas the real antenna may exhibit small asymmetries due to construction tolerances, feedline routing, and connector parasitics. Environmental factors such as ground conductivity, dielectric constant of the soil, and nearby objects may also influence the measured response. These effects result in frequency shifts of a few MHz in the location of the reflection minima, which are acceptable at this prototyping stage but will be addressed in future simulation campaigns incorporating full site-specific boundary conditions.

TABLE 11

S<sup>11</sup> SIMULATION VS MEASUREMENT COMPARISON FOR DIFFERENT BALUN HEIGHTS.

| Simulation Simulation | min. Measurement max. Measurement | Concept freq. min. freq. freq. max. freq. | @-10dB (MHz) @-10dB (MHz) @-10dB (MHz) @-10dB (MHz) | 7.5cm 100 112 147 145 | 12.5cm 100 112 150 149 | 22.5cm 100 111 157 158 | 32.5cm 100 111 170 166 | 45.5cm 145 117 200 179 |
|-----------------------|-----------------------------------|-------------------------------------------|-----------------------------------------------------|-----------------------|------------------------|------------------------|------------------------|------------------------|
| Simulation            | BW                                | (bandwidth)                               | (MHz)                                               | 47                    | 50                     | 57                     | 70                     | 55                     |
| Measurement           | BW                                | (bandwidth)                               | (MHz)                                               | 33                    | 37                     | 47                     | 55                     | 62                     |
| Simulation            | min.                              | gain (dB)                                 |                                                     | -16.58                | -17.98                 | -21.25                 | -28.54                 | -27.24                 |
| Measurement           | min.                              | gain                                      | (dB)                                                | -15.81                | -16.50                 | -19.72                 | -41.91                 | -28.45                 |
| Simulation            | frequency                         | @                                         | min. gain (MHz)                                     | 122                   | 123                    | 130                    | 139                    | 169                    |
| Measurement           | frequency                         |                                           | @ min. gain (MHz)                                   | 126                   | 124                    | 124                    | 126                    | 161                    |

# 5. FUTURE WORK

The results presented in this work establish the foundation for a low-frequency radiometric system capable of supporting future observational efforts targeting the global 21-cm signal and foreground removal strategies. Several lines of work are currently underway to improve the system's performance, expand its capabilities, and move toward field deployment in scientifically viable sites.

We are developing novel, software optimized antenna designs (Restrepo et al. 2023) along with radio sky model validation of antenna chromaticity and bayesian foreground models (Mora et al, in prep).

Another immediate objective is to improve the absolute calibration accuracy of the system. This includes implementing a three-position switching scheme (antenna, load, and noise diode) to enable calibration of the total power spectrum in physical temperature units, as well as tracking and correcting for gain fluctuations over time. Laboratory tests of the switching mechanism and noise injection levels are currently in preparation.

We are developing improved analog front-end systems that incorporate high-selectivity bandpass filtering and enhanced gain flatness across the 100–200 MHz band. This design will reduce out-of-band signal contamination and better match the dynamic range constraints of the SDR receivers. New amplifiers with lower intrinsic noise temperatures and better impedance matching are also being evaluated.

We are currently characterizing the RFI environment and antenna performance at potential observation sites, with short-term deployments at remote locations in the Colombian Andes and in Antarctica. Future deployments will focus on long-duration sky monitoring, interference analysis, and assessment of diurnal stability and ionospheric variability.

From a software perspective, future development will include real-time data compression and RFI excision algorithms implemented on embedded systems, in order to minimize storage requirements and support

![](2508.18020v2_assets/_page_19_Figure_2.jpeg)

Fig. 17. S<sup>11</sup> simulation vs measurement plots for the blade antenna with balun tuner height @ 7.5 cm, 12.5 cm, 22.5 cm, 32.5 cm, and 42.5 cm.

autonomous long-term operations. Real-time spectral averaging strategies, such as adaptive Savitzky–Golay filtering and time–frequency occupancy tracking, will be benchmarked against standard post-processing pipelines.

In the longer term, this platform is intended to serve as the core for a field-deployable, calibrated radiometer capable of foreground characterization and model testing for global 21-cm signal detection. In particular, it will contribute to the design and validation of instruments suitable for operation in extreme environments, including high-altitude sites in Colombia and future campaigns in the Antarctic Peninsula.

### 6. CONCLUSIONS

We have presented the design, simulation, implementation, and initial testing of a low-frequency radio telescope prototype developed to support future observations of the global 21-cm signal. The system combines a blade dipole antenna optimized for 100–200 MHz operation with a reconfigurable software-defined radio (SDR) receiver chain. Through a series of electromagnetic simulations, laboratory measurements, and in-situ tests, we evaluated the spectral response, sensitivity, and stability of the prototype in configurations relevant for global

signal detection.

Simulations and measurements of the antenna reflection coefficient S<sup>11</sup> across multiple balun tuner heights demonstrated good agreement, with frequency shifts between modeled and measured resonances remaining below 15 MHz. SDR receiver tests showed that, while all devices offered basic functionality across the desired band, the Ettus E310 provided the best performance in terms of noise floor, linearity, and dynamic range. Cascaded low-noise amplifiers reduced the system temperature to approximately 450 K, confirming the viability of this analog front-end configuration for moderate-sensitivity drift scan experiments.

The integrated system was deployed for initial data acquisition in a rural site in the Eastern Colombian Andes. Spectral measurements across the 100–212 MHz range confirmed broadband functionality and supported the preliminary evaluation of analog and digital filtering strategies. Although the system is not yet optimized for the detection of the 21-cm cosmological signal, its current configuration enables site testing, calibration experiments, and foreground characterization.

Compared to established radiometers such as EDGES, SARAS, PRIZM, and BIGHORNS, this CANTAR prototype demonstrates broadly consistent performance in key areas such as impedance match and system temperature, while introducing a novel digital backend architecture based on commercial software-defined radios (SDRs). For instance, our best-performing antenna configurations achieve simulated and measured S<sup>11</sup> values below –25 dB over bandwidths of 50–70 MHz, which is comparable to the –15 to –20 dB targets reported for EDGES high-band (Bowman et al. 2009) and SARAS 3 (Singh et al. 2018). Similarly, the prototype system temperature of 443–453 K using a dual-stage low-noise amplifier is within the 300–500 K range reported for BIGHORNS and PRIZM (Sokolowski et al. 2015; Philip et al. 2019).

Our choice to use SDRs rather than custom analog signal chains or digitizers introduced higher noise floors and greater spectral instability in devices like the LimeNet Mini (noise floor –78 dB). This highlights the need to optimize gain settings to prevent compression or quantization artifacts. Clock jitter, ADC resolution limits, and undocumented internal filtering further complicated the calibration process—issues less prominent in fixed-hardware systems.

Despite these limitations, our results show that with proper analog filtering and preamplifier design, SDRbased systems can meet the core sensitivity and linearity requirements for global 21-cm observations. Radiometric sensitivity estimates indicate that, under ideal conditions, the current system could reach sub-millikelvin thermal noise levels over 1 MHz bandwidths with 1000 hours of integration, suggesting that—despite remaining challenges in calibration and systematics control—it is thermally capable of detecting global 21-cm signals of cosmological origin.

This prototype marks an initial but necessary step toward the deployment of scientifically capable instrumentation for global 21-cm cosmology in Colombia and beyond. Continued development will focus on improving calibration, stability, and RFI mitigation, while supporting training and capacity-building for the national radio astronomy community.

# 7. ACKNOWLEDGEMENTS

GC received support from Proyecto CODI 2021-42970 Convocatoria Proyectos de Investigaci´on Regionalizaci´on 2021, Vicerrector´ıa de Investigaci´on, Universidad de Antioquia. OR thanks the Radio Astronomy Instrumentation Group of Universidad de Chile for generously sharing their ANSYS license for the electromagnetic simulations. The CASIRI Station and the Antarctic scientific expeditions were funded by Vicerrector´ıa de Investigaci´on y Extensi´on VIE at Universidad Industrial de Santander and by MinCiencias with the project "Desarrollo de un arreglo interferom´etrico de Radio Telescopios para establecer una estaci´on de Radio Astronom´ıa de la UIS en el P´aramo de Berl´ın (Santander)". contract No. 82527 CT ICETEX 2022-0723. The authors also express their gratitude to Programa Ant´artico Colombiano, Comisi´on Colombiana del Oc´eano, Fuerza Aeroespacial Colombiana, Armada de Colombia, Instituto Ant´artico Chileno, Ej´ercito de Chile, Armada de Chile, Fuerza A´erea de Chile for all their support that made our Antarctic Expeditions possible. The authors thank Jimena Giraldo for typesetting assistance.

## REFERENCES

- Barkana, R. & Loeb, A. 2005, ApJ, 626, 1 Bernardi, G., Zwart, J. T. L., Price, D., Greenhill, L. J., Mesinger, A., Dowell, J., Eftekhari, T., Ellingson, S. W., Kocz, J., & Schinzel, F. 2016, MNRAS, 461, 2847 Bharadwaj, S. & Ali, S. S. 2004, MNRAS, 352, 142 Bowman, J. D., Morales, M. F., & Hewitt, J. N. 2009, ApJ, 695, 183 Bowman, J. D., Rogers, A. E. E., Monsalve, R. A., Mozdzen, T. J., & Mahesh, N. 2018, Nature, 555, 67 Cheng, C., Parsons, A. R., Kolopanis, M., Jacobs, D. C., Liu, A., Kohn, S. A., Aguirre, J. E., Pober, J. C., Ali, Z. S., Bernardi, G., Bradley, R. F., Carilli, C. L., DeBoer, D. R., Dexter, M. R., Dillon, J. S., Klima, P., MacMahon, D.
- H. E., Moore, D. F., Nunhokee, C. D., Walbrugh, W. P., & Walker, A. 2018, ApJ, 868, 26 Costa, A. A., Landim, R. C. G., Wang, B., & Abdalla, E. 2018, European Physical Journal C, 78, 746 de Lera Acedo, E., de Villiers, D. I. L., Razavi-Ghods, N., Handley, W., Fialkov, A., Magro, A., Anstey, D., Bevins,
- H. T. J., Chiello, R., Cumner, J., Josaitis, A. T., Roque, I. L. V., Sims, P. H., Scheutwinkel, K. H., Alexander, P., Bernardi, G., Carey, S., Cavillot, J., Croukamp, W., Ely, J. A., Gessey-Jones, T., Gueuning, Q., Hills, R., Kulkarni, G., Maiolino, R., Meerburg, P. D., Mittal, S., Pritchard, J. R., Puchwein, E., Saxena, A., Shen, E., Smirnov, O., Spinelli, M., & Zarb-Adami, K. 2022, Nature Astronomy, 6, 984 DeBoer, D. R., Parsons, A. R., Aguirre, J. E., Alexander, P., Ali, Z. S., Beardsley, A. P., Bernardi, G., Bowman, J. D., Bradley, R. F., Carilli, C. L., Cheng, C., de Lera Acedo, E., Dillon, J. S., Ewall-Wice, A., Fadana, G., Fagnoni, N., Fritz, R., Furlanetto, S. R., Glendenning, B., Greig, B., Grobbelaar, J., Hazelton, B. J., Hewitt, J. N., Hickish, J., Jacobs, D. C., Julius, A., Kariseb, M., Kohn, S. A., Lekalake, T., Liu, A., Loots, A., MacMahon, D., Malan, L., Malgas, C., Maree, M., Martinot, Z., Mathison, N., Matsetela, E., Mesinger, A., Morales, M. F., Neben, A. R., Patra, N., Pieterse, S., Pober, J. C., Razavi-Ghods, N., Ringuette, J., Robnett, J., Rosie, K., Sell, R., Smith, C., Syce, A., Tegmark, M., Thyagarajan, N., Williams, P. K. G., & Zheng, H. 2017, PASP, 129, 045001 Facchinetti, G., Lopez-Honorez, L., Qin, Y., & Mesinger, A. 2024, JCAP, 2024, 005 Feng, W., Friedt, J.-M., & Wan, P. 2021, IEEE Transactions on Instrumentation and Measurement, 70, 1 Furlanetto, S. R., Oh, S. P., & Briggs, F. H. 2006, Phys. Rep., 433, 181 Ghara, R., Zaroubi, S., Ciardi, B., Mellema, G., Giri, S. K., Mertens, F. G., Mevius, M., Koopmans, L. V. E., Iliev,
- I. T., Acharya, A., Brackenhoff, S. A., Ceccotti, E., Chege, K., Georgiev, I., Ghosh, S., Hothi, I., H¨ofer, C., Ma, Q., Munshi, S., Offringa, A. R., Shaw, A. K., Pandey, V. N., Yatawatta, S., & Choudhury, M. 2025, A&A, 699, A109 Keller, R., Staufenbiel, B., & Aderhold, N. 2015, in 2015 1st URSI Atlantic Radio Science Conference (URSI AT-RASC), 1–1 Monsalve, R. A., Altamirano, C., Bidula, V., Bustos, R., Bye, C. H., Chiang, H. C., D´ıaz, M., Fern´andez, B., Guo, X., Hendricksen, I., Hornecker, E., Lucero, F., Mani, H., McGee, F., Mena, F. P., Pessˆoa, M., Prabhakar, G., Restrepo, O., Sievers, J. L., & Thyagarajan, N. 2024, MNRAS, 530, 4125 Monsalve, R. A., Rogers, A. E. E., Bowman, J. D., & Mozdzen, T. J. 2017, ApJ, 835, 49 Mozdzen, T. J., Bowman, J. D., Monsalve, R. A., & Rogers, A. E. E. 2016, MNRAS, 455, 3890 Philip, L., Abdurashidova, Z., Chiang, H. C., Ghazi, N., Gumba, A., Heilgendorff, H. M., J´auregui-Garc´ıa, J. M., Malepe, K., Nunhokee, C. D., Peterson, J., Sievers, J. L., Simes, V., & Spann, R. 2019, Journal of Astronomical Instrumentation, 8, 1950004 Price, D. C., Greenhill, L. J., Fialkov, A., Bernardi, G., Garsden, H., Barsdell, B. R., Kocz, J., Anderson, M. M., Bourke,
  - S. A., Craig, J., Dexter, M. R., Dowell, J., Eastwood, M. W., Eftekhari, T., Ellingson, S. W., Hallinan, G., Hartman,
- J. M., Kimberk, R., Lazio, T. J. W., Leiker, S., MacMahon, D., Monroe, R., Schinzel, F., Taylor, G. B., Tong, E., Werthimer, D., & Woody, D. P. 2018, MNRAS, 478, 4193 Ragoomundun, N. & Beeharry, G. K. 2019, Experimental Astronomy, 47, 313 Restrepo, O. A., Lucero, F. I., Chaparro, G., Rodriguez, R., Pizarro, F., Bustos, R., D´ıaz, M., & Mena, F. P. 2023, Journal of Astronomical Instrumentation, 12, 2350005 Restrepo, O. A., Lucero, F. I., Molina, R., Chaparro, G., Mena, F. P., & Bustos, R. 2020, Boletin de la Asociacion Argentina de Astronomia La Plata Argentina, 61C, 65 Rogers, A. 2012, EDGES Group Memo 087, https://www.haystack.mit.edu/wp-content/uploads/2020/07/memo\_ EDGES\_087.pdf, mIT Haystack Observatory, accessed 2025-07-28 Singh, S., Subrahmanyan, R., Shankar, N. U., Rao, M. S., Girish, B. S., Raghunathan, A., Somashekar, R., & Srivani,
  - K. S. 2018, Experimental Astronomy, 45, 269

Sokolowski, M., Tremblay, S. E., Wayth, R. B., Tingay, S. J., Clarke, N., Roberts, P., Waterson, M., Ekers, R. D., Hall, P., Lewis, M., Mossammaparast, M., Padhi, S., Schlagenhaufer, F., Sutinjo, A., & Tickner, J. 2015, PASA, 32, e004 Vacaliuc, B., Oxley, P., Fields, D., Kurtz, D. S., & Leech, M. 2011, in Annual meeting of the Society of Amateur Radio Astronomers, Oak Ridge National Laboratory (ORNL)

Efren Acevedo, David Gonzalez, Felipe P. Mosquera, Julian Rodriguez-Ferreira: Universidad Industrial de Santander, 680002, Carrera 27 Calle 9, Bucaramanga, Santander, Colombia (efrenacevedoc@gmail.com, david2248098@correo.uis.edu.co, felipe.mosquera@fudarta.org, jgrodrif@uis.edu.co). German Chaparro: Universidad de Antioquia, Calle 67 N. 53-108, 050010, Medellin, Antioquia, Colombia (german.chaparro@udea.edu.co). Oscar Restrepo: Universidad ECCI, Carrera 19 N. 49 - 20, 110221, Bogot´a, Cundinamarca, Colombia (orestrepog@ecci.edu.co).