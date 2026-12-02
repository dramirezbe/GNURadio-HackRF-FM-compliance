# Full FM RX DSP Pipeline Legacy

## 1. General pipeline

```mermaid
flowchart LR
    ANT["📡 Antenna<br/>50 Ω"] --> IQ["IQ i8<br/>[-128, 127]"]

    IQ --> BUF1["IQ buffer"]
    IQ --> BUF2["IQ buffer"]

    subgraph PSD_BRANCH["PSD branch"]
        direction LR
        BUF1 --> NORM1["Normalize<br/>÷128"]
        NORM1 -- "IQ balance" --> CPX1["complex double"]
        CPX1 --> EPSD["PSD engine"]
        EPSD --> COMP["compliance"]
    end

    subgraph AUDIO_BRANCH["Audio branch"]
        direction LR
        BUF2 --> NORM2["Normalize<br/>÷128"]
        NORM2 -- "IQ balance" --> CPX2["complex double"]
        CPX2 --> EAUD["Audio engine"]
        EAUD --> DEV["deviation<br/>+<br/>audio"]
    end
```

## 2. PSD engine

```mermaid
flowchart LR
    IN(["complex double"]) --> FFT

    subgraph WIN["window (per-window averaging)"]
        direction LR
        FFT["FFT"] --> MAG["|·|²<br/>Mag²"]
    end

    MAG --> WC["Window<br/>compensation"]
    WC --> DBM["dBFS → dBm<br/>@ 50 Ω"]
    DBM --> SPK["Spike<br/>removal"]
    SPK --> LOC["Localization<br/>(peak / channel detection)"]
```

## 3. Audio engine

```mermaid
flowchart LR
    IN(["complex double"]) --> FS["Station filter<br/>IIR, order 6"]

    FS -- "FM" --> PRE["Pre-decimator"]
    FS -- "AM" --> ENV["Envelope"]

    subgraph FM["FM demodulation"]
        direction LR
        PRE --> PD["Phase<br/>discriminator"]
        PD --> DEC48["Decimator<br/>48 kHz"]
        DEC48 --> LPF1["Audio LPF"]
        LPF1 --> FDEV["Frequency<br/>deviation"]
    end

    subgraph AM["AM demodulation"]
        direction LR
        ENV --> DEC["Decimator"]
        DEC --> LPF2["Audio LPF"]
        LPF2 --> MD["Modulation<br/>depth"]
    end

    LPF1 -. "audio" .-> OPUS1[["Opus / TCP"]]
    LPF2 -. "audio" .-> OPUS2[["Opus / TCP"]]
```

---

### Transcription notes

- **IQ i8 range:** the whiteboard reads `[-127, 128]`; a signed `int8` spans `[-128, 127]`. The diagram uses
  the correct range.
- **Station filter IIR, order 6:** the whiteboard's "IIR @6" means a 6th-order IIR filter.
- **48 kHz decimator:** the decimator outputs audio at 48 kHz, the usual audio rate.
- **Localization:** the sketch under the block shows peaks over a noise floor, with per-channel thresholds and
  markers.
- **IQ balance:** it sits between *Normalize* and *complex double* in both branches, so it is drawn as the
  label of that link.
