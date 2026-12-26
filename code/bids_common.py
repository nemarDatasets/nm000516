"""Shared helpers for the BIDS-iEEG conversion (convert_to_bids.py)."""
import glob, json, os, re, sys, shutil, hashlib, datetime
import numpy as np
import scipy.io as sio, h5py


def desc(v, depth=0):
    if isinstance(v, np.ndarray):
        d = {"shape": list(v.shape), "dtype": str(v.dtype)}
        if v.dtype.kind in "fiu" and v.size:
            d.update(min=float(np.nanmin(v)), max=float(np.nanmax(v)))
            if v.size <= 8:
                d["val"] = v.ravel().tolist()
        elif v.dtype.kind == "U":
            d["str"] = v.ravel()[:10].tolist() if v.size else ""
        elif v.dtype.kind == "O" and depth < 3:
            d["items"] = [desc(x, depth + 1) for x in v.ravel()[:4]]
        elif v.dtype.names and depth < 3:
            d["fields"] = {n: desc(v[n].ravel()[0] if v.size else None, depth + 1) for n in v.dtype.names}
        return d
    if isinstance(v, dict):
        return {k: desc(x, depth + 1) for k, x in list(v.items())[:60]}
    if isinstance(v, (str, int, float)):
        return v
    return str(type(v))


def mat(p):
    try:
        m = sio.loadmat(p, squeeze_me=False)
        return {k: desc(v) for k, v in m.items() if not k.startswith("__")}
    except NotImplementedError:
        out = {}
        with h5py.File(p, "r") as f:
            def vis(n, o):
                if isinstance(o, h5py.Dataset) and not n.startswith("#refs#"):
                    d = {"shape": list(o.shape), "dtype": str(o.dtype), "class": o.attrs.get("MATLAB_class", b"").decode() if isinstance(o.attrs.get("MATLAB_class", b""), bytes) else ""}
                    if o.size <= 16 and o.dtype.kind in "fiu":
                        d["val"] = o[()].ravel().tolist()
                    if d["class"] == "char" and o.size < 200:
                        d["str"] = "".join(chr(c) for c in o[()].ravel())
                    out[n] = d
            f.visititems(vis)
        return out




# ---------------------------------------------------------------- BIDS writing helpers
R = os.environ.get("R", "<PATH_TO_WORK>")  # set R to your working directory
O5 = os.path.join(R, "work", "open500")
CH_COLS = ["name", "type", "units", "low_cutoff", "high_cutoff", "sampling_frequency", "reference", "group", "status", "status_description", "description"]


def out_dir(cid):
    return os.path.join(R, "work", cid, "bids")


def rep_dir(cid):
    d = os.path.join(R, "work", cid, "reports"); os.makedirs(d, exist_ok=True); return d


def quota_free_tb():
    try:
        q = "<PATH_TO_QUOTA_ROOT>"
        for cand in ("/quota-group", q, R):
            try:
                mx = int(os.getxattr(cand, "ceph.quota.max_bytes")); used = int(os.getxattr(cand, "ceph.dir.rbytes"))
                if mx > 0:
                    return (mx - used) / 1e12
            except Exception:
                continue
    except Exception:
        pass
    st = os.statvfs(R)
    return st.f_bavail * st.f_frsize / 1e12


def fresh_out(cid, need_tb=0.0):
    free = quota_free_tb()
    if free - need_tb < 20:
        raise SystemExit(f"QUOTA FLOOR: free {free:.1f} TB - need {need_tb:.2f} TB < 20 TB")
    o = out_dir(cid)
    if os.path.exists(os.path.join(o, ".nemar", "config.json")):
        raise SystemExit(f"REFUSE: {o} already has .nemar (uploaded tree)")
    if os.path.isdir(o):
        raise SystemExit("Use a fresh output directory")
    os.makedirs(o)
    print("quota free TB", round(free, 1), flush=True)
    return o


