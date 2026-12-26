"""BIDS-iEEG conversion of OSF xw386 'sEEG - Continuous grasping dataset' (licence CC-BY-4.0 per
OSF API) -> BIDS-iEEG. data.zip holds p1..p8/{execute,imagine}.xdf (LSL: 'Micromed' EEG stream, float32 microvolts, nominal
1024 or 2048 Hz + 'GraspMarkerStream' string markers) and electrode_locations.csv (name, type, location, coord_x/y/z).
Each XDF -> BrainVision float32 (samples as recorded; LSL time stamps only used to place markers), markers -> events.tsv.
Usage: python convert_to_bids.py osf-xw386"""
import os, sys, json, glob, datetime, csv
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
from bids_common import *  # noqa
import pyxdf

CID = sys.argv[1] if len(sys.argv) > 1 else "osf-xw386"
SRC = os.path.join(O5, CID)
B = os.path.join(SRC, "_x", "data.zip.d")
OUT = fresh_out(CID, need_tb=0.01); REP = rep_dir(CID)
CONV = "code/convert_to_bids.py (BIDS-iEEG conversion of OSF xw386 LSL XDF recordings to BrainVision float32)"
node = fetch_json("https://api.osf.io/v2/nodes/xw386/")
lic = fetch_json("https://api.osf.io/v2/licenses/563c1cf88c5e4a3877f9e96a/")
contrib = fetch_json("https://api.osf.io/v2/nodes/xw386/contributors/?embed=users")
authors = []
for c in contrib.get("data", []) if isinstance(contrib, dict) else []:
    try:
        authors.append(c["embeds"]["users"]["data"]["attributes"]["full_name"])
    except Exception:
        pass
lic_name = (lic.get("data", {}).get("attributes", {}) or {}).get("name") if isinstance(lic, dict) else None
LIC = "CC-BY-4.0"
rep = {"cid": CID, "converter": CONV, "osf_license_name": lic_name, "licence_written": LIC, "runs": []}
if not authors or lic_name != "CC-By Attribution 4.0 International" or node["data"]["relationships"]["license"]["data"]["id"] != "563c1cf88c5e4a3877f9e96a":
    raise ValueError("Verify OSF creators and licence before converting")
