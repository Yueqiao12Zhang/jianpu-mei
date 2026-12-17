"""Reproduce the Figure 1 denominator and the tonic-only control from frozen inputs."""
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from musicdiff import DetailLevel
from musicdiff.annotation import AnnScore
from musicdiff.m21utils import M21Utils
from repro.fig1 import REF, REAL, WScore, BL, score_sample

def counts(record):
    detail = 0
    for name in BL.OMRNED_DETAIL_NAMES:
        detail |= int(getattr(DetailLevel, name))
    annotated = AnnScore(BL.to_music21(record), detail)
    bars = [b for part in annotated.part_list for b in part.bar_list]
    notes = [n for b in bars for n in b.annot_notes]
    assert not any(b.extras_list for b in bars)
    assert len(notes) == 10
    for note in notes:
        assert len(note.pitches) == 1
        assert M21Utils.pitch_size(note.pitches[0]) == 1
        # AnnNote.notation_size adds one for note_head after the pitch terms.
        assert note.notation_size() == 2
    assert annotated.notation_size() == 20
    print(record.side, len(bars), "measures, 10 pitches + 10 noteheads = 20 units")

if __name__ == "__main__":
    ref, pred = WScore.load(REF), WScore.load(REAL)
    counts(ref)
    counts(pred)
    ned = BL.omr_ned(ref, pred)
    assert (ned["cost"], ned["n_ref"], ned["n_pred"]) == (32, 20, 20)
    print("OMR-NED = 32/(20+20)")
    assert ref.tonic == "C"
    test = replace(ref, side="prediction", tonic="D")
    result = score_sample(ref, test, "core")
    assert (result["FP"], result["FN"], result["TP"]) == (0, 0, 27)
    print("Tonic-only change from 1=C to 1=D: 27/27 signs match, JNER = 0")
