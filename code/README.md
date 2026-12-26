# Conversion notes

The conversion scripts document the XDF conversion and event alignment. Use scratch directories. They do not reconstruct the final curated metadata or infer participant identities.

- `primary_study.py` is a standalone selection tool. It requires Python 3.9 or newer and uses only the standard library. Run without arguments to check the selection, or supply a new directory outside this dataset to copy the primary BrainVision files and metadata for analysis. It excludes the other project, the combined quality report and the conversion scripts. The export starts its own change log at 1.0.0. By default it copies the repository license. To use the [SPDX text](https://github.com/spdx/license-list-data/blob/main/text/CC-BY-4.0.txt), pass --spdx-license followed by the downloaded file. The script verifies its SHA-256 digest before writing the copy.
- `convert_to_bids.py` and `bids_common.py` prepare the primary BrainVision draft. Set the working directory as described in PATHS.md. The converter reads the extracted archive from its input directory B. The converter writes draft statistics outside the BIDS tree in the reports directory. The importer measures the added signals directly from their BrainVision headers and sample counts.
- `add_867ag_runs.py` takes a preconverted draft and requires independently verified assignments supplied outside the dataset. It accepts only new project-specific labels and refuses to add runs to existing subjects. It expects a full draft with electrode files for each new label. Do not reconstruct assignments from channel names.
- `recompute_867ag_events.py` requires an external JSON object assigning verified input labels to recording stems. It places markers on the sample axis. `update_867ag_events.py` uses the resulting summary and event tables to update the scratch copy.

The conversion scripts require NumPy, SciPy, h5py and pyxdf. See PATHS.md for local configuration.

## Primary signal verification

The selection checks the primary archive metadata, study DOI, approval scope, task labels, channel order, unique electrode names, SEEG contact membership and agreement across tasks, channel types and counts, sampling rates, SEEG references, cue pairs, sample timing and BrainVision file references before export. It compares the SHA-256 of the UTF-8 approval quotation with the digest of the passage in the linked 2023 article. Review the article before changing this digest. To verify the converted signals independently, sort the 16 primary `.eeg` paths relative to the dataset root using forward slashes. For each path, append a tab, the lowercase SHA-256 hex digest of that file and a line feed. The SHA-256 digest of the concatenated UTF-8 lines must equal `PRIMARY_DIGEST` in the selector. This checks the selected signal bytes and their placement. It cannot establish identity across projects.

## Recording comparison

Use the version 1 archives linked in the dataset README. For Global motor dynamics, the SHA-256 of data.zip is `0e8bac843f8126e47f195f13d7015321677f3d2a1cf5afe61148ebd5cf583485`. Compare the ten Preprocessing-sEEG grasp XDF entries with the execution entries in each Ottenhoff archive using uncompressed size and ZIP CRC32. Exclude the five matches to the primary study. Two of the remaining five have candidates in Global motor dynamics.

For each of those two candidates, compute SHA-256 over the uncompressed XDF bytes in both archives. Both pairs agree. Read the Micromed stream with pyxdf. Reshape the corresponding little-endian float32 BrainVision signal in multiplexed order (samples by channels) and multiply by the header resolution of 0.1 µV in float32. Both arrays match their respective XDF streams sample for sample. Compare the signal arrays directly without using participant characteristics or attempting to link people across projects.

The final metadata for these two recordings uses the amplifier and reference reported in Ottenhoff et al. (2024). The draft importer leaves reference values unavailable pending this comparison.