parts = sorted([d for d in os.listdir(B) if d.startswith("p")], key=lambda s: int(s[1:]))
prow = []
for pdir in parts:
    sub = f"{len(prow)+1:02d}"
    loc = list(csv.DictReader(open(os.path.join(B, pdir, "electrode_locations.csv"))))
    locmap = {r["electrode_name_1"]: r for r in loc}
    D = os.path.join(OUT, f"sub-{sub}", "ieeg")
    for fn in sorted(glob.glob(os.path.join(B, pdir, "*.xdf"))):
        task = os.path.splitext(os.path.basename(fn))[0]
        streams, header = pyxdf.load_xdf(fn)
        eeg = [s for s in streams if s["info"]["type"][0] == "EEG"]
        mk = [s for s in streams if s["info"]["type"][0] == "Markers"]
        assert len(eeg) == 1, [s["info"]["name"] for s in streams]
        s = eeg[0]; info = s["info"]
        sf = float(info["nominal_srate"][0])
        chs = info["desc"][0]["channels"][0]["channel"]
        names = [c["label"][0] for c in chs]
        units_src = [c.get("unit", ["n/a"])[0] for c in chs]
        X = np.asarray(s["time_series"], dtype=np.float32).T  # [nch x n]
        ts = np.asarray(s["time_stamps"])
        types, units, desc = [], [], []
        for nm, u in zip(names, units_src):
            r = locmap.get(nm)
            if r is not None:
                types.append("SEEG" if r["type"].strip().lower() == "depth" else ("ECOG" if r["type"].strip().lower() in ("grid", "strip", "ecog") else "SEEG"))
                desc.append(f"{r['type']} contact; location {r['location']}")
            else:
                # Micromed ECG and marker inputs (typed ECG/TRIG since version 1.0.1)
                if nm == "EKG+":
                    types.append("ECG"); desc.append("ECG input of the Micromed amplifier (stream label EKG+)")
                elif nm in ("MKR1+", "MKR2+"):
                    types.append("TRIG"); desc.append(f"marker input of the Micromed amplifier (stream label {nm}); content not documented by the release")
                else:
                    types.append("MISC"); desc.append("channel not listed in electrode_locations.csv")
            units.append("uV" if u.lower() in ("microvolts", "uv", "µv") else "n/a")
        stem = f"sub-{sub}_task-{task}"
        n = write_bv(os.path.join(D, stem + "_ieeg"), X, sf, names, units, f"{CONV}; Micromed LSL stream")
        channels(os.path.join(D, stem + "_channels.tsv"), names, types, units, sf, desc=desc, ref=["White matter electrode" if t == "SEEG" else "n/a" for t in types])
        eff = float(info.get("effective_srate") or 0)
        ieeg_json(os.path.join(D, stem + "_ieeg.json"), task, sf, n / sf, types, "White matter electrode without epileptic activity, selected visually by the epileptologist",
                  TaskDescription={"execute": "Continuous grasping task, executed movements (OSF xw386 release, file execute.xdf).",
                                   "imagine": "Continuous grasping task, imagined movements (OSF xw386 release, file imagine.xdf)."}.get(task, task),
                  SourceDatasetDOI="10.17605/osf.io/xw386",
                  Manufacturer=info["desc"][0].get("manufacturer", ["n/a"])[0] if info.get("desc") and info["desc"][0] else "n/a",
                  RecordingSetup="Recorded with Lab Streaming Layer (XDF); signals are the samples of the LSL stream as recorded.",
                  EffectiveSamplingFrequencyLSL=round(eff, 4))
        rows = []
        for m in mk:
            for t, v in zip(m["time_stamps"], m["time_series"]):
                val = v[0] if isinstance(v, (list, np.ndarray)) else v
                onset_lsl = float(t - ts[0])
                # Place the marker on the file's sample axis (Micromed sample nearest on the LSL clock);
                # the LSL onset drifts from sample / sf because the effective rate differs from the nominal one.
                k = int(np.searchsorted(ts, t))
                k = 0 if k <= 0 else (len(ts) - 1 if k >= len(ts) else (k if (ts[k] - t) < (t - ts[k - 1]) else k - 1))
                rows.append([f"{k / sf:.6f}", "0", k, str(val).replace("\t", " "), f"{onset_lsl:.6f}"])
        rows.sort(key=lambda r: float(r[4]))
        wtsv(os.path.join(D, stem + "_events.tsv"), ["onset", "duration", "sample", "value", "onset_lsl"], rows)
        wjson(os.path.join(D, stem + "_events.json"), {"value": {"Description": "string marker from the LSL 'GraspMarkerStream' (verbatim)"},
                                                       "sample": {"Description": "0-based index of the Micromed sample whose LSL time stamp (pyxdf, clock-synchronised and dejittered) is nearest to the marker's LSL time stamp; onset = sample / nominal sampling rate"},
                                                       "onset_lsl": {"Description": "marker LSL time stamp minus the LSL time stamp of the first Micromed sample (LSL clock)", "Units": "s"}})
        rep["runs"].append({"stem": stem, "n_ch": len(names), "n": n, "sf": sf, "eff_sf": eff, "dur_s": n / sf, "n_markers": len(rows),
                            "n_misc": types.count("MISC"), "absmax": float(np.abs(X).max()), "n_streams": len(streams)})
    # electrodes
    erows = []
    for r in loc:
        try:
            xyz = [f"{float(r[k]):.4f}" for k in ("coord_x", "coord_y", "coord_z")]
        except Exception:
            xyz = ["n/a"] * 3
        erows.append([r["electrode_name_1"]] + xyz + ["n/a", r["type"], r["location"]])
    wtsv(os.path.join(D, f"sub-{sub}_space-Other_electrodes.tsv"), ["name", "x", "y", "z", "size", "type", "location"], erows)
    wjson(os.path.join(D, f"sub-{sub}_space-Other_electrodes.json"), {"location": {"Description": "anatomical label as given in electrode_locations.csv (FreeSurfer Destrieux / aseg name)"}})
    wjson(os.path.join(D, f"sub-{sub}_space-Other_coordsystem.json"), {
        "iEEGCoordinateSystem": "Other", "iEEGCoordinateUnits": "n/a",
        "iEEGCoordinateSystemDescription": "coord_x/coord_y/coord_z as given in the release electrode_locations.csv; the coordinate space and units are not stated in the release (location labels are FreeSurfer Destrieux names)."})
    prow.append([f"sub-{sub}", "n/a", "n/a"])
wtsv(os.path.join(OUT, "participants.tsv"), ["participant_id", "age", "sex"], prow)
wjson(os.path.join(OUT, "participants.json"), {"participant_id": {"Description": "Local BIDS subject label"}, "age": {"Description": "not given in the release", "Units": "year"},
      "sex": {"Description": "not given in the release"}})
wjson(os.path.join(OUT, "dataset_description.json"), {
    "Name": "sEEG - Continuous grasping dataset", "BIDSVersion": "1.10.0", "DatasetType": "raw", "License": LIC,
    "Authors": authors, "Version": "1.0.0",
    "HowToAcknowledge": "Cite the OSF project https://osf.io/xw386/ (sEEG - Continuous grasping dataset) and its associated publication.",
    "ReferencesAndLinks": ["https://osf.io/xw386/"], "SourceDatasets": [{"URL": "https://osf.io/xw386", "DOI": "10.17605/osf.io/xw386", "Version": "1"}],
    "GeneratedBy": [{"Name": "convert_to_bids.py", "Description": "BIDS-iEEG conversion of OSF xw386 LSL XDF recordings to BrainVision float32."}]})
open(os.path.join(OUT, "README.md"), "w").write("# sEEG - Continuous grasping dataset\n\nPrimary conversion draft from https://osf.io/xw386 (10.17605/osf.io/xw386), data.zip v1.\n")
open(os.path.join(OUT, "CHANGES"), "w").write(f"1.0.0\t{datetime.date.today().isoformat()}\n  - BIDS-iEEG conversion of OSF xw386 (October 2026).\n")
open(os.path.join(OUT, ".bidsignore"), "w").write("sourcedata/\ncode/\n")
os.makedirs(os.path.join(OUT, "code"), exist_ok=True)
for f in ("convert_to_bids.py", "bids_common.py"):
    shutil.copyfile(os.path.join(H, f), os.path.join(OUT, "code", f))
rep["n_files"], rep["bytes"] = tree_stats(OUT)
wjson(os.path.join(REP, "conversion_report.json"), rep)
print(json.dumps(rep, default=str)[:4000])
