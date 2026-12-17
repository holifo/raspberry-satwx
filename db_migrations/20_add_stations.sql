-- A column from Raspberry-Downlink v2.23.0, before the split. Raspberry-SatWX doesn't use it; it
-- stays so that a database brought over from Raspberry-Downlink and a new one have the same columns.
ALTER TABLE decoded_passes ADD COLUMN stations integer;
UPDATE decoded_passes SET stations = img_count WHERE sat_type = 4;
