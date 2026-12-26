# sEEG - Continuous grasping dataset

This raw BIDS-iEEG conversion contains 21 continuous stereo-EEG recordings of executed or imagined hand grasping. The primary study involved eight participants. Five further execution recordings come from a second OSF project.

**Participant grouping requires verification.** The tree has ten BIDS subject labels and no session folders. The original conversion assigned three additional recordings to existing labels as `run-2` and created two more labels. The deposits do not establish the correspondence between people across projects. Treat ten as a folder count. Do not use these groupings for paired analyses, train/test splits by person or electrode localization across projects until the depositors confirm them.

## Selecting the primary study

Use the recording sidecar field `SourceDatasetDOI` to select the study before grouping by participant. The primary DOI, `10.17605/osf.io/xw386`, selects exactly eight execution and imagery pairs (16 recordings, 1.7295 hours). The second DOI, `10.17605/osf.io/867ag`, identifies five execution recordings (0.5377 hours). Exclude all five from analyses of the primary cohort. In particular, the primary electrode tables do not establish contact locations for the three added runs in shared folders.

Run `python3 code/primary_study.py` to check the primary selection. With the recording files available, pass a new directory outside this dataset as the argument to create a standalone analysis copy of those 16 recordings. This leaves the original files in place. The selection uses the source DOI and makes no participant matches between projects.

## Source

Both projects distribute their data under CC-BY-4.0. Version 1 refers to each project's `data.zip` file version.

- Maarten C. Ottenhoff, *sEEG - Continuous grasping dataset*, https://osf.io/xw386 (DOI 10.17605/osf.io/xw386). [Archive v1](https://osf.io/download/aj3ub/?version=1). All eight execution and eight imagery XDF recordings were converted.
- Maxime Verwoert, *Preprocessing-sEEG*, https://osf.io/867ag (DOI 10.17605/osf.io/867ag). [Archive v1](https://osf.io/download/tgcsz/?version=1). Five of ten grasping recordings were added. The other five match primary recordings by uncompressed size and ZIP CRC32. The ten single-word recordings are outside the grasping task.

To check the two source archives, compare the SHA-256 digest of each complete ZIP with the value reported by OSF for version 1.

| Project | SHA-256 of `data.zip` |
| --- | --- |
| xw386 | `fb3b2306d4980aad09707433eb5ef7a957b584b288b3f399c01841f263c3dc05` |
| 867ag | `433fa73c63043bf57bacdb22980cbd02f340581674776d0a95b5ec773e8f318b` |

The tree contains BrainVision data and BIDS tables. It excludes the native XDF files, the original electrode CSV files and the archives. Electrode tables carry source coordinates and labels. Coordinate space and units are unspecified.

## Directory layout

The root contains dataset_description.json, participants.tsv and participants.json. Each `sub-*/ieeg/` directory holds BrainVision triplets (`.vhdr`, `.eeg`, `.vmrk`), recording metadata, channel and event tables, and electrode and coordinate files. The conversion scripts live in `code/`. The [NeuralReport summary](derivatives/neuralreport/report.html) describes recording quality.

## Acquisition and conversion

The conversion preserved nominal Micromed sampling rates of 1024 Hz (18 recordings) and 2048 Hz (3 recordings) in BrainVision float32 files. Each recording has a text header and marker file in Git and a binary signal file in git-annex. The primary headers use vectorized storage (one channel at a time). The five additional headers use multiplexed storage (one sample across channels at a time). Use the resolution in each header to scale the stored values. The 21 recordings total 2.2672 hours. Four have 125 channels, five have 127, three have 128, seven have 130 and two have 133. Counts include SEEG contacts and auxiliary ECG, trigger and miscellaneous channels.

`task-execute` denotes actual grasping (13 recordings) and `task-imagine` denotes imagined grasping (8). The event tables contain the GraspMarkerStream strings. Each recording has 122 markers. Between `experimentStarted` and `experimentEnded`, 30 left-hand cues (`Links`) and 30 right-hand cues (`Rechts`) each have a start and an end marker. The event sidecars define all six values. These markers describe cues, not measured hand movements. The converter paired each marker with the nearest Micromed sample by Lab Streaming Layer timestamp. The zero-based sample index divided by the nominal rate gives onset in seconds. The separate onset_lsl column retains elapsed time on the stream clock.

For the primary recordings, Ottenhoff et al. describe two Micromed SD LTM amplifiers and a white matter reference selected by the epileptologist. The additional recordings have no reference assigned in this conversion. See [conversion notes](code/README.md) for the scope of the scripts.

## Ethics

[Ottenhoff et al. (2023)](https://doi.org/10.3389/fnins.2023.1283491) link their study to the primary OSF deposit. The EthicsApprovals entry applies only to those 16 recordings.

> The experimental protocol was approved by the institutional review board of Maastricht University and Epilepsy Center Kempenhaeghe (METC 2018-0451). All experiments were in accordance with the local guidelines and regulations and under supervision of experienced healthcare staff. All participants joined the study voluntarily and gave written informed consent.

The [Preprocessing-sEEG toolbox](https://github.com/neuralinterfacinglab/Preprocessing-sEEG/tree/09b93dd1eae63417b402367735598670433e8c68) links the second archive to its own study metadata. Its participant table describes task availability within that project. The ten people listed for grasping in that table include five who also performed the speech task. This describes overlap within the second project only.

[Verwoert’s dissertation](https://doi.org/10.26481/dis.20251010mv), chapter 3, section 3.2.1, reports board approval for the re-referencing study and states “All participants joined the study voluntarily and signed written informed consent.” Sections 3.2.2 and 3.6 describe partial overlap with earlier grasping work. They do not identify which recordings overlap or cite the later 867ag archive. The CC-BY-4.0 terms cover reuse of that archive. Protocol coverage for the five added recordings and participant correspondence across the projects still require confirmation before release.
