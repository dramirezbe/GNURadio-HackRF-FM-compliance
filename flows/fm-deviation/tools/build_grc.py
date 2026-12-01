#!/usr/bin/env python3
"""Regenerate the checked-in, editable GNU Radio Companion diagrams."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]


class Literal(str):
    pass


class FlowYaml(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


FlowYaml.add_representer(Literal, lambda d, x: d.represent_scalar(
    "tag:yaml.org,2002:str", x, style="|"))


def state(x, y):
    return dict(coordinate=[x, y], rotation=0, state="enabled")


class Graph:
    def __init__(self, name, title, description, imports="import fm_lab"):
        self.name = name
        self.doc = dict(
            options=dict(parameters=dict(id=name, title=title, author="", copyright="",
                                          description=description,
                                          generate_options="no_gui", output_language="python",
                                          gen_linking="dynamic", thread_safe_setters="",
                                          run_options="run", catch_exceptions="True",
                                          run_command="{python} -u {filename}", hier_block_src_path=".:"),
                         states=state(16, 16)),
            blocks=[], connections=[], metadata=dict(file_format=1))
        self.add("import", "lab_imports", 340, 16, imports=imports)

    def add(self, kind, name, x, y, **kw):
        self.doc["blocks"].append(dict(name=name, id=kind, parameters=kw, states=state(x, y)))
        return name

    def var(self, name, value, x, y=120):
        return self.add("variable", name, x, y, value=value)

    def source(self, name, filename, typ, x, y):
        return self.add("blocks_file_source", name, x, y, file=f"fm_lab.path('{filename}')",
                        type=typ, repeat="False")

    def sink(self, name, filename, typ, x, y):
        return self.add("blocks_file_sink", name, x, y, file=f"fm_lab.path('{filename}')", type=typ)

    def epy(self, name, cls, x, y):
        return self.add("epy_block", name, x, y, _source_code=Literal(
            f"import fm_blocks\n\n\nclass blk(fm_blocks.{cls}):\n"
            f"    def __init__(self):\n        super().__init__()\n"))

    def vector(self, name, typ, x, y, inverse=False):
        return self.add("blocks_vector_to_stream" if inverse else "blocks_stream_to_vector",
                        name, x, y, type=typ, num_items="fm_lab.WINDOW")

    def link(self, *blocks):
        for a, b in zip(blocks, blocks[1:]):
            src, out = a if isinstance(a, tuple) else (a, 0)
            dst, inp = b if isinstance(b, tuple) else (b, 0)
            self.doc["connections"].append([src, str(out), dst, str(inp)])

    def save(self):
        (ROOT/"grc"/f"{self.name}.grc").write_text(
            yaml.dump(self.doc, Dumper=FlowYaml, sort_keys=False, allow_unicode=True, width=95))


def acquisition(hardware=False):
    name = "fm01b_acquire_hackrf" if hardware else "fm01_acquire_sigmf"
    desc = ("Bounded Soapy HackRF capture. Requires a connected receiver."
            if hardware else "Convert recorded or synthetic ci8 SigMF to complex wideband IQ.")
    g = Graph(name, "01b Soapy HackRF RX acquisition" if hardware else "01 SigMF acquisition", desc)
    g.var("cfg", "fm_lab.config('hackrf')" if hardware else "fm_lab.config()", 16)
    g.var("rate_wide", "cfg['sample_rate']", 260)
    if hardware:
        s = g.add("soapy_hackrf_source", "hackrf_rx", 16, 245, type="fc32",
                  samp_rate="rate_wide", center_freq="cfg['center_hz']",
                  bandwidth="cfg['analog_bandwidth_hz']", amp="False",
                  gain="cfg['lna_db']", vga="cfg['vga_db']")
        b = g.add("blocks_head", "capture_limit", 290, 245, type="complex",
                  num_items="round(rate_wide*cfg['seconds'])")
    else:
        s = g.source("sigmf_data", "source.sigmf-data", "byte", 16, 245)
        b = g.add("blocks_interleaved_char_to_complex", "iq_signed_bytes", 290, 245,
                  scale_factor="128.0", vector_input="False")
    g.link(s, b, g.sink("wide_iq", "wide.c64", "complex", 550, 245))
    mag = g.add("blocks_complex_to_mag_squared", "instantaneous_power", 550, 430)
    partial = g.add("blocks_integrate_xx", "sum_1000", 795, 430,
                    type="float", decim="1000")
    integrate = g.add("blocks_integrate_xx", "sum_20ms", 1020, 430,
                      type="float", decim="rate_wide//50000")
    scale = g.add("blocks_multiply_const_xx", "average_20ms", 1245, 430,
                  type="float", const="50.0/rate_wide")
    g.link(b, mag, partial, integrate, scale,
           g.sink("wide_power", "wide_power.f32", "float", 1470, 430))
    g.save()


def preprocess(g, source, x, y):
    """DC selector and widely-linear IQ correction using GNU Radio core only."""
    dc = g.add("blocks_correctiq", "remove_dc_spike", x, y+155,
               comment="Remove DC Spike estimates and subtracts the I/Q bias near DC.")
    select = g.add("blocks_selector", "dc_bypass", x+225, y, type="complex",
                   num_outputs="1", input_index="int(cfg['remove_dc'])",
                   showports="False")
    direct = g.add("blocks_multiply_const_xx", "direct_iq", x+460, y,
                   type="complex", const="iq_scale")
    conj = g.add("blocks_conjugate_cc", "make_image", x+460, y+188)
    cancel = g.add("blocks_multiply_const_xx", "weight_image", x+700, y+188,
                   type="complex", const="-iq_image*iq_scale")
    add = g.add("blocks_add_xx", "iq_image_cancelled", x+935, y, type="complex")
    g.link(source, (select, 0))
    g.link(source, dc, (select, 1))
    g.link(select, direct, (add, 0))
    g.link(select, conj, cancel, (add, 1))
    return add


def preprocess_variables(g):
    g.var("iq_image", "fm_lab.iq_coeff(complex(cfg['iq_image_real'], cfg['iq_image_imag']))",
          1060, 95)
    g.var("iq_scale", "1.0/(1.0-abs(iq_image)**2)", 1370, 95)


def channelization():
    g = Graph("fm02_channelization_tracking", "02 Channelization and tracking",
              "FIR DDCs, a startup guard, and causal NCO tracking for the main channel.",
              "import fm_lab\nfrom gnuradio.fft import window")
    g.var("cfg", "fm_lab.config()", 16)
    g.var("rate_wide", "cfg['sample_rate']", 240)
    g.var("decim", "rate_wide//fm_lab.CHANNEL_RATE", 470)
    g.var("ddc_taps", "firdes.low_pass_2(1.0, rate_wide, 115e3, 30e3, 60, window.WIN_KAISER)", 760)
    preprocess_variables(g)
    src = g.source("wide_input", "wide.c64", "complex", 16, 245)
    corrected = preprocess(g, src, 280, 245)
    for label, freq, y in (("main", "station_hz", 245), ("adjacent", "adjacent_hz", 570)):
        ddc = g.add("freq_xlating_fir_filter_xxx", f"{label}_ddc", 1445, y,
                    type="ccf", decim="decim", taps="ddc_taps", samp_rate="rate_wide",
                    center_freq=f"cfg['{freq}']-cfg['center_hz']")
        guard = g.add("blocks_skiphead", f"{label}_guard", 1715, y,
                      type="complex", num_items="fm_lab.GUARD")
        g.link(corrected, ddc, guard)
        if label == "main":
            g.link(guard, g.vector("channel_windows", "complex", 1945, y),
                   g.epy("track_windows", "Track", 2165, y),
                   g.vector("unwrap_iq", "complex", 2405, y, inverse=True),
                   g.sink("channel_output", "channel.c64", "complex", 2625, y))
        else:
            g.link(guard, g.sink("adjacent_output", "adjacent.c64", "complex", 1945, y))
    g.save()


def demodulation():
    g = Graph("fm03_per_channel_demodulation", "03 Per-channel demodulation",
              "MPX in Hz, unsquelched IQ power, mono audio, and the RDS band.",
              "import fm_lab\nimport math")
    src = g.source("tracked_channel", "channel.c64", "complex", 16, 155)
    demod = g.add("analog_quadrature_demod_cf", "fm_discriminator", 300, 155,
                  gain="fm_lab.CHANNEL_RATE/(2*math.pi)")
    g.link(src, demod, g.sink("mpx_hz", "mpx.f32", "float", 570, 155))
    mag = g.add("blocks_complex_to_mag_squared", "channel_power", 300, 365)
    g.link(src, mag, g.sink("power_per_sample", "channel_power.f32", "float", 570, 365))
    low = g.add("low_pass_filter", "mono_and_decimation", 570, 525,
                type="fir_filter_fff", decim="8", samp_rate="fm_lab.CHANNEL_RATE",
                cutoff_freq="15e3", width="3e3")
    deemph = g.add("analog_fm_deemph", "listening_deemphasis", 845, 525,
                   samp_rate="50e3", tau="75e-6")
    scale = g.add("blocks_multiply_const_xx", "audio_scale", 1070, 525,
                  type="float", const="1.0/75000")
    g.link(demod, low, deemph, scale, g.sink("mono_audio", "audio_50k.f32", "float", 1300, 525))
    band = g.add("band_pass_filter", "around_57khz", 570, 790, type="fir_filter_fff",
                 decim="1", samp_rate="fm_lab.CHANNEL_RATE", low_cutoff_freq="54e3",
                 high_cutoff_freq="60e3", width="2e3")
    g.link(demod, band, g.sink("rds_diagnostic", "rds_band.f32", "float", 845, 790))
    g.save()


def measurements():
    g = Graph("fm04_compliance_measurands", "04 Measurand estimation",
              "20 ms windows, IQ quality checks, and exploratory uncalibrated measurands.")
    mpx = g.source("recover_mpx", "mpx.f32", "float", 16, 155)
    pwr = g.source("recover_power", "channel_power.f32", "float", 16, 370)
    meas = g.epy("measure_windows", "Measure", 590, 155)
    g.link(mpx, g.vector("mpx_windows", "float", 310, 155), (meas, 0))
    g.link(pwr, g.vector("power_windows", "float", 310, 370), (meas, 1))
    g.save()


def json_stage(name, title, description, filename, cls):
    g = Graph(name, title, description)
    g.link(g.source("ndjson_input", filename, "byte", 16, 155), g.epy("process_records", cls, 345, 155))
    g.save()


def main():
    acquisition()
    acquisition(hardware=True)
    channelization()
    demodulation()
    measurements()
    json_stage("fm05_rule_evaluation_alerting", "05 Rule evaluation and local alerts",
               "Simulated rule with hysteresis, persistence, and invalid-window handling.",
               "measurands.ndjson", "Rules")
    json_stage("fm06_reporting_evidence", "06 Reporting and evidence",
               "JSON report, SigMF clips, and SHA-256 manifest. No external notifications.",
               "decisions.ndjson", "Archive")


if __name__ == "__main__":
    main()
