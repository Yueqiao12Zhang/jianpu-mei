"""JNER v0.1: written-jianpu evaluation (docs/omr_metric_design_spec.md).

  model     the written view W (anchors, boundaries, marks) and its JSON form
  render    jianpu-ly + LilyPond rendering of fragments, with a log of what LilyPond actually drew
  gt        fragments cut from a .jly label at bar lines, and their W ground truth
  align     the W-anchor alignment of spec §5.2
  scoring   tokens, JNER, Boundary-F1, MarkJoint-F1, and the legacy EER on the same sample
  adapters  each OMR system's output -> W
  baselines token SER and OMR-NED (MusicDiff) on the same W

JNER is a proposed metric, not a validated one; EER (jianpu_eval.score) is kept unchanged next to it.
"""
