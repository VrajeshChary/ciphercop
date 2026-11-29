"""Consecutive-frame agreement for high-resolution aerial detection."""
import cv2
import numpy as np


class AerialSupport:
    def __init__(self):
        self.reset()

    def reset(self):
        self.previous = np.empty((0, 6), dtype=np.float32)
        self.sequence = 0
        self.shape = None
        self.thumbnail = None

    def input_size(self, frame):
        thumb = cv2.resize(frame, (32, 18), interpolation=cv2.INTER_AREA)
        if self.shape != frame.shape or (self.thumbnail is not None and cv2.absdiff(self.thumbnail, thumb).mean() > 35):
            self.reset()
        self.shape, self.thumbnail = frame.shape, thumb
        return 1280 if self.sequence % 2 == 0 else 960

    def select(self, rows):
        """Return fresh detections, using the other scale as supporting evidence."""
        people = rows[rows[:, 5] < 2].copy()
        old = self.previous
        self.previous = people.copy()
        self.sequence += 1
        small = people[:, 3] - people[:, 1] < 40
        supported = np.zeros(len(people), dtype=bool)
        if len(people) and len(old):
            intersection = np.maximum(0, np.minimum(people[:, None, 2:4], old[:, 2:4])
                                      - np.maximum(people[:, None, :2], old[:, :2])).prod(axis=2)
            area = (people[:, 2:4] - people[:, :2]).prod(axis=1)
            old_area = (old[:, 2:4] - old[:, :2]).prod(axis=1)
            overlap = intersection / np.maximum(1, area[:, None] + old_area - intersection)
            i, j = np.nonzero(overlap >= .4)
            used_now = np.zeros(len(people), dtype=bool)
            used_old = np.zeros(len(old), dtype=bool)
            for k in np.argsort(-overlap[i, j]):
                a, b = i[k], j[k]
                if used_now[a] or used_old[b]:
                    continue
                used_now[a] = used_old[b] = True
                supported[a] = np.sqrt(people[a, 4] * old[b, 4]) >= (.24 if small[a] else .28)
        independent = people[:, 4] >= np.where(small, .39, .48)
        kept = people[(supported | independent) & (people[:, 4] >= .12)]
        kept[:, 5] = 0
        cars = rows[(rows[:, 5] == 3) & (rows[:, 4] >= .25)].copy()
        cars[:, 5] = 2
        return np.concatenate([kept, cars])
