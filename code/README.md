# Conversion notes

These scripts document the XDF conversion and event alignment. Use scratch directories. They do not reconstruct the final curated metadata or infer participant identities.

- `convert_to_bids.py` and `bids_common.py` prepare the primary BrainVision draft. The extracted archive belongs under `$R/work/open500/osf-xw386/_x/data.zip.d`. The primary conversion report retains run statistics from the initial conversion, before auxiliary channel reclassification.
- `add_867ag_runs.py` takes a preconverted draft and requires independently verified assignments supplied outside the dataset. Its historical automatic matching procedure has been retired. Do not reconstruct assignments from channel names.
- `recompute_867ag_events.py` requires an external JSON object assigning verified input labels to recording stems. It places markers on the sample axis. `update_867ag_events.py` uses the resulting summary and event tables to update the scratch copy.

The scripts require NumPy, SciPy, h5py and pyxdf. See PATHS.md for local configuration.
