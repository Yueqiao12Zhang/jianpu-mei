# Additional checks for jp-mei/0.3

Run from the release root after installation. Both checks read the archived data.

    .venv/bin/python -B src/repro/check_durations.py .
    .venv/bin/python -B src/repro/check_technique_controls.py . > replay.csv

## Consistency of the two duration values

The first script uses only XML from encodings/dizi15 and encodings/gt30. It skips grace groups. For u underlines, a augmentation dots and d extension positions, it evaluates (2 − 2^−a) / 2^u + d in quarter notes. Independently, for numeric MEI dur and a dots count k, it evaluates (4 / dur) × (2 − 2^−k). Calculations use exact rational arithmetic. The check applies to these profile records, without tuplets or other time modifications. It does not assess the completeness of the transcription against the scans.

The sole discrepancy is note a1 of madi_p0134 (Ma 2004, printed page 124, PDF page 134). The count includes the two extension positions occupied by breath vibrato. Its four quarter notes require dur="1" in this exercise. The archived record retains two quarter notes and the MEI retains dur="2". The script reports the discrepancy in durations.txt. The published counts in the manuscript describe this frozen version. Any subsequent data correction should be versioned separately.

## Technique comparisons

The second script uses the release's alignment, relation tuples and mutation generator. It compares single-note marks as a multiset of sign type and aligned target. It excludes the 15 digit controls. It flags a trial if at least one single-note mark or relation differs. This check does not run the event error rate diagnostic, which requires relative pitches that may be absent on MEI readback.

The procedure detected all 247 single mutations. For unchanged copies it compared each original written record and relation record with its clone. For identifier changes it compared the two MEI readbacks before and after consistently renaming every XML ID and its local references. No excerpt in either condition showed a technique difference and all 91 technique objects matched in each condition. The same 15 excerpts were used in both conditions. These are implementation checks. They give no estimate of a recognizer's accuracy or of robustness to other encoding differences.

The per-excerpt control results are recorded in controls.csv. The original six-output sample and comparisons are in encodings/n1/manifest.json and results/n1/ in the release. The alignment and sign-counting rules are implemented in src/jianpu_eval/jner/align.py and scoring.py.
