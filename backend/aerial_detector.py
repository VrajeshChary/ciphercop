"""CPU aerial person detection with motion-aligned support for overlapping people."""
import cv2
import numpy as np


def box_iou(a, b):
    intersection = np.maximum(0, np.minimum(a[:, None, 2:4], b[:, 2:4])
                              - np.maximum(a[:, None, :2], b[:, :2])).prod(axis=2)
    areas = (a[:, 2:4] - a[:, :2]).prod(axis=1)
    other_areas = (b[:, 2:4] - b[:, :2]).prod(axis=1)
    return intersection / np.maximum(1, areas[:, None] + other_areas - intersection)


def backward_motion(gray, previous, people, measure_camera=True, scale=0.5):
    """Measure local displacement at five interior points and camera motion on a grid."""
    offsets = np.array([[.5, .5], [.35, .25], [.65, .25], [.35, .7], [.65, .7]], np.float32)
    interior = people[:, None, :2] + (people[:, None, 2:4] - people[:, None, :2]) * offsets
    h, w = gray.shape
    points = interior.reshape(-1, 2) * scale
    if measure_camera:
        grid = np.stack(np.meshgrid(np.linspace(4, w-5, 14), np.linspace(4, h-5, 8)), axis=-1)
        points = np.vstack((points, grid.reshape(-1, 2))).astype(np.float32)
    old, status, error = cv2.calcOpticalFlowPyrLK(gray, previous, points, None, winSize=(17, 17), maxLevel=3)
    valid = status.ravel().astype(bool)
    displacement = (1.0 / scale) * (old.reshape(-1, 2) - points)
    split = len(people) * len(offsets)
    local = displacement[:split].reshape(-1, len(offsets), 2)
    mask = valid[:split].reshape(-1, len(offsets))
    local[~mask] = np.nan
    motion = np.zeros((len(people), 2), np.float32)
    usable = mask.any(axis=1)
    motion[usable] = np.nanmedian(local[usable], axis=1)
    if not measure_camera:
        return motion, None
    background = displacement[split:][valid[split:]]
    camera = np.median(background, axis=0) if len(background) else np.zeros(2)
    errors = np.where(mask, error[:split].reshape(mask.shape), 0)
    reliable = usable & (errors.sum(axis=1) < 45 * mask.sum(axis=1))
    relative = np.linalg.norm(motion - camera, axis=1)
    return motion, np.clip((relative - 2) / 5, 0, 1) * reliable


def patch_samples(gray, boxes, scale=0.5):
    """Sample a 7 × 7 grid inside each box in the downscaled image."""
    axis = np.linspace(.1, .9, 7, dtype=np.float32)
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
        self.model = ov.Core().compile_model(model_path, "CPU", {"PERFORMANCE_HINT": "LATENCY"})
        _, self.height, self.width, _ = self.model.input(0).shape
        self.reset()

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

    def proposals(self, frame):
        h, w = frame.shape[:2]
        scale = min(self.width / w, self.height / h)
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
        left, top = (self.width - nw) // 2, (self.height - nh) // 2
        image = cv2.copyMakeBorder(cv2.resize(frame, (nw, nh)), top, self.height-nh-top,
                                   left, self.width-nw-left, cv2.BORDER_CONSTANT, value=(114, 114, 114))
        if self.mirror:
            image = cv2.flip(image, 1)
        output = self.model(image[None], share_inputs=True, share_outputs=True)[0][0]
        candidates = np.maximum.reduce((output[4], output[5], output[7])) >= .055
        scores = output[4:, candidates]
        classes = scores.argmax(axis=0)
        keep = (classes < 2) | (classes == 3)
        confidence = scores.max(axis=0)[keep]
        boxes = output[:4, candidates][:, keep].T * [self.width, self.height, self.width, self.height]
        boxes[:, :2] -= boxes[:, 2:] / 2
        if self.mirror:
            boxes[:, 0] = self.width - boxes[:, 0] - boxes[:, 2]
        boxes[:, :2] -= [left, top]
        boxes /= scale
        indices = np.asarray(cv2.dnn.NMSBoxes(boxes.tolist(), confidence.tolist(), .055, .6), dtype=int)
        boxes[:, 2:] += boxes[:, :2]
        boxes[:, ::2] = boxes[:, ::2].clip(0, w)
        boxes[:, 1::2] = boxes[:, 1::2].clip(0, h)
        return np.column_stack((boxes, confidence, classes[keep]))[indices].astype(np.float32)

    def select(self, rows, gray):
        people = rows[(rows[:, 5] < 2) & ((rows[:, 3] - rows[:, 1]) >= 12)].copy()
        old, self.previous = self.previous, people.copy()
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
        if len(old) and previous_gray is not None:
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
        self.accepted = (confidence >= .09) & ((pair_score >= cutoff) | (confidence >= cutoff + .20))
        size = people[:, 2:4] - people[:, :2]
        margin = .015 * size
        # Calibrate the reported extent only. Flow and patch verification
        # continue to sample the original detector box.
        margin[small] = size[small] * np.array([.221, -.01075], dtype=np.float32)
        people[:, :2] -= margin
        people[:, 2:4] += margin
        self.adjustment = people[:, :4] - self.previous[:, :4]
        people[:, 5] = 0
        return np.concatenate((people[self.accepted], cars))

    def verify_motion(self, gray):
        rows = np.concatenate((self.previous, self.cars))
        motion, _ = backward_motion(self.gray, gray, rows, measure_camera=False, scale=self.flow_scale)
        moved = rows.copy()
        moved[:, :4] += np.tile(motion, (1, 2))
        before, after = patch_samples(self.gray, rows, scale=self.flow_scale), patch_samples(gray, moved, scale=self.flow_scale)
        norm = np.sqrt((before * before).sum(axis=1) * (after * after).sum(axis=1))
        verified = (before * after).sum(axis=1) >= .55 * np.maximum(1, norm)
        # A box that leaves the image cannot use replicated border pixels as evidence.
        centers = (moved[:, :2] + moved[:, 2:4]) * (0.5 * self.flow_scale)
        verified &= ((centers >= 0) & (centers < gray.shape[::-1])).all(axis=1)
        count = len(self.previous)
        valid_people = verified[:count]
        self.previous = moved[:count][valid_people]
        self.accepted = self.accepted[valid_people]
        self.adjustment = self.adjustment[valid_people]
        people = self.previous[self.accepted].copy()
        people[:, :4] += self.adjustment[self.accepted]
        people[:, 5] = 0
        self.cars = moved[count:][verified[count:]]
        self.gray = gray
        return np.concatenate((people, self.cars))

    def detect(self, frame):
        self.flow_scale = min(0.5, 960.0 / max(frame.shape[:2]))
        gray = cv2.cvtColor(
            cv2.resize(frame, None, fx=self.flow_scale, fy=self.flow_scale, interpolation=cv2.INTER_AREA),
            cv2.COLOR_BGR2GRAY,
        )
        thumbnail = cv2.resize(gray, (32, 18), interpolation=cv2.INTER_AREA)
        if self.gray is not None and (self.gray.shape != gray.shape or cv2.absdiff(self.thumbnail, thumbnail).mean() > 35):
            self.reset()
        self.thumbnail = thumbnail
        if self.frames_since_detection in (1, 2) and len(self.previous) + len(self.cars):
            self.frames_since_detection += 1
            self.method = "optical_flow_and_patch_check"
            return self.verify_motion(gray)
        rows = self.proposals(frame)
        self.mirror = not self.mirror
        self.frames_since_detection = 1
        self.method = "detector"
        return self.select(rows, gray)
