-- v1.16.0: seconds of the pass in which the satellite sent a bare carrier instead of data (a fault of
-- its transmitter), found by spectrogram.py satellite_carrier; NULL = not looked for
ALTER TABLE decoded_passes ADD COLUMN carrier_s integer;
