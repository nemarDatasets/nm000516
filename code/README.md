# Conversion notes

The conversion scripts document the XDF conversion and event alignment. Use scratch directories. They do not reconstruct the final curated metadata or infer participant identities.

- `primary_study.py` is a standalone selection tool. It requires Python 3.9 or newer and uses only the standard library. Run without arguments to check the selection, or supply a new directory outside this dataset to copy the primary BrainVision files and metadata for analysis. It excludes the other project, the combined quality report and the conversion scripts.
- `convert_to_bids.py` and `bids_common.py` prepare the primary BrainVision draft. Set the working directory as described in PATHS.md. The converter reads the extracted archive from its input directory B. The primary conversion report retains run statistics from the initial conversion, before auxiliary channel reclassification.
- `add_867ag_runs.py` takes a preconverted draft and requires independently verified assignments supplied outside the dataset. It accepts only new project-specific labels and refuses to add runs to existing subjects. It expects a full draft with electrode files for each new label. Do not reconstruct assignments from channel names.
- `recompute_867ag_events.py` requires an external JSON object assigning verified input labels to recording stems. It places markers on the sample axis. `update_867ag_events.py` uses the resulting summary and event tables to update the scratch copy.

The conversion scripts require NumPy, SciPy, h5py and pyxdf. See PATHS.md for local configuration.
