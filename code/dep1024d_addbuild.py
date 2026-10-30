#!/usr/bin/env python3
"""dep1024d add-build (insp104-deposit-1024, subagent 4c6bd33f; Bruno 24 Oct 10:36 PDT "Yes, works"): write the NEW runs of an
INSPECT-104 draft into a fresh clone of an existing PRIVATE NEMAR dataset and update its text files. Never overwrites an existing
path except participants.tsv/.json, scans.tsv, README and dataset_description.json (text edits; the dataset Name is never touched).
  a867ag : OSF 867ag grasp_execute runs -> nm000516 (OSF xw386 grasping). BrainVision draft only; the source XDF (real dates in
           3 headers) is never copied. A draft subject whose channel label list equals an nm000516 subject's list is that person
           (same implant): its run is added as run-2 after a cross-correlation check against the existing run (must not be the
           same recording); otherwise it becomes a new subject.
  ab7n5c : OSF b7n5c (Mayo SEEG, Jensen/Miller) -> nm000470 (OSF p5n2k). Motor runs of patients already in nm000470 are NOT
           added (8 sample-identical; BRB/ROR/WFR = same samples at lag 0 with a different bipolar montage: INSPECT-104 Job
           i104cmpperm-osf-b7n5c-241339-1). Added: all runs of new patients, noun/verb runs of existing patients.
Usage: dep1024d_addbuild.py <item> <clone> <draft> <orig tree (read-only, for the duplicate check)> <workdir>
Writes <workdir>/newfiles.txt, editfiles.txt, build_report.json; prints BUILD_OK."""
import collections, csv, hashlib, io, json, os, re, shutil, sys
import numpy as np

ITEM, C, X, ORIG, W = sys.argv[1:6]
NEW, EDIT = [], []
REP = collections.OrderedDict(item=ITEM, runs=[], skipped=[], dupcheck=[])


def die(msg):
    print("BUILD_FAIL", msg); sys.exit(1)


def rtsv(p):
    with open(p, newline="") as f:
        r = list(csv.reader(f, delimiter="\t"))
    return r[0], r[1:]


def wtsv(p, head, rows):
    with open(p, "w", newline="") as f:
        f.write("\t".join(head) + "\n")
        for r in rows: f.write("\t".join(str(x) for x in r) + "\n")


def put_new(rel, data=None, src=None):
    p = os.path.join(C, rel)
    if os.path.lexists(p): die(f"path already exists in the dataset: {rel}")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if src is not None: shutil.copyfile(src, p)
    else:
        with open(p, "wb" if isinstance(data, bytes) else "w") as f: f.write(data)
    os.chmod(p, 0o644); NEW.append(rel)


def edit(rel, text):
    p = os.path.join(C, rel)
    tmp = p + ".dep1024d.tmp"
    with open(tmp, "w") as f: f.write(text)
    os.chmod(tmp, 0o644); os.replace(tmp, p)
    if rel not in EDIT and rel not in NEW: EDIT.append(rel)


def bv_read(vhdr):
    h = open(vhdr, encoding="utf-8", errors="replace").read()
    nch = int(re.search(r"NumberOfChannels=(\d+)", h).group(1))
    si = float(re.search(r"SamplingInterval=([\d.]+)", h).group(1)); sf = 1e6 / si
    assert "IEEE_FLOAT_32" in h, vhdr
    eeg = vhdr[:-5] + ".eeg"
    a = np.memmap(eeg, dtype="<f4", mode="r")
    return a.reshape(-1, nch), sf


def renamed_bv(src_base, dst_base, dst_rel_dir):
    """copy .eeg/.vhdr/.vmrk with internal DataFile/MarkerFile names rewritten"""
    sb, db = os.path.basename(src_base), os.path.basename(dst_base)
    put_new(f"{dst_rel_dir}/{db}_ieeg.eeg", src=src_base + "_ieeg.eeg")
    for ext in ("vhdr", "vmrk"):
        t = open(f"{src_base}_ieeg.{ext}", encoding="utf-8", errors="strict").read()
        t2 = t.replace(f"{sb}_ieeg.eeg", f"{db}_ieeg.eeg").replace(f"{sb}_ieeg.vmrk", f"{db}_ieeg.vmrk")
        if sb in t2: die(f"old name left in {ext} of {sb}")
        put_new(f"{dst_rel_dir}/{db}_ieeg.{ext}", data=t2)
    a = hashlib.sha256(open(src_base + "_ieeg.eeg", "rb").read()).hexdigest()
    b = hashlib.sha256(open(os.path.join(C, dst_rel_dir, db + "_ieeg.eeg"), "rb").read()).hexdigest()
    if a != b: die(f"eeg copy mismatch {db}")


