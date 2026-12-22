-- v1.6.0: the steady lines (spurs) heard during a pass, found by spectrogram.py from its spectrum:
-- JSON [[MHz, dB above the noise, % of the pass present, 1 when inside the LRPT signal], …]
ALTER TABLE decoded_passes ADD COLUMN spurs text;
