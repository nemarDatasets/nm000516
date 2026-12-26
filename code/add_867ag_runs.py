#!/usr/bin/env python3
"""Prepare additional grasping runs in a scratch copy only.
Usage: add_867ag_runs.py a867ag <scratch> <draft> <original> <workdir> <authorized JSON>
Supply five verified source labels and five new project-specific destination labels.
No automatic participant matching is performed.
"""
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
    tmp = p + ".add_runs.tmp"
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
    if "DataOrientation=VECTORIZED" in h:
        return a.reshape(nch, -1).T, sf
    if "DataOrientation=MULTIPLEXED" not in h:
        die("Unsupported BrainVision orientation")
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
    REP["dupcheck"].append(out); print("DUPCHECK", label)
    return out


def labels(p):
    return [r[0] for r in rtsv(p)[1]]


# =====================================================================================================================
if ITEM == "a867ag":
    ph, prow = rtsv(f"{C}/participants.tsv")
    have = [r[0] for r in prow]
    tmpl_ev_json = open(f"{C}/sub-01/ieeg/sub-01_task-execute_events.json").read()
    with open(sys.argv[6]) as f:
        assignments = json.load(f)
    if len(assignments) != 5 or len(set(assignments.values())) != 5:
        die("Expected five independently verified assignments")
    for source, target in assignments.items():
        if not re.fullmatch(r"[0-9]{2}", source) or not re.fullmatch(r"sub-prep0[1-5]", target):
            die("Invalid subject label")
        if target in have or os.path.lexists(os.path.join(C, target)):
            die("A project label already exists in the destination")
    if ph != ["participant_id", "age", "sex"]:
        die("Unexpected participant columns")
    # Compare signals with matching channel layouts only to reject duplicates.
    # Never reuse a subject label based on this test.
    existing = []
    for subject in have:
        candidate = f"{C}/{subject}/ieeg/{subject}_task-execute"
        if os.path.isfile(candidate + "_channels.tsv"):
            existing.append(candidate)
    for source in assignments:
        incoming = f"{X}/sub-{source}/ieeg/sub-{source}_task-graspexecute"
        for candidate in existing:
            if labels(incoming + "_channels.tsv") != labels(candidate + "_channels.tsv"):
                continue
            result = dup_check(incoming + "_ieeg.vhdr", candidate + "_ieeg.vhdr", "execution")
            if result["max_abs_r"] is None or result["max_abs_r"] > 0.9:
                die("Potential duplicate or inconclusive comparison")
        existing.append(incoming)
    hours = 0.0; newp = []
    for s, tgt in assignments.items():
        base = f"{X}/sub-{s}/ieeg/sub-{s}_task-graspexecute"
        ent = f"{tgt}_task-execute"
        newp.append([tgt, "n/a", "n/a"])
        for suf in ("space-Other_electrodes.tsv", "space-Other_electrodes.json", "space-Other_coordsystem.json"):
            put_new(f"{tgt}/ieeg/{tgt}_{suf}", src=f"{X}/sub-{s}/ieeg/sub-{s}_{suf}")
        rd = f"{tgt}/ieeg"
        renamed_bv(base, f"{X}/{rd}/{ent}", rd)
        # channels: units spelled like the rest of the dataset (uV)
        h, rows = rtsv(base + "_channels.tsv"); ui = h.index("units")
        ref_index = h.index("reference")
        for r in rows:
            if r[ref_index] == "n/a (not stated in the release)":
                r[ref_index] = "n/a"
            if r[ui] == "µV": r[ui] = "uV"
        buf = io.StringIO(); w = csv.writer(buf, delimiter="\t", lineterminator="\n"); w.writerow(h); w.writerows(rows)
        put_new(f"{rd}/{ent}_channels.tsv", data=buf.getvalue())
        j = json.load(open(base + "_ieeg.json"), object_pairs_hook=collections.OrderedDict)
        j["TaskName"] = "execute"
        j["StudyApprovalScope"] = "unconfirmed"
        for key in ("StudyPublicationDOI", "CorroboratingDatasetDOI"):
            j.pop(key, None)
        j["SourceDatasetDOI"] = "10.17605/osf.io/867ag"
        j["TaskDescription"] = "Executed left and right hand grasping on cue."
        put_new(f"{rd}/{ent}_ieeg.json", data=json.dumps(j, indent=2, ensure_ascii=False) + "\n")
        sf = float(j["SamplingFrequency"])
        h, rows = rtsv(base + "_events.tsv")
        oi, di, ti = h.index("onset"), h.index("duration"), h.index("trial_type")
        ev = [[r[oi], r[di], str(int(round(float(r[oi]) * sf))), r[ti]] for r in rows]
        buf = io.StringIO(); w = csv.writer(buf, delimiter="\t", lineterminator="\n"); w.writerow(["onset", "duration", "sample", "value"]); w.writerows(ev)
        put_new(f"{rd}/{ent}_events.tsv", data=buf.getvalue())
        put_new(f"{rd}/{ent}_events.json", data=tmpl_ev_json)
        signal, rate = bv_read(base + "_ieeg.vhdr")
        if not np.isclose(rate, sf):
            die("BrainVision and sidecar sampling rates disagree")
        duration = signal.shape[0] / rate
        hours += duration / 3600
        REP["runs"].append(dict(dst=ent, n_channels=signal.shape[1], sfreq=rate, duration_s=duration))
    if newp:
        wtsv(f"{C}/participants.tsv", ph, prow + newp)
    REP["hours_added"] = hours
    dd = json.load(open(f"{C}/dataset_description.json"))
    if not any("867ag" in json.dumps(x) for x in dd.setdefault("SourceDatasets", [])):
        dd["SourceDatasets"].append({"URL":"https://osf.io/867ag","DOI":"10.17605/osf.io/867ag","Version":"1"})
    edit("dataset_description.json", json.dumps(dd, indent=2, ensure_ascii=False) + "\n")
    print("Prepared", len(REP["runs"]), "runs")
else:
    die("Expected a867ag")
