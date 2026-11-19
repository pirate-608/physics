"""检查图片原式、计算数值、计算范围及输入完整性。"""
import csv
import math
import tempfile
import unittest
from pathlib import Path

from lab1_grating import (
    RAW, ROOT, RAD, PARTS, FIELDS, analyze, calibrate, diffraction_angle,
    dms, doublet, read_measurements, write_csv, write_markdown,
)


class GratingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read_measurements(RAW / "lab1_grating_data.csv")
        cls.result = analyze(cls.data)
        cls.temp_root = ROOT / ".tmp" / "grating-tests"
        cls.temp_root.mkdir(parents=True, exist_ok=True)

    def test_image_formula_with_full_circle_compensation(self):
        readings = tuple((degree * 60 + minute) * 60 for degree, minute in
                         ((354, 43), (174, 43), (13, 35), (193, 35)))
        self.assertEqual(diffraction_angle(readings), 9 * 3600 + 26 * 60)

    def test_hand_checked_angles_and_calibration(self):
        # 各窗夹角手算，再除4；不通过待测函数生成期望值。
        self.assertEqual([r.theta for r in self.data], [
            25140, 27075, 35820, 33960, 33945, 33960, 33900, 33930, 33990,
            68790, 72885, 73200])
        self.assertEqual(self.result["mean"], 33947.5)
        self.assertEqual(dms(self.result["mean"]), "9°25′47.5″")
        self.assertAlmostEqual(self.result["ua"], 12.5)
        self.assertAlmostEqual(self.result["d"], 3332.9444075387896)
        self.assertAlmostEqual(self.result["D"], 0.00030414494657903516)
        self.assertAlmostEqual(self.result["doublet"]["gap_angle"], 315)
        self.assertAlmostEqual(self.result["doublet"]["gap_lambda"], 2.3870640020549)

    def test_calibration_dispersion_derivative(self):
        theta, u, epsilon = self.result["mean"] * RAD, self.result["uc"] * RAD, 1e-7
        _, _, _, udirect = calibrate(theta, u, 1, 546.07)
        high = calibrate(theta + epsilon, u, 1, 546.07)[2]
        low = calibrate(theta - epsilon, u, 1, 546.07)[2]
        self.assertTrue(math.isclose(udirect, (high - low) / (2 * epsilon) * u,
                                     rel_tol=1e-8))

    def test_doublet_uses_both_image_formulas(self):
        result = doublet(72885 * RAD, 73200 * RAD, self.result["d"])
        self.assertAlmostEqual(result["secant"],
            result["gap_angle"] * RAD / result["gap_lambda"])
        self.assertAlmostEqual(result["theory"],
            2 / (self.result["d"] * math.cos(result["mean"] * RAD)))

    def test_only_required_uncertainties_are_exported(self):
        for part in PARTS:
            for row in self.result["tables"][part]:
                required = part == PARTS[0] and row["row_type"] == "mean"
                self.assertEqual(bool(row["u_d_nm"]), required)
                self.assertEqual(bool(row["u_D_rad_per_nm"]), required)
                self.assertNotIn("u_lambda_nm", row)
                self.assertNotIn("u_theta_arcsec", row)

    def bad_input(self, mutate, message):
        with (RAW / "lab1_grating_data.csv").open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            fields, rows = reader.fieldnames, list(reader)
        mutate(rows)
        with tempfile.TemporaryDirectory(dir=self.temp_root) as tmp:
            path = Path(tmp) / "bad.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, message):
                read_measurements(path)

    def test_input_completeness(self):
        self.bad_input(lambda rows: rows.pop(0), "缺少读数窗")
        self.bad_input(lambda rows: rows.append(dict(rows[0])), "重复")
        self.bad_input(lambda rows: rows[0].update(angle_minute="60"), "超出范围")
        self.bad_input(lambda rows: rows[0].update(review_status="pending"), "未确认")

    def test_export_structure(self):
        with tempfile.TemporaryDirectory(dir=self.temp_root) as tmp:
            root = Path(tmp)
            for part, count in zip(PARTS, (10, 1, 4)):
                path = root / f"{part}.csv"
                write_csv(path, self.result["tables"][part])
                self.assertEqual(path.read_bytes()[:3], b"\xef\xbb\xbf")
                with path.open(encoding="utf-8-sig", newline="") as f:
                    reader = csv.DictReader(f)
                    self.assertEqual(tuple(reader.fieldnames), FIELDS)
                    self.assertEqual(len(list(reader)), count)
            path = root / "data.md"
            write_markdown(path, self.result)
            self.assertEqual(sum(line.startswith("|---") for line in
                                 path.read_text(encoding="utf-8").splitlines()), 3)
            self.assertNotIn("待核对", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
