# Conversion code

Scripts that produced this dataset's BIDS-iEEG conversion.

- `convert_to_bids.py`: converts the OSF xw386 XDF recordings to BrainVision float32 (`.eeg`/`.vhdr`/`.vmrk`), events, channels and electrode files.
- `bids_common.py`: helper functions imported by `convert_to_bids.py`.
- `add_867ag_runs.py`: adds the grasping runs from OSF 867ag as BrainVision recordings and updates the text files.
- `recompute_867ag_events.py`: recomputes the events of the 867ag runs on each recording's sample axis.
- `update_867ag_events.py`: applies the channel typing, event and metadata fixes of version 1.0.1 and later.
- `conversion_report.json`: per-run report written by `convert_to_bids.py` (channels, sampling rates, durations, XDF stream fields).

Third-party Python packages imported (not shipped): `h5py`, `numpy`, `pyxdf`, `scipy`. Every other import resolves to the Python
standard library or to a file in this `code/` folder.

Paths: the scripts take the working directory from the environment variable `R` (default placeholder `<PATH_TO_WORK>`) and read
the source files from the location given on the command line. See `PATHS.md`.