def xcorr_max(x, y):
    """max normalised cross-correlation of template x (n) sliding over y (m >= n), any lag"""
    x = (x - x.mean()) / (x.std() + 1e-12); n = len(x); m = len(y)
    L = 1 << int(np.ceil(np.log2(n + m)))
    c = np.fft.irfft(np.fft.rfft(y, L) * np.conj(np.fft.rfft(x, L)), L)[:m - n + 1]
    cs = np.concatenate([[0], np.cumsum(y)]); cs2 = np.concatenate([[0], np.cumsum(y * y)])
    s = cs[n:] - cs[:-n]; s2 = cs2[n:] - cs2[:-n]
    sd = np.sqrt(np.maximum(s2 / n - (s / n) ** 2, 1e-12))
    r = c / (n * sd)
    i = int(np.argmax(np.abs(r))); return float(r[i]), i


def dup_check(new_vhdr, old_vhdr, label):
    a, sfa = bv_read(new_vhdr); b, sfb = bv_read(old_vhdr)
    res = []
    for ch in range(0, min(a.shape[1], b.shape[1], 64), 8):   # 8 channels spread over the montage
        x = np.asarray(a[:, ch], dtype=np.float64); y = np.asarray(b[:, ch], dtype=np.float64)
        if sfa != sfb:   # bring the template to the existing run's rate (integer factor)
            k = sfa / sfb
            if abs(k - round(k)) > 1e-6 or k < 1: return dict(label=label, note=f"rates {sfa} vs {sfb}", max_abs_r=None)
            k = int(round(k)); x = x[: len(x) // k * k].reshape(-1, k).mean(1)
        mid = len(x) // 2; n = int(10 * sfb); tpl = x[mid - n // 2: mid + n // 2]
        if np.std(tpl) == 0: continue
        r, lag = xcorr_max(tpl, y); res.append(abs(r))
    out = dict(label=label, new=os.path.basename(new_vhdr), old=os.path.basename(old_vhdr), sf_new=sfa, sf_old=sfb,
               n_samples_new=a.shape[0], n_samples_old=b.shape[0], channels_tested=len(res),
               max_abs_r=max(res) if res else None, median_abs_r=float(np.median(res)) if res else None)
    REP["dupcheck"].append(out); print("DUPCHECK", json.dumps(out))
    return out


def labels(p):
    return [r[0] for r in rtsv(p)[1]]


# =====================================================================================================================
if ITEM == "a867ag":
    run_rep = {r["file"]: r for r in json.load(open(f"{X}/code/conversion_report.json"))["runs"]}
    ph, prow = rtsv(f"{C}/participants.tsv")
    have = [r[0] for r in prow]
    ex_lab = {}
    for s in have:
        p = f"{C}/{s}/ieeg/{s}_task-execute_channels.tsv"
        if os.path.exists(p): ex_lab[s] = labels(p)
    tmpl_ev_json = open(f"{C}/sub-01/ieeg/sub-01_task-execute_events.json").read()
    src_subs = ["08", "09", "10", "11", "14"]   # grasp_execute runs NOT in nm000516 (INSPECT-104: 06/07/12/13/15 = nm000516 sub-01/02/06/07/08)
    # safety: the 5 known duplicates must still map to the existing subjects by label list
    for s, t in (("06", "sub-01"), ("07", "sub-02"), ("12", "sub-06"), ("13", "sub-07"), ("15", "sub-08")):
        if labels(f"{X}/sub-{s}/ieeg/sub-{s}_task-graspexecute_channels.tsv") != ex_lab.get(t): die(f"known duplicate sub-{s} does not match {t}")
    nxt = max(int(s[4:]) for s in have) + 1
    hours = 0.0; newp = []
    for s in src_subs:
        base = f"{X}/sub-{s}/ieeg/sub-{s}_task-graspexecute"
        lab = labels(base + "_channels.tsv")
        match = [t for t, l in ex_lab.items() if l == lab]
        if len(match) > 1: die(f"sub-{s} matches several subjects {match}")
        if match:
            tgt = match[0]; ent = f"{tgt}_task-execute_run-2"
            d = dup_check(base + "_ieeg.vhdr", f"{ORIG}/{tgt}/ieeg/{tgt}_task-execute_ieeg.vhdr", f"867ag sub-{s} vs nm000516 {tgt}")
            if d["max_abs_r"] is None or d["max_abs_r"] > 0.9: die(f"duplicate check failed or inconclusive: {d}")
            # the existing run keeps its name; BIDS reads it as the first run
        else:
            tgt = f"sub-{nxt:02d}"; nxt += 1; ent = f"{tgt}_task-execute"
            newp.append([tgt, f"867ag/sub-{s}", "n/a", "n/a"])
            for suf in ("space-Other_electrodes.tsv", "space-Other_electrodes.json", "space-Other_coordsystem.json"):
                put_new(f"{tgt}/ieeg/{tgt}_{suf}", src=f"{X}/sub-{s}/ieeg/sub-{s}_{suf}")
        rd = f"{tgt}/ieeg"
        renamed_bv(base, f"{X}/{rd}/{ent}", rd)
        # channels: units spelled like the rest of nm000516 (uV)
        h, rows = rtsv(base + "_channels.tsv"); ui = h.index("units")
        for r in rows:
            if r[ui] == "µV": r[ui] = "uV"
        buf = io.StringIO(); w = csv.writer(buf, delimiter="\t", lineterminator="\n"); w.writerow(h); w.writerows(rows)
        put_new(f"{rd}/{ent}_channels.tsv", data=buf.getvalue())
        j = json.load(open(base + "_ieeg.json"), object_pairs_hook=collections.OrderedDict)
        j["TaskName"] = "execute"
        j["TaskDescription"] = ("Continuous grasping task, executed movements: left/right hand grasping on cue (OSF 867ag release, "
                                f"file sub-{s}/grasp_execute_1.xdf; GraspMarkerStream start;/end;Links|Rechts).")
        put_new(f"{rd}/{ent}_ieeg.json", data=json.dumps(j, indent=2, ensure_ascii=False) + "\n")
        sf = float(j["SamplingFrequency"])
        h, rows = rtsv(base + "_events.tsv")
        oi, di, ti = h.index("onset"), h.index("duration"), h.index("trial_type")
        ev = [[r[oi], r[di], str(int(round(float(r[oi]) * sf))), r[ti]] for r in rows]
        buf = io.StringIO(); w = csv.writer(buf, delimiter="\t", lineterminator="\n"); w.writerow(["onset", "duration", "sample", "value"]); w.writerows(ev)
        put_new(f"{rd}/{ent}_events.tsv", data=buf.getvalue())
        put_new(f"{rd}/{ent}_events.json", data=tmpl_ev_json)
        rr = run_rep[f"sub-{s}/ieeg/sub-{s}_task-graspexecute_ieeg.vhdr"]
        hours += rr["duration_s"] / 3600
        REP["runs"].append(dict(src=f"867ag sub-{s} grasp_execute_1", dst=ent, person=("existing " + tgt) if match else ("new " + tgt),
                                n_channels=rr["n_channels"], sfreq=rr["sfreq"], duration_s=rr["duration_s"]))
    if newp:
        wtsv(f"{C}/participants.tsv.dep1024d.tmp", ph, prow + newp); os.replace(f"{C}/participants.tsv.dep1024d.tmp", f"{C}/participants.tsv"); EDIT.append("participants.tsv")
        pj = json.load(open(f"{C}/participants.json"), object_pairs_hook=collections.OrderedDict)
        pj["release_id"]["Description"] = ("participant folder in data.zip: OSF xw386 (p1..p8) for sub-01..sub-08; values '867ag/sub-NN' "
                                           "= participant folder in data.zip of OSF 867ag (subjects added October 2026)")
        edit("participants.json", json.dumps(pj, indent=2, ensure_ascii=False) + "\n")
    REP["hours_added"] = hours; REP["new_people"] = [r[0] for r in newp]
    dd = json.load(open(f"{C}/dataset_description.json"), object_pairs_hook=collections.OrderedDict)
    name0 = dd.get("Name")
    if "https://osf.io/867ag/" not in dd.setdefault("ReferencesAndLinks", []): dd["ReferencesAndLinks"].append("https://osf.io/867ag/")
    if not any("867ag" in json.dumps(x) for x in dd.setdefault("SourceDatasets", [])):
        dd["SourceDatasets"].append({"URL": "https://osf.io/867ag/"})
    assert dd["Name"] == name0
    edit("dataset_description.json", json.dumps(dd, indent=2, ensure_ascii=False) + "\n")
    lines = "\n".join(f"- `{r['dst']}`: {r['src']} ({r['person']}), {r['n_channels']} channels, {r['sfreq']:g} Hz, {r['duration_s'] / 60:.1f} min"
                      for r in REP["runs"])
    dl = "\n".join(f"- {d['label']}: max |r| = {d['max_abs_r']:.3f} over {d['channels_tested']} channels (10-s templates, any lag)" for d in REP["dupcheck"])
    t = open(f"{C}/README").read().rstrip("\n")
    t += f"""

## Grasping runs added from OSF 867ag (October 2026)
OSF project 867ag (https://osf.io/867ag/, licence CC-By Attribution 4.0 International) holds raw XDF stereo-EEG of 15 patients of
the same group: single-word reading (sub-01..10, already held as NEMAR nm000371) and the same grasping task
(grasp_execute_1.xdf, sub-06..15). Five of its grasping recordings are the same recordings as sub-01, sub-02, sub-06, sub-07 and
sub-08 here (same sample counts) and were not added. The other five are new recordings and were added:
{lines}
A 867ag participant whose channel label list is identical to that of a subject here is the same person (same implant); the
recording is then added to that subject as `run-2` (the existing run keeps its name). Each such run was checked against the
existing run of that subject with cross-correlation; none is the same recording:
{dl}
Conversion: the 'Micromed' LSL stream written sample by sample as BrainVision float32 (values unchanged), events from the
'GraspMarkerStream' (`value`, `sample` as for the other runs), electrodes of the new subjects from that release's
electrode_locations.csv (`anatomical_label`, `PTD`; space and units not stated in the release). The source XDF files are not
included: three of them carry real recording dates in their headers. Added {hours:.3f} h.
"""
    edit("README", t + "\n")

# =====================================================================================================================
elif ITEM == "ab7n5c":
    run_rep = {r["file"]: r for r in json.load(open(f"{X}/code/conversion_report.json"))["runs"]}
    ph, prow = rtsv(f"{C}/participants.tsv")
    ci = ph.index("source_code"); code2sub = {r[ci]: r[0] for r in prow}
    bh, brow = rtsv(f"{X}/participants.tsv"); bcode = {r[0][4:]: dict(zip(bh, r)) for r in brow}
    # units convention of nm000470 main
    u470 = sorted({r[2] for r in rtsv(f"{C}/sub-02/ieeg/sub-02_task-motor_channels.tsv")[1] if r[1] == "SEEG"})
    print("UNITS_470", u470)
    if len(u470) != 1: die(f"mixed SEEG units in nm000470 sub-02: {u470}")
    U = u470[0]
    DUP_MOTOR = {"DIS", "JBG", "MNY", "MOM", "NMB", "POC", "TOS", "TYL"}            # sample-identical (owner3 compare_470)
    SAME_SAMPLES_OTHER_MONTAGE = {"BRB", "ROR", "WFR"}                                # i104cmpperm: lag 0, best-pair |r| 0.9996-1
    new_codes = sorted(c for c in bcode if c not in code2sub)
    nxt = max(int(s[4:]) for s in code2sub.values()) + 1
    newsub = {}
    for c in new_codes: newsub[c] = f"sub-{nxt:02d}"; nxt += 1
    hours = 0.0; newp = []; labmap = []
    for c in sorted(bcode):
        runs = sorted(f[len(f"sub-{c}_task-"):-len("_ieeg.vhdr")] for f in os.listdir(f"{X}/sub-{c}/ieeg") if f.endswith("_ieeg.vhdr"))
        tgt = code2sub.get(c) or newsub[c]
        for task in runs:
            if c in code2sub and task == "motor":
                why = "sample-identical to nm000470" if c in DUP_MOTOR else ("same samples, different bipolar montage (channel-permutation check)" if c in SAME_SAMPLES_OTHER_MONTAGE else None)
                if why is None: die(f"unexpected existing motor run {c}")
                REP["skipped"].append(dict(src=f"b7n5c {c} motor", dst=f"{tgt} task-motor", reason=why)); continue
            if c in code2sub and os.path.exists(f"{C}/{tgt}"):
                if any(f"task-{task}_" in f for f in os.listdir(f"{C}/{tgt}/ieeg")): die(f"{tgt} already has task-{task}")
            base = f"{X}/sub-{c}/ieeg/sub-{c}_task-{task}"; ent = f"{tgt}_task-{task}"; rd = f"{tgt}/ieeg"
            renamed_bv(base, f"{X}/{rd}/{ent}", rd)
            h, rows = rtsv(base + "_channels.tsv"); ui = h.index("units")
            for r in rows: r[ui] = U
            buf = io.StringIO(); w = csv.writer(buf, delimiter="\t", lineterminator="\n"); w.writerow(h); w.writerows(rows)
            put_new(f"{rd}/{ent}_channels.tsv", data=buf.getvalue())
            put_new(f"{rd}/{ent}_events.tsv", src=base + "_events.tsv")
            put_new(f"{rd}/{ent}_ieeg.json", src=base + "_ieeg.json")
            rr = run_rep[f"sub-{c}/ieeg/sub-{c}_task-{task}_ieeg.vhdr"]; hours += rr["duration_s"] / 3600
            REP["runs"].append(dict(src=f"b7n5c {c} {task}", dst=ent, person=("existing " if c in code2sub else "new ") + tgt,
                                    n_channels=rr["n_channels"], sfreq=rr["sfreq"], duration_s=rr["duration_s"]))
            # scans.tsv
            sp = f"{C}/{tgt}/{tgt}_scans.tsv"
            if os.path.exists(sp):
                sh, srows = rtsv(sp); srows.append([f"ieeg/{ent}_ieeg.vhdr"] + ["n/a"] * (len(sh) - 1))
                buf = io.StringIO(); w = csv.writer(buf, delimiter="\t", lineterminator="\n"); w.writerow(sh); w.writerows(srows)
                if f"{tgt}/{tgt}_scans.tsv" in NEW:
                    open(sp, "w").write(buf.getvalue())
                else: edit(f"{tgt}/{tgt}_scans.tsv", buf.getvalue())
            else:
                put_new(f"{tgt}/{tgt}_scans.tsv", data=f"filename\tacq_time\nieeg/{ent}_ieeg.vhdr\tn/a\n")
        if c in newsub and any(not (c in code2sub and t == "motor") for t in runs):
            for suf in ("space-Other_electrodes.tsv", "space-Other_coordsystem.json"):
                put_new(f"{tgt}/ieeg/{tgt}_{suf}", src=f"{X}/sub-{c}/ieeg/sub-{c}_{suf}")
            b = bcode[c]; hd = b["handedness"] if b["handedness"] in ("L", "R") else "n/a"
            newp.append(dict(participant_id=tgt, age=b["age"], sex=b["sex"], handedness=hd, source_code=c))
        if c in code2sub and c in DUP_MOTOR and any(t != "motor" for t in runs):
            # language runs of an existing patient use the release's pair labels; map them to the dp### names of the identical motor run
            ml = labels(f"{X}/sub-{c}/ieeg/sub-{c}_task-motor_channels.tsv")
            dl = labels(f"{C}/{tgt}/ieeg/{tgt}_task-motor_channels.tsv")
            dps = [x for x in dl if x.startswith("dp")]
            if len(dps) != len(ml): die(f"{c}: dp count {len(dps)} != release motor labels {len(ml)}")
            for i, (a_, b_) in enumerate(zip(dps, ml)): labmap.append([tgt, c, a_, b_])
    # participants (new rows + language_dominance column from the b7n5c README table)
    if "language_dominance" not in ph:
        ph2 = ph + ["language_dominance"]
        prow2 = [r + [bcode.get(r[ci], {}).get("language_dominance", "n/a")] for r in prow]
    else: ph2, prow2 = ph, prow
    for n in newp:
        n["language_dominance"] = bcode[n["source_code"]]["language_dominance"]
        prow2.append([n.get(k, "n/a") for k in ph2])
    buf = io.StringIO(); w = csv.writer(buf, delimiter="\t", lineterminator="\n"); w.writerow(ph2); w.writerows(prow2)
    edit("participants.tsv", buf.getvalue())
    pj = json.load(open(f"{C}/participants.json"), object_pairs_hook=collections.OrderedDict)
    pj.setdefault("language_dominance", {"Description": "language-dominant hemisphere (OSF b7n5c release README table)",
                                         "Levels": {"L": "left", "R": "right"}})
    edit("participants.json", json.dumps(pj, indent=2, ensure_ascii=False) + "\n")
    if labmap:
        put_new("code/dep1024d_b7n5c_channel_map.tsv", data="participant_id\tsource_code\tmotor_channel_name\tb7n5c_pair_label\n" +
                "".join("\t".join(r) + "\n" for r in labmap))
    REP["hours_added"] = hours; REP["new_people"] = [n["participant_id"] + "=" + n["source_code"] for n in newp]
    dd = json.load(open(f"{C}/dataset_description.json"), object_pairs_hook=collections.OrderedDict)
    name0 = dd.get("Name")
    if "https://osf.io/b7n5c/" not in dd.setdefault("ReferencesAndLinks", []): dd["ReferencesAndLinks"].append("https://osf.io/b7n5c/")
    if not any("b7n5c" in json.dumps(x) for x in dd.setdefault("SourceDatasets", [])): dd["SourceDatasets"].append({"URL": "https://osf.io/b7n5c/"})
    assert dd["Name"] == name0
    edit("dataset_description.json", json.dumps(dd, indent=2, ensure_ascii=False) + "\n")
    ex = [r for r in REP["runs"] if r["person"].startswith("existing")]; nw = [r for r in REP["runs"] if r["person"].startswith("new")]
    fmt = lambda rr: "\n".join(f"- `{r['dst']}`: {r['src']}, {r['n_channels']} bipolar pairs, {r['duration_s']:.1f} s" for r in rr)
    t = open(f"{C}/README").read().rstrip("\n")
    t += f"""

## Runs added from OSF b7n5c (October 2026)
OSF project b7n5c (https://osf.io/b7n5c/, "Mapping" dataset of the same Mayo Clinic programme, Jensen/Miller; README file
READ_ME_Mapping_dataset_notes.docx) holds bipolar sEEG (dp_data, 1200 Hz, g.tec) of 20 patients for the motor task and for
noun and verb production. Licence: the OSF project states no licence. These added runs are a private copy only and must not be
redistributed or published unless the authors grant permission (Bruno Aristimunha, October 2026: a private copy needs no
licence). The CC-BY-4.0 licence of this dataset applies to the OSF p5n2k recordings only.

Not added (duplicates of runs already here): the motor runs of DIS, JBG, MNY, MOM, NMB, POC, TOS and TYL are sample-identical
to the motor runs here; the motor runs of BRB, ROR and WFR have the same samples at lag 0 with a different bipolar montage
(channel-permutation check: best-pair |r| 0.9996-1.0000), so they are the same recordings.

Noun/verb runs added to patients already here:
{fmt(ex)}

New patients (participants.tsv: age, sex, handedness and language dominance from the release README table):
{fmt(nw)}

Channel names of the added runs are the release's bipolar pair labels (label = first contact of the pair). For patients already
here, `code/dep1024d_b7n5c_channel_map.tsv` maps the `dp###` names of their motor runs to these labels (the motor runs are
sample-identical, same column order). Events (`trial_type`, `value`): cue and movement/speech onsets from the release's
`*_seg.mat` files (OSN and STL motor cues from `*_dp_stuff_mot.mat`; ROR motor has no cue vector). Data written unchanged as
BrainVision float32, units as for the other runs here ({U}). Electrodes of the new patients: the release's interpolated pair
locations (space-Other). The de-faced MRI volumes and stimulation-mapping files of b7n5c are not included. Added {hours:.3f} h.

Ethics statement of the release (its README asks that it be included): "The study was conducted according to the guidelines of
the Declaration of Helsinki and approved by the Institutional Review Board of the Mayo Clinic IRB# 15-006530, which also
authorizes sharing of the data. Each patient / representative voluntarily provided independent written informed consent to
participate in this study as specifically described in the IRB review (with the consent form independently approved by the IRB)."
"""
    edit("README", t + "\n")
else:
    die("unknown item")

open(f"{W}/newfiles.txt", "w").write("\n".join(NEW) + "\n")
open(f"{W}/editfiles.txt", "w").write("\n".join(EDIT) + "\n")
json.dump(REP, open(f"{W}/build_report.json", "w"), indent=2)
print(f"BUILD_OK item={ITEM} new_files={len(NEW)} edited={len(EDIT)} runs={len(REP['runs'])} skipped={len(REP['skipped'])} "
      f"hours_added={REP['hours_added']:.4f} new_people={REP['new_people']}")
