# Absolute paths in `code/` (close-out, 3 Nov 2026)

The conversion scripts were run on Voyager (SDSC) inside Kubernetes Jobs and keep the paths of that environment. They are listed here instead of being edited, so the scripts stay exactly as run. To re-run a script, replace each path with the location named in the last column.

| file | line | path as written | what it is / what to use |
|---|---|---|---|
| `code/c14s2_common.py` | 50 | `/voyager/ceph/groups/sdp190/bpinto/ieeg-nemar-20261005` | campaign root on Voyager (`$R`/`W`); replace with your own working directory |
| `code/c14s2_common.py` | 65 | `/voyager/ceph/groups/sdp190` | campaign root on Voyager (`$R`/`W`); replace with your own working directory |
| `code/c14s2_conv_lit126.py` | 17 | `harness/c14s2_conv_lit126.py` | shipped here as `code/c14s2_conv_lit126.py` |
