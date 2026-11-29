# CSE422L Exam Server

A deliberately small version of the JMX exam server. Students can still use the
**same remote PCs, CLI and daemon** (`jmx start`, `jmx get questions`,
`jmx submit`, etc.), but this server does **not** judge or score anything.

> Submissions are collected and saved exactly as received. No verdict, no
> score, no Piston execution, no per-question test data, no `~judge` /
> `~testcases` / `~wrapper` folders.

## What is different from the CSE221L server

| Removed | Kept |
| --- | --- |
| `pistonjudge/` and the judge loader | TCP server + 4-byte length-prefixed JSON protocol |
| Scoring, verdicts, best-score tracking | Student roster from a CSV file given at startup |
| Wrapper/testcase folder requirements | Per-PC session/attendance approval dialog |
| `score` column and score reports | Submission files + score-free audit records |

The C++ `jmx` CLI and `jmxd` daemon are unchanged. The `score: 0` field in a
submit response exists only because `jmxd` expects an integer there; it is a
protocol placeholder, **not** a grade. Students are told this explicitly in
the server-supplied text described below.

## Layout

```
examServer/
├── server/                 # the Python server
│   ├── server.py           # entry point
│   ├── router.py           # action dispatch (all jmx actions handled)
│   ├── controller/         # one module per action
│   ├── db/
│   │   ├── schema.sql      # run only when the exam database is absent
│   │   ├── connectToDB.py
│   │   ├── connectToDBServer.py
│   │   ├── createAndPopulate.py
│   │   ├── hostSets.py     # persistent PC IP -> assigned set mapping
│   │   └── roster.py       # student roster loaded from the startup CSV
│   ├── salp/               # wire protocol (send/receive JSON)
│   └── utils/              # args, folders, dialog, slot helper, question sets
└── tests/                  # contract tests with a stub database
```

## Setup

```bash
cd ~/Work/CSE422L/examServer
conda env create -f server/environment.yml
conda activate jmx422lenv
cp .env.example server/.env      # then edit DB_* credentials
```

The startup prompts ask for a student list CSV path (for example
`~/CSE422L-15.csv`). Its first header row needs `ID` and `Name` columns;
other columns (attendance, labs, notes), secondary header rows, and blank rows
are ignored. Duplicate IDs with conflicting names are rejected. The path is
validated before the server starts listening.

Create the question folders like this (no judge/testcase folders needed):

```
~/questions/<exam_id>/A/Q1/problem.pdf
~/questions/<exam_id>/A/Q1/genetic_algorithm.py
~/questions/<exam_id>/B/Q1/a_star.py
~/questions/<exam_id>/B/Q1/writable_starter.py
...
```

`<exam_id>` is generated from the interactive setup, e.g.
`cse422l_fall2026_section1_quiz0`. Each directory directly inside the exam
folder is a **set** (A, B, ...), and each directory inside a set is a
**question** (`Q1`, `Q2`, ...). The question folder name becomes the question
ID sent to the student, so `A/Q1/genetic_algorithm.py` arrives in the student's
workspace as `Q1/genetic_algorithm.py`. A set may also keep question files
directly in the set folder (`A/genetic_algorithm.py`); in that case the
filename stem is used as the question ID. Delivered file types are `.md`,
`.py`, `.java`, and `.cpp` (sent as text) plus `.pdf` (sent as base64). Folders
starting with `~` are ignored.

### Original filenames and writable files

Every delivered question carries its original server-side filename in the
`filename` field, so the kiosk never has to guess it from the question ID.
A file named `writable_starter.py` is still sent as `writable_starter.py`;
`jmxd` strips the exact, case-sensitive `writable_` prefix before writing the
file and gives only that file to the exam taker as writable (`0644`, owned by
the kiosk user). Every other delivered file stays read-only (`0444`). A PDF
can be made writable the same way (`writable_handout.pdf`).

Two files that would land on the same kiosk path (for example `Q1/starter.py`
and `Q1/writable_starter.py`) are rejected with a duplicate-file error instead
of silently overwriting one another.

Submissions are grouped by set, then by student:

```
~/responses/<exam_id>/<set>/<student_id>/Q1_<timestamp>_<pc>.py
```

`jmx start` records the PC's set, so every later `jmx submit` and
`jmx get recent-submissions` / `jmx get best-submission` from that PC uses the
same set folder. If no mapping is available (for example, an unseen IP), the
server falls back to searching all set folders for retrieval and saves new
submissions directly under `~/responses/<exam_id>/<student_id>/` so nothing is
lost.

### Host-based set distribution

Sets are sorted naturally, and the trailing number in the PC hostname decides
which set that PC receives:

```
set_index = (host_number - 1) % number_of_sets
```

With sets `[A, B]`:

| Host | Set |
| --- | --- |
| `examkiosk1` | A |
| `examkiosk2` | B |
| `examkiosk3` | A |
| `examkiosk4` | B |

With three sets `[A, B, C]`, hosts 1–4 get `A, B, C, A`. Hostnames without a
trailing number get a stable hash-based assignment. The assignment made at
`jmx start` is stored in the `host_sets` table (keyed by the PC's IP), so a
later `jmx get questions` from that same PC receives its own set again, even
after a server restart. The `host_sets` table is created automatically if an
older exam database does not have it.

Run it:

```bash
cd ~/Work/CSE422L/examServer/server
python server.py
```

On first run, if the exam database does not exist, `db/schema.sql` is executed
to create the database and its `students`, `sessions` and `submissions` tables.
The `students` table is then populated from the CSV path entered at startup. If
the database already exists, neither step is repeated and the CSV is not read.

## CLI compatibility contract

| CLI command | Server action | Server response essentials |
| --- | --- | --- |
| `jmx hello` | handled locally by `jmxd` | `jmx` prints `Hi!` |
| `jmx hello --server` | `hello` | `status`, `message` (includes ungraded notice) |
| `jmx start -i ID` | `start` | `student_id`, `student_name`, `exam_id`, `set`, `questions[{qid, filename, content, extension, encoding, mime_type, size}]` for that host's set |
| `jmx get questions` | `get_questions` | `set` + the same `questions[...]` for the same host's set |
| `jmx submit -q Q1 -f Q1.py` | `submit` | `verdict="UNGRADED"`, `score=0`, `details` with the notice |
| `jmx get stats` | `get_stats` | `payload.stats` string with submission counts, no scores |
| `jmx get recent-submissions -q Q1` | `get_recent_submissions` | up to 3 newest `{filename, content, extension}` |
| `jmx get best-submission -q Q1` | `get_best_submission` | newest saved submission (no score to compare) |
| `jmx end` | `end` | `status: SUCCESS` |

`get stats` returns SUCCESS even when the student has no submissions yet.
`get recent-submissions` / `get best-submission` return an empty list instead
of an error when nothing has been saved.

## How students learn that submissions are ungraded

`jmxd` hardcodes the success text for `start` and `end`, so the notice is
placed in every server field that the CLI actually prints:

- `jmx hello --server` message
- `jmx submit` → `Server response: Details: ...`
- `jmx get stats` message and stats text
- `jmx get recent-submissions` / `jmx get best-submission` messages

The `start` response also carries a `notice` field for future clients. No
changes to the remote PCs are required.

## Tests

```bash
cd ~/Work/CSE422L/examServer
python -m unittest discover -s tests -v
```

The tests use a stub database and still check every router action, the fields
`jmxd` parses, and the ungraded messaging.
