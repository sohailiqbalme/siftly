# Analysis scripts

## User study (NFR-6)

`user_study_analysis.py` analyses the filled user-study sheet (one row
per participant, columns of
`docs/05-quality/user-study-kit/timing-sheet.csv`): completion without
help, median times, pre/post gain, Likert medians, and — when both
groups are present — a two-group Mann-Whitney U comparison with effect
sizes plus Fisher's exact test. Test choices and reasons are in the
script header. Stdlib only:

```bash
python3 analysis/user_study_analysis.py <filled-sheet>.csv
```

**No study has run yet.** The only filled sheet here,
`synthetic_user_study_TEST_ONLY.csv`, contains invented rows that exist
solely to test the script. Its filename contains "synthetic", so the
script prints a TEST ONLY banner at the top and bottom of the report.
Never report those numbers as study results, and never rename the file
to remove the warning. Real results belong in a new sheet with
participant codes only (no names), produced by running the kit in
`docs/05-quality/user-study-kit/`.
