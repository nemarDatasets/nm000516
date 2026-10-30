"""nm000516: recompute the events of the 5 runs added from OSF 867ag on the recording's sample axis (Voyager Job; jfb1030,
Oct 2026, external review by J. Gadonneix). Reads the release's grasp_execute_1.xdf (pyxdf 1.17.5 as in the converter, clock
sync + dejitter defaults); sample = Micromed sample nearest to each marker time stamp, onset = sample / nominal rate,
onset_lsl = marker time - first Micromed time. Usage: python jfb1030_events_867ag.py <867ag data.zip extract dir> <NEMAR tree> <out dir>"""
import csv, json, os, sys
import numpy as np
import pyxdf
SRC, REPO, O = sys.argv[1], sys.argv[2], sys.argv[3]
MAP = {"08": "sub-04_task-execute_run-2", "09": "sub-05_task-execute_run-2", "10": "sub-09_task-execute",
       "11": "sub-03_task-execute_run-2", "14": "sub-10_task-execute"}
os.makedirs(O, exist_ok=True)
summary = {"pyxdf": getattr(pyxdf, "__version__", "?"), "runs": []}
for s, stem in MAP.items():
    fn = f"{SRC}/sub-{s}/grasp_execute_1.xdf"
    streams, header = pyxdf.load_xdf(fn)
    eeg = [x for x in streams if x["info"]["name"][0] == "Micromed"]
    if not eeg:
        eeg = [x for x in streams if x["info"]["type"][0] == "EEG"]
    mk = [x for x in streams if x["info"]["type"][0] == "Markers"]
    assert len(eeg) == 1, [x["info"]["name"] for x in streams]
    e = eeg[0]
    sf = float(e["info"]["nominal_srate"][0])
    ts = np.asarray(e["time_stamps"], dtype=float); n = len(ts); d = np.diff(ts)
    eff = float(e["info"].get("effective_srate") or 0)
    gaps = np.where(d > 1.5 / sf)[0]
    rows = []
    for m in mk:
        for t, v in zip(m["time_stamps"], m["time_series"]):
            val = v[0] if isinstance(v, (list, np.ndarray)) else v
            k = int(np.searchsorted(ts, t))
            kn = 0 if k <= 0 else (n - 1 if k >= n else (k if (ts[k] - t) < (t - ts[k - 1]) else k - 1))
            outside = bool(t < ts[0] - 0.5 / sf or t > ts[-1] + 0.5 / sf)
            lo = float(t - ts[0])
            rows.append({"sample": kn, "onset": kn / sf, "lsl_onset": lo, "value": str(val).replace("\t", " "),
                         "outside": outside, "resid_ms": 1000.0 * float(t - ts[kn]), "stream": m["info"]["name"][0]})
    rows.sort(key=lambda r: r["lsl_onset"])
    sub = stem.split("_")[0]
    cur = list(csv.DictReader(open(f"{REPO}/{sub}/ieeg/{stem}_events.tsv"), delimiter="\t"))
    same_n = len(cur) == len(rows)
    mism_val = sum(1 for a, b in zip(cur, rows) if a["value"] != b["value"]) if same_n else None
    mism_onset = max(abs(float(a["onset"]) - b["lsl_onset"]) for a, b in zip(cur, rows)) if same_n else None
    with open(f"{O}/{stem}_events.tsv", "w") as fo:
        fo.write("onset\tduration\tsample\tvalue\tonset_lsl\n")
        for r in rows:
            fo.write(f"{r['onset']:.6f}\t0\t{r['sample']}\t{r['value']}\t{r['lsl_onset']:.6f}\n")
    drift = [r["lsl_onset"] - r["onset"] for r in rows]
    rr = {"src": f"867ag sub-{s}", "stem": stem, "sf": sf, "eff_sf": eff, "n_samples": n, "lsl_span_s": float(ts[-1] - ts[0]),
          "n_gaps": int(len(gaps)), "max_step_s": float(d.max()), "n_markers": len(rows), "marker_streams": sorted(set(r["stream"] for r in rows)),
          "n_outside": sum(r["outside"] for r in rows), "n_current_rows": len(cur), "value_mismatch": mism_val,
          "max_abs_current_onset_minus_lsl_onset_s": mism_onset,
          "drift_ms_last": 1000 * drift[-1], "drift_ms_max": 1000 * max(drift, key=abs),
          "max_abs_resid_ms": max(abs(r["resid_ms"]) for r in rows),
          "n_sample_changed": sum(1 for a, b in zip(cur, rows) if int(a["sample"]) != b["sample"]) if same_n else None}
    summary["runs"].append(rr); print(json.dumps(rr), flush=True)
json.dump(summary, open(f"{O}/summary.json", "w"), indent=1)
print("DONE_516")