def wtsv(p, header, rows):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w") as f:
        f.write("\t".join(header) + "\n")
        for r in rows:
            f.write("\t".join("n/a" if (v is None or v == "" or (isinstance(v, float) and np.isnan(v))) else str(v) for v in r) + "\n")


def _jd(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def wjson(p, o):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w") as f:
        json.dump(o, f, indent=2, ensure_ascii=False, default=_jd); f.write("\n")


def bv_name(n):
    return str(n).replace(",", "\\1")


def write_bv(base, chan_arrays_or_matrix, sfreq, names, units, comment, orientation="VECTORIZED", markers=None):
    """Write BrainVision IEEE_FLOAT_32. chan_arrays_or_matrix: callable i->1D array (VECTORIZED, streamed) or 2D array [nch x n]."""
    os.makedirs(os.path.dirname(base), exist_ok=True)
    stem = os.path.basename(base); nch = len(names); n = None
    with open(base + ".eeg", "wb") as fo:
        if callable(chan_arrays_or_matrix):
            assert orientation == "VECTORIZED"
            for i in range(nch):
                a = np.asarray(chan_arrays_or_matrix(i), dtype="<f4").ravel()
                if n is None:
                    n = len(a)
                assert len(a) == n, "channel length mismatch"
                fo.write(a.tobytes())
        else:
            X = np.asarray(chan_arrays_or_matrix)
            n = X.shape[1]
            if orientation == "VECTORIZED":
                fo.write(X.astype("<f4").tobytes(order="C"))
            else:
                fo.write(X.T.astype("<f4").tobytes(order="C"))
    L = ["Brain Vision Data Exchange Header File Version 1.0", f"; {comment}", "", "[Common Infos]", "Codepage=UTF-8",
         f"DataFile={stem}.eeg", f"MarkerFile={stem}.vmrk", "DataFormat=BINARY", f"DataOrientation={orientation}",
         f"NumberOfChannels={nch}", f"SamplingInterval={1e6 / sfreq!r}", "", "[Binary Infos]", "BinaryFormat=IEEE_FLOAT_32", "", "[Channel Infos]"]
    for i in range(nch):
        u = units[i] if units[i] not in ("n/a", "", None) else ""
        L.append(f"Ch{i + 1}={bv_name(names[i])},,1,{u}")
    open(base + ".vhdr", "w", encoding="utf-8").write("\n".join(L) + "\n")
    M = ["Brain Vision Data Exchange Marker File, Version 1.0", "", "[Common Infos]", "Codepage=UTF-8", f"DataFile={stem}.eeg", "", "[Marker Infos]", "Mk1=New Segment,,1,1,0"]
    for k, (typ, desc_, s0, dur) in enumerate(markers or [], start=2):
        M.append(f"Mk{k}={typ},{bv_name(desc_)},{int(s0) + 1},{max(1, int(dur))},0")
    open(base + ".vmrk", "w", encoding="utf-8").write("\n".join(M) + "\n")
    return n


def channels(path, names, types, units, sfreq, desc=None, ref="n/a", low="n/a", high="n/a", group=None):
    rows = []
    for i, nm in enumerate(names):
        rows.append([nm, types[i], units[i], low, high, sfreq, ref if isinstance(ref, str) else ref[i], (group[i] if group else "n/a"), "good", "n/a", (desc[i] if desc else "n/a")])
    wtsv(path, CH_COLS, rows)


def count_types(types):
    out = {}
    for key, t in (("ECOGChannelCount", "ECOG"), ("SEEGChannelCount", "SEEG"), ("EEGChannelCount", "EEG"), ("EOGChannelCount", "EOG"),
                   ("ECGChannelCount", "ECG"), ("EMGChannelCount", "EMG"), ("MiscChannelCount", "MISC"), ("TriggerChannelCount", "TRIG")):
        out[key] = sum(1 for x in types if x == t)
    return out


def ieeg_json(path, task, sfreq, dur, types, reference, powerline="n/a", **kw):
    d = {"TaskName": task, "SamplingFrequency": sfreq, "PowerLineFrequency": powerline, "SoftwareFilters": "n/a", "iEEGReference": reference,
         "RecordingDuration": round(float(dur), 6), "RecordingType": "continuous"}
    d.update(count_types(types)); d.update(kw)
    wjson(path, d)


def hardlink_tree(src, dst):
    """Hardlink (cp -al) the raw originals into bids/sourcedata/<name>; falls back to copy if hardlinks fail."""
    import subprocess
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    r = subprocess.run(["cp", "-al", src, dst], capture_output=True, text=True)
    if r.returncode != 0:
        r2 = subprocess.run(["cp", "-a", src, dst], capture_output=True, text=True)
        return {"mode": "copy", "err": r.stderr[:300], "rc": r2.returncode}
    return {"mode": "hardlink"}


def tree_stats(o):
    n = 0; b = 0
    for root, ds, fs in os.walk(o):
        for f in fs:
            n += 1; b += os.path.getsize(os.path.join(root, f))
    return n, b


def fetch_json(url):
    import urllib.request
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "bids-ieeg-convert"}), timeout=60))
    except Exception as e:
        return {"error": repr(e)}


