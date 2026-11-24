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
| Scoring, verdicts, best-score tracking | Student roster from Google Sheets |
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
│   │   └── gdrive/         # Google Sheets student roster
│   ├── salp/               # wire protocol (send/receive JSON)
│   └── utils/              # interactive args, folders, dialog, slot helper
└── tests/                  # contract tests with a stub database
```

## Setup

```bash
cd ~/Work/CSE422L/examServer
conda env create -f server/environment.yml
conda activate jmx422lenv
cp server/.env.example server/.env      # then edit DB_* credentials
# Put service_account.json inside server/, or set GOOGLE_SERVICE_ACCOUNT_JSON.
```

Create the question folders like this (no judge/testcase folders needed):

```
~/questions/<exam_id>/Q1/Q1.md
~/questions/<exam_id>/Q1/Q1.py
~/questions/<exam_id>/Q2/Q2.md
...
```

`<exam_id>` is generated from the interactive setup, e.g.
`cse422l_fall2026_section1_quiz0`. Each question subfolder needs at least one
`.md`, `.py`, `.java`, or `.cpp` file. Folders starting with `~` are ignored.
Responses are created automatically under `~/responses/<exam_id>/<student_id>/`.

Run it:

```bash
cd ~/Work/CSE422L/examServer/server
python server.py
```

On first run, if the exam database does not exist, `db/schema.sql` is executed
to create the database and its `students`, `sessions` and `submissions` tables.
The `students` table is then populated from the configured Google Sheet. If
the database already exists, neither step is repeated.

## CLI compatibility contract

| CLI command | Server action | Server response essentials |
| --- | --- | --- |
| `jmx hello` | handled locally by `jmxd` | `jmx` prints `Hi!` |
| `jmx hello --server` | `hello` | `status`, `message` (includes ungraded notice) |
| `jmx start -i ID` | `start` | `student_id`, `student_name`, `exam_id`, `questions[{qid, content, extension}]` |
| `jmx get questions` | `get_questions` | `questions[...]` in the same shape |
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
