"""Select the primary grasping study by source, without matching people across archives."""
import argparse
import csv
import hashlib
import json
from math import isclose
import shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.17605/osf.io/xw386"
PAPER = "https://doi.org/10.3389/fnins.2023.1283491"


# Hash of sorted relative paths and converted signal hashes, independent of
# subject correspondence between projects. Update only after source review.
PRIMARY_DIGEST = "6d6f70731c034a0cc073ae94f678b1d7e8bd1956ec33e38629df6b96b255bf57"


def verify_signals(selected):
    manifest = hashlib.sha256()
    for recording in sorted(p.with_suffix(".eeg") for p in selected):
        signal = hashlib.sha256()
        with recording.open("rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                signal.update(block)
        name = recording.relative_to(ROOT).as_posix()
        manifest.update(f"{name}\t{signal.hexdigest()}\n".encode())
    if manifest.hexdigest() != PRIMARY_DIGEST:
        raise ValueError("Primary signal files differ from the verified conversion")


def primary_metadata():
    dd = json.loads((ROOT / "dataset_description.json").read_text())
    source, = [s for s in dd["SourceDatasets"] if s["DOI"] == DOI]
    if (source["URL"] != "https://osf.io/xw386" or source["Version"] != "1"
            or source["ArchiveURL"] != "https://osf.io/download/aj3ub/?version=1"
            or source["ArchiveSHA256"] != "fb3b2306d4980aad09707433eb5ef7a957b584b288b3f399c01841f263c3dc05"):
        raise ValueError("Primary archive differs from the verified source")
    statement, = dd["EthicsApprovals"]
    if (dd["EthicsApprovalsSourceDOI"] != DOI
            or dd["EthicsApprovalsPublicationDOI"] != PAPER.removeprefix("https://doi.org/")
            or hashlib.sha256(statement.encode()).hexdigest() !=
            "542fae7a5dd3b212d06d91487b2f0aa9ec9c44f6a0afc8230c195f3455377b45"):
        raise ValueError("Check the primary study citation and approval quotation")
    return dd, source


def check_channels(sidecar, metadata):
    """Check the contact order and reference before copying primary data."""
    table = sidecar.with_name(sidecar.name.removesuffix("ieeg.json") + "channels.tsv")
    with table.open(newline="") as f:
        channels = list(csv.DictReader(f, delimiter="\t"))
    header = sidecar.with_suffix(".vhdr").read_text(encoding="utf-8-sig")
    fields = dict(line.split("=", 1) for line in header.splitlines()
                  if "=" in line and not line.startswith(";"))
    n = int(fields["NumberOfChannels"])
    rate = 1e6 / float(fields["SamplingInterval"])
    if n != len(channels) or rate != metadata["SamplingFrequency"]:
        raise ValueError("Header and sidecar disagree on channel count or rate")
    types = {"SEEG": "SEEG", "ECG": "ECG", "MISC": "Misc", "TRIG": "Trigger"}
    counts = Counter(row["type"] for row in channels)
    if counts.keys() - types.keys() or any(
        counts[k] != metadata[v + "ChannelCount"] for k, v in types.items()
    ):
        raise ValueError("Unexpected primary channel inventory")
    subject = sidecar.parents[1].name
    electrodes = sidecar.with_name(f"{subject}_space-Other_electrodes.tsv")
    with electrodes.open(newline="") as f:
        names = [row["name"] for row in csv.DictReader(f, delimiter="\t")]
    if len(names) != len(set(names)) or not all(names):
        raise ValueError("Missing or duplicate electrode name")
    recorded = {row["name"] for row in channels if row["type"] == "SEEG"}
    if len(recorded) != counts["SEEG"] or not recorded.issubset(names):
        raise ValueError("SEEG channels must match distinct electrode names")
    for index, row in enumerate(channels, 1):
        name = fields[f"Ch{index}"].split(",", 1)[0].replace(r"\1", ",")
        if name != row["name"] or float(row["sampling_frequency"]) != rate:
            raise ValueError("Channel order or rate differs from the BrainVision header")
        if row["type"] == "SEEG" and row["reference"] != metadata["iEEGReference"]:
            raise ValueError("Contact reference differs from the recording sidecar")
    return recorded


def check_events(sidecar, metadata):
    table = sidecar.with_name(sidecar.name.removesuffix("ieeg.json") + "events.tsv")
    with table.open(newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    values = [row["value"] for row in rows]
    if len(values) != 122 or values[0] != "experimentStarted" or values[-1] != "experimentEnded":
        raise ValueError("Expected 60 cue pairs between experiment boundaries")
    starts = values[1:-1:2]
    if Counter(starts) != {"start;Links": 30, "start;Rechts": 30}:
        raise ValueError("Expected 30 cues per hand")
    if values[2:-1:2] != [s.replace("start;", "end;") for s in starts]:
        raise ValueError("Cue boundary mismatch")
    rate = metadata["SamplingFrequency"]
    length = round(rate * metadata["RecordingDuration"])
    previous = 0
    for row in rows:
        sample = int(row["sample"])
        # Onsets are rounded to six decimal places. Adjacent markers can share a sample.
        if (not previous <= sample < length or float(row["duration"]) != 0
                or not isclose(float(row["onset"]), sample / rate, rel_tol=0, abs_tol=5.001e-7)):
            raise ValueError("Invalid event position or duration")
        previous = sample


def select_primary():
    selected = []
    other_subjects = set()
    contacts = {}
    for sidecar in sorted(ROOT.glob("sub-*/ieeg/*_ieeg.json")):
        metadata = json.loads(sidecar.read_text())
        primary = metadata["SourceDatasetDOI"] == DOI
        scope = metadata["StudyApprovalScope"]
        if primary:
            if scope != "primary" or metadata.get("StudyPublicationDOI") != PAPER.removeprefix("https://doi.org/"):
                raise ValueError("Unexpected primary approval scope")
        elif (metadata["SourceDatasetDOI"] != "10.17605/osf.io/867ag"
              or scope not in {"unconfirmed", "globalMotorDynamics"}):
            raise ValueError("Approval scope disagrees with recording source")
        if primary:
            subject = sidecar.parents[1].name
            task = metadata["TaskName"]
            if not subject[4:].isdigit() or sidecar.name != f"{subject}_task-{task}_ieeg.json":
                raise ValueError("Unexpected primary study label or task")
            for ext, field in ((".vhdr", "DataFile"), (".vhdr", "MarkerFile"), (".vmrk", "DataFile")):
                lines = sidecar.with_suffix(ext).read_text(encoding="utf-8-sig").splitlines()
                names = [line.split("=", 1)[1] for line in lines if line.startswith(field + "=")]
                suffix = ".eeg" if field == "DataFile" else ".vmrk"
                if names != [sidecar.with_suffix(suffix).name]:
                    raise ValueError("BrainVision reference leaves the selected recording")
            recorded = check_channels(sidecar, metadata)
            if contacts.setdefault(subject, recorded) != recorded:
                raise ValueError("Primary tasks have different SEEG contact sets")
            check_events(sidecar, metadata)
            selected.append(sidecar)
        else:
            other_subjects.add(sidecar.parents[1].name)
    counts = Counter((p.parents[1].name, json.loads(p.read_text())["TaskName"])
                     for p in selected)
    subjects = sorted({subject for subject, task in counts})
    if other_subjects.intersection(subjects):
        raise ValueError("A primary subject folder contains another project")
    expected = Counter((s, task) for s in subjects for task in ("execute", "imagine"))
    if len(subjects) != 8 or counts != expected or any("_run-" in p.name for p in selected):
        raise ValueError("Expected eight primary execution and imagery pairs")
    return selected, subjects


def export_primary(destination, spdx_license=None):
    selected, subjects = select_primary()
    destination = destination.resolve()
    if destination == ROOT or ROOT in destination.parents or destination.exists():
        raise ValueError("Choose a new directory outside the source dataset")
    license_text = (spdx_license or ROOT / "LICENSE").read_bytes()
    if spdx_license and hashlib.sha256(license_text).hexdigest() != (
        "d557539df68e771cc1eedcc91d13f70fca930e508d11eedcafa4b15db49e3744"
    ):
        raise ValueError("Expected the documented SPDX CC-BY-4.0 text")
    files = [ROOT / ".gitattributes"]
    for p in selected:
        stem = p.name.removesuffix("ieeg.json")
        files.extend(p.with_name(stem + suffix) for suffix in (
            "ieeg.json", "ieeg.eeg", "ieeg.vhdr", "ieeg.vmrk",
            "channels.tsv", "events.tsv", "events.json"))
    for subject in subjects:
        folder = ROOT / subject / "ieeg"
        files.extend(folder / f"{subject}_space-Other_{suffix}" for suffix in
                     ("electrodes.json", "electrodes.tsv", "coordsystem.json"))
    for p in files:
        with p.open("rb") as f:
            if f.read(15).startswith(b"/annex/objects/"):
                raise ValueError("Retrieve the recording files before exporting")
    with (ROOT / "participants.tsv").open() as f:
        header, *rows = csv.reader(f, delimiter="\t")
    rows = [row for row in rows if row[0] in subjects]
    if sorted(row[0] for row in rows) != subjects:
        raise ValueError("Participant table does not match the selected recordings")
    dd, source = primary_metadata()
    dd.pop("EthicsApprovalsScope")
    dd.pop("AdditionalStudyApproval")
    dd.update(Version="1.0.0", SourceDatasets=[source], Authors=["Maarten C. Ottenhoff"],
              ReferencesAndLinks=[source["URL"], PAPER],
              HowToAcknowledge=f"Cite Maarten C. Ottenhoff, {dd['Name']} ({DOI}) and Ottenhoff et al. (2023), {PAPER}.",
              GeneratedBy=[{"Name": "convert_to_bids.py"}, {"Name": "primary_study.py"}])
    dictionary = json.loads((ROOT / "participants.json").read_text())
    dictionary["participant_id"]["Description"] = (
        "BIDS participant label shared by one execution and one imagery recording."
    )
    if set(header) != set(dictionary):
        raise ValueError("Participant dictionary does not match table")
    verify_signals(selected)
    destination.mkdir(parents=True)
    (destination / "LICENSE").write_bytes(license_text)
    (destination / "participants.json").write_text(json.dumps(dictionary, indent=2) + "\n")
    (destination / "CHANGES").write_text(
        "1.0.0\t2026-12-26\n  - Initial primary study subset with eight execution and imagery pairs.\n"
    )
    for p in files:
        output = destination / p.relative_to(ROOT)
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, output)
    with (destination / "participants.tsv").open("w", newline="") as f:
        csv.writer(f, delimiter="\t", lineterminator="\n").writerows([header, *rows])
    (destination / "dataset_description.json").write_text(json.dumps(dd, indent=2) + "\n")
    (destination / "README.md").write_text(
        f"# {dd['Name']}\n\nRaw BIDS-iEEG analysis subset for eight participants. "
        "Each has one executed and one imagined grasping recording.\n\n"
        f"## Source\n\nMaarten C. Ottenhoff, {source['URL']} ({DOI}), data.zip v1, CC-BY-4.0. "
        f"[Archive v1]({source['ArchiveURL']}). SHA-256 `{source['ArchiveSHA256']}`. "
        "All 16 XDF recordings were converted to BrainVision at their nominal rates "
        "of 1024 or 2048 Hz. Native archives and XDF files are excluded.\n\n"
        "## Recordings\n\nEach sub-*/ieeg/ folder contains task-execute (actual grasping) "
        "and task-imagine (imagined grasping). Use events.tsv for the 30 left and 30 right "
        "cues per recording. The marker files contain only a segment boundary. "
        "Match SEEG channels to contacts by name within each folder. The eight electrode "
        "tables contain 957 depth contacts, compared with 956 reported in the paper. "
        "Of the 957, 859 occur in both tasks and 98 in neither. "
        "Electrode coordinate space and units are unspecified.\n\n"
        f"## Ethics\n\n[Ottenhoff et al. (2023)]({PAPER})\n\n> {dd['EthicsApprovals'][0]}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, help="New directory for an analysis copy")
    parser.add_argument("--verify-signals", action="store_true", help="Check primary signal hashes without exporting")
    parser.add_argument("--spdx-license", type=Path, help="Verified SPDX CC-BY-4.0 text for the copy")
    args = parser.parse_args()
    if args.spdx_license and not args.output:
        parser.error("--spdx-license requires an output directory")
    if args.output:
        export_primary(args.output, args.spdx_license)
    else:
        primary_metadata()
        recordings, people = select_primary()
        if args.verify_signals:
            verify_signals(recordings)
        print(f"{len(recordings)} primary recordings in {len(people)} pairs")
