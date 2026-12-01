#!/usr/bin/env python3
"""Generate the six cumulative live diagrams and the direct HackRF variant."""
from build_grc import Graph, Literal, ROOT, FlowYaml, state, preprocess, preprocess_variables
import yaml


STAGES = ("acquisition", "channelization", "demodulation", "measurands",
          "alerting", "archive")


def filename(stage, hardware=False):
    return "fm_live_hackrf" if hardware else f"fm_live_{stage:02d}_{STAGES[stage-1]}"


class LiveGraph(Graph):
    def add(self, kind, block_id, x, y, **params):
        self.doc["blocks"].append(dict(name=block_id, id=kind, parameters=params,
                                       states=state(x, y)))
        return block_id

    def save(self):
        folder = ROOT/("grc" if self.unified else "grc/live")
        folder.mkdir(exist_ok=True)
        target = folder/f"{self.name}.grc"
        if self.unified and target.is_file():
            # Preserve canvas placement even when GRC saved a graph with missing wires.
            old = yaml.safe_load(target.read_text())
            placed = {block["name"]: block["states"] for block in old.get("blocks", ())}
            for entry in self.doc["blocks"]:
                if entry["name"] in placed:
                    for key in ("coordinate", "rotation"):
                        if key in placed[entry["name"]]:
                            entry["states"][key] = placed[entry["name"]][key]
            for key in ("coordinate", "rotation"):
                if key in old.get("options", {}).get("states", {}):
                    self.doc["options"]["states"][key] = old["options"]["states"][key]
        if self.unified:
            for entry in self.doc["blocks"]:
                for key, value in entry["parameters"].items():
                    if isinstance(value, str) and key not in ("source_code", "_source_code"):
                        entry["parameters"][key] = (value.replace("fm_lab.", "full_support.lab.")
                                                    .replace("fm_live.", "full_support.live."))
        target.write_text(yaml.dump(
            self.doc, Dumper=FlowYaml, sort_keys=False, allow_unicode=True, width=95))

    def custom(self, name, cls, x, y, args=""):
        if self.unified:
            w = self.signature_window
            signatures = {
                "TrackLive": ("sync_block", f"[(np.complex64, {w})]", f"[(np.complex64, {w})]",
                              (), (), "02 · NCO tracking"),
                "MeasureLive": ("sync_block", f"[(np.float32, {w}), (np.float32, {w}), (np.complex64, {w})]",
                                "[np.float32]", (), ("windows",), "04 · Windowed measurands"),
                "RulesLive": ("basic_block", "[]", "[]", ("windows",), ("decisions",),
                              "05 · Rule evaluation and simulated alerts"),
                "ArchiveLive": ("basic_block", "[]", "[]", ("decisions",), (),
                                "06 · Continuous report and SigMF clips"),
            }
            base, ins, outs, messages_in, messages_out, title = signatures[cls]
            ports = "".join(
                f"        self.message_port_register_{direction}(pmt.intern({port!r}))\n"
                for direction, keys in (("in", messages_in), ("out", messages_out))
                for port in keys)
            return self.add("epy_block", name, x, y, runtime="True", _source_code=Literal(
                "from gnuradio import gr\nimport numpy as np\nimport pmt\n\n\n"
                f"class blk(gr.{base}):\n"
                "    def __new__(cls, runtime=False):\n"
                "        # GRC probes only the signatures before loading embedded modules.\n"
                "        if runtime:\n"
                "            from fm_pipeline_full_full_support import live\n"
                f"            return live.{cls}({args})\n"
                "        return super().__new__(cls)\n\n"
                "    def __init__(self, runtime=False):\n"
                f"        super().__init__({title!r}, in_sig={ins}, out_sig={outs})\n"
                +ports))
        return self.add("epy_block", name, x, y, _source_code=Literal(
            f"import fm_live\n\n\nclass blk(fm_live.{cls}):\n"
            f"    def __init__(self):\n        super().__init__({args})\n"))

    def fft(self, name, label, x, y, tab, fc, bw, is_mpx=False):
        return self.add("qtgui_freq_sink_x", name, x, y, type="float" if is_mpx else "complex",
                        name=label, fc=fc, bw=bw, fftsize="4096" if tab else "8192",
                        gui_hint=f"views@{tab}: 0,0,1,1", average="0.2", grid="True",
                        freqhalf="False" if is_mpx else "True", autoscale="True")

    def scope(self, name, label, x, y, tab, rate, points, unit, ymin, ymax, row=0):
        # name is the GRC block ID and the label is what Qt displays.
        return self.add("qtgui_time_sink_x", name, x, y, type="float", name=label,
                        gui_hint=f"views@{tab}: {row},0,1,1", srate=str(rate), size=str(points),
                        yunit=unit, ymin=str(ymin), ymax=str(ymax), grid="True")