MAT_DATE = re.compile(rb"Created on: [A-Z][a-z]{2} ([A-Z][a-z]{2}) +(\d{1,2}) (\d\d:\d\d:\d\d) (\d{4})")


def sourcedata_tree(src, dst, skip_names=(".DS_Store",), skip_dirs=("__MACOSX",)):
    """Hardlink the raw originals into dst (cp -al), drop OS junk links, and for every .mat whose 116-byte text header carries
    'Created on: <date>' replace the link by a copy with the day set to 01 ('Created on: Mmm 01 yyyy [day->01]', same length).
    The raw download itself is never modified (hardlink broken before writing). Returns a summary dict."""
    info = hardlink_tree(src, dst)
    scrubbed = 0; removed = 0
    for root, ds, fs in os.walk(dst):
        for d in list(ds):
            if d in skip_dirs:
                shutil.rmtree(os.path.join(root, d)); ds.remove(d); removed += 1
        for f in fs:
            p = os.path.join(root, f)
            if f in skip_names or f.startswith("._"):
                os.unlink(p); removed += 1; continue
            if f.lower().endswith(".mat"):
                with open(p, "rb") as fh:
                    head = fh.read(116)
                m = MAT_DATE.search(head)
                if m:
                    rep = (b"Created on: " + m.group(1) + b" 01 " + m.group(4) + b" [day->01]")
                    span = m.end() - m.start(); rep = rep[:span].ljust(span, b" ")
                    tmp = p + ".tmp_scrub"
                    shutil.copyfile(p, tmp)
                    with open(tmp, "r+b") as fh:
                        fh.seek(m.start()); fh.write(rep)
                    os.chmod(tmp, 0o644)
                    os.replace(tmp, p)  # replaces the hardlink in dst only
                    scrubbed += 1
    info.update(mat_headers_day01=scrubbed, junk_removed=removed)
    return info


def electrodes_na(ieeg_dir, prefix, names, why):
    """electrodes.tsv with n/a coordinates (BIDS requires one per iEEG run) + coordsystem.json stating no coordinates."""
    wtsv(os.path.join(ieeg_dir, f"{prefix}_space-Other_electrodes.tsv"), ["name", "x", "y", "z", "size"], [[n, "n/a", "n/a", "n/a", "n/a"] for n in names])
    wjson(os.path.join(ieeg_dir, f"{prefix}_space-Other_coordsystem.json"), {"iEEGCoordinateSystem": "Other", "iEEGCoordinateUnits": "n/a",
          "iEEGCoordinateSystemDescription": f"No electrode coordinates: {why}"})
