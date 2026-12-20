# Paths used by `code/`

No machine-specific absolute paths remain in these files. Each script needs the following placeholder replaced with a location on
your system before it is run:

| placeholder | used in | what to use |
|---|---|---|
| `<PATH_TO_WORK>` | `bids_common.py` (default of the environment variable `R`) | set `R` to your working directory, or edit the default |
| `<PATH_TO_QUOTA_ROOT>` | `bids_common.py` (free-space check) | any directory on the same file system as `R`, or remove the check |

Scripts take the source directory and the NEMAR tree as command-line arguments (see the docstring at the top of each file), so
no other paths are hard-coded.
