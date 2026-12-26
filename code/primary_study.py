"""Select the primary grasping study by source, without matching people across archives."""
import argparse
import csv
import json
import shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.17605/osf.io/xw386"
PAPER = "https://doi.org/10.3389/fnins.2023.1283491"


def select_primary():
    selected = []
    other_subjects = set()
    for sidecar in sorted(ROOT.glob("sub-*/ieeg/*_ieeg.json")):
        metadata = json.loads(sidecar.read_text())
        if metadata["SourceDatasetDOI"] == DOI:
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


def export_primary(destination):
    selected, subjects = select_primary()
    destination = destination.resolve()
    if destination == ROOT or ROOT in destination.parents or destination.exists():
        raise ValueError("Choose a new directory outside the source dataset")
    files = [ROOT / "LICENSE", ROOT / "participants.json"]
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
    dd = json.loads((ROOT / "dataset_description.json").read_text())
    source, = [s for s in dd["SourceDatasets"] if s["DOI"] == DOI]
    dd.update(SourceDatasets=[source], Authors=["Maarten C. Ottenhoff"],
              ReferencesAndLinks=[source["URL"], PAPER],
              HowToAcknowledge=f"Cite Maarten C. Ottenhoff, {dd['Name']} ({DOI}) and Ottenhoff et al. (2023), {PAPER}.",
              GeneratedBy=[{"Name": "convert_to_bids.py"}, {"Name": "primary_study.py"}])
    destination.mkdir(parents=True)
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
        f"Converted from XDF to BrainVision. Study methods and ethics: {PAPER}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, help="New directory for an analysis copy")
    args = parser.parse_args()
    if args.output:
        export_primary(args.output)
    else:
        recordings, people = select_primary()
        print(f"{len(recordings)} primary recordings in {len(people)} pairs")
