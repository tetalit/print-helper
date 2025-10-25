from collections import deque
import numpy as np
from .processing import iou
from typing import List, Dict

class Aggregator:
    def __init__(self, window_s: float, consensus_k: int, iou_thresh: float):
        self.history = deque()
        self.window_s = window_s
        self.consensus_k = consensus_k
        self.iou_thresh = iou_thresh

    def add_frame(self, timestamp: float, detections: List[Dict], frame):
        self.history.append({'t': timestamp, 'detections': detections, 'frame': frame})
        cutoff = timestamp - self.window_s
        while self.history and self.history[0]['t'] < cutoff:
            self.history.popleft()

    def _gather_items(self):
        items = []
        for entry in self.history:
            for d in entry['detections']:
                items.append({'box': d['box'], 'conf': d['conf']})
        return items

    def get_confirmed(self):
        items = self._gather_items()
        groups = []
        for det in items:
            placed = False
            for g in groups:
                rep = g['reps'][0]
                if iou(det['box'], rep['box']) >= self.iou_thresh:
                    g['reps'].append(det)
                    placed = True
                    break
            if not placed:
                groups.append({'reps': [det]})
        confirmed = []
        for g in groups:
            if len(g['reps']) >= self.consensus_k:
                xs1 = [r['box'][0] for r in g['reps']]
                ys1 = [r['box'][1] for r in g['reps']]
                xs2 = [r['box'][2] for r in g['reps']]
                ys2 = [r['box'][3] for r in g['reps']]
                avg_box = [int(np.mean(xs1)), int(np.mean(ys1)), int(np.mean(xs2)), int(np.mean(ys2))]
                confirmed.append({'box': avg_box, 'conf': float(np.mean([r['conf'] for r in g['reps']]))})
        return confirmed

    def has_consensus(self) -> bool:
        return len(self.get_confirmed()) > 0
