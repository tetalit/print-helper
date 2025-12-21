import csv
import time
from datetime import datetime

from .status import get_print_stats, get_extruder, get_heater_bed
from utils.material_mapping import extract_material_from_filename, MATERIAL_MAP
from utils.rolling_stats import RollingStats
from utils.autorules import auto_label


class DatasetCollector:
    def __init__(self, csv_path="dataset.csv", interval=2.0):
        self.csv_path = csv_path
        self.interval = interval

        self.nozzle_stats = RollingStats()
        self.bed_stats = RollingStats()

        self._init_csv()

    def _init_csv(self):
        try:
            with open(self.csv_path, "x", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "timestamp",
                    "material",
                    "material_id",
                    "print_state",
                    "time_since_start",

                    "nozzle_current",
                    "nozzle_target",
                    "nozzle_delta",
                    "nozzle_std",

                    "bed_current",
                    "bed_target",
                    "bed_delta",
                    "bed_std",

                    "label",
                ])
        except FileExistsError:
            pass

    def collect_once(self):
        print_stats = get_print_stats()
        extruder = get_extruder()
        bed = get_heater_bed()

        # пишем данные ТОЛЬКО во время печати
        if print_stats.get("state") != "printing":
            return

        filename = print_stats.get("filename", "")
        material = extract_material_from_filename(filename)

        # не пишем строку, если материал не распознан
        if material is None:
            return

        material_id = MATERIAL_MAP[material]

        nozzle_current = extruder["temperature"]
        nozzle_target = extruder["target"]
        bed_current = bed["temperature"]
        bed_target = bed["target"]

        self.nozzle_stats.add(nozzle_current)
        self.bed_stats.add(bed_current)

        nozzle_delta = abs(nozzle_current - nozzle_target)
        bed_delta = abs(bed_current - bed_target)

        nozzle_std = self.nozzle_stats.std()
        bed_std = self.bed_stats.std()

        label = auto_label(
            material,
            nozzle_delta,
            nozzle_std
        )

        row = [
            datetime.utcnow().isoformat(),
            material,
            material_id,
            print_stats["state"],
            print_stats.get("print_duration", 0),

            round(nozzle_current, 2),
            round(nozzle_target, 2),
            round(nozzle_delta, 2),
            round(nozzle_std, 3),

            round(bed_current, 2),
            round(bed_target, 2),
            round(bed_delta, 2),
            round(bed_std, 3),

            label,
        ]

        with open(self.csv_path, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(row)

    def run(self):
        while True:
            try:
                self.collect_once()
            except Exception as e:
                print("DatasetCollector error:", e)
            time.sleep(self.interval)
