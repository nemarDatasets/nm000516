"""Run in a scratch tree with the recomputed event directory as argument."""
import csv, glob, io, json, os, sys

ROOT = os.getcwd(); EV = sys.argv[1]; changed = []
ADDED = {r["stem"] for r in json.load(open(f"{EV}/summary.json"))["runs"]}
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
for stem in sorted(ADDED):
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
