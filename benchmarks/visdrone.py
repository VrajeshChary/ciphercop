"""Compare GarudaSense detectors at IoU 0.50 on labeled VisDrone MOT frames.

Run from the repository root: python -m benchmarks.visdrone SEQUENCE_DIRECTORY --tune
Then run without --tune to compare the 480 baseline with the production default.
The input directory contains annotations.txt and numbered seven-digit JPEGs.
"""
import argparse
import csv
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

from backend.edge_pipeline import RealVideoCVPipeline


def score(detections, people, ignored):
    """Confidence-ordered one-to-one matching, followed by ignored-region filtering."""
    matched = set()
    fp = 0
    gt = people[:, 2:6].copy()
    gt[:, 2:] += gt[:, :2]
    ignore_boxes = ignored[:, 2:6].copy()
    ignore_boxes[:, 2:] += ignore_boxes[:, :2]
    for det in sorted(detections, key=lambda d: -d["conf"]):
        if det["cls_id"] != 0:
            continue
        box = np.array(det["bbox"])
        area = np.prod(box[2:] - box[:2])
        overlap = np.maximum(0, np.minimum(gt[:, 2:], box[2:]) - np.maximum(gt[:, :2], box[:2])).prod(axis=1)
        iou = overlap / (area + people[:, 4] * people[:, 5] - overlap)
        if matched:
            iou[list(matched)] = 0
        if len(iou) and iou.max() >= 0.5:
            matched.add(int(iou.argmax()))
            continue
        ignored_area = np.maximum(0, np.minimum(ignore_boxes[:, 2:], box[2:]) - np.maximum(ignore_boxes[:, :2], box[:2])).prod(axis=1)
        if not np.any(ignored_area >= 0.5 * area):
            fp += 1
    return matched, fp


def metrics(counts):
    tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
    return dict(tp=tp, fp=fp, fn=fn, precision=tp/max(tp+fp, 1),
                recall=tp/max(tp+fn, 1), f1=2*tp/max(2*tp+fp+fn, 1))


class ObservedPipeline(RealVideoCVPipeline):
    def detect_pedestrians(self, frame, **options):
        self.detections = super().detect_pedestrians(frame, **options)
        return self.detections


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--sizes", nargs="+", type=int, help="Explicit tuning resolutions")
    parser.add_argument("--tune", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.sizes and not args.tune:
        parser.error("--sizes applies only to tuning")
    profiles = (args.sizes or [480, 768, 960, 1280]) if args.tune else [480, "production"]
    rows = np.loadtxt(args.directory/"annotations.txt", delimiter=",", usecols=range(10), dtype=int)
    files = sorted(args.directory.glob("[0-9]*.jpg"))
    if args.tune:
        indices = list(range(1, 65, 4))
    else:
        indices = list(range(65, len(files)+1))
        assert indices and all(int(p.stem) == i for i,p in enumerate(files, 1))
    assert files and all((args.directory/f"{i:07d}.jpg").is_file() for i in indices)
    streams = {}
    times = Counter()
    counts = defaultdict(Counter)
    instance_rows = []
    sample = cv2.imread(str(files[0]))
    for size in profiles:
        override = None if size == "production" else size
        pipeline = ObservedPipeline(str(args.directory/"%07d.jpg"), inference_size=override)
        assert pipeline.detector_backend == "yolov8"
        pipeline.detect_pedestrians(sample)
        if not args.tune:
            # Start frame 65 with the real predecessor for optical flow.
            assert pipeline.cap.set(cv2.CAP_PROP_POS_FRAMES, 64)
            pipeline.pending_frame = None
            pipeline.frame_index = 64
            pipeline.prev_gray = cv2.imread(str(files[63]), cv2.IMREAD_GRAYSCALE)
        streams[size] = pipeline
    for pos, idx in enumerate(indices):
        labels = rows[rows[:, 0] == idx]
        people = labels[(labels[:, 6] > 0) & np.isin(labels[:, 7], [1, 2])]
        ignored = labels[(labels[:, 6] == 0) | (labels[:, 7] == 0)]
        marks = {}
        for size in (profiles if (pos//16)%2 == 0 else reversed(profiles)):
            pipeline = streams[size]
            start = time.perf_counter()
            if args.tune:
                pipeline.detect_pedestrians(cv2.imread(str(files[idx-1])))
            else:
                _, _, crowd, _ = pipeline.process_next_frame({}, {})
                assert crowd["source_frame"] == idx
            times[size] += time.perf_counter()-start
            matched, fp = score(pipeline.detections, people, ignored)
            counts[size].update(tp=len(matched), fp=fp, fn=len(people)-len(matched))
            marks[size] = matched
        for i, row in enumerate(people):
            instance_rows.append([idx, *row[[1,2,3,4,5,7,8,9]].tolist(), *[int(i in marks[s]) for s in profiles]])
        if (pos+1)%100 == 0:
            print("Scored", pos+1, "frames", flush=True)
    summary = {s:dict(**metrics(counts[s]), frames=len(indices), fps=len(indices)/times[s]) for s in profiles}
    print(json.dumps(summary, indent=2), flush=True)
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output/"metrics.json").write_text(json.dumps(summary, indent=2))
        with (args.output/"labeled-people.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["frame","track","x","y","width","height","category","truncation","occlusion",*[f"hit_{s}" for s in profiles]])
            writer.writerows(instance_rows)


if __name__ == "__main__":
    main()
