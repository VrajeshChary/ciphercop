# GarudaSense sample data

The `footage` folder contains two 768 × 432 MP4 clips at 12 frames per second. The first shows an elevated view of a paved outdoor lot and contains 647 frames. The second shows an indoor corridor and contains 732 frames. Their capture device and geographic location are unverified. Corresponding copies in `backend/media` are available through the dashboard's source selector.

The Hyderabad waypoints in `telemetry` and example profiles in `watchlist` are demonstration data. There is no timestamp alignment or calibration tying the waypoints to either clip. The dashboard leaves the replay location and physical density unknown.

`forensic_pairs` contains historical sample bundles and PDFs. To test the current workflow, seal frames from the running replay, download the resulting bundle, and compare candidate uploads against that record.

The additional aerial replay used for verification is a 36-frame excerpt of VisDrone2019-MOT test-challenge sequence `uav0000006_06900_v`. The clip in the dashboard's uploaded sources uses original frames 0000001–0000036 in order, encoded at 12 FPS for playback. It has no accompanying pose or ground calibration. [Source frames](https://huggingface.co/datasets/huseyincavus/visdrone2019-mot/tree/main/VisDrone2019-MOT-test-challenge/VisDrone2019-MOT-test-challenge/sequences/uav0000006_06900_v)
