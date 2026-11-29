"""Score labeled VisDrone clips using the deployed pipeline and a frozen baseline.

Run from the repo root. Supply the pre-change backend/edge_pipeline.py via
--baseline-source. The cache contains one directory per sequence with original
seven-digit JPEG filenames and annotations.txt from VisDrone2019-MOT-val.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
import multiprocessing
import sys
import tempfile
import time
from collections import Counter
from difflib import unified_diff
from pathlib import Path

import cv2
import numpy as np

from benchmarks.visdrone import metrics, score

SCENES = (("uav0000086_00000_v", 65, 464), ("uav0000339_00001_v", 1, 275))
HELD_OUT_CROSSING = ("uav0000137_00458_v", 1, 233)
FRESH_CROSSING = ("uav0000305_00000_v", 1, 184)
NIGHT_CROSSING = ("uav0000117_02622_v", 1, 349)
UNSEEN_CROSSING = ("uav0000182_00000_v", 1, 300)
RESERVED_CROSSING = ("uav0000268_05773_v", 1, 300)
RESERVED_EXTENSION = ("uav0000268_05773_v", 301, 600)
UHD_CROSSING = ("uav0000268_05773_v", 1, 600)
TEST_DEV_CROSSING = ("uav0000297_00000_v", 1, 146)
TEST_DEV_NIGHT = ("uav0000119_02301_v", 1, 179)
TEST_DEV_ROUNDABOUT = ("uav0000355_00001_v", 1, 160)
TEST_DEV_NIGHT_INTERSECTION = ("uav0000120_04775_v", 1, 120)
TEST_DEV_AVENUE = ("uav0000188_00000_v", 1, 120)
FIELDS = ("frame", "track", "x", "y", "width", "height", "category", "truncation", "occlusion")
GROUPS = ("small", "partial", "heavy", "any_occlusion", "small_occluded")
FROZEN_BASELINES = {
    "stable-4k": "dae47c6379b81d5f88a4c520baea96c581ad39cb12be2f8d47cf9398fecfb799",
    "replay-recovery": "de85e093c4eacc00426268c6e0a563b6663c4cabad1e53b56143e90295c217e4",
    "occlusion-throughput": "349f3c2513518b9c4f9e4669a429e8dd46fbe7c17ac699bf6abfd3f6dbd424af",
    "heartbeat-release": "681263b33bec68af8b3b5631c0047be0eaafcc8ac7538c0063840adb5b22e818",
    "uhd-detail": "ed4c95c4333973f8ebca415d4c1f826955cdc15d42d9a4cd1231454e4e146280",
    "uhd-recovery": "963670429575b4807d6ecffe95661fb939375fc1d651b9b1f1e2958a1742fe6d",
    "intersection-precision": "9c1c9a071f28b0dfed90da4e890e8f52740db52aa66ce0fde80b5a4fcd8d5039",
    "crossing-precision": "8c2a5c6ec1f21c871b6c7cfd710a1eb83c2cd66f76351273c53b2a0c0efb5efe",
    "refinement": "8ddf7e2ad8899839a33fe9d69a047d96d0d5e574782e5b8a7503329e2c3d4a29",
    "throughput": "3a30e2319d31dc1c835eb4c6f3ff11cafec8390a209696936ef9760696be621f",
    "release": "8e3889a9f0113c06f1d7d6fa893f6c12413d3f8c8c6d45e4e4e2fd882019fd63",
    "antigravity": "a4861a6d6cbbfc92ed3624d14c417d1dba32316ac4c9fb895af10fe941686ab3",
    "visdrone-partial": "7c50480a0d83433761db10069f374e236f9645b01bf5399001f130ecb59d59f4",
    "visdrone-precision": "d2cad61d733133b6e1dcb9f0783247f129255bf5ed749a8ed65a01dd01af10c2",
    "pytorch960": "f0b47942237e629344952f9d6b19113fa57afb443f245a25f022b33d332b11ed",
    "int8-1536": "351ebe688d5cc46a2575dccbb4c07c1fd50028d2684edc86462382f6cdb71e4c",
}
ANNOTATION_SHA256 = {
    "uav0000188_00000_v": "59e6b6e3d6456c333da6c23fb719fd1daba1603aca8e242fc40b92e4f5c405b6",
    "uav0000120_04775_v": "051cedf5cfd3fe345d7aaa78e545d0d6f810a5650558020203df985675ba23f5",
    "uav0000355_00001_v": "a0666d7b7dd140634df7aea3d9e5f5a8891fd6e1d139092aa36184d1e115ac1b",
    "uav0000119_02301_v": "cb87d0028f5a43322aa7a345e5c9f5a00202f021c2c3ddfc2727fa0442d32945",
    "uav0000297_00000_v": "df3bdf7a688d183b5ed9117c8aff8e425109ced0d6858fc9a03b078bc977d37a",
    "uav0000268_05773_v": "0ec45408deafc855d4d1e06cddff24c002e7423f27ca28dedd0becedff978ec7",
    "uav0000182_00000_v": "d463eda76e1fb9eb5d94a6edc04df34e8723bb80206b28e99cd364e8616a3db4",
    "uav0000117_02622_v": "31658130cfc9a03b86c6cdb888d6655bff80917a872a72c49d9265a2370815c1",
    "uav0000137_00458_v": "f055c20516df44a7092500e868830ac3a07f24e02f3241992ff211e3438887cc",
    "uav0000305_00000_v": "6414b5f6ab2e35cb20d04a226438b58f69bb89ece8561fb471a8fa1b687a5280",
    "uav0000086_00000_v": "3a6942ae4692f3e129a7b39539c653648d8bf57a77bc37a7a38ce16bb8fb1bcd",
    "uav0000339_00001_v": "e7f17b7132ef3c08b1f4818f6931af8c76228f7c3b0958f3e974341c4bc53a2a",
}


def load_pipeline(path, profile):
    spec = importlib.util.spec_from_file_location(f"garudasense_{profile}_pipeline", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.RealVideoCVPipeline


def instance_groups(height, occlusion):
    small = height < 32
    return (small, occlusion == 1, occlusion == 2, occlusion > 0, small and occlusion > 0)


def run_profile(scene, first, last, profile, source_file, weights, expected_backend, out, frozen_support=None, frozen_detector=None):
    import torch
    import ultralytics
    if frozen_detector is not None:
        spec = importlib.util.spec_from_file_location("backend.aerial_detector", frozen_detector)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    if frozen_support is not None:
        spec = importlib.util.spec_from_file_location("backend.aerial_support", frozen_support)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    implementation = load_pipeline(source_file, profile)

    class Observed(implementation):
        def detect_pedestrians(self, frame, **options):
            self.observed = super().detect_pedestrians(frame, **options)
            return self.observed

    frames = sorted(scene.glob("[0-9]*.jpg"))
    if [int(f.stem) for f in frames] != list(range(1, last + 1)):
        raise ValueError(f"Incomplete sequence {scene.name}")
    annotation_file = scene / "annotations.txt"
    if hashlib.sha256(annotation_file.read_bytes()).hexdigest() != ANNOTATION_SHA256[scene.name]:
        raise ValueError(f"Annotation checksum differs for {scene.name}")
    labels = np.loadtxt(annotation_file, delimiter=",", usecols=range(10), dtype=int)
    source = str(scene / "%07d.jpg")
    pipe = Observed(source, weights_path=str(weights))
    if pipe.detector_backend == "opencv_hog":
        raise RuntimeError("Unexpected substitute detector")
    # Warm inference and all postprocessing outside the timed window. Reopening
    # clears playback state before scoring, including optical flow history.
    for _ in range(3):
        pipe.process_next_frame({}, {})
    pipe.open_video(source)
    if first > 1:
        assert pipe.cap.set(cv2.CAP_PROP_POS_FRAMES, first - 1)
        pipe.pending_frame = None
        pipe.frame_index = first - 1
        pipe.prev_gray = cv2.imread(str(frames[first - 2]), cv2.IMREAD_GRAYSCALE)

    counts = Counter()
    denominators = Counter()
    hits = Counter()
    durations = []
    frame_methods = Counter()
    with ((out / f"{profile}.csv").open("w", newline="") as handle,
          (out / f"{profile}-frames.csv").open("w", newline="") as frame_handle):
        writer = csv.writer(handle)
        writer.writerow((*FIELDS, "hit"))
        frame_writer = csv.writer(frame_handle)
        frame_writer.writerow(("frame", "tp", "fp", "fn", "processing_seconds", "method"))
        for idx in range(first, last + 1):
            frame_labels = labels[labels[:, 0] == idx]
            gt = frame_labels[(frame_labels[:, 6] > 0) & np.isin(frame_labels[:, 7], [1, 2])]
            ignored = frame_labels[(frame_labels[:, 6] == 0) | (frame_labels[:, 7] == 0)]
            pipe.observed = None
            start = time.perf_counter()
            _, _, crowd, _ = pipe.process_next_frame({}, {})
            durations.append(time.perf_counter() - start)
            assert crowd["source_frame"] == idx
            if expected_backend is not None and crowd["detector_backend"] != expected_backend:
                raise RuntimeError(f"Expected {expected_backend}, got {crowd['detector_backend']}")
            boxes = pipe.observed
            assert boxes is not None and sum(d["cls_id"] == 0 for d in boxes) == crowd["person_count"]
            matched, fp = score(boxes, gt, ignored)
            counts.update(tp=len(matched), fp=fp, fn=len(gt) - len(matched))
            method = crowd.get("detection_method", "detector")
            frame_methods[method] += 1
            frame_writer.writerow((idx, len(matched), fp, len(gt) - len(matched), durations[-1], method))
            for i, row in enumerate(gt):
                hit = int(i in matched)
                writer.writerow((idx, *row[[1, 2, 3, 4, 5, 7, 8, 9]].tolist(), hit))
                for name, selected in zip(GROUPS, instance_groups(row[5], row[9])):
                    if selected:
                        denominators[name] += 1
                        hits[name] += hit
            if (idx - first + 1) % 100 == 0:
                print(f"{scene.name} {profile}: {idx - first + 1}/{last - first + 1}", flush=True)

    detail = {key: {"hit": hits[key], "labeled": denominators[key],
                    "recall": hits[key] / denominators[key] if denominators[key] else None}
              for key in GROUPS}
    result = dict(**metrics(counts), labeled=counts["tp"] + counts["fn"], first=first,
                  last=last, frames=len(durations), seconds=sum(durations),
                  fps=len(durations) / sum(durations), groups=detail, detector=pipe.detector_backend,
                  frame_methods=dict(frame_methods),
                  torch_threads=torch.get_num_threads(), opencv_threads=cv2.getNumThreads(),
                  torch=str(torch.__version__), ultralytics=ultralytics.__version__, opencv=cv2.__version__)
    (out / f"{profile}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    pipe.cap.release()
    print(scene.name, profile, json.dumps(result), flush=True)


def render_examples(cache, output, scenes=SCENES):
    """Show matched annotation transitions, favoring hard cases near each scene midpoint."""
    from PIL import Image, ImageDraw, ImageFont

    sheet = Image.new("RGB", (960, 287 * len(scenes)), "white")
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.load_default(size=20)
    caption = ImageFont.load_default(size=14)
    statuses = (("Recovered", 0, 1), ("Still missed", 0, 0), ("Lost", 1, 0))
    for scene_index, (name, first, last) in enumerate(scenes):
        with (output / name / "labeled-people.csv").open() as handle:
            rows = [{k: int(v) for k, v in row.items()} for row in csv.DictReader(handle)]
        midpoint = (first + last) / 2
        y = scene_index * 287
        draw.text((12, y + 8), f"{name}  |  labeled person appearances", font=title, fill="#172033")
        for col, (status, before, after) in enumerate(statuses):
            x = 12 + 316 * col
            candidates = [r for r in rows if (r["hit_before"], r["hit_after"]) == (before, after)]
            draw.text((x, y + 39), status, font=caption, fill="#172033")
            if not candidates:
                draw.text((x, y + 72), "No example in this scene", font=caption, fill="#505866")
                continue
            def priority(row):
                difficult = int(row["height"] < 32) + int(row["occlusion"] > 0)
                return -difficult, abs(row["frame"] - midpoint), row["track"]
            r = min(candidates, key=priority)
            with Image.open(cache / name / f"{r['frame']:07d}.jpg") as full:
                left = max(0, min(full.width - 168, r["x"] + r["width"] // 2 - 84))
                top = max(0, min(full.height - 112, r["y"] + r["height"] // 2 - 56))
                crop = full.crop((left, top, left + 168, top + 112)).resize((294, 196))
            scale = 294 / 168
            box = [(r["x"] - left) * scale, (r["y"] - top) * scale,
                   (r["x"] + r["width"] - left) * scale, (r["y"] + r["height"] - top) * scale]
            ImageDraw.Draw(crop).rectangle(box, outline="#ffdf48", width=2)
            sheet.paste(crop, (x, y + 61))
            draw.text((x, y + 260), f"Frame {r['frame']} / ID {r['track']} / {r['height']} px / occl. {r['occlusion']}",
                      font=caption, fill="#172033")
    sheet.save(output / "examples.png")


def nonselection_results(output, selection):
    """Score the complementary frame window using the existing paired predictions and times."""
    summary = {}
    for name, first, last in SCENES:
        omitted = set(selection[name])
        if not omitted or not omitted.issubset(range(first, last + 1)):
            raise ValueError(f"Invalid development frames for {name}")
        out = output / name
        profiles = {}
        summary[name] = {"excluded_frames": sorted(omitted), "profiles": profiles}
        for profile in ("before", "after"):
            count = Counter()
            elapsed = 0.0
            frames = 0
            with (out / "per-frame.csv").open() as handle:
                for row in csv.DictReader(handle):
                    if int(row["frame"]) in omitted:
                        continue
                    frames += 1
                    elapsed += float(row[f"processing_seconds_{profile}"])
                    for key in ("fp", "fn", "tp"):
                        count[key] += int(row[f"{key}_{profile}"])
            denominator, hits = Counter(), Counter()
            with (out / "labeled-people.csv").open() as handle:
                for row in csv.DictReader(handle):
                    if int(row["frame"]) in omitted:
                        continue
                    hit = int(row[f"hit_{profile}"])
                    mask = instance_groups(int(row["height"]), int(row["occlusion"]))
                    for key, selected in zip(GROUPS, mask):
                        if selected:
                            denominator[key] += 1
                            hits[key] += hit
            assert frames == last - first + 1 - len(omitted) and frames > 0
            groups = {k: {"hit": hits[k], "labeled": denominator[k],
                          "recall": hits[k] / denominator[k] if denominator[k] else None}
                      for k in GROUPS}
            profiles[profile] = dict(**metrics(count), frames=frames, fps=frames/elapsed, groups=groups)
    (output / "nonselection-metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-source", type=Path, required=True)
    parser.add_argument("--baseline-detector", type=Path, help="Frozen aerial_detector.py for baselines that use the EdgeFirst detector")
    parser.add_argument("--include-held-out-crossing", action="store_true")
    parser.add_argument("--include-fresh-crossing", action="store_true")
    parser.add_argument("--include-night-crossing", action="store_true", help="Score the five-scene release set")
    parser.add_argument("--include-unseen-crossing", action="store_true", help="Score the release set and reserved intersection")
    parser.add_argument("--include-reserved-crossing", action="store_true",
                        help="Score the six established scenes and a reserved seventh crossing")
    parser.add_argument("--include-testdev-crossing", action="store_true",
                        help="Score the seven established scenes and a reserved MOT test-dev crossing")
    parser.add_argument("--include-testdev-night", action="store_true",
                        help="Score the eight established scenes and a reserved MOT test-dev night crossing")
    parser.add_argument("--include-testdev-roundabout", action="store_true",
                        help="Score the eight established scenes and a reserved MOT test-dev roundabout")
    parser.add_argument("--include-testdev-night-intersection", action="store_true",
                        help="Score the nine established scenes and a reserved MOT test-dev night intersection")
    parser.add_argument("--include-testdev-avenue", action="store_true",
                        help="Score the ten established scenes and a reserved MOT test-dev avenue crossing")
    parser.add_argument("--only-scene", help="Run a single scene from the selected suite into a separate --output directory")
    parser.add_argument("--reserved-crossing-extension", action="store_true",
                        help="Score only frames 301 through 600 of the reserved crossing")
    parser.add_argument("--reverse-order", action="store_true", help="Reverse the before/after execution order for a paired timing repeat")
    parser.add_argument("--baseline-support", type=Path, help="Frozen aerial_support.py for the VisDrone precision baseline")
    parser.add_argument("--baseline-version", choices=FROZEN_BASELINES, default="pytorch960")
    parser.add_argument("--baseline-weights", type=Path, default=Path("models/yolov8n.pt"))
    parser.add_argument("--candidate-source", type=Path, default=Path("backend/edge_pipeline.py"))
    parser.add_argument("--candidate-weights", type=Path, default=Path("models/yolov8n.pt"))
    parser.add_argument("--candidate-backend", help="Fail if a scored frame uses another backend")
    parser.add_argument("--selection-frames", type=Path,
                        help="JSON mapping sequence names to frame numbers used for configuration selection")
    parser.add_argument("--cache", type=Path, default=Path(tempfile.gettempdir()) / "GarudaSense-VisDrone-val")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.reserved_crossing_extension and args.output is None:
        parser.error("--reserved-crossing-extension requires a separate --output directory")
    scenes = SCENES
    include_night_intersection = args.include_testdev_night_intersection or args.include_testdev_avenue
    include_roundabout = args.include_testdev_roundabout or include_night_intersection
    include_testdev = args.include_testdev_crossing or args.include_testdev_night or include_roundabout
    if args.include_night_crossing or args.include_unseen_crossing or args.include_reserved_crossing or include_testdev:
        scenes += (HELD_OUT_CROSSING, FRESH_CROSSING, NIGHT_CROSSING)
    elif args.include_fresh_crossing:
        scenes += (HELD_OUT_CROSSING, FRESH_CROSSING)
    elif args.include_held_out_crossing:
        scenes += (HELD_OUT_CROSSING,)
    if args.include_unseen_crossing or args.include_reserved_crossing or include_testdev:
        scenes += (UNSEEN_CROSSING,)
    if include_testdev:
        scenes += (UHD_CROSSING, TEST_DEV_CROSSING)
    elif args.include_reserved_crossing:
        scenes += (RESERVED_CROSSING,)
    if args.include_testdev_night:
        scenes += (TEST_DEV_NIGHT,)
    if include_roundabout:
        scenes += (TEST_DEV_ROUNDABOUT,)
    if include_night_intersection:
        scenes += (TEST_DEV_NIGHT_INTERSECTION,)
    if args.include_testdev_avenue:
        scenes += (TEST_DEV_AVENUE,)
    if args.reserved_crossing_extension:
        scenes = (RESERVED_EXTENSION,)
    if args.only_scene:
        scenes = tuple(scene for scene in scenes if scene[0] == args.only_scene)
        if not scenes or args.output is None:
            parser.error("--only-scene requires a selected scene ID and a separate --output directory")
    production = args.candidate_source
    if args.output is None:
        folder = {"pytorch960": "visdrone-two-scenes", "int8-1536": "visdrone-precision",
                  "visdrone-precision": "visdrone-partial", "visdrone-partial": "visdrone-small-crossings",
                  "antigravity": "visdrone-release", "release": "visdrone-throughput",
                  "throughput": "visdrone-refinement", "refinement": "visdrone-crossing-precision",
                  "crossing-precision": "visdrone-intersection-precision",
                  "intersection-precision": "visdrone-uhd-recovery",
                  "uhd-recovery": "visdrone-uhd-detail",
                  "heartbeat-release": "visdrone-occlusion-throughput",
                  "occlusion-throughput": "visdrone-replay-recovery",
                  "replay-recovery": "visdrone-stable-4k",
                  "stable-4k": "visdrone-fast-4k",
                  "uhd-detail": "visdrone-heartbeat-release"}[args.baseline_version]
        args.output = Path("deliverables/verification") / folder
    args.output.mkdir(parents=True, exist_ok=True)
    baseline = args.baseline_source.read_bytes()
    # Account for CRLF/LF conversions when restoring the archived text.
    expected_hash = FROZEN_BASELINES[args.baseline_version]
    if hashlib.sha256(baseline).hexdigest() != expected_hash:
        canonical = baseline.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        lf = args.baseline_source.read_text(encoding="utf-8").encode()
        if all(hashlib.sha256(s).hexdigest() != expected_hash for s in (canonical, lf)):
            raise ValueError(f"Source differs from the frozen {args.baseline_version} baseline")
    diff = unified_diff(production.read_text(encoding="utf-8").splitlines(True),
                        args.baseline_source.read_text(encoding="utf-8").splitlines(True),
                        fromfile="a/backend/edge_pipeline.py", tofile="b/backend/edge_pipeline.py")
    (args.output / "restore-baseline.patch").write_text("".join(diff), encoding="utf-8")
    if args.baseline_version in {"visdrone-partial", "antigravity", "release", "throughput", "refinement", "crossing-precision", "intersection-precision", "uhd-recovery", "uhd-detail", "heartbeat-release", "occlusion-throughput", "replay-recovery", "stable-4k"}:
        if args.baseline_detector is None:
            parser.error(f"The {args.baseline_version} baseline requires --baseline-detector")
        frozen = args.baseline_detector.read_text(encoding="utf-8")
        accepted = {
            "stable-4k": {"71a2d78e3b9bca1a4dd035d65a18b95e01811aec6f5aadb4142eb41d317d1b3a"},
            "replay-recovery": {"0149bc88b739ac3aa9cca1c8d2567123688a9d733e3f3dde4df99be88aa178d8"},
            "occlusion-throughput": {"c9bd65d503fd810098c12fd8a7d03b9c9d000a6818d30409e46ec421dd50315a"},
            "heartbeat-release": {"ad69a8190d833ced91dccba7f8b4216d390d5d5e15398f143229578c143c1d10"},
            "uhd-detail": {"0b620865fc436fb89b621e874dafa51eba1973d81b7f1bbf99151ef881b1bfac"},
            "uhd-recovery": {"69f0cf1f6ca463191d19374f403c2e90b273b129b886e38f9b22ad7c24e99354"},
            "intersection-precision": {"f7d290ff3a08f7c5450d4ef21606d45425858ad5b4a4bd839b992eab01482b88"},
            "crossing-precision": {"5f2a3acfc9408e56f2599374b940f5ea192501586ef957da390fb1abb24422b9"},
            "refinement": {"5f2a3acfc9408e56f2599374b940f5ea192501586ef957da390fb1abb24422b9"},
            "release": {"bc8ef1fe0932c7104094787cbccb08902c4b3cf14241430335aa0fef8ad4f9ac"},
            "throughput": {"bc8ef1fe0932c7104094787cbccb08902c4b3cf14241430335aa0fef8ad4f9ac"},
            "antigravity": {"2fac95bdcf153b1b05ba612e938172e074c7087e2987bfe54e04589ed8e5ef13"},
            "visdrone-partial": {"bf9eff0ed084a6493db4d38574483b7154cb9b156104865ba5f8b2a23a4e8a3d",
                                 "17451cd4a431b3667319d10c89e3426bdb12e111b99bb20979416cf435925b5d"},
        }[args.baseline_version]
        if hashlib.sha256(frozen.encode()).hexdigest() not in accepted:
            raise ValueError("Incorrect frozen aerial detector")
        diff = unified_diff(Path("backend/aerial_detector.py").read_text(encoding="utf-8").splitlines(True),
                            frozen.splitlines(True), fromfile="a/backend/aerial_detector.py", tofile="b/backend/aerial_detector.py")
        with (args.output / "restore-baseline.patch").open("a", encoding="utf-8") as handle:
            handle.writelines(diff)
    if args.baseline_version == "visdrone-precision":
        if args.baseline_support is None:
            parser.error("The visdrone-precision baseline requires --baseline-support")
        support = args.baseline_support.read_bytes().replace(b"\r\n", b"\n")
        digest = "c002a0b375aedce5943917d81dd0318ee259ec5b1afd4f70c85a2c60c92162fa"
        if all(hashlib.sha256(data).hexdigest() != digest for data in (support, support.replace(b"\n", b"\r\n"))):
            raise ValueError("Incorrect frozen aerial support implementation")
        diff = unified_diff(Path("backend/aerial_support.py").read_text().splitlines(True),
                            args.baseline_support.read_text().splitlines(True),
                            fromfile="a/backend/aerial_support.py", tofile="b/backend/aerial_support.py")
        with (args.output / "restore-baseline.patch").open("a", encoding="utf-8") as handle:
            handle.writelines(diff)
    context = multiprocessing.get_context("spawn")
    summary = {}
    for scene_index, (name, first, last) in enumerate(scenes):
        scene = args.cache / name
        out = args.output / name
        out.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            order = ("before", "after") if scene_index == 0 else ("after", "before")
            if args.reverse_order:
                order = order[::-1]
            for profile in order:
                if profile == "before":
                    src, weights = args.baseline_source, args.baseline_weights
                    expected = "yolov8" if args.baseline_version == "pytorch960" else "yolov8-openvino-int8-cpu"
                    if args.baseline_version == "visdrone-precision":
                        expected = "visdrone-yolo11n-openvino-int8-cpu"
                    elif args.baseline_version in {"visdrone-partial", "antigravity", "release", "throughput", "refinement", "crossing-precision", "intersection-precision", "uhd-recovery", "uhd-detail", "heartbeat-release", "occlusion-throughput", "replay-recovery", "stable-4k"}:
                        expected = "edgefirst-yolov8s-openvino-int8-cpu"
                else:
                    src, weights, expected = production, args.candidate_weights, args.candidate_backend
                process = context.Process(target=run_profile,
                                          args=(scene, first, last, profile, src, weights, expected, tmp,
                                                args.baseline_support if profile == "before" else None,
                                                args.baseline_detector if profile == "before" else None))
                process.start()
                process.join()
                if process.exitcode != 0:
                    raise RuntimeError(f"{name} {profile} failed")
            profiles = {p: json.loads((tmp / f"{p}.json").read_text()) for p in order}
            summary[name] = profiles
            with ((tmp / "before.csv").open() as a, (tmp / "after.csv").open() as b,
                  (out / "labeled-people.csv").open("w", newline="") as output):
                before, after = csv.reader(a), csv.reader(b)
                assert next(before) == next(after)
                writer = csv.writer(output)
                writer.writerow((*FIELDS, "hit_before", "hit_after"))
                recovered = lost = 0
                for row, other in zip(before, after, strict=True):
                    assert row[:-1] == other[:-1]
                    writer.writerow((*row, other[-1]))
                    recovered += (row[-1], other[-1]) == ("0", "1")
                    lost += (row[-1], other[-1]) == ("1", "0")
                profiles.update(recovered=recovered, lost=lost)
            with ((tmp / "before-frames.csv").open() as a, (tmp / "after-frames.csv").open() as b,
                  (out / "per-frame.csv").open("w", newline="") as frame_out):
                before, after = csv.reader(a), csv.reader(b)
                header = next(before)
                assert header == next(after)
                writer = csv.writer(frame_out)
                writer.writerow(("frame", *(f"{k}_before" for k in header[1:]),
                                 *(f"{k}_after" for k in header[1:])))
                for row, other in zip(before, after, strict=True):
                    assert row[0] == other[0]
                    writer.writerow((*row, *other[1:]))
        with (out / "subgroups.csv").open("w", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(("group", "labeled", "before_hits", "after_hits", "before_recall", "after_recall"))
            for group in GROUPS:
                before = profiles["before"]["groups"][group]
                after = profiles["after"]["groups"][group]
                assert before["labeled"] == after["labeled"]
                writer.writerow((group, before["labeled"], before["hit"], after["hit"],
                                 before["recall"], after["recall"]))
        (args.output / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    render_examples(args.cache, args.output, scenes)
    if args.selection_frames:
        selection = json.loads(args.selection_frames.read_text(encoding="utf-8"))
        nonselection_results(args.output, selection)


if __name__ == "__main__":
    main()

