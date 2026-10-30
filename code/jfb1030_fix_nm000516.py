#!/usr/bin/env python3
"""nm000516 fixes, external review by J. Gadonneix (Oct 2026). Deterministic, idempotent; run from the dataset root:
    python3 code/jfb1030_fix_nm000516.py <dir with the recomputed 867ag events + summary.json>
The input dir is written by code/jfb1030_events_867ag.py (Voyager Job; reads the 5 OSF 867ag grasp_execute_1.xdf with the
converter's pyxdf 1.17.5, clock sync + dejitter defaults, as the 1.0.1 xw386 event fix did).
Item 1: `EKG+` typed ECG and `MKR1+`/`MKR2+` typed TRIG (were MISC) in every channels.tsv: these are the Micromed amplifier's
  ECG and marker inputs (channel labels of the Micromed LSL stream; the same lab's sibling release OSF e23v9 = NEMAR nm000479
  is typed this way). Values and units unchanged; ieeg.json channel counts recomputed from channels.tsv.
Item 2: the 5 runs added from OSF 867ag (Oct 2026) had events on the LSL clock (onset = marker LSL time - first Micromed LSL
  time; sample = round(onset x nominal rate)) while their events.json describes the recording's sample axis (as the xw386 runs
  since 1.0.1), and no EffectiveSamplingFrequencyLSL. Now: sample = Micromed sample nearest to the marker time stamp,
  onset = sample / SamplingFrequency, onset_lsl kept; EffectiveSamplingFrequencyLSL and RecordingSetup in _ieeg.json; the
  events.json onset_lsl text states the run's maximum difference. Coordinate space of the new sub-09/sub-10: not stated in
  OSF 867ag either (electrode_locations.csv, project page, authors' Preprocessing-sEEG code): coordsystem description aligned
  with the xw386 subjects."""
import csv, glob, io, json, os, sys

ROOT = os.getcwd(); EV = sys.argv[1]; changed = []
ADDED = {"sub-04_task-execute_run-2": "08", "sub-05_task-execute_run-2": "09", "sub-09_task-execute": "10",
         "sub-03_task-execute_run-2": "11", "sub-10_task-execute": "14"}


def rtsv(p):
    with open(p, newline="", encoding="utf-8") as f:
        r = list(csv.reader(f, delimiter="\t"))
    return r[0], r[1:]


def put(p, txt):
    if not os.path.exists(p) or open(p, encoding="utf-8").read() != txt:
        open(p, "w", encoding="utf-8").write(txt); changed.append(os.path.relpath(p, ROOT))


def wtsv(p, h, rows):
    buf = io.StringIO(); w = csv.writer(buf, delimiter="\t", lineterminator="\n"); w.writerow(h); w.writerows(rows); put(p, buf.getvalue())


def wjson(p, d):
    put(p, json.dumps(d, indent=2, ensure_ascii=False) + "\n")


TYPE = {"EKG+": ("ECG", "ECG input of the Micromed amplifier (stream label EKG+)"),
        "MKR1+": ("TRIG", "marker input of the Micromed amplifier (stream label MKR1+); content not documented by the release"),
        "MKR2+": ("TRIG", "marker input of the Micromed amplifier (stream label MKR2+); content not documented by the release")}
COUNT = (("ECOGChannelCount", "ECOG"), ("SEEGChannelCount", "SEEG"), ("EEGChannelCount", "EEG"), ("EOGChannelCount", "EOG"),
         ("ECGChannelCount", "ECG"), ("EMGChannelCount", "EMG"), ("MiscChannelCount", "MISC"), ("TriggerChannelCount", "TRIG"))
nt = 0
for ct in sorted(glob.glob(f"{ROOT}/sub-*/ieeg/*_channels.tsv")):
    h, rows = rtsv(ct)
    ti, di = h.index("type"), h.index("description")
    for r in rows:
        if r[0] in TYPE and r[ti] != TYPE[r[0]][0]:
            r[ti], r[di] = TYPE[r[0]]; nt += 1
    wtsv(ct, h, rows)
    js = ct[: -len("_channels.tsv")] + "_ieeg.json"
    j = json.load(open(js, encoding="utf-8"))
    cnt = {}
    for r in rows:
        cnt[r[ti]] = cnt.get(r[ti], 0) + 1
    for k, t in COUNT:
        if k in j or cnt.get(t):
            j[k] = cnt.get(t, 0)
    assert sum(cnt.values()) == len(rows)
    stem = os.path.basename(ct)[: -len("_channels.tsv")]
    if stem in ADDED:
        summ = {r["stem"]: r for r in json.load(open(f"{EV}/summary.json"))["runs"]}[stem]
        assert abs(float(j["SamplingFrequency"]) - summ["sf"]) < 1e-9 and round(j["RecordingDuration"] * summ["sf"]) == summ["n_samples"], stem
        j["RecordingSetup"] = "Recorded with Lab Streaming Layer (XDF); signals are the samples of the LSL stream as recorded."
        j["EffectiveSamplingFrequencyLSL"] = round(summ["eff_sf"], 4)
    wjson(js, j)
