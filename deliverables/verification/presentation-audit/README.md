# GarudaSense presentation and rehearsal

Open [GarudaSense-Presentation.pptx](GarudaSense-Presentation.pptx). PowerPoint exported all ten corrected slides at 1600 × 900. Keep the [PDF copy](GarudaSense-Presentation.pdf) or [slide preview](slide-preview.png) open locally as a fallback. The benchmark and bandwidth charts show separate measurements.

## Three-minute judge walkthrough

| Time | On screen | What to say |
|---|---|---|
| 0:00–0:35 | Select the bundled VisDrone basketball court clip (`uav0000086`). Point out the annotated feed, crowd motion grid and frame-age indicator. | “This is recorded aerial footage running through the local detection pipeline right now. The map is local. This clip has no synchronized camera pose, so geographic targeting and calibrated crowd density are unavailable.” |
| 0:35–1:05 | Press **L**. Point out the paused image and continuing telemetry. Press **L** again and wait for **LIVE**. | “The gateway can stop sending images while it keeps sending crowd and detection metadata. The dashboard separates an intentional pause from an interrupted feed.” |
| 1:05–2:20 | Open **Evidence Vault**. Seal, download the bundle and unsigned integrity PDF, then upload the downloaded bundle against the same evidence record. Offer the judge a same-length, one-byte change. | “The browser sends the actual bytes. The gateway recomputes SHA-256 and reports the comparison. The altered copy can also show the first differing offset when the stored original is available.” |
| 2:20–3:00 | Press **M** or show slide 7. Close on the basketball court and held-out avenue results. | “We scored 2,887 labeled frames per version across eleven VisDrone clips. The court was 83.80% precision and 79.50% recall. The held-out avenue was 58.55% precision and 12.99% recall. Scene geometry and occlusion matter.” |

Use [localhost](http://127.0.0.1:8000) from the presentation machine. Run `python scripts/preflight_tgiccc.py` from the repo, then launch `LAUNCH_TGICCC_DEMO.bat`. If the stage camera or venue network is unavailable, use bundled replay. Keep the deck open locally and use the browser rehearsal screenshots if the gateway fails. Use a fresh demo session and keep the same clip selected until you seal. The session's rolling buffer can contain frames from earlier selections. The reset shortcut **R** clears unsealed session state and uploaded videos. Use it between demos when those uploads can be discarded.

To produce the altered copy after downloading the sealed bundle, replace the filename in this command and run it in the download directory.

```powershell
python -c "from pathlib import Path; p=Path('downloaded-bundle.bin'); b=p.read_bytes(); p.with_name(p.stem+'-altered.bin').write_bytes(b[:-1]+bytes([b[-1]^1]))"
```

## Questions to rehearse

| Judge question | Evidence-backed answer |
|---|---|
| Is this real-time at 4K? | The prior valid 4K pair measured 11.11 → 11.32 replay FPS, excluding JPEG and network. Repeat runs yielded different detections and invalidate a repeatable speed claim. The stage demo uses the bundled court clip. |
| What did the detector miss? | On the labeled 4K crossing, track 26 matched 13 of 155 unoccluded appearances and 0 of 145 heavily occluded appearances. The held-out avenue’s 12.99% recall exposes a separate generalization gap. |
| What happens when detection stops or video freezes? | The browser rehearsal withheld real WebSocket frames. It showed **DELAYED**, then retained and dimmed the last image and displayed **Signal Interrupted**, before returning to **LIVE** when delivery resumed. |
| Is this identifying people? | The working appearance search compares clothing colors. Lighting, similar clothing and missing crops all limit its usefulness. The local demonstration uses operator review. |
| Can the system contact emergency services? | The local workflow exercises a confirmation gate, then generates a CAP-format payload and a route for example responders. Agency receipt and field routing require an integration trial. |
| What does the seal prove? | A byte-for-byte digest match to the stored bundle at sealing time. The PDF is an unsigned integrity report. Device provenance, third-party custody and admissibility need their own validation. |
| Is the thermal mode a sensor? | Thermal LUT applies a false-color palette to the RGB replay. |
| What does telemetry-only save? | The local replay log reports actual WebSocket payload bytes divided by elapsed time. Rates vary with scene and processing cadence. The two bundled VisDrone samples measured 833–1,202 kB/s in video mode and 9.13–9.53 kB/s in telemetry-only mode in this run. |

## Audit evidence

- Windows launch preflight passed 6/6. The browser rehearsal exercised 1080p and 720p, live playback and offline map rendering, upload, heartbeat recovery, vision/flow controls, all operator views, benchmark metrics, evidence and reset.
- The Python suite passed 68 tests. The only pytest warning concerned a deprecated AnyIO plugin API. The frontend production build passed. Lint exited successfully with one React effect warning and Vite reported the large frontend bundle.
- The isolated API ran with authentication enabled for protected routes and passed 10/10. Four bundled clips and a separate upload each streamed annotated JPEGs and telemetry-only packets. Each sealed bundle matched its downloaded original and rejected a same-length one-byte alteration. [API output](evidence/api.stdout.txt) · [Replay results](evidence/replay.jsonl)
- Docker Engine 28.3.3 under WSL built the image. Its smoke test passed non-root execution (UID 100), upload/replay, authenticated sealing, restart, and persisted SHA-256 verification.
- Antigravity’s local index associated 19 conversations with this workspace. Reviewed themes include authentication, SQLite persistence, offline map and UI work, corrupt upload handling, HUD controls, evidence/copy tools, dispatch and demo packaging. The audit used the current working tree, including commits `6eb8261`, `93d3544`, `121805a` and `d092485`. The older Desktop deck makes claims that conflict with the measured results. Use the deck linked above.

### 4K decoder investigation

The same image tensor yielded identical class-score arrays across 20 OpenVINO CPU compiles. The box-coordinate array switched between two outputs. Replacing the detector's distribution-to-distance 1×1 convolution with its equivalent weighted sum made one input reproducible across 12 compiles. Two isolated experimental 600-frame runs reproduced all 1,208 annotation outcomes from the valid historical candidate, with 462 true positives, 415 false positives and 746 false negatives. They ran at 9.34 and 8.18 FPS while other audit tasks were active. The experiment does not establish a speed gain or accuracy parity on the other clips, so the decoder change remains experimental. [Original compile outputs](evidence/models.txt) · [Experimental run 1](evidence/reduce-1.json) · [Experimental run 2](evidence/reduce-2.json)

This rehearsal covers localhost and the local container. A field pilot still needs calibrated paired telemetry and video, actual camera and network failure testing, production access control and confirmation of agency integration and operational procedures. [Labeled replay benchmark](../visdrone-replay-recovery/README.md)
