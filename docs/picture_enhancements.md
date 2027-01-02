# Picture enhancements

After a Meteor pass is decoded, `scripts/image_processors/enhance_images.py` gives its pictures four last touches. They are on
by default; turn them off with **Enhance the pictures** in Admin > Settings (`enhance_images: false`). A change counts for new passes.

| Step | Pictures | What it does |
|---|---|---|
| Cloud detail | MSA | SatDump draws thick cloud as plain white there. Its shape is in channels 1 and 2, so it is taken from them: nothing is invented. |
| Missing data | colour and infrared pictures | A part that was not received is left dark. It used to look like thick cloud (MCIR, 3.9 um) or clear sky (MSA). Short gaps, up to 40 lines, stay filled from the lines around them. |
| Dark land | MSA | Large dark land areas are made brighter. That is the colour of the map under the clouds, not a measurement. |
| Sharpening | colour pictures | Light, and not on noise or the map's lines. |

- **The ends of a pass:** where hardly anything was received, the lines are cut off. Every picture of the pass is cut alike, so the
  compare slider still fits.
- **The single-channel pictures** (MSU-MR Channel 1 to 6) keep the values that were received. Use those to measure or compare.
- **The capitals map and the daily map** are drawn from the satellite's data in another way and are not changed.

To redo a pass that is still kept: `./scripts/reprocess_meteor.sh -l`, then `./scripts/reprocess_meteor.sh` with its number.