print(f"channel types changed: {nt}")

tmpl = json.load(open(f"{ROOT}/sub-01/ieeg/sub-01_task-execute_events.json", encoding="utf-8"))
for stem, s in ADDED.items():
    sub = stem.split("_")[0]
    ep = f"{ROOT}/{sub}/ieeg/{stem}_events.tsv"
    h0, cur = rtsv(ep)
    hn, new = rtsv(f"{EV}/{stem}_events.tsv")
    assert hn == ["onset", "duration", "sample", "value", "onset_lsl"]
    if h0 == ["onset", "duration", "sample", "value"]:
        assert len(cur) == len(new) and all(a[3] == b[3] for a, b in zip(cur, new)), stem
    wtsv(ep, hn, new)
    mx = max(abs(float(r[0]) - float(r[4])) for r in new) * 1000
    ej = json.loads(json.dumps(tmpl))
    ej["onset_lsl"]["Description"] = ej["onset_lsl"]["Description"].rsplit("; for this run", 1)[0] + f"; for this run it differs from onset by up to {mx:.1f} ms."
    ej["onset_lsl"]["Description"] = ej["onset_lsl"]["Description"].replace("(the onset given in version 1.0.0)", "(recomputed from the XDF; the onsets of this run before Oct 2026 were on this LSL axis, rounded differently)")
    ej["value"]["Description"] = "string marker from the LSL 'GraspMarkerStream' (verbatim)"
    wjson(f"{ROOT}/{sub}/ieeg/{stem}_events.json", ej)
    print(f"{stem}: {len(new)} events on the sample axis; max |onset - onset_lsl| {mx:.1f} ms")

for sub in ("sub-09", "sub-10"):
    cp = f"{ROOT}/{sub}/ieeg/{sub}_space-Other_coordsystem.json"
    c = json.load(open(cp, encoding="utf-8"))
    c["iEEGCoordinateSystemDescription"] = ("coord_x/coord_y/coord_z as given in the release electrode_locations.csv (OSF 867ag); the coordinate "
                                            "space and units are not stated in the release, its project page or the authors' Preprocessing-sEEG code "
                                            "(location labels are FreeSurfer Destrieux/aseg names), as for the OSF xw386 subjects.")
    wjson(cp, c)

rp = f"{ROOT}/README"; s = open(rp, encoding="utf-8").read(); s0 = s
o1 = ("Channel types: SEEG for contacts listed in electrode_locations.csv (type 'depth'),\n  MISC for any other stream channel.")
n1 = ("Channel types: SEEG for contacts listed in electrode_locations.csv (type 'depth'),\n"
      "  ECG for the amplifier's `EKG+` input, TRIG for its marker inputs `MKR1+`/`MKR2+` (Oct 2026; they were MISC), MISC for any other\n"
      "  stream channel.")
s = s.replace(o1, n1)
o2 = ("Conversion: the 'Micromed' LSL stream written sample by sample as BrainVision float32 (values unchanged), events from the\n"
      "'GraspMarkerStream' (`value`, `sample` as for the other runs),")
n2 = ("Conversion: the 'Micromed' LSL stream written sample by sample as BrainVision float32 (values unchanged), events from the\n"
      "'GraspMarkerStream' (`value`; since Oct 2026 on the recording's sample axis with `onset_lsl` kept, as for the other runs;\n"
      "`EffectiveSamplingFrequencyLSL` in `_ieeg.json`: 1024.0014-1024.0969 Hz, 2048.1164 Hz for sub-05 run-2; the LSL onsets were up\n"
      "to 37 ms early by the end of a run),")
s = s.replace(o2, n2)
if s != s0:
    open(rp, "w", encoding="utf-8").write(s); changed.append("README")
assert "EKG+` input" in s and "since Oct 2026 on the recording's sample axis" in s

cp = f"{ROOT}/CHANGES"; c = open(cp, encoding="utf-8").read()
if "external review by J. Gadonneix" not in c:
    L = c.split("\n"); i = 1
    while i < len(L) and L[i].startswith("  "):
        i += 1
    L[i:i] = ["  - (Oct 2026, external review by J. Gadonneix) channels.tsv: EKG+ typed ECG, MKR1+/MKR2+ typed TRIG (were MISC); ieeg.json counts.",
              "  - (Oct 2026, external review by J. Gadonneix) the 5 runs added from OSF 867ag: events moved from the LSL clock to the recording's sample axis (onset_lsl kept), EffectiveSamplingFrequencyLSL added; sub-09/sub-10 coordsystem text. Converter code/c14s2_conv_lit126.py aligned with 1.0.1 and these changes; 867ag event recompute in code/jfb1030_events_867ag.py, add-build script code/dep1024d_addbuild.py."]
    open(cp, "w", encoding="utf-8").write("\n".join(L)); changed.append("CHANGES")
print("CHANGED", len(changed))
