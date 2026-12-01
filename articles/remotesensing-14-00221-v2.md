---
source: /home/javastral-gcpds/Downloads/design-SDR-2021-current/remotesensing-14-00221-v2.pdf
sami_version: 0.3.8
---
![](remotesensing-14-00221-v2_assets/_page_0_Picture_12.jpeg)

**Citation:** Feng, W.; Friedt, J.-M.; Wan, P. SDR-Implemented Passive Bistatic SAR System Using Sentinel-1 Signal and Its Experiment Results. *Remote Sens.* **2022**, *14*, 221. [https://](https://doi.org/10.3390/rs14010221) [doi.org/10.3390/rs14010221](https://doi.org/10.3390/rs14010221)

Academic Editor: Timo Balz

Received: 2 November 2021

Accepted: 28 December 2021

Published: 4 January 2022

**Publisher's Note:** MDPI stays neutral with regard to jurisdictional claims in published maps and institutional affiliations.

![](remotesensing-14-00221-v2_assets/_page_0_Picture_21.jpeg)

**Copyright:** © 2022 by the authors. Licensee MDPI, Basel, Switzerland. This article is an open access article distributed under the terms and conditions of the Creative Commons Attribution (CC BY) license [\(https://](https://creativecommons.org/licenses/by/4.0/) [creativecommons.org/licenses/by/](https://creativecommons.org/licenses/by/4.0/) 4.0/).

![](remotesensing-14-00221-v2_assets/_page_0_Picture_1.jpeg)

#### *Article*

# **SDR-Implemented Passive Bistatic SAR System Using Sentinel-1 Signal and Its Experiment Results**

**Weike Feng <sup>1</sup> [,](https://orcid.org/0000-0002-4205-538X) Jean-Michel Friedt 2,[\\*](https://orcid.org/0000-0003-4888-7133) and Pengcheng Wan [<sup>1</sup>](https://orcid.org/0000-0001-5960-8377)**

> <sup>1</sup> Early Warning and Detection Department, Air Force Engineering University, Xi'an 710051, China; fengweike007@163.com (W.F.); wppcheng@163.com (P.W.)

<sup>2</sup> Time & Frequency Department, FEMTO-ST, 25030 Besancon, France

**\*** Correspondence: jmfriedt@femto-st.fr

**Abstract:** A fixed-receiver mobile-transmitter passive bistatic synthetic aperture radar (MF-PB-SAR) system, which uses the Sentinel-1 SAR satellite as its non-cooperative emitting source, has been developed by using embedded software-defined radio (SDR) hardware for high-resolution imaging of the targets in a local area in this study. Firstly, Sentinel-1 and the designed system are introduced. Then, signal model, signal pre-processing methods, and effective target imaging methods are presented. At last, various experiment results of target imaging obtained at different locations are shown to validate the developed system and the proposed methods. It was found that targets in a range of several kilometers can be well imaged.

**Keywords:** passive bistatic radar; synthetic aperture radar; high-resolution imaging; Sentinel-1; software-defined radio

#### **1. Introduction**

Passive bistatic radar (PBR), which uses non-cooperative emitting sources for target illumination, has attracted increasing attentions in the last decades, owing to its unique remote sensing capabilities [\[1\]](#page-15-0): (1) no need for frequency allocation; (2) no pollution to the crowded radio frequency environment; (3) working well without using self-designed radar transmitter; and (4) obtaining the target scattering information from a particular bistatic angle. Along with its development, various applications have been realized by PBR, including moving target detection and range-Doppler mapping, synthetic aperture radar (SAR) imaging, air/sea target inverse SAR (ISAR) imaging, displacement estimation, and coherent change detection [\[2](#page-16-0)[–7\]](#page-16-1).

Among these applications, passive bistatic SAR (PB-SAR) imaging has been used for providing abundant information (e.g., size, shape, and scattering intensity) of stationary targets. Depending on the type of emitting source, the majority of PB-SAR systems can be divided into two categories: fixed-transmitter mobile-receiver PB-SAR (FM-PB-SAR) and mobile-transmitter fixed-receiver PB-SAR (MF-PB-SAR). In FM-PB-SAR, the emitting source is stationary while the receiver is mobile to obtain a high cross-range resolution. Different non-cooperative signals with a certain bandwidth can be used for FM-PB-SAR [\[8–](#page-16-2)[11\]](#page-16-3), such as broadcasting digital TV signal (either terrestrial or satellite) and communication Wi-Fi signal. If properly designed, the FM-PB-SAR systems can achieve well-focused image of the targets in a local area. However, in spite of the range resolution determined by the signal bandwidth, the cross-range resolution of FM-PB-SAR is closely related to the receiver motion, which may be restricted in practical implementations (such as the rail length in [\[8,](#page-16-2)[11\]](#page-16-3)). In MF-PB-SAR, the employed non-cooperative source is mobile, while the receiver is fixed on the ground; thus, the system can be more convenient to implement than FM-PB-SAR to obtain a high cross-range resolution (if no transmitter-receiver synchronization is considered). For example, TerraSAR-X was used for MF-PB-SAR as the non-cooperative emitting source in [\[12,](#page-16-4)[13\]](#page-16-5), and GNSS signal was applied for target imaging in [\[14,](#page-16-6)[15\]](#page-16-7).

In recent years, advanced C-band SAR satellites, Sentinel-1 A/B, launched by European Space Agency (ESA) in 2014/2016, have become a burgeoning focus for MF-PB-SAR studies. For example, the COBIS system is presented in [\[16](#page-16-8)[,17\]](#page-16-9), demonstrating the feasibility of Sentinel-1 signal for MF-PB-SAR imaging. In these works, with specially designed receiver and accessories, timing, frequency, and position synchronization between satellite transmitter and ground receiver were conducted and the back projection (BP) imaging algorithm was employed to obtain the image of targets. Moreover, via the Terrain Observation with Progressive Scans SAR (TOPSAR) technique, Sentinel-1 can cover three different sub-swaths with a scanning beam; thus, the pulse repetition intervals (PRIs) and amplitudes of the received signal pulses change in a long data-receiving period. In such a case, to improve the cross-range resolution, a multiple-aperture focusing method based on the autoregressive (AR) model is proposed in [\[18\]](#page-16-10), and a compressive sensing (CS)-based azimuth profile reconstruction method is proposed in [\[19\]](#page-16-11).

Although having been well validated, there are still some problems of current Sentinel-1-based MF-PB-SAR studies: (1) the specialized and exquisite ground receiver makes the system expensive and difficult to implement; (2) the requirement of exact satellite information needs accurate and complicated transmitter–receiver synchronization, reducing the system flexibility; (3) existing target imaging methods, such as the BP- and CS-based methods presented in [\[17](#page-16-9)[,19\]](#page-16-11), induce high computational costs. Recently, software-defined radio (SDR) hardware has been applied to radar applications with an increasing interest, such as the multichannel digital weather radar in [\[20\]](#page-16-12), the high-range-resolution radar in [\[21\]](#page-16-13), and the ground-based multiple-input multiple-output (MIMO) radar in [\[22\]](#page-16-14), which shows a low-cost and flexible solution for MF-PB-SAR development because of its reconfigurability and structural universality. Therefore, in this study, to reduce the development cost and improve the system flexibility, we demonstrate the use of commercial-off-the-shelf (COTS) SDR hardware to implement an MF-PB-SAR system using Sentinel-1 as its emitting source, making the system handheld and deployable on remote field areas. Moreover, without the requirement of exact satellite information, an effective approach and its high-resolution version realized based on efficient 2D CS algorithm are proposed for target imaging with reduced computing complexity.

The remainder of this paper is organized as follows: In Section [2,](#page-1-0) Sentinel-1 and the designed MF-PB-SAR system are introduced. In Section [3,](#page-4-0) the signal model, signal pre-processing methods, and target imaging methods are presented. In Section [4,](#page-10-0) various experiment results of target imaging at different locations are presented to show the effectiveness of the developed system and the proposed methods. Finally, Section [5](#page-15-1) concludes this paper.

### <span id="page-1-0"></span>**2. Sentinel-1 and System Overview**

Sentinel-1 is a set of two SAR satellites at an altitude of 693 km launched by ESA to provide continuous, all-weather, and day-and-night imagery of the Earth surface at C-band. Its resolution, area coverage, and revisit time are more advanced than some others, such as ERS-1/2 and ENVISAT ASAR. The satellites are in a near-polar and sun-synchronous orbit, sharing the same orbit plane with a 180◦ orbital phasing difference. The repeat cycle of each satellite is 12 days; therefore, the maximal repeat cycle at the equator is 6 days, and the revisit rate is greater at higher latitudes, e.g., the Sentinel-1 A/B can be observed at least every three days above 45◦ N latitude and twice each day at Arctic latitudes. As opposed to dedicated observations as planned for RADARSat or TerraSAR, the continuous monitoring of the Earth by Sentinel-1 allows for accurately predicting its flight time from its orbit period and the observations published on the ESA Copernicus website [\[23\]](#page-16-15) with a sub-minute resolution. Knowing the ground station location, its flight geometry can be collected from orbital parameter computation, in our case obtained from the Heavens Above website [\[24\]](#page-16-16).

To obtain a large swath width and a moderate resolution at the same time, the interferometric wide (IW) swath mode is used as the default data acquisition mode of Sentinel-1 when scanning the land by using the TOPSAR technique. In IW mode, the satellite transmitted signal is a set of chirp pulses with three different PRIs corresponding to three overlapped sub-swaths on the land, as shown in Figure [1.](#page-2-0) In such a case, since the satellite moves and periodically steers its antenna beam from sub-swath 1 to sub-swath 3, the PRI and amplitude of the IW signal received by a directional antenna fixed on the ground changes along with time, as shown in Figure [2.](#page-2-1) It can be seen that three IW signals have different PRIs, i.e., 582.37 µs (IW 1), 688.88 µs (IW 2), and, 593.18 µs (IW 3), as identified from the signal autocorrelation or decoding the level-0 raw data provided by ESA on the Copernicus website. Furthermore, due to the gains of the satellite antenna and the ground receiving antenna, the amplitudes of different IW signals change greatly, and the signal-to-noise ratio (SNR) is relatively low in some parts. Over sea or remote areas, such as the North Pole, larger swath width and lower resolution in the so-called extra wide (EW) measurement mode are used by Sentinel-1 with different PRIs from the IW measurement mode. The developed system can receive either IW or EW signal by simply changing its corresponding software parameters, making the implementation of the system feasible over most ground covered areas of the Earth.

<span id="page-2-0"></span>![](remotesensing-14-00221-v2_assets/_page_2_Figure_3.jpeg)

**Figure 1.** The scanning process in the IW mode of Sentinel-1 using the TOPSAR technology, where each sub-swath corresponds to individual IW signal, designated by IW 1, IW 2, and IW 3.

<span id="page-2-1"></span>![](remotesensing-14-00221-v2_assets/_page_2_Figure_5.jpeg)

**Figure 2.** The Sentinel-1 signal received by a directional antenna fixed on the ground: three different PRIs and amplitude differences of these IW signals can be observed.

The center frequency and bandwidth of the Sentinel-1 signal are 5.405 GHz, corresponding to a wavelength of about 5.55 cm, and up to 100 MHz programmable, respectively. In this study, the bandwidth of the system received signal is limited by the adopted SDR receiver. Considering high-precision data acquisition and transmission in the dual-channels of the SDR receiver, the upper signal bandwidth is 30 MHz, providing a bistatic range resolution of 10 m, as shown in Figure [3,](#page-3-0) where Figure [3a](#page-3-0) shows the real part of a received IW 3 signal pulse and Figure [3b](#page-3-0) shows its corresponding range ambiguity function.

<span id="page-3-0"></span>![](remotesensing-14-00221-v2_assets/_page_3_Figure_2.jpeg)

**Figure 3.** (**a**) Real part of a received signal pulse (IW 3) and (**b**) its range ambiguity function, showing a bistatic range resolution of 10 m with the SDR receiver setup limited to a 30 MHz bandwidth.

As shown in Figure [4,](#page-3-1) the SDR implemented MF-PB-SAR system is mainly composed by two helical antennas (one is used for directly receiving the Sentinel-1 signal, acting as the reference, and another is used for receiving the target reflections in the observed scene, named as surveillance), an SDR receiver (Ettus B210), a single-board Raspberry Pi 4 (RPi 4) used to collect and store the data, and a host computer for signal processing and result displaying. Detailed information of these components is given as follows.

<span id="page-3-1"></span>![](remotesensing-14-00221-v2_assets/_page_3_Diagram_5.jpeg)

**Figure 4.** The general structure of the developed MF-PB-SAR system, including one SDR receiver (Ettus B210), a host computer, a RPi 4, and two antennas (reference and surveillance antennas).

- (1) Antennas. The helical antennas are designed according to [\[25\]](#page-16-17) by winding four turns of enameled copper wire around a 15 mm hollow Teflon tube, providing a frequency band from 4.8 to 8.5 GHz, including the Sentinel-1 signal band. The low antenna gain design of 5 dB is selected for a wide beam to observe a broad imaging scene. The reference antenna is set at an angle matching the satellite elevation during its pass, and the surveillance antenna is set pointing to the targets in the observation scene.
- (2) SDR Receiver. The 70 MHz–6 GHz COTS Ettus B210 dual-channel SDR hardware is chosen as the receiver of the developed MF-PB-SAR system due to its high performance and low cost. Two receiving channels share a local oscillator (LO), setting at 5405 MHz, and the parameters (e.g., gain and offset) of each channel are adjusted according to the practical condition. As mentioned above, the data sampling frequency of Ettus B210 is set at 30 MS/s considering the dual-channel high-precision data acquisition and transmission.
- (3) RPi 4. The single-board computer RPi 4 fitted with a USB 3.0 port collects the data from the B210 and stores them in its RAM. Data collection duration and communication speed are maximized by reducing the sample resolution to a single byte/sample.

- Hence, at a rate of 30 MS/s, the complex dual-channel sample requires 7.2 GB/minute. The 8 GB RAM version of the RPi4 can hence hold 1 min worth of data or twice the pass duration of the satellite, allowing sample flexibility in data acquisition starting time.
- (4) Host computer. Once the 7.2 GB of data have been collected in RPi 4, they are transferred to the host computer. Signal pre-process and process, as are introduced in the next Section, are then conducted, and the target imaging results are finally displayed. The overall working flow of the developed MF-PB-SAR system can be summarized as:
- (1) The reference antenna orientation is set to ensure maximum reception of the direct satellite signal on the foundation of its relative position to Sentinel-1, where the scheduled pass geometry of the satellite is queried in public information, such as the Heavens Above website. The surveillance antenna is set to face the targets, and, to reduce the direct-path interference (DPI) in the surveillance channel, it is placed properly to make the satellite within its side lobe during the measurement.
- (2) The time window for data acquisition is determined from past datasets made available on the ESA Copernicus website, whose file name includes the beginning and ending of the data sampling with one second resolution. While a horizon-to-horizon satellite pass lasts 9 min, a given area is only illuminated for a few seconds. As introduced before, the satellite repeats its pattern over a period of 12 days. By searching the pattern over the scheduled site in the previous public raw data, the future accurate acquisition time within several seconds can be determined.
- (3) The signal of two channels is collected and converted into complex format by Ettus B210 and transmitted to RPi 4. RPi 4 stores the data in its RAM and later transfers them to the host computer, which finally analyzes and processes the data with the proposed methods.

With a current consumption of 1.55 A at 5 V supply when running at full speed in performance mode (1.5 GHz) as needed to collect and store the data, the setup allows for collecting up to 85 datasets autonomously on a single 2200 mAh battery pack as used in the system.

## <span id="page-4-0"></span>**3. Signal Model and Processing Methods**

# *3.1. Signal Modeling and Pre-Processing*

In this subsection, the signal modeling and pre-processing methods for the developed MF-PB-SAR system are presented.

Firstly, assume the signals received by the reference and surveillance antennas (as shown in Figure [4\)](#page-3-1) are defined as reference signal and surveillance signal and expressed as *sre f*(*n*) and *ssur*(*n*) in the discrete time domain, respectively. Here, *n* = *fst*, *t* denotes time, and *f<sup>s</sup>* denotes the system sampling frequency. Since the SNR of the received signal changes with time, the first signal pre-processing step we conducted is to select a specific IW (EW) signal fragment and then determine its corresponding PRI for the following process. Here, we select the IW (EW) signal fragment sampled when the satellite just flies above and its beam just steers to the experiment site. As shown in Figure [2,](#page-2-1) the corresponding IW (EW) signal fragment can be selected according to the amplitude of the received reference signal. If the satellite is above the experiment site, the SNR of the reference signal is high. Thus, given an amplitude threshold *χ*, set according to practical conditions, the starting and ending points of the selected IW (EW) signal fragment can be obtained as *n<sup>s</sup>* and *n<sup>e</sup>* with *sre f*(*ns*) ≥ *<sup>χ</sup>* and *sre f*(*ne*) ≥ *<sup>χ</sup>*. We note that, out of the collected data samples, the selected IW (EW) signal fragment typically lasts a few hundred milliseconds at most.

For the selected signal fragment, a 2D reference signal matrix can be formed by

$$S_{ref} = [s_{ref}^1, s_{ref}^2, \dots, s_{ref}^P] \in \mathcal{C}^{N \times P} \quad (1)$$

where *N<sup>r</sup>* denotes the number of selected sampling points in each pulse, determining the system maximal detection range, *P* denotes the number of selected pulses, determined by *n<sup>s</sup>* and *n<sup>e</sup>* as *P* = b(*n<sup>e</sup>* − *ns*)/*N*0c, and *s p re f*(*p* <sup>=</sup> 1, 2, . . . , *P*) can be expressed as

| $s_{ref}^2 = [s_{ref}(n_s + (p-1)N_0), s_{ref}(n_s + (p-1)N_0 + 1), \dots, s_{ref}(n_s + (p-1)N_0 + N_r - 1)]^T \in C^{N_r \times 1}$ | (2) |
|---------------------------------------------------------------------------------------------------------------------------------------|-----|
|---------------------------------------------------------------------------------------------------------------------------------------|-----|

with (·) *T* as matrix transpose, *N*<sup>0</sup> = b *fsT*c ≥ *N<sup>r</sup>* as the number of sampling points corresponding to the PRI *T*, depended on the IW or EW, and b·c as the floor function.

Only when the correct PRI is adopted for the selected signal fragment can the signal matrix in (1) be used for following process. Moreover, to ensure the signal matrix in (1) contains all samples of each IW (EW) signal pulse, the starting and ending points *n<sup>s</sup>* and *n<sup>e</sup>* should be fine-tuned after the initial detection. For example, for the reference signal shown in Figure [2](#page-2-1) with an amplitude threshold of *χ* = 60, the obtained signal matrix is presented in Figure [5](#page-5-0) with the number of sampling points in each pulse as *N<sup>r</sup>* = 2401, corresponding to a maximal detection range of 24 km given *f<sup>s</sup>* = 30 MS/s. It can be seen from Figure [5a](#page-5-0) that the IW 3 signal fragment with a PRI of 593.18 µs is selected with *P* = 251 pulses, and, in order to contain all the samples of each pulse, some reserved sample points are included at the beginning of each pulse. If an incorrect PRI is used, the signal matrix is not well aligned, as shown in Figure [5b](#page-5-0),c.

<span id="page-5-0"></span>![](remotesensing-14-00221-v2_assets/_page_5_Figure_5.jpeg)

**Figure 5.** The obtained 2D reference signal matrices with (**a**) PRI = 593.18 µs (IW 3), (**b**) PRI = 582.37 µs (IW 1), and (**c**) PRI = 688.88 µs (IW 2).

Similarly, a 2D surveillance signal matrix can also be generated, expressed as

$$S_{sur} = [s_{sur}^1 s_{sur}^2 \dots s_{sur}^P] \in C^{N_r \times P} \quad (3)$$

where

$$s_{sur}^T = [s_{sur}(n_s + (p-1)N_0), s_{sur}(n_s + (p-1)N_0 + 1), \dots, s_{sur}(n_s + (p-1)N_0 + N_r - 1)]^T \in C^{N_r \times 1} \quad (4)$$

In this study, as shown in Figure [6,](#page-6-0) we assume the ground target is located at (*x*, *y*) with the height of 0, the reference and surveillance antennas are collocated at (0, 0, 0), and the satellite is at (−*H* cot *ϕ*, *y p sat*, *H*) with *H* as its height (693 km) and *<sup>ϕ</sup>* as its incident angle (depending on the satellite beam) for the *p*-th pulse in the selected IW (EW) signal fragment (i.e., the *p*-th columns in (1) and (3)). To make it simple, we assume the satellite moves horizontally during the short data acquisition period, i.e., the satellite moves along the *y* axis, as indicated by the red dotted line in Figure [6.](#page-6-0)

For the imaging process, a plane (i.e., *α-o-β*) is formed by the satellite moving trajectory and the antenna position, as indicated by the yellow plane in Figure [6.](#page-6-0) On the *α-o-β* plane, the antennas are at (0, 0), the target is at (*α*, *β*), and the satellite position corresponding to the *p*-th signal pulse is (*α p sat*, *βsat*) with *<sup>α</sup> p sat* = *y p sat* and *βsat* = −*H*/ sin *<sup>ϕ</sup>*, where *α p sat* = *<sup>α</sup> c sat* + [*p* − 1 − (*P* − 1)/2]*d*, *d* = *vT*, and *v* denotes the linear speed of the satellite, which is estimated to be 7.49 km/s based on the satellite altitude and the orbit period. Since the SNR of the reference signal is the highest when the satellite is just above the antennas, the center satellite position is the same with the antenna, i.e., *α c sat* = 0, if the IW (EW) signal fragment is ideally selected.

<span id="page-6-0"></span>![](remotesensing-14-00221-v2_assets/_page_6_Picture_2.jpeg)

**Figure 6.** Imaging geometry of the developed SDR MF-PB-SAR system with the satellite height *H* = 693 km and the incident angle *ϕ* of the satellite obtained from the Heavens Above website. The target in the *x-o-y* plane is projected on the *α-o-β* plane for imaging process.

Assuming the satellite transmitted signal at the *p*-th pulse in the selected IW (EW) signal fragment is *g p* 0 (*τ*) in the continuous time domain with *τ* ∈ [0, *T*], the received signals by the reference and surveillance antennas can be expressed as

$$g_{ref}^*(\tau) = A^T g_0^T(\tau - \tau_{ref}^T), g_{sur}^*(\tau) = \sigma(\alpha, \beta) g_0^T[\tau - \tau_{sat}^T(\alpha, \beta) - \tau_{sur}(\alpha, \beta)] + g_{dpi}^T(\tau) \quad (5)$$

where *A <sup>p</sup>* denotes the amplitude of the reference signal in the *p*-th pulse, affected by the gains of satellite and reference antennas, *σ*(*α*, *β*) denotes the target reflection coefficient, *g p dpi*(*τ*) denotes the DPI signal (i.e., the satellite signal received directly by the surveillance antenna), and

$$\tau_{ref}^p = \sqrt{(\alpha_{sat}^p)^2 + \beta_{sat}^2/c}, \quad \tau_{sur}(\alpha, \beta) = \sqrt{\alpha^2 + \beta^2/c}, \quad \tau_{sat}^p(\alpha, \beta) = \sqrt{(\alpha_{sat}^p - \alpha)^2 + (\beta_{sat} - \beta)^2/c} \quad (6)$$

denote the delays from the satellite to the reference antenna, from the target to the surveillance antenna, and from the satellite to the target, with *c* as the speed of light.

Based on (5) and according to the signal matrix formation procedure, the *nr*-th (*n<sup>r</sup>* = 1, 2, . . . , *Nr*) elements of *s p re f* and *s p sur* can be expressed as

$$s_{ref}^p(n_r) = g_{ref}^p \left\{ \tau = (n_r - 1 - n^p)/f_s + \tau_{ref}^p \right\}, \quad s_{sur}^p(n_r) = g_{sur}^p \left\{ \tau = (n_r - 1 - n^p)/f_s + \tau_{ref}^p \right\} \quad (7)$$

where *n <sup>p</sup>* denotes the number of reserved sampling points as shown in Figure [5a](#page-5-0).

In practice, the DPI component is always stronger than the target reflections and thus may make some targets undetectable in the imaging result. To solve this problem, the second signal pre-processing step we conducted is to suppress the DPI while keeping the target reflections. In this study, the LS-based method [\[11\]](#page-16-3) is used to do so, giving

$$s_{sur}^p \leftarrow s_{sur}^p - u_p(u_p^H u_p)^{-1} u_p^H s_{sur}^p \quad (8)$$

where (·) H denotes conjugate transpose, (·) −1 denotes matrix inverse, and *U<sup>p</sup>* is constructed by the delayed copies of *s p re f* , expressed as

$$\mathbf{u}_p = [u_p^1, u_p^2, \dots, u_p^L] \in C^{N_r \times L}$$

where

$$\mathbf{u}_p^T = [s_{ref}(n_s + (p-1)N_0 - l), \dots, s_{ref}(n_s + (p-1)N_0 + N_r - 1 - l)]^T \in C^{N_r \times 1} \quad (10)$$

Furthermore, in order to reduce the influence of amplitude differences of the signals in different pulses on target imaging, the last signal pre-processing we conducted in this study is to proportionally estimate *A* = [*A* 1 , *A* 2 , . . . , *A P* ] ∈ *R* 1×*P* , based on which the received reference signals are compensated. It should be noted that, because the target reflection signals are much smaller and thus more affected by noise, amplitude differences of the surveillance signals in different pulses are not compensated in order to avoid increasing the noise level.

To proportionally estimate *A*, the amplitude maximum of the reference signal in each pulse is calculated first to obtain

$$S_{ref}|\max = [|s_{ref}^1|_{\max}, |s_{ref}^2|_{\max}, \dots, |s_{ref}^P|_{\max}] \in R^{1 \times P} \quad (11)$$

Then, a cubic polynomial curve fitting method is used to obtain the estimation of *A*e *p* , expressed as

$$|\mathbf{S}_{ref}|_{\max}(p) \simeq \sum_{i=1}^3 a_i p^i \rightarrow \tilde{\mathbf{A}}^p = \sum_{i=1}^3 a_i p^i \quad (12)$$

At last, the received reference signals can be compensated by

$$S_{ref} \leftarrow [s_{ref}^1 / \tilde{A}^1, s_{ref}^2 / \tilde{A}^2, \dots, s_{ref}^p / \tilde{A}^p] \quad (13)$$

Based on (8) and (13), 2D reference and surveillance signal matrices can be obtained, establishing the signal model used in this study and laying the foundation for the following imaging process.

# *3.2. Effective Imaging Methods*

In this subsection, effective target imaging methods are proposed for the developed system. Firstly, for the *p*-th pulse of the obtained signal matrices, the reference and surveillance signal vectors *s p re f* and *s p sur* are transformed to the discrete frequency domain, giving

$$\begin{cases} s_{ref}^p(f_{n_r}) = G_0^p(f_{n_r}) \exp(-j2\pi f_{n_r} n^p / f_s) \\ s_{sur}^p(f_{n_r}) = \sigma(\alpha, \beta) G_0^p(f_{n_r}) \exp(-j2\pi f_{n_r} n^p / f_s) \exp\{j2\pi f_{n_r} [\tau_{ref}^p - \tau_{sat}^p(\alpha, \beta) - \tau_{sur}(\alpha, \beta)]\} \end{cases} \quad (14)$$

where *fn<sup>r</sup>* = *f<sup>c</sup>* + [*n<sup>r</sup>* − 1 − (*N<sup>r</sup>* − 1)/2] *fs*/*N<sup>r</sup>* denotes the *nr*-th frequency (*n<sup>r</sup>* = 1, 2, . . . , *Nr*), *f<sup>c</sup>* denotes the center frequency, and *G p* 0 (*fn<sup>r</sup>* ) denotes the spectrum of the transmitted signal *g p* (*τ*).

0 Then, a signal vector in the discrete frequency domain can be obtained by combing the reference and surveillance vectors, as

$$s^{\mathcal{P}}(f_{nr}) = s_{sur}^{\mathcal{P}}(f_{nr})[s_{ref}^{\mathcal{P}}(f_{nr})]^* = \sigma(\alpha, \beta) \exp\{-j2\pi f_{nr}[\tau_{sat}^{\mathcal{P}}(\alpha, \beta) - \tau_{ref}^{\mathcal{P}} + \tau_{sur}(\alpha, \beta)]\} \quad (15)$$

where [·] ∗ denotes conjugate and, since the signal spectrum *G p* 0 (*fn<sup>r</sup>* )is flat, we set *G p* 0 (*fn<sup>r</sup>* ) <sup>2</sup> <sup>=</sup> 1 for simplification in (15).

As the satellite is far from the antennas and the targets, the following approximations can be used based on the second-order Taylor expansions

$$r_{ref} \simeq [-\beta_{sat} - (\alpha_{sat}^p)^2/(2\beta_{sat})]/c, \tau_{sat}(\alpha, \beta) \simeq [(\beta - \beta_{sat}) - (\alpha_{sat}^p - \alpha)^2/(2\beta_{sat} - 2\beta)]/c \quad (16)$$

and thus

$$\tau_{sat}^p(\alpha, \beta) - \tau_{ref}^p \simeq [\beta + (\alpha_{sat}^p \alpha - \alpha^2/2)/(\beta_{sat} - \beta)]/c \quad (17)$$

where the term related to the square of *α p sat* is ignored considering it is relatively much smaller. According to (17), the signal vector given in (15) can be approximated by

$$s^p(f_{nr}) \simeq \sigma(\alpha, \beta) \exp[-j2\pi f_{nr}(\beta/c + \alpha_{sat}^p \alpha/c)] \quad (18)$$

where *β<sup>I</sup>* = (*<sup>α</sup>* <sup>2</sup> + *β* 2 ) 1/2 <sup>+</sup> *<sup>β</sup>* <sup>−</sup> *<sup>α</sup>* <sup>2</sup>/(*βsat* − *β*)/2 and *<sup>α</sup><sup>I</sup>* = *<sup>α</sup>*/(*βsat* − *β*).

Furthermore, as the signal bandwidth is much smaller than the signal center frequency, the following approximation can be used

$$\exp\left\{-j2\pi f_{n_1}\alpha_{st}^p\alpha/c\right\} \simeq \exp\left\{-j2\pi\alpha_{st}^p\alpha_I/\lambda_c\right\} \quad (19)$$

where *λ<sup>c</sup>* denotes the signal wavelength corresponding to the center frequency *fc*.

Therefore, (18) can be approximated by

$$s^2(f_{nr}) \simeq \sigma(\alpha, \beta) \exp[-j2\pi f_{nr}\beta/c] \exp[-j2\pi a_{sat}^2 \alpha_1/\lambda_c] \quad (20)$$

For a local imaging scene, the phase difference between (20) and (15) is always small. For example, given *βsat* = −1000 km, satellite moving length as 1350 m (corresponding to *P* = 301 and *d* = 4.5 m, longer than those used in the field experiments), center satellite position as *α c sat* = 0, and an imaging scene with *<sup>α</sup>* ∈ [−5, 5] km and *β* ∈ [0, 10] km, which is the maximal imaging size in the various experiments conducted in different locations by the developed system, the maximal phase difference between (20) and (15) for all satellite positions and all frequencies of different targets in the imaging scene is shown in Figure [7a](#page-8-0). Moreover, as the center satellite position deviates from 0 if the IW (EW) signal fragment is not ideally selected, Figure [7b](#page-8-0) shows the maximal phase difference between (20) and (15) of all the targets in the imaging scene with respect to *α c sat* ∈ [−100, 100] m. It can be learned from Figure [7](#page-8-0) that, for the given parameters, the phase difference between (20) and (15) is always smaller than π/2, verifying the feasibility of applying (20) for the following target imaging process [\[26](#page-16-18)[,27\]](#page-16-19).

<span id="page-8-0"></span>![](remotesensing-14-00221-v2_assets/_page_8_Figure_9.jpeg)

**Figure 7.** (**a**) Maximal phase difference for all satellite positions and all frequencies of different targets in the imaging scene with the satellite center position as 0 and (**b**) maximal phase difference of the imaging scene with different satellite center positions.

It can be observed from (20) that its exponential terms form the kernels of a 2D Fourier transform (FT) with respect to *<sup>α</sup><sup>I</sup>* and *β<sup>I</sup>* , therefore, 2D inverse fast FT (IFFT) can be used to obtain a focused image as

$$\mathbf{\Sigma}_{LR} = \mathbf{F}_1^H \mathbf{S} \mathbf{F}_2^* \in \mathbf{C}^{O \times L} \quad (21)$$

where *S* = [*s* 1 , *s* 2 , . . . , *s P* ] ∈ *C Nr*×*P* , *F*<sup>1</sup> ∈ *C <sup>N</sup>r*×*<sup>O</sup>* and *F*<sup>2</sup> ∈ *C <sup>P</sup>*×*<sup>L</sup>* denote the FT matrices, given by

$$F_1 = \exp[-j2\pi f_1 \beta_1^T c], F_2 = \exp[-j2\pi \alpha_{st} \alpha_1^T \lambda_c] \quad (22)$$

with *f <sup>r</sup>* = [ *f*1, *f*2, . . . , *fN<sup>r</sup> <sup>T</sup>* − *fc*, <sup>α</sup>*sat* = [*<sup>α</sup>* 1 *sat*, *<sup>α</sup>* 2 *sat*, . . . , *<sup>α</sup> P sat*] *<sup>T</sup>* <sup>−</sup> *<sup>α</sup> c sat*, β*<sup>I</sup>* ∈ *R* <sup>1</sup>×*<sup>O</sup>* and <sup>α</sup>*<sup>I</sup>* ∈ *C* 1×*L* set according to the imaging scene size.

Based on (20), it can be derived that the [*o*, *l*]-th element of **Σ***LR* can be expressed as

| $\Sigma_{LR}(\beta_1^r, \alpha_1^r) = \sigma(\alpha, \beta) e^{-j2\pi(\beta_1 - \beta_1^r)/\lambda_c} e^{-j2\pi \alpha_{sat}^r(\alpha_1 - \alpha_1^r)/\lambda_c} \sin c[B_r(\beta_1 - \beta_1^r)/c] \sin c[B_r(\alpha_1 - \alpha_1^r)/\lambda_c]$ | (23) |
|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------|
|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------|

where *B<sup>r</sup>* = *f<sup>s</sup>* and *B<sup>a</sup>* = *Pd* denote the signal bandwidths in the *β<sup>I</sup>* and *<sup>α</sup><sup>I</sup>* directions, respectively.

By formulating the imaging process as Fourier transform, the computational cost can be much reduced compared to the typical BP algorithm, and no exact satellite information is needed. However, in spite of its efficiency, the imaging process based 2D IFFT has the same problem with the BP algorithm, i.e., the imaging resolution is limited and high-level imaging sidelobes are generated. To suppress sidelobes and improve resolution, a CSbased imaging method is proposed by exploiting the sparsity of the scene [\[28,](#page-16-20)[29\]](#page-16-21). For the proposed method, the following minimization problem is established to achieve a high-resolution target image

$$\Sigma_{HR} \leftarrow \min_{\Sigma} \frac{1}{2} \left\| S - F_1 \Sigma F_2^T \right\|_F^2 + \xi \left\| \Sigma \right\|_1 \quad (24)$$

where ||·||*<sup>F</sup>* denotes the Frobenius norm, ||·||<sup>1</sup> denotes the *L*<sup>1</sup> norm, representing the sparsity of **Σ**, and *ξ* denotes the regularization parameter.

An effective way to solve (24) is to use the 2D fast iterative soft thresholding algorithm (FISTA) [\[30\]](#page-16-22), whose [*k* + 1]-th iteration can be expressed as

$$\begin{cases} \Sigma_{k+1} = \text{soft } [Z_k + \mu F_1^H (S - F_1 Z_k F_2^T) F_2^*, \theta] \\ \eta_{k+1} = (1 + \sqrt{1 + 4\eta_k^2})/2 \\ Z_{k+1} = \Sigma_{k+1} + (\eta_k - 1)(\Sigma_{k+1} - \Sigma_k) / \eta_{k+1} \end{cases} \quad (25)$$

where soft [*x*, *θ*] = *x*/|*x*|max(|*x*|−*θ*, 0) denotes the soft thresholding function with *θ* as the threshold, *<sup>η</sup>k*+<sup>1</sup> denotes a variable, and *<sup>µ</sup>* ∈ (0, 1/ *F*<sup>1</sup> 2   *F*<sup>2</sup> 2 ) denotes the step size.

*F F* In summary, the high-resolution imaging algorithm based on 2D FISTA for the developed SDR MF-PB-SAR system is shown in Algorithm 1.

**Algorithm 1** The proposed high-resolution imaging algorithm based on 2D FISTA

**Input:** *S*, *F*<sup>1</sup> , *F*2, *<sup>µ</sup>*, *θ*, the maximal iteration number *K*, and the stop parameter *<sup>ς</sup>*.

**Initial: Σ**<sup>0</sup> = 0, *Z*<sup>0</sup> = 0, and *<sup>η</sup>*<sup>0</sup> = 1.

**for** *k* = 0 **to** *K* − 1 **do**

*J<sup>k</sup>* = *F*<sup>1</sup>

<sup>H</sup>(*S* − *F*1*ZkF*

*T* 2 )*F*<sup>2</sup> ∗ ;

$$\begin{aligned} \mathbf{\Sigma}_{k+1} &= \text{soft } [\mathbf{Z}_k + \mu \mathbf{J}_k, \theta]; \\ \eta_{k+1} &= (1 + \sqrt{1 + 4\eta_k^2})/2; \end{aligned}$$

*Zk*+<sup>1</sup> = **Σ***k*+<sup>1</sup> + (*η<sup>k</sup>* − 1)(**Σ***k*+<sup>1</sup> − **Σ***<sup>k</sup>*

)/*ηk*+<sup>1</sup> ;

**if** ||**Σ***k*+<sup>1</sup> − **Σ***<sup>k</sup>*

||*F*/||**Σ***<sup>k</sup>*

||*<sup>F</sup>* < *<sup>ς</sup>* **then**

*K*<sup>0</sup> = *k* + 1; stop iteration.

**end if**

**end for Return: Σ***HR* = **Σ***<sup>K</sup>* **or Σ***HR* = **Σ***K*<sup>0</sup> .

Based on **Σ***LR* or **Σ***HR*, the reflection coefficient of the target at (*α*, *β*) can be obtained by the interpolation process, expressed as

$$\bar{\sigma}(\alpha, \beta) = \Sigma[\alpha / (\beta_{sat} - \beta), (\alpha^2 + \beta^2)^{1/2} + \beta - \alpha^2 / (\beta_{sat} - \beta) / 2] \quad (26)$$

which forms the imaging method on the *α-o-β* plane.

At last, in order to achieve the target image on the *x-o-y* plane, the following approximated relationships of (*x*, *y*) and (*α*, *β*) are applied in this study:

$$x = y \cdot \tau_{\text{sat}}^z(\alpha, \beta) + \tau_{\text{sur}}(\alpha, \beta) = \tau_{\text{sat}}^z(x, y) + \tau_{\text{sur}}(x, y) \quad (27)$$

where the superscript '*z'* denotes that the satellite is at the position with *αsat* = *ysat* = 0, based on which the second equation in (27) can be simplified to

$$\sqrt{y^2 + (H / \sin \varphi + \beta)^2} + \sqrt{y^2 + \beta^2} = \sqrt{(H \cot \varphi + x)^2 + y^2 + H^2} + \sqrt{x^2 + y^2} \quad (28)$$

Therefore, given the target at (*x*, *y*) on the ground, its corresponding point (*α*, *β*) on the *α-o-β* plane can be obtained based on the first equation in (27) and the solution of (28), providing the image on the *x-o-y* plane achieved by interpolation according to the process in (26).

#### <span id="page-10-0"></span>**4. Experiment Results**

Thanks to the transportable capability of the developed SDR MF-PB-SAR system, various experiments were conducted at different locations. In this section, some imaging results are presented to validate the system and the proposed methods.

The first experiment we conducted is at a mountainous area in Besançon, France, as shown in Figure [8,](#page-10-1) where the aerial picture of the scene is also shown as the reference for imaging, provided by OpenStreetMap. The observation is during the ascending pass of Sentinel-1 so that the scene is illuminated from the west and the surveillance antenna is oriented to the east to collect the signals reflected by the targets. Here, the IW 3 signal is selected and processed, where the incident angle is set as *<sup>ϕ</sup>* = 43◦ and all other parameters are the same as Figure [5a](#page-5-0), i.e., *χ* = 60, *Nr* = 2401, *P* = 251, and *T* = 593.18 µs. It should be noted that the dataset used to draw Figure [2,](#page-2-1) Figure [3,](#page-3-0) and Figure [5](#page-5-0) are obtained by this experiment.

<span id="page-10-1"></span>![](remotesensing-14-00221-v2_assets/_page_10_Figure_6.jpeg)

**Figure 8.** (**a**) Setup of the experiment conducted in Besançon, France, at the Fort Chaudanne location and (**b**) the aerial picture of the observed scene with the experiment site indicated by the red nail.

The imaging results with respect to *<sup>α</sup><sup>I</sup>* and *β<sup>I</sup>* obtained by 2D IFFT-based method and 2D FISTA-based method are shown in Figure [9](#page-10-2) with a 40 dB dynamic range. It can be seen that both methods can achieve well-focused images of the scene and display some clear features, while the sparsity-based method enjoys higher imaging resolution and low sidelobe level, which is more clearly shown in Figure [10.](#page-11-0) In Figure [10,](#page-11-0) two cuts along the abscissa of Figure [8a](#page-10-1),b for an ordinate with two isolated targets are compared, demonstrating the sidelobe reduction and resolution improvement achieved by the 2D FISTA-based imaging method.

<span id="page-10-2"></span>![](remotesensing-14-00221-v2_assets/_page_10_Figure_9.jpeg)

**Figure 9.** Imaging results of the mountainous area in Besançon obtained by (**a**) 2D IFFT and (**b**) 2D FISTA; the abscissa and ordinate are *<sup>α</sup><sup>I</sup>* and *β<sup>I</sup>* , respectively.

<span id="page-11-0"></span>![](remotesensing-14-00221-v2_assets/_page_11_Figure_2.jpeg)

**Figure 10.** Sidelobe reduction and resolution improvement as observed from the cross-sections of Figure [9a](#page-10-2),b for an ordinate with two isolated targets.

To show the functions of DPI suppression as that in (8) and amplitude compensation as that in (13), the imaging results obtained by 2D IFFT without DPI suppression and by 2D FISTA without amplitude compensation are shown in Figure [11.](#page-11-1) It can be observed by comparing Figures [9a](#page-10-2) and [11a](#page-11-1) that the DPI has negative influence on target imaging. As indicated by the red rectangle in Figure [11a](#page-11-1), some artifacts are generated by the DPI. It can also be observed by comparing Figures [9b](#page-10-2) and [11b](#page-11-1) that, as the signal obtained without amplitude compensation is not exactly consistent with the model established in (20), although the influence is not obvious, the imaging result has more artifacts than that obtained with amplitude compensation.

<span id="page-11-1"></span>![](remotesensing-14-00221-v2_assets/_page_11_Figure_5.jpeg)

**Figure 11.** Imaging results of the mountainous area in Besançon obtained by (**a**) 2D IFFT without DPI suppression as that in (8) and (**b**) 2D FISTA without amplitude compensation as that in (13).

Based on the image obtained by 2D FISTA as shown in Figure [9b](#page-10-2), the MF-PB-SAR images on the *α-o-β* plane (the scene size is included in Figure [7a](#page-8-0), hence the feasibility of signal approximations) and on *x-o-y* plane are obtained by solving (26) and using the linear interpolation method, as shown in Figure [12.](#page-12-0) It can be observed that the abscissa/ordinate of Figure [12](#page-12-0) are magnified/minified as compared to Figure [9b](#page-10-2), matching the ground scale of the actual scene. To assess the imaging performance, the obtained MF-PB-SAR image on the *x-o-y* plane is overlaid above the aerial picture and the digital elevation model (DEM), as illuminated in Figure [13,](#page-12-1) where the abscissa of the obtained image is rotated to be parallel to the satellite flight path. It can be seen that the obtained image matches well with the real scene: the mountains, man-made structures in the river shores (as indicated by rectangles), and cliff (as indicated by the arrow) can be identified.

<span id="page-12-0"></span>![](remotesensing-14-00221-v2_assets/_page_12_Figure_2.jpeg)

**Figure 12.** MF-PB-SAR images of the mountainous area in Besançon on (**a**) the *α-o-β* plane and (**b**) the *x-o-y* plane, obtained by the linear interpolation process.

<span id="page-12-1"></span>![](remotesensing-14-00221-v2_assets/_page_12_Figure_4.jpeg)

**Figure 13.** MF-PB-SAR image of the mountainous area in Besançon during an ascending pass with the satellite beam facing east, overlaid with (**a**) the aerial picture provided by OpenStreetMap and (**b**) the digital elevation model (DEM).

The second experiment we conducted is at an urban area in Paris, France, as shown in Figure [14.](#page-12-2) This aera contains abundant targets, e.g., building, street, and park, for imaging and the landmark of Paris, Eiffel Tower, is about 5.73 km from the experiment site, as indicated by the red star in Figure [14b](#page-12-2). During the measurement, the ascending pass of Sentinel-1 illuminates the city from the west, so that the surveillance antenna is facing eastward. The processing parameters are: *<sup>ϕ</sup>* = 52◦ , *χ* = 60, *Nr* = 2401, *P* = 275, and *T* = 688.88 µs (i.e., the IW 2 signal fragment is selected in this experiment).

<span id="page-12-2"></span>![](remotesensing-14-00221-v2_assets/_page_12_Picture_7.jpeg)

![](remotesensing-14-00221-v2_assets/_page_12_Figure_8.jpeg)

**Figure 14.** (**a**) Setup of the experiment conducted in Paris, France, at the Mont Valerien location and (**b**) the aerial picture of the imaging scene, where the experiment site is indicated by the red nail.

Figure [15a](#page-13-0),b show the imaging results obtained by 2D FISTA on the *α-o-β* plane (the scene size is still included in Figure [7\)](#page-8-0) and the *x-o-y* plane, respectively. It can be seen that the images are well focused, and different ground features can be easily observed. By overlaying the MF-PB-SAR image on the *x-o-y* plane with the aerial picture provided by OpenStreetMap, as shown in Figure [16,](#page-13-1) the imaging result can be verified: long street (indicated by the rectangle), tall buildings (indicated by the circles), river-shore man-made structure, park (indicated by the polygon), and the Eiffel Tower match well with the actual scene.

<span id="page-13-0"></span>![](remotesensing-14-00221-v2_assets/_page_13_Figure_3.jpeg)

**Figure 15.** MF-PB-SAR images of the urban area in Paris (**a**) on the *α-o-β* plane and (**b**) on the *x-o-y* plane, obtained by the 2D FISTA-based imaging method.

<span id="page-13-1"></span>![](remotesensing-14-00221-v2_assets/_page_13_Picture_5.jpeg)

![](remotesensing-14-00221-v2_assets/_page_13_Figure_6.jpeg)

**Figure 16.** MF-PB-SAR image of the urban area in Paris, overlaid with the aerial picture.

The third experiment we conducted is at Spitsbergen, Norway, close to the North Pole, as shown in Figure [17.](#page-14-0) Different from previous two experiments, EW illumination signal with a PRI of *T* = 613.25 µs are sampled and used for target imaging in this case. Other processing parameters are: *<sup>ϕ</sup>* = 45◦ , *χ* = 60, *N<sup>r</sup>* = 3201 (to achieve a longer detection range than *N<sup>r</sup>* = 2401), and *P* = 201. Moreover, to verify the stability and repeatability of the developed system, two datasets were sampled with an interval of 12 days (i.e., the period of the satellite) at 22 September and 4 October 2021.

<span id="page-14-0"></span>![](remotesensing-14-00221-v2_assets/_page_14_Picture_2.jpeg)

![](remotesensing-14-00221-v2_assets/_page_14_Figure_3.jpeg)

**Figure 17.** Setup of the experiment conducted in Spitsbergen, Norway. The system is fixed on the same position for a period of 12 days to show its stability and repeatability.

The imaging results at two different dates obtained by the 2D FISTA-based imaging method on the *α-o-β* plane (the scene size is still included in Figure [7\)](#page-8-0) and the *x-o-y* plane are shown in Figure [18.](#page-14-1) It can be seen that multiple snow mountains can be well imaged and the imaging results corresponding to two different dates are similar to each other, demonstrating the stability of the developed system. Figure [19](#page-15-2) shows the overlay between the MF-PB-SAR image (colorful) and the SAR image (grey) generated by Sentinel-1 during a pass at 3 October. It can be learned that the match is reasonable, and the obtained image can show different scattering properties of the mountains from a bistatic angle. It should be mentioned that, although the measurements at two different dates allow for phase comparison in the context of differential interferometry process, detailed analysis is ongoing.

<span id="page-14-1"></span>![](remotesensing-14-00221-v2_assets/_page_14_Figure_6.jpeg)

**Figure 18.** MF-PB-SAR images of the snow mountains in Spitsbergen (**a**,**b**) on the *α-o-β* plane and (**c**,**d**) on the *x-o-y* plane. The left sub-figures and right sub-figures correspond to the data sampled in 22 September and 4 October, respectively.

<span id="page-15-2"></span>![](remotesensing-14-00221-v2_assets/_page_15_Picture_2.jpeg)

**Figure 19.** Overlay between the MF-PB-SAR image obtained in Spitsbergen and the SAR image generated by Sentinel-1.

# <span id="page-15-1"></span>**5. Conclusions**

By using commercial-off-the-shelf software-defined radio hardware, a passive bistatic synthetic aperture radar using the C-band SAR satellite, Sentinel-1, as its emitting source has been developed and validated, with no need for accurate time and position synchronization between the satellite in space and the fixed receiver on the ground. Its system structure, signal model, imaging geometry, signal pre-processing method, and approximation-based effective target imaging methods have been introduced in this paper. Experiments in mountainous and urban areas have been conducted, and the imaging results have shown that the developed system and the proposed methods can obtain well-focused images that match the actual local scene in a range of several kilometers. Running the full data acquisition on a Raspberry Pi 4 single-board computer makes the system deployable for autonomous remote sensing measurements. Data acquisition and processing software is available at [https://github.com/jmfriedt/sentinel1\\_pbr](https://github.com/jmfriedt/sentinel1_pbr) (accessed on 1 November 2021). In the future, high-resolution target imaging methods that combine multiple signal fragments and differential interferometry processing methods will be studied, and the application of the developed MF-PB-SAR system, such as the displacement monitoring of mountains, buildings, and towers, will be carried out.

**Author Contributions:** J.-M.F. proposed the idea, conducted the experiments, analyzed the data, and helped to write the manuscript; W.F. established the signal model, proposed the processing methods, and wrote the manuscript; P.W. helped to write the manuscript and gave suggestions on the processing methods. All authors have read and agreed to the published version of the manuscript.

**Funding:** This research was funded by National Natural Science Foundation of China under grant number 62001507 and Young Talent fund of University Association for Science and Technology in Shaanxi, China under grant number 20210106. The APC and the SDR hardware were funded by the French Space Agency CNES under grant number R-S18/LN-0001-036. The trip to Spitsbergen was funded by the French Paul Emile Victor Polar Institute IPEV as part of the PRISM grant.

**Institutional Review Board Statement:** Not applicable.

**Informed Consent Statement:** Not applicable.

**Data Availability Statement:** [https://github.com/jmfriedt/sentinel1\\_pbr](https://github.com/jmfriedt/sentinel1_pbr)(accessed on 1 November 2021).

**Acknowledgments:** The antennas were fabricated at the mechanical workshop of FEMTO-ST (Besançon, France) by P. Abbe and V. Tissot.

**Conflicts of Interest:** The authors declare no conflict of interest.

- <span id="page-15-0"></span>1. Griffiths, H.D.; Baker, C.J. *An Introduction to Passive Radar*; Artech House: Norwood, MA, USA, 2017.

- <span id="page-16-0"></span>2. Huang, C.; Li, Z.; Lou, M.; Qiu, X.; An, H.; Wu, J.; Yang, J.; Huang, W. BeiDou-Based Passive Radar Vessel Target Detection: Method and Experiment via Long-Time Optimized Integration. *Remote Sens.* **2021**, *13*, 3933. [\[CrossRef\]](http://doi.org/10.3390/rs13193933)
- 3. Feng, W.; Friedt, J.-M.; Cherniak, G.; Sato, M. Batch Compressive Sensing for Passive Radar Range-Doppler Map Generation. *IEEE Trans. Aerosp. Electron. Syst.* **2019**, *55*, 3090–3102. [\[CrossRef\]](http://doi.org/10.1109/TAES.2019.2897474)
- 4. Fang, Y.; Atkinson, G.; Sayin, A.; Chen, J.; Wang, P.; Antoniou, M.; Cherniakov, M. Improved Passive SAR Imaging with DVB-T Transmissions. *IEEE Trans. Geosci. Remote Sens.* **2020**, *58*, 5066–5076. [\[CrossRef\]](http://doi.org/10.1109/TGRS.2020.2972156)
- 5. Qiu, W.; Giusti, E.; Bacci, A.; Martorella, M.; Berizzi, F.; Zhao, H.; Fu, Q. Compressive sensing–based algorithm for passive bistatic ISAR with DVB-T signals. *IEEE Trans. Aerosp. Electron. Syst.* **2015**, *51*, 2166–2180. [\[CrossRef\]](http://doi.org/10.1109/TAES.2015.130761)
- 6. Feng, W.; Friedt, J.-M.; Nico, G.; Wang, S.; Martin, G.; Sato, M. Passive Bistatic Ground-Based Synthetic Aperture Radar: Concept, System, and Experiment Results. *Remote Sens.* **2019**, *11*, 1753. [\[CrossRef\]](http://doi.org/10.3390/rs11151753)
- <span id="page-16-1"></span>7. Liu, F.; Antoniou, M.; Zeng, Z.; Cherniakov, M. Coherent Change Detection Using Passive GNSS-Based BSAR: Experimental Proof of Concept. *IEEE Trans. Geosci. Remote Sens.* **2013**, *51*, 4544–4555. [\[CrossRef\]](http://doi.org/10.1109/TGRS.2012.2231082)
- <span id="page-16-2"></span>8. Feng, W.; Friedt, J.-M.; Cherniak, G.; Sato, M. Passive Radar Imaging by Filling Gaps Between ISDB Digital TV Channels. *IEEE J. Sel. Top. Appl. Earth Obs. Remote Sens.* **2019**, *12*, 2055–2068. [\[CrossRef\]](http://doi.org/10.1109/JSTARS.2019.2891114)
- 9. Gromek, D.; Kulpa, K.; Samczynski, P. Experimental Results of Passive SAR Imaging Using DVB-T Illuminators of Opportunity. *IEEE Geosci. Remote Sens. Lett.* **2016**, *13*, 1124–1128. [\[CrossRef\]](http://doi.org/10.1109/LGRS.2016.2571901)
- 10. Gromek, D.; Radecki, K.; Drozdowicz, J.; Samczy ´nski, P.; Szabatin, J. Passive SAR imaging using DVB-T illumination for airborne applications. *IET Radar Sonar Navig.* **2019**, *13*, 213–221. [\[CrossRef\]](http://doi.org/10.1049/iet-rsn.2018.5123)
- <span id="page-16-3"></span>11. Feng, W.; Friedt, J.; Cherniak, G.; Hu, Z.; Sato, M. Direct path interference suppression for short-range passive bistatic synthetic aperture radar imaging based on atomic norm minimisation and Vandermonde decomposition. *IET Radar Sonar Navig.* **2019**, *13*, 1171–1179. [\[CrossRef\]](http://doi.org/10.1049/iet-rsn.2018.5214)
- <span id="page-16-4"></span>12. Krysik, P.; Maslikowski, L.; Samczynski, P.; Kurowska, A. Bistatic Ground-Based Passive SAR Imaging Using TerraSAR-X as An Illuminator of Opportunity. In Proceedings of the IEEE International Conference on Radar, Adelaide, SA, Australia, 9–12 September 2013; pp. 39–42.
- <span id="page-16-5"></span>13. Zhang, H.; Deng, Y.; Wang, R.; Li, N.; Zhao, S.; Hong, F.; Wu, L.; Loffeld, O. Spaceborne/Stationary Bistatic SAR Imaging with TerraSAR-X as an Illuminator in Staring-Spotlight Mode. *IEEE Trans. Geosci. Remote Sens.* **2016**, *54*, 5203–5216. [\[CrossRef\]](http://doi.org/10.1109/TGRS.2016.2558294)
- <span id="page-16-6"></span>14. Ma, H.; Antoniou, M.; Cherniakov, M. Passive GNSS-Based SAR Resolution Improvement Using Joint Galileo E5 Signals. *IEEE Geosci. Remote Sens. Lett.* **2015**, *12*, 1640–1644. [\[CrossRef\]](http://doi.org/10.1109/LGRS.2015.2417594)
- <span id="page-16-7"></span>15. Liu, F.; Fan, X.; Zhang, T.; Liu, Q. GNSS-Based SAR Interferometry for 3-D Deformation Retrieval: Algorithms and Feasibility Study. *IEEE Trans. Geosci. Remote Sens.* **2018**, *56*, 5736–5748. [\[CrossRef\]](http://doi.org/10.1109/TGRS.2018.2825220)
- <span id="page-16-8"></span>16. Anghel, A.; Cacoveanu, R.; Datcu, M. Repeat-Pass Spaceborne Transmitter-Stationary Receiver Bistatic Sar Interferometry— First Results. In Proceedings of the IGARSS 2018—2018 IEEE International Geoscience and Remote Sensing Symposium, Valencia, Spain, 22–27 July 2018; IEEE: Valencia, Spain, 2018; pp. 3651–3654.
- <span id="page-16-9"></span>17. Anghel, A.; Cacoveanu, R.; Moldovan, A.-S.; Rommen, B.; Datcu, M. COBIS: Opportunistic C-Band Bistatic SAR Differential Interferometry. *IEEE J. Sel. Top. Appl. Earth Obs. Remote Sens.* **2019**, *12*, 3980–3998. [\[CrossRef\]](http://doi.org/10.1109/JSTARS.2019.2939194)
- <span id="page-16-10"></span>18. Rosu, F.; Anghel, A.; Cacoveanu, R.; Rommen, B.; Datcu, M. Multiaperture Focusing for Spaceborne Transmitter/Ground-Based Receiver Bistatic SAR. *IEEE J. Sel. Top. Appl. Earth Obs. Remote Sens.* **2020**, *13*, 5823–5832. [\[CrossRef\]](http://doi.org/10.1109/JSTARS.2020.3025058)
- <span id="page-16-11"></span>19. Focsa, A.; Anghel, A.; Datcu, M. A Compressive-Sensing Approach for Opportunistic Bistatic SAR Imaging Enhancement by Harnessing Sparse Multiaperture Data. *IEEE Trans. Geosci. Remote Sens.* **2022**, *60*, 1–14. [\[CrossRef\]](http://doi.org/10.1109/TGRS.2021.3071861)
- <span id="page-16-12"></span>20. Meier, J.; Kelley, R.; Isom, B.M.; Yeary, M.; Palmer, R.D. Leveraging Software-Defined Radio Techniques in Multichannel Digital Weather Radar Receiver Design. *IEEE Trans. Instrum. Meas.* **2012**, *61*, 1571–1582. [\[CrossRef\]](http://doi.org/10.1109/TIM.2011.2178670)
- <span id="page-16-13"></span>21. Prager, S.; Thrivikraman, T.; Haynes, M.S.; Stang, J.; Hawkins, D.; Moghaddam, M. Ultrawideband Synthesis for High-Range-Resolution Software-Defined Radar. *IEEE Trans. Instrum. Meas.* **2020**, *69*, 3789–3803. [\[CrossRef\]](http://doi.org/10.1109/TIM.2019.2937423)
- <span id="page-16-14"></span>22. Feng, W.; Friedt, J.-M.; Wan, P. SDR-Implemented Ground-Based Interferometric Radar for Displacement Measurement. *IEEE Trans. Instrum. Meas.* **2021**, *70*, 1–18. [\[CrossRef\]](http://doi.org/10.1109/TIM.2021.3069805)
- <span id="page-16-15"></span>23. Available online: [https://www.esa.int/Applications/Observing\\_the\\_Earth/Copernicus](https://www.esa.int/Applications/Observing_the_Earth/Copernicus) (accessed on 31 October 2021).
- <span id="page-16-17"></span><span id="page-16-16"></span>24. Available online: <https://heavens-above.com/> (accessed on 31 October 2021).
- 25. Balanis, C.A. *Antenna Theory: Analysis and Design*; John Wiley & Sons: Hoboken, NJ, USA, 2015.
- <span id="page-16-18"></span>26. Fortuny-Guasch, J. A Fast and Accurate Far-Field Pseudopolar Format Radar Imaging Algorithm. *IEEE Trans. Geosci. Remote Sens.* **2009**, *47*, 1187–1196. [\[CrossRef\]](http://doi.org/10.1109/TGRS.2008.2007908)
- <span id="page-16-19"></span>27. Han, K.; Wang, Y.; Chang, X.; Tan, W.; Hong, W. Generalized pseudopolar format algorithm for radar imaging with highly suboptimal aperture length. *Sci. China Inf. Sci.* **2014**, *58*, 1–15. [\[CrossRef\]](http://doi.org/10.1007/s11432-014-5224-3)
- <span id="page-16-20"></span>28. Bi, H.; Bi, G.; Zhang, B.; Hong, W.; Wu, Y. From Theory to Application: Real-Time Sparse SAR Imaging. *IEEE Trans. Geosci. Remote Sens.* **2020**, *58*, 2928–2936. [\[CrossRef\]](http://doi.org/10.1109/TGRS.2019.2958067)
- <span id="page-16-21"></span>29. Fang, J.; Xu, Z.; Zhang, B.; Hong, W.; Wu, Y. Fast Compressed Sensing SAR Imaging Based on Approximated Observation. *IEEE J. Sel. Top. Appl. Earth Obs. Remote Sens.* **2014**, *7*, 352–363. [\[CrossRef\]](http://doi.org/10.1109/JSTARS.2013.2263309)
- <span id="page-16-22"></span>30. Li, S.; Zhao, G.; Li, H.; Ren, B.; Hu, W.; Liu, Y.; Yu, W.; Sun, H. Near-Field Radar Imaging via Compressive Sensing. *IEEE Trans. Antennas Propag.* **2014**, *63*, 828–833. [\[CrossRef\]](http://doi.org/10.1109/TAP.2014.2381262)