def create(level, hardware=False, unified=False, embedded_support=None, signature_window=None):
    name = "fm_pipeline_full" if unified else filename(level, hardware)
    title = ("FM · Complete pipeline" if unified else
             f"Continuous FM · {'HackRF RX' if hardware else str(level).zfill(2)+' '+STAGES[level-1]}")
    imports = "import math\nfrom gnuradio.fft import window"
    if not unified:
        imports = "import fm_lab\nimport fm_live\n"+imports
    g = LiveGraph(name, title, "Continuous pipeline from input IQ to archived evidence.",
                  imports)
    g.unified = unified
    g.signature_window = signature_window
    if unified:
        assert embedded_support and signature_window
        g.add("epy_module", "full_support", 104, 680, source_code=Literal(embedded_support))
    g.doc["options"]["parameters"]["generate_options"] = "qt_gui"
    tab_labels = ["Wideband", "FM channel", "MPX and audio", "Measurands"][:min(level, 4)]
    g.add("qtgui_tab_widget", "views", 700, 16, num_tabs=str(len(tab_labels)),
          **{f"label{i}": label for i, label in enumerate(tab_labels)})
    g.var("cfg", "full_support.unified.graph_config()" if unified else f"fm_live.config({hardware})", 16)
    g.var("rate_wide", "cfg['sample_rate']", 295)
    g.var("rate_channel", "fm_lab.CHANNEL_RATE", 550)
    g.var("offset_hz", "cfg['station_hz']-cfg['center_hz']", 780)
    preprocess_variables(g)
    if unified:
        wide = g.add("epy_block", "selected_source", 16, 275, cfg="cfg",
                     _source_code=Literal("""from gnuradio import gr
import numpy as np


class blk(gr.sync_block):
    \"\"\"One native source, selected with --real, --synth, or --database.\"\"\"

    def __new__(cls, cfg=None):
        # GRC calls blk() without arguments to inspect ports. It does not open hardware while editing.
        # At runtime, the factory returns a native hierarchical block rather than a Python IQ loop.
        if cfg is not None:
            from fm_pipeline_full_full_support import unified
            return unified.Source(cfg)
        return super().__new__(cls)

    def __init__(self, cfg=None):
        super().__init__("01 · Soapy RX or SigMF replay", in_sig=None, out_sig=[np.complex64])
"""))
    elif hardware:
        wide = g.add("soapy_hackrf_source", "rx_soapy", 16, 275, type="fc32",
                     samp_rate="rate_wide", center_freq="cfg['center_hz']",
                     bandwidth="cfg['analog_bandwidth_hz']", amp="False",
                     gain="cfg['lna_db']", vga="cfg['vga_db']")
    else:
        reader = g.add("blocks_file_source", "sigmf_iq_loop", 16, 275,
                       file="fm_lab.path('source.sigmf-data')", type="byte", vlen="2",
                       repeat="True", length="cfg['loop_samples']")
        convert = g.add("blocks_interleaved_char_to_complex", "iq_cf32", 297, 275,
                        vector_input="True", scale_factor="128.0")
        wide = g.add("blocks_throttle2", "replay_clock", 557, 275, type="complex",
                     samples_per_second="rate_wide", limit="time", maximum="0.005")
        g.link(reader, convert, wide)
    conditioned = preprocess(g, wide, 820, 275)
    wide_fft = g.add("qtgui_freq_sink_x", "wide_fft", 1980, 275, type="complex",
                     name="Wideband spectrum · DC and I/Q image",
                     fc="cfg['center_hz']", bw="rate_wide", fftsize="8192",
                     nconnections="2", label1="Raw IQ", label2="After DC and I/Q correction",
                     color1="blue", color2="red", gui_hint="views@0: 0,0,1,1",
                     average="0.2", grid="True", ymin="-120", ymax="0")
    g.link(wide, (wide_fft, 0))
    g.link(conditioned, (wide_fft, 1))
    power1 = g.add("blocks_complex_to_mag_squared", "wide_mag2", 830, 625)
    group1 = g.add("blocks_integrate_xx", "wide_sum_1000", 1105, 625, type="float", decim="1000")
    group2 = g.add("blocks_integrate_xx", "wide_sum_20ms", 1370, 625,
                   type="float", decim="rate_wide//50000")
    mean1 = g.add("blocks_multiply_const_xx", "wide_mean", 1645, 625, type="float", const="50/rate_wide")
    g.link(wide, power1, group1, group2, mean1,
           g.scope("wide_level", "Raw IQ digital power", 1920, 625, 0, 50, 100, "rel.", 0, 2, 1))
    if level == 1:
        g.save()
        return

    ddc = g.add("freq_xlating_fir_filter_xxx", "tune_to_channel", 830, 855, type="ccf",
                center_freq="offset_hz", samp_rate="rate_wide", decim="rate_wide//fm_live.TUNE_RATE",
                taps="firdes.low_pass_2(1.0,rate_wide,450e3,350e3,55,window.WIN_KAISER)")
    sharp = g.add("low_pass_filter", "channel_select", 1105, 855, type="fir_filter_ccf",
                  samp_rate="fm_live.TUNE_RATE", decim="5", cutoff_freq="115e3", width="30e3",
                  win="window.WIN_KAISER")
    frame = g.vector("tracking_input", "complex", 1380, 855)
    track = g.custom("track_live", "TrackLive", 1655, 855)
    unwrap = g.vector("channel_stream", "complex", 1930, 855, inverse=True)
    g.link(conditioned, ddc, sharp, frame, track, unwrap)
    g.link(unwrap, g.fft("channel_fft", "Main channel spectrum", 2205, 855, 1,
                         "cfg['station_hz']", "rate_channel"))
    if level == 2:
        g.save()
        return

    mpx = g.add("analog_quadrature_demod_cf", "fm_to_mpx", 2205, 975,
                gain="rate_channel/(2*math.pi)")
    g.link(unwrap, mpx, g.fft("mpx_fft", "MPX spectrum · 19 kHz pilot and 57 kHz band",
                             2480, 975, 2, "0", "rate_channel", is_mpx=True))
    audio = g.add("low_pass_filter", "mono_filter", 2480, 1195,
                  type="fir_filter_fff", decim="8", samp_rate="rate_channel",
                  cutoff_freq="15e3", width="3e3")
    audio_de = g.add("analog_fm_deemph", "mono_deemphasis", 2755, 1195, samp_rate="50e3", tau="75e-6")
    scale = g.add("blocks_multiply_const_xx", "normalize_audio", 3020, 1195,
                  type="float", const="1.0/75000")
    g.link(mpx, audio, audio_de, scale,
           g.scope("audio_preview", "Mono audio · time domain", 3290, 1195,
                   2, 50000, 1024, "rel.", -1, 1, 1))
    if level == 3:
        g.save()
        return

    mpx_frame = g.vector("mpx_windows", "float", 2480, 1465)
    power_frame = g.add("blocks_complex_to_mag_squared", "iq_power_windows",
                        2205, 1465, vlen="fm_lab.WINDOW")
    metrics = g.custom("measure_live", "MeasureLive", 2755, 1465,
                       f"publish={level >= 5}, include_iq={level >= 6}")
    g.link(mpx, mpx_frame, (metrics, 0))
    g.link(track, power_frame, (metrics, 1))
    g.link(track, (metrics, 2))
    g.link(metrics, g.scope("peak_over_time", "Peak deviation per window · NaN if invalid",
                            3030, 1465, 3, 50, 100, "kHz", 0, 185))
    if level >= 5:
        rule = g.custom("evaluate_live", "RulesLive", 3030, 1700, f"publish={level >= 6}")
        g.link((metrics, "windows"), (rule, "windows"))
    if level == 6:
        report = g.custom("archive_live", "ArchiveLive", 3310, 1700)
        g.link((rule, "decisions"), (report, "decisions"))
    g.save()


if __name__ == "__main__":
    for n in range(1, 7):
        create(n)
    create(6, hardware=True)
