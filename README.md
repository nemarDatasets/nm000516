[![DOI](https://img.shields.io/badge/DOI-10.82901%2Fnemar.nm000516-blue)](https://doi.org/10.82901/nemar.nm000516)

# sEEG - Continuous grasping dataset

This raw BIDS-iEEG conversion contains 21 continuous stereo-EEG recordings of executed or imagined hand grasping. The primary study involved eight participants. Five further execution recordings come from a second OSF project. Two of the five also appear in the Global motor dynamics study. For the other three, the approval link rests on the inference described under Ethics. Participant overlap across projects is unknown.

## Participant labels

The two projects use separate subject labels. The eight numeric labels each have an execution and an imagery recording from the primary study. The five labels beginning with `sub-prep` each have one execution recording from Preprocessing-sEEG. There are no session directories.

The 13 rows in `participants.tsv` count project-specific labels. The number of distinct people across the two projects is unknown. Earlier versions grouped three added recordings with primary participants without an official key. Those assignments have been withdrawn. Analyze the projects separately. Combining them could put data from the same person in both training and test sets.

## Study coverage

| Recording source | Recordings | Hours | Study documenting approval and consent |
| --- | ---: | ---: | --- |
| Continuous grasping | 16 | 1.729542 | [Ottenhoff et al. 2023](https://doi.org/10.3389/fnins.2023.1283491) |
| Preprocessing-sEEG, also in Global motor dynamics | 2 | 0.212804 | [Ottenhoff et al. 2024](https://doi.org/10.1088/1741-2552/ad851c) |
| Other Preprocessing-sEEG executions | 3 | 0.324861 | Inferred from [Verwoert dissertation](https://doi.org/10.26481/dis.20251010mv), chapter 3; not confirmed by the depositor |

Hours are based on sample counts and nominal rates. The 18 recording sidecars with a verified study citation carry its `StudyPublicationDOI`. Only the primary study includes both tasks for each participant.

## Selecting the primary study

Each recording sidecar carries a `StudyApprovalScope` value. Only `primary` refers to the approval in dataset_description.json. The value `globalMotorDynamics` links two recordings to AdditionalStudyApproval in dataset_description.json. The value `unconfirmed` marks the other three additions. The two OSF licenses address reuse rights. They cannot establish which study protocol covered a recording.

Use the recording sidecar field `SourceDatasetDOI` to select the study before grouping by participant. The primary DOI, `10.17605/osf.io/xw386`, selects exactly eight execution and imagery pairs (16 recordings, 1.7295 hours). The second DOI, `10.17605/osf.io/867ag`, identifies five execution recordings (0.5377 hours). Exclude all five from analyses of the primary cohort.

Run `python3 code/primary_study.py` to check the archive metadata, approval quotation, citations, selection, channel tables, contact names and BrainVision references. Add `--verify-signals` to check the 16 signal files against the conversion digest. To export them with their own participant dictionary, citation and change log, supply a new directory outside the dataset. Export verifies the signals before writing and leaves the originals in place.

## Source

Both projects distribute their data under CC-BY-4.0. Version 1 refers to each project's `data.zip` file version.

- Maarten C. Ottenhoff, *sEEG - Continuous grasping dataset*, https://osf.io/xw386 (DOI 10.17605/osf.io/xw386). [Archive v1](https://osf.io/download/aj3ub/?version=1). All eight execution and eight imagery XDF recordings were converted.
- Maxime Verwoert, *Preprocessing-sEEG*, https://osf.io/867ag (DOI 10.17605/osf.io/867ag). [Archive v1](https://osf.io/download/tgcsz/?version=1). Five of ten grasping recordings were added. The other five match primary recordings by uncompressed size and ZIP CRC32. The ten single-word recordings are outside the grasping task.

The SourceDatasets entries give the versioned download links and archive hashes as ArchiveURL and ArchiveSHA256. To check the two source archives, compare the SHA-256 digest of each complete ZIP with the value reported by OSF for version 1.

| Project | SHA-256 of `data.zip` |
| --- | --- |
| xw386 | `fb3b2306d4980aad09707433eb5ef7a957b584b288b3f399c01841f263c3dc05` |
| 867ag | `433fa73c63043bf57bacdb22980cbd02f340581674776d0a95b5ec773e8f318b` |

The tree contains BrainVision data and BIDS tables. It excludes the native XDF files, the original electrode CSV files and the archives. Where coordinates are included, the source leaves their space and units unspecified.

## Directory layout

The root contains dataset_description.json, participants.tsv and participants.json. Each `sub-*/ieeg/` directory holds BrainVision triplets (`.vhdr`, `.eeg`, `.vmrk`), recording metadata, channel tables and event files. Electrode tables include source coordinates for the eight primary labels and two additional labels. For the three recordings formerly grouped with primary participants, the tables list the SEEG contacts, groups and descriptions from each recording’s own channel table. Coordinates and contact sizes are marked `n/a` because the primary electrode locations cannot be assigned to those recordings. The conversion scripts live in `code/`.

## Matching channels to contacts

Join the SEEG rows of each channels table to the electrode table in the same folder by `name`. Row order differs. Use the channels table for the order of signals in the BrainVision file. A contact listed only in the electrode table has no corresponding SEEG signal in that recording.

The eight primary electrode tables contain 957 depth contacts. Of those, 859 appear in both tasks and 98 appear in neither. Each task therefore contributes 859 SEEG channel rows. The five added recordings contribute 488 more, for 2,206 in all. These counts use contact names within each folder and do not link people across projects.

[Ottenhoff et al. (2023)](https://doi.org/10.3389/fnins.2023.1283491) report 956 implanted contacts in “Electrode coverage” and 42 to 125 recordable contacts per participant in “Participants”. The primary files have 54 to 127 SEEG channels per recording. The conversion classifies channels by matching stream labels to the source depth contacts. The paper does not explain the one-contact difference or specify how to reproduce its recordable range from the files. The contact names and anatomical labels match all eight electrode_locations.csv files in the primary archive. Do not use these counts to infer which contacts entered the published analysis.

## Reading the quality report

The [QC summary](derivatives/neuralreport/summary.json) counts all 21 recordings. Its subject count of 13 refers to project labels. The [static HTML report](derivatives/neuralreport/report.html) describes a selection of three labels and omits the interactive timelines and event browser. “No signal check” means the light report gives no verdict on decoding performance. For cue timing, use each recording’s `_events.tsv` table.

## Acquisition and conversion

The conversion preserved nominal Micromed sampling rates of 1024 Hz (18 recordings) and 2048 Hz (3 recordings) in BrainVision float32 files. Each recording has a text header and marker file in Git and a binary signal file in git-annex. The primary headers use vectorized storage (one channel at a time). The five additional headers use multiplexed storage (one sample across channels at a time). Use the resolution in each header to scale the stored values. The 21 recordings total 2.2672 hours. Four have 125 channels, five have 127, three have 128, seven have 130 and two have 133. Each recording includes one ECG and two trigger channels. Across the 21 channel tables, 2,206 rows describe SEEG contacts and 426 are classified as miscellaneous. These totals count channels again when a participant performs a second task.

`task-execute` denotes actual grasping (13 recordings) and `task-imagine` denotes imagined grasping (8). The event tables contain the GraspMarkerStream strings. Each recording has 122 instantaneous markers in its events.tsv table. Use these tables for cue timing. To measure a cue interval, subtract the start onset from the next end onset for the same hand. The duration column is zero for both markers. Across all 1,260 cue pairs, the difference between end and start samples divided by the nominal sampling frequency ranges from 3.0000 to 3.0049 seconds (rounded to four decimal places). The primary .vmrk files contain only a segment boundary and the five additional .vmrk files have no marker entries. Between `experimentStarted` and `experimentEnded`, 30 left-hand cues (`Links`) and 30 right-hand cues (`Rechts`) each have a start and an end marker. The event sidecars define all six values. These markers describe cues, not measured hand movements. The converter paired each marker with the nearest Micromed sample by Lab Streaming Layer timestamp. The zero-based sample index divided by the nominal rate gives onset in seconds. The separate onset_lsl column retains elapsed time on the stream clock.

For sample-aligned analyses use `sample` or `onset`. Across the 2,562 markers the largest absolute difference between `onset_lsl` and `onset` is 144.144 ms in the primary study and 37.240 ms in the five added executions. These differences reflect the two time bases. They do not measure response latency. The primary selection tool checks the sequence of cue pairs, event bounds and sample-to-onset conversion before export.

For the primary recordings, Ottenhoff et al. describe two Micromed SD LTM amplifiers and a white matter reference selected by the epileptologist. For two additional recordings, Ottenhoff et al. (2024), section 2.4, describe the same amplifier model and a white matter reference selected by the epileptologist. The other three use `n/a` for the reference. The [toolbox workbook](https://github.com/neuralinterfacinglab/Preprocessing-sEEG/blob/09b93dd1eae63417b402367735598670433e8c68/documents/dataset.xlsx) lists reference and ground contacts for all ten grasping participants. Assigning those contacts to these recordings would require verified participant links. See [conversion notes](code/README.md) for the scope of the scripts.

## Ethics

[Ottenhoff et al. (2023)](https://doi.org/10.3389/fnins.2023.1283491) link their study to the primary OSF deposit. Match EthicsApprovalsSourceDOI in dataset_description.json to SourceDatasetDOI in the recording sidecars to identify the 16 recordings covered by this statement.

> The experimental protocol was approved by the institutional review board of Maastricht University and Epilepsy Center Kempenhaeghe (METC 2018-0451). All experiments were in accordance with the local guidelines and regulations and under supervision of experienced healthcare staff. All participants joined the study voluntarily and gave written informed consent.

### Five recordings from Preprocessing-sEEG

The [toolbox README](https://github.com/neuralinterfacinglab/Preprocessing-sEEG/blob/09b93dd1eae63417b402367735598670433e8c68/README.md) explicitly identifies the archive as “Data associated with the paper” and links to 10.17605/OSF.IO/867AG. It gives no paper title or citation. The [OSF data license](https://doi.org/10.17605/osf.io/867ag) permits reuse under CC BY 4.0. The MIT license in the toolbox applies to the software.

[Verwoert’s dissertation](https://doi.org/10.26481/dis.20251010mv), chapter 3, section 3.2.1, reports approval by the boards of Maastricht University and Epilepsy Center Kempenhaeghe (METC 2018-0451) for the re-referencing study. It states “All participants joined the study voluntarily and signed written informed consent.”

Table 3.1 and the toolbox workbook give the same task counts. Five participants performed only grasping, five only speech and five both tasks. Section 3.2.2 describes 30 cues per hand and partial overlap with earlier grasping work. These aggregate counts and task details cannot establish individual identities or protocol coverage. Section 3.6 states “The grasp task data is partially available through [23, 24]. The full data and code will be made public upon submission.” Reference 23 is the primary study above. [Reference 24](https://doi.org/10.1088/1741-2552/ad851c) describes eight participants and directs readers to [a different OSF project](https://osf.io/9xk57). The dissertation does not identify the archive for the full study.

Chapter 3 reports 10 participants who performed grasping, and the archive linked by the authors' toolbox holds 10 grasping recordings. From this match we infer that its approval and consent statement covers all five additions. The depositor has not confirmed this.

### Two recordings also in Global motor dynamics

Two execution XDF files in Preprocessing-sEEG match files in Maarten C. Ottenhoff’s [Global motor dynamics archive](https://osf.io/9xk57) (10.17605/osf.io/9xk57, [data.zip v1](https://osf.io/download/h8tr6/?version=1), CC-BY-4.0). The uncompressed XDF files match by SHA-256, and the scaled BrainVision samples match their Micromed streams. See the [comparison procedure](code/README.md#recording-comparison). This archive corroborates the two recordings. All five additions were converted from Preprocessing-sEEG.

[Ottenhoff et al. (2024)](https://doi.org/10.1088/1741-2552/ad851c) link that archive in their data availability statement. Section 2.2 states:

> The institutional review board of Maastricht University and Epilepsy Center Kempenhaeghe (METC 20180451) approved the experimental protocol. All experiments were in accordance with local guidelines and regulations, and under supervision of experienced health care staff. All participants participated voluntarily and provided written informed consent.

The file comparison establishes which recordings the second statement covers. It cannot resolve participant overlap. The three remaining execution files have no corresponding entry by size and CRC32 in either cited Ottenhoff archive. Their coverage rests on the inference from the dissertation above.
