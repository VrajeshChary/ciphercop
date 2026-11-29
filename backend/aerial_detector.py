"""CPU aerial person detection with motion-aligned support for overlapping people."""
from functools import lru_cache

import cv2
import numpy as np

_MOTION_POINTS = np.array([[.5, .5], [.35, .25], [.65, .25], [.35, .7], [.65, .7]], np.float32)
_PATCH_AXIS = np.linspace(.1, .9, 7, dtype=np.float32)


@lru_cache(maxsize=16)
def _camera_grid(h, w):
    return np.stack(np.meshgrid(np.linspace(4, w - 5, 14), np.linspace(4, h - 5, 8)), axis=-1).reshape(-1, 2)


def box_iou(a, b):
    width = np.minimum(a[:, None, 2], b[:, 2]) - np.maximum(a[:, None, 0], b[:, 0])
    height = np.minimum(a[:, None, 3], b[:, 3]) - np.maximum(a[:, None, 1], b[:, 1])
    intersection = np.maximum(0, width) * np.maximum(0, height)
    areas = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    other_areas = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return intersection / np.maximum(1, areas[:, None] + other_areas - intersection)


def backward_motion(gray, previous, people, measure_camera=True, scale=0.5):
    """Measure local displacement at five interior points and camera motion on a grid."""
    offsets = _MOTION_POINTS
    interior = people[:, None, :2] + (people[:, None, 2:4] - people[:, None, :2]) * offsets
    h, w = gray.shape
    points = interior.reshape(-1, 2) * scale
    if measure_camera:
        points = np.vstack((points, _camera_grid(h, w))).astype(np.float32)
    old, status, error = cv2.calcOpticalFlowPyrLK(gray, previous, points, None, winSize=(17, 17), maxLevel=3)
    valid = status.ravel().astype(bool)
    displacement = (1.0 / scale) * (old.reshape(-1, 2) - points)
    split = len(people) * len(offsets)
    local = displacement[:split].reshape(-1, len(offsets), 2)
    mask = valid[:split].reshape(-1, len(offsets))
    local[~mask] = np.inf
    motion = np.zeros((len(people), 2), np.float32)
    samples = mask.sum(axis=1)
    usable = samples > 0
    ordered = np.sort(local[usable], axis=1)
    count = samples[usable]
    indices = np.arange(len(count))
    motion[usable] = (ordered[indices, (count - 1) // 2] + ordered[indices, count // 2]) * .5
    if not measure_camera:
        return motion, None
    background = displacement[split:][valid[split:]]
    camera = np.median(background, axis=0) if len(background) else np.zeros(2)
    errors = np.where(mask, error[:split].reshape(mask.shape), 0)
    reliable = usable & (errors.sum(axis=1) < 45 * samples)
    relative = np.linalg.norm(motion - camera, axis=1)
    return motion, np.clip((relative - 2) / 5, 0, 1) * reliable


def patch_samples(gray, boxes, scale=0.5):
    """Sample a 7 × 7 grid inside each box in the downscaled image."""
    axis = _PATCH_AXIS
    size = boxes[:, 2:4] - boxes[:, :2]
    x = scale * (boxes[:, 0, None] + size[:, 0, None] * axis)
    y = scale * (boxes[:, 1, None] + size[:, 1, None] * axis)
    shape = (len(boxes), 7, 7)
    grid_x = np.broadcast_to(x[:, None, :], shape).reshape(-1, 7)
    grid_y = np.broadcast_to(y[:, :, None], shape).reshape(-1, 7)
    samples = cv2.remap(gray, grid_x, grid_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    samples = samples.reshape(len(boxes), -1).astype(np.float32)
    return samples - samples.mean(axis=1, keepdims=True)


class AerialPersonDetector:
    backend = "edgefirst-yolov8s-openvino-int8-cpu"

    def __init__(self, model_path):
        import openvino as ov
        self._core = ov.Core()
        self._graph = self._core.read_model(model_path)
        self._stabilize_box_decoder(self._graph, ov.opset13)
        self.model = self._core.compile_model(self._graph, "CPU", {"PERFORMANCE_HINT": "LATENCY"})
        self._tile_requests = None
        _, self.height, self.width, _ = self.model.input(0).shape
        self.reset()

    @staticmethod
    def _stabilize_box_decoder(graph, ops):
        # The bundled decoder's 1x1 convolution is a weighted sum of the
        # 16 distances. The CPU plugin can compile it into two different box
        # decoders while keeping class scores identical.
        for node in graph.get_ordered_ops():
            if node.get_friendly_name() != "/model.22/dfl/conv/Conv" or node.get_type_name() != "Convolution":
                continue
            probabilities, weights = (port.get_source_output() for port in node.inputs())
            if tuple(weights.get_shape()) != (1, 16, 1, 1):
                raise ValueError("Unexpected EdgeFirst box decoder weight shape")
            weights = ops.reshape(weights, ops.constant([1, 16, 1, 1], np.int64), False)
            distances = ops.reduce_sum(ops.multiply(probabilities, weights), ops.constant([1], np.int64), True)
            node.output(0).replace(distances.output(0))
            graph.validate_nodes_and_infer_types()
            return
        raise ValueError("Missing EdgeFirst box decoder")

    def reset(self):
        self.previous = np.empty((0, 6), np.float32)
        self.gray = None
        self.flow_scale = 0.5
        self.thumbnail = None
        self.mirror = False
        self.frames_since_detection = 0
        self.method = "detector"
        self.accepted = np.empty(0, bool)
        self.adjustment = np.empty((0, 4), np.float32)
        self.cars = np.empty((0, 6), np.float32)
        self.previous_patches = None
        self.rider_boxes = None
        self.rider_matches = np.empty(0, bool)
        self.tiled = False
        self.tile_pass = 0
        self.detail_center = None
        self.detail_support = None

    def _source_xywh(self, positions, left, top, scale):
        boxes = positions.T * [self.width, self.height, self.width, self.height]
        boxes[:, :2] -= boxes[:, 2:] / 2
        if self.mirror:
            boxes[:, 0] = self.width - boxes[:, 0] - boxes[:, 2]
        boxes[:, :2] -= [left, top]
        return boxes / scale

    @staticmethod
    def _can_confirm_detail(base_people, crop):
        x1, y1, x2, y2 = crop
        intersection = np.minimum(base_people[:, 2:4], (x2, y2)) - np.maximum(base_people[:, :2], (x1, y1))
        # A detail box stays inside the crop and has height < 60 and width <= .85 * height.
        # Its IoU cannot exceed this intersection divided by the regular box area.
        max_intersection = np.clip(intersection, 0, (51, 60)).prod(axis=1)
        area = np.maximum(1, (base_people[:, 2:4] - base_people[:, :2]).prod(axis=1))
        # Leave headroom for rounding when crop-relative boxes become source coordinates.
        return np.any(max_intersection / area >= .419)

    def _prepare_input(self, frame):
        h, w = frame.shape[:2]
        scale = min(self.width / w, self.height / h)
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
        left, top = (self.width - nw) // 2, (self.height - nh) // 2
        if self.tiled:
            # Resize directly into the padded input instead of copying the
            # resized crop into a second allocation.
            image = np.empty((self.height, self.width, 3), dtype=frame.dtype)
            image[:top] = image[top + nh:] = 114
            image[top:top + nh, :left] = image[top:top + nh, left + nw:] = 114
            cv2.resize(frame, (nw, nh), dst=image[top:top + nh, left:left + nw])
        else:
            image = cv2.copyMakeBorder(cv2.resize(frame, (nw, nh)), top, self.height - nh - top,
                                       left, self.width - nw - left, cv2.BORDER_CONSTANT, value=(114, 114, 114))
        if self.mirror:
            cv2.flip(image, 1, dst=image)
        return image[None], (h, w, left, top, scale)

    def proposals(self, frame, collect_riders=True):
        image, geometry = self._prepare_input(frame)
        output = self.model(image, share_inputs=True, share_outputs=True)[0][0]
        return self._decode_proposals(output, geometry, collect_riders)

    def _decode_proposals(self, output, geometry, collect_riders):
        h, w, left, top, scale = geometry
        candidates = np.maximum.reduce((output[4], output[5], output[7])) >= .055
        scores = output[4:, candidates]
        classes = scores.argmax(axis=0)
        keep = (classes < 2) | (classes == 3)
        confidence = scores.max(axis=0)[keep]
        boxes = self._source_xywh(output[:4, candidates][:, keep], left, top, scale)
        indices = np.asarray(cv2.dnn.NMSBoxes(boxes.tolist(), confidence.tolist(), .055, .6), dtype=int)
        boxes[:, 2:] += boxes[:, :2]
        boxes[:, ::2] = boxes[:, ::2].clip(0, w)
        boxes[:, 1::2] = boxes[:, 1::2].clip(0, h)
        rows = np.column_stack((boxes, confidence, classes[keep]))[indices].astype(np.float32)
        people = rows[rows[:, 5] < 2, :4]
        height = people[:, 3] - people[:, 1]
        if (collect_riders and len(people) >= 5 and np.count_nonzero((rows[:, 5] == 3) & (rows[:, 4] >= .25)) >= 12
                and 2 * np.count_nonzero(height <= 36) >= len(people)):
            # EdgeFirst VisDrone classes bicycle, tricycle, awning-tricycle and motor.
            rider_score = np.maximum.reduce((output[6], output[10], output[11], output[13]))
            riders = (rider_score >= .25) & (rider_score >= np.maximum(output[4], output[5]))
            self.rider_boxes = self._source_xywh(output[:4, riders], left, top, scale)
            self.rider_boxes[:, 2:] += self.rider_boxes[:, :2]
        return rows

    def _regular_tile_proposals(self, frame, crops):
        if self._tile_requests is None:
            self._tile_requests = ()
            if self.model.get_property("INFERENCE_NUM_THREADS") >= 6:
                try:
                    model = self._core.compile_model(self._graph, "CPU", {
                        "PERFORMANCE_HINT": "LATENCY", "NUM_STREAMS": 3, "INFERENCE_NUM_THREADS": 6,
                    })
                    self._tile_requests = tuple(model.create_infer_request() for _ in range(3))
                except (RuntimeError, ValueError):
                    # The single-request CPU path works on runtimes without multiple streams.
                    pass

        if not self._tile_requests:
            return [self.proposals(frame[y:y2, x:x2], collect_riders=False) for x, y, x2, y2 in crops]

        rows = []
        for start in range(0, len(crops), len(self._tile_requests)):
            batch = crops[start:start + len(self._tile_requests)]
            requests = self._tile_requests[:len(batch)]
            inputs = []
            for request, (x, y, x2, y2) in zip(requests, batch):
                image, geometry = self._prepare_input(frame[y:y2, x:x2])
                inputs.append((image, geometry))
                request.start_async([image], share_inputs=True)
            for request, (_, geometry) in zip(requests, inputs):
                request.wait()
                rows.append(self._decode_proposals(request.get_output_tensor().data[0], geometry, False))
        return rows

    def _tiled_proposals(self, frame):
        """Run overlapping views with less downsampling than the full frame."""
        h, w = frame.shape[:2]
        tile_w, tile_h = round(w * .59), round(h * .59)
        bands = (0, h - tile_h) if self.tile_pass == 0 else ((h - tile_h) * (self.tile_pass % 2),)
        crops = [(x, y, x + tile_w, y + tile_h) for y in bands for x in (0, w - tile_w)]
        center = np.array([w / 2, h / 2])
        small_people = self.previous[self.accepted & (self.previous[:, 4] >= .20)
                                     & (self.previous[:, 3] - self.previous[:, 1] < 60)]
        if len(small_people):
            centers = (small_people[:, :2] + small_people[:, 2:4]) * .5
            observed = np.median(centers, axis=0)
            center += [.15, .45] * (observed - center)
        self.detail_center = center if self.detail_center is None else .65 * self.detail_center + .35 * center
        dw, dh = round(w * .45), round(h * .45)
        dx, dy = (w - dw) // 2, (h - dh) // 2
        crops.append((dx, dy, dx + dw, dy + dh))
        views = self._regular_tile_proposals(frame, crops)
        for rows, (x, y, _, _) in zip(views, crops):
            rows[:, :4] += (x, y, x, y)
        proposals = np.concatenate(views)
        # Periodically inspect a closer view of the active small-person cluster.
        # The extra view supplements the regular views without replacing their boxes.
        self.detail_support = None
        if self.tile_pass % 4 == 1 and len(small_people):
            dw, dh = round(w * .27), round(h * .27)
            dx = max(0, min(w - dw, round(self.detail_center[0] - dw / 2)))
            dy = max(0, min(h - dh, round(self.detail_center[1] - dh / 2)))
            base_people = proposals[proposals[:, 5] < 2]
            if self._can_confirm_detail(base_people, (dx, dy, dx + dw, dy + dh)):
                detail = self.proposals(frame[dy:dy + dh, dx:dx + dw], collect_riders=False)
                sizes = detail[:, 2:4] - detail[:, :2]
                detail = detail[(detail[:, 5] < 2) & (detail[:, 4] >= .22)
                                & (sizes[:, 1] >= 12) & (sizes[:, 1] < 60)
                                & (sizes[:, 0] <= .85 * sizes[:, 1])]
                detail[:, :4] += (dx, dy, dx, dy)
                overlap = box_iou(detail, base_people)
                confirmed = (overlap >= .42).any(axis=1)
                self.detail_support = detail[confirmed]
                strong_base = (overlap[:, base_people[:, 4] >= .24] >= .35).any(axis=1)
                proposals = np.concatenate((proposals, detail[confirmed & ~strong_base]))
        groups = []
        for is_person in (True, False):
            rows = proposals[(proposals[:, 5] < 2) == is_person]
            xywh = rows[:, :4].copy()
            xywh[:, 2:4] -= xywh[:, :2]
            keep = np.asarray(cv2.dnn.NMSBoxes(xywh.tolist(), rows[:, 4].tolist(), .055, .45), dtype=int)
            groups.append(rows[keep])
        self.tile_pass += 1
        return np.concatenate(groups), np.asarray(crops)

    @staticmethod
    def _uncovered(boxes, crops, fresh):
        centers = (boxes[:, :2] + boxes[:, 2:4]) * .5
        inside = ((centers[:, None] >= crops[None, :, :2])
                  & (centers[:, None] < crops[None, :, 2:])).all(axis=2)
        duplicates = (box_iou(boxes, fresh) >= .45).any(axis=1)
        return ~(inside.any(axis=1) | duplicates)

    def _select_tiled(self, rows, crops, gray, motion=None):
        if self.gray is None or not (len(self.previous) + len(self.cars)):
            return self.select(rows, gray)
        # These are current-frame, patch-checked boxes from the band that
        # will receive fresh inference on the next detector pass.
        if motion is None:
            self.verify_motion(gray)
        else:
            self._apply_motion(gray, *motion)
        hold = self._uncovered(self.previous, crops, rows[rows[:, 5] < 2])
        hold_cars = self._uncovered(self.cars, crops, rows[rows[:, 5] == 3])
        people, accepted, adjustment = self.previous[hold], self.accepted[hold], self.adjustment[hold]
        cars = self.cars[hold_cars]
        self.select(rows, gray)
        self.previous = np.concatenate((self.previous, people))
        self.accepted = np.concatenate((self.accepted, accepted))
        self.adjustment = np.concatenate((self.adjustment, adjustment))
        self.rider_matches = np.zeros(len(self.previous), bool)
        self.cars = np.concatenate((self.cars, cars))
        return self._tracked_rows()

    def _tracked_rows(self):
        people = self.previous[self.accepted].copy()
        people[:, :4] += self.adjustment[self.accepted]
        people[:, 5] = 0
        return np.concatenate((people, self.cars))

    def select(self, rows, gray):
        self.previous_patches = None
        people = rows[(rows[:, 5] < 2) & ((rows[:, 3] - rows[:, 1]) >= 12)].copy()
        old, self.previous = self.previous, people.copy()
        self.rider_matches = np.zeros(len(people), bool)
        if self.rider_boxes is not None and len(self.rider_boxes) and len(people):
            lo = np.maximum(people[:, None, :2], self.rider_boxes[None, :, :2])
            hi = np.minimum(people[:, None, 2:4], self.rider_boxes[None, :, 2:4])
            overlap = np.maximum(0, hi - lo).prod(axis=2)
            person_area = (people[:, 2:4] - people[:, :2]).prod(axis=1)
            self.rider_matches = (overlap >= .70 * person_area[:, None]).any(axis=1) & (person_area > 0)
        previous_gray, self.gray = self.gray, gray
        cars = rows[(rows[:, 5] == 3) & (rows[:, 4] >= .25)].copy()
        cars[:, 5] = 2
        self.cars = cars
        if not len(people):
            self.accepted = np.empty(0, bool)
            self.adjustment = np.empty((0, 4), np.float32)
            return cars
        confidence = people[:, 4]
        pair_score = np.zeros(len(people))
        relative_motion = np.zeros(len(people))
        continuing = np.zeros(len(people), bool) if self.tiled else None
        if len(old) and previous_gray is not None:
            if previous_gray is gray:
                shift = np.zeros_like(people[:, :4])
            else:
                flow, relative_motion = backward_motion(gray, previous_gray, people, scale=self.flow_scale)
                shift = np.tile(flow, (1, 2))
            overlap = box_iou(people[:, :4] + shift, old)
            current, past = np.nonzero(overlap >= .4)
            used, seen = set(), set()
            for k in np.argsort(-overlap[current, past]):
                a, b = current[k], past[k]
                if a in used or b in seen:
                    continue
                used.add(a)
                seen.add(b)
                pair_score[a] = np.sqrt(confidence[a] * old[b, 4])
                if continuing is not None:
                    continuing[a] = (self.accepted[b] and old[b, 4] >= .60
                                     and confidence[a] >= .075 and overlap[a, b] >= .60)
                people[a, :4] = .65 * people[a, :4] + .35 * (old[b, :4] - shift[a])
        overlap = box_iou(self.previous, self.previous)
        np.fill_diagonal(overlap, 0)
        overlap[:, confidence < .18] = 0
        crowding = np.minimum(1, 4 * overlap.max(axis=1))
        small = self.previous[:, 3] - self.previous[:, 1] < 40
        # The two native human classes have different confidence distributions
        # at small scales. Give crowd overlap less weight for tiny proposals.
        people_class = people[:, 5]
        cutoff = .46 + .04 * people_class - .08 * relative_motion - .19 * crowding
        cutoff -= small * (.15 - .09 * crowding - .08 * people_class)
        if self.tiled:
            # The closer views already localize small boxes. Retain weaker
            # proposals when another detector pass independently supports them.
            cutoff[small] = .18
        self.accepted = (confidence >= .09) & ((pair_score >= cutoff) | (confidence >= cutoff + .20))
        if self.tiled and self.detail_support is not None and len(self.detail_support):
            corroborated = (box_iou(self.previous, self.detail_support) >= .42).any(axis=1)
            self.accepted |= small & (confidence >= .22) & corroborated
        size = people[:, 2:4] - people[:, :2]
        margin = .015 * size
        # Calibrate the reported extent only. Flow and patch verification
        # continue to sample the original detector box.
        margin[small] = 0 if self.tiled else size[small] * np.array([.221, -.01075], dtype=np.float32)
        if continuing is not None:
            # A distant upright person can have a convincing but under-wide box.
            # Leave all boxes that already pass the replay width gate intact.
            narrow = ((people[:, 2].astype(np.int32) - people[:, 0].astype(np.int32) < 12)
                      & (size[:, 0] >= 8) & (size[:, 1] >= 24) & (size[:, 0] < .39 * size[:, 1]))
            supported = (confidence >= .44) | ((confidence >= .18) & (pair_score >= .25))
            # A current upright proposal can sustain an already confirmed
            # track across one refresh. Its low score cannot confirm the
            # next refresh, and intervening frames still need patch evidence.
            continuing &= small & narrow
            self.accepted |= continuing
            calibrate = small & narrow & (supported | continuing) & self.accepted
            margin[calibrate, 0] = np.maximum(0, (np.minimum(16, .47 * size[calibrate, 1]) - size[calibrate, 0]) / 2)
            # A subpixel translation between detector passes can make an
            # 11.x-pixel box alternate between widths 11 and 12 after rounding.
            # Preserve supported tracks across that rounding boundary.
            reported_width = (people[:, 2] + margin[:, 0]) - (people[:, 0] - margin[:, 0])
            rounding_boundary = (small & self.accepted & (confidence >= .44)
                                 & (reported_width >= 11.5) & (reported_width < 12)
                                 & (size[:, 1] >= 24) & (size[:, 0] < .39 * size[:, 1]))
            margin[rounding_boundary, 0] += (12.125 - reported_width[rounding_boundary]) / 2
        people[:, :2] -= margin
        people[:, 2:4] += margin
        self.adjustment = people[:, :4] - self.previous[:, :4]
        people[:, 5] = 0
        return np.concatenate((people[self.accepted], cars))

    @staticmethod
    def _measure_motion(previous_gray, gray, rows, before, scale):
        motion, _ = backward_motion(previous_gray, gray, rows, measure_camera=False, scale=scale)
        moved = rows.copy()
        moved[:, :4] += np.tile(motion, (1, 2))
        if before is None:
            before = patch_samples(previous_gray, rows, scale=scale)
        after = patch_samples(gray, moved, scale=scale)
        norm = np.sqrt((before * before).sum(axis=1) * (after * after).sum(axis=1))
        verified = (before * after).sum(axis=1) >= .55 * np.maximum(1, norm)
        # A box that leaves the image cannot use replicated border pixels as evidence.
        centers = (moved[:, :2] + moved[:, 2:4]) * (0.5 * scale)
        verified &= ((centers >= 0) & (centers < gray.shape[::-1])).all(axis=1)
        return moved, after, verified

    def _apply_motion(self, gray, moved, after, verified):
        self.previous_patches = after[verified]
        count = len(self.previous)
        valid_people = verified[:count]
        self.previous = moved[:count][valid_people]
        self.accepted = self.accepted[valid_people]
        self.rider_matches = self.rider_matches[valid_people]
        self.adjustment = self.adjustment[valid_people]
        self.cars = moved[count:][verified[count:]]
        self.gray = gray

    def verify_motion(self, gray):
        rows = np.concatenate((self.previous, self.cars))
        motion = self._measure_motion(self.gray, gray, rows, self.previous_patches, self.flow_scale)
        self._apply_motion(gray, *motion)
        return self._tracked_rows()

    def detect(self, frame, *, tracking_frame=None, motion_worker=None):
        flow_scale = min(.5, 960.0 / max(frame.shape[:2]))
        tracking_image = tracking_frame if tracking_frame is not None else cv2.resize(
            frame, None, fx=flow_scale, fy=flow_scale, interpolation=cv2.INTER_AREA
        )
        gray = cv2.cvtColor(tracking_image, cv2.COLOR_BGR2GRAY)
        thumbnail = cv2.resize(gray, (32, 18), interpolation=cv2.INTER_AREA)
        if self.gray is not None and (self.flow_scale != flow_scale or self.gray.shape != gray.shape
                                      or cv2.absdiff(self.thumbnail, thumbnail).mean() > 35):
            self.reset()
        self.flow_scale = flow_scale
        self.thumbnail = thumbnail
        self.tiled = max(frame.shape[:2]) >= 3200 and min(frame.shape[:2]) >= 1600
        if self.frames_since_detection in (1, 2) and len(self.previous) + len(self.cars):
            self.frames_since_detection += 1
            self.method = "optical_flow_and_patch_check"
            return self.verify_motion(gray)
        self.rider_boxes = None
        if self.tiled:
            motion = None
            if motion_worker is not None and self.gray is not None and (len(self.previous) + len(self.cars)):
                # Regular tiles read the previous tracks. Measure their motion
                # in parallel, then publish the resulting state after detection.
                previous_rows = np.concatenate((self.previous, self.cars))
                motion = motion_worker.submit(self._measure_motion, self.gray, gray, previous_rows,
                                              self.previous_patches, self.flow_scale)
            rows, crops = self._tiled_proposals(frame)
            selected = self._select_tiled(rows, crops, gray, motion.result() if motion is not None else None)
        else:
            selected = self.select(self.proposals(frame), gray)
        self.mirror = not self.mirror
        self.frames_since_detection = 1
        self.method = "detector"
        return selected
