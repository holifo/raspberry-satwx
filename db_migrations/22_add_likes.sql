-- likes on a capture's pictures (v1.7.0, Lib\Likes): one per browser and picture. `pass` is the
-- capture's file_path (kept by a reprocess, unlike its id), `image` the picture's file-name suffix
-- (as Capture::getEnhancements lists it), `viewer` a hash of the browser's random sw1_like cookie,
-- `ipk` a hash of the address and the day (only for the hourly cap, never shown)
CREATE TABLE IF NOT EXISTS image_likes (
  pass text NOT NULL,
  image text NOT NULL,
  viewer text NOT NULL,
  ts integer NOT NULL,
  ipk text,
  PRIMARY KEY (pass, image, viewer)
);
CREATE INDEX IF NOT EXISTS image_likes_ipk ON image_likes (ipk, ts);
