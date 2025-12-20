from collections import deque
import numpy as np


class RollingStats:
    def __init__(self, maxlen=30):  # ~60 секунд при опросе раз в 2 сек
        self.values = deque(maxlen=maxlen)

    def add(self, value: float):
        self.values.append(value)

    def std(self):
        return float(np.std(self.values)) if len(self.values) > 1 else 0.0

    def min(self):
        return float(min(self.values)) if self.values else 0.0

    def max(self):
        return float(max(self.values)) if self.values else 0.0