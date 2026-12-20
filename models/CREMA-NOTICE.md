# Attribution and conditions of use

Model: the CREMA structured chord model, `training/chords/resources/model.h5` of [bmcfee/crema](https://github.com/bmcfee/crema)
at commit 051c91697fd16856a0a1019cc06ee1f11fb52c5f, converted to ONNX for this app. Licensed under the BSD 2-Clause
License. (CREMA's `setup.cfg` names ISC; its `LICENSE.md`, the licence text the repository ships, is BSD 2-Clause.)

## Attribution

> Brian McFee, Juan Pablo Bello.
> **"Structured training for large-vocabulary chord recognition."**
> Proceedings of the 18th International Society for Music Information Retrieval Conference (ISMIR), Suzhou, 2017.

CREMA: Copyright (c) 2017, Brian McFee, BSD 2-Clause License.

## Changes made

The Keras checkpoint was converted to ONNX. The harmonic constant-Q front end (44.1 kHz, 4096-sample hop, six octaves
from C1 at 36 bins per octave, harmonics 1 and 2, decibels relative to the loudest bin) is part of the graph, written as
convolutions with librosa's own filters and resampling. No weights were modified or fine-tuned. The converted file
matches CREMA's own pipeline (pumpp 0.6.0, librosa 0.9.2, TensorFlow 2.15) on the conversion fixtures: the most likely
chord agrees on every frame. The app reads the model's outputs per beat; the conversion scripts are in `scripts/crema/`
of the Silly MIDI Tools repository.

## Use in this app

The model finds the chords in a recording for the MIDI editor's Chords lane. It is downloaded on demand and is not
bundled.
