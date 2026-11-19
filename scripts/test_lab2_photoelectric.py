"""检查解析解、不确定度、协方差传播，以及排除波长后两种方法的重算。"""
import math
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import numpy as np

from lab2_photoelectric import (
    DEFAULT_INPUT, FREQUENCIES, FREQUENCY_SCALE, Data,
    analyze, fit_line, instrument_covariance, main, propagate, read_data,
)


class PhotoelectricTests(unittest.TestCase):
    def test_command_line_help(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as caught:
            main(["--help"])
        self.assertEqual(caught.exception.code, 0)
        self.assertIn("--relative-tolerance", output.getvalue())
        self.assertIn("3%", output.getvalue())

    @classmethod
    def setUpClass(cls):
        cls.data = read_data(DEFAULT_INPUT)

    def test_hand_calculated_ols_and_covariance(self):
        # 手算：Sxx=5、Sxy=4、SSE=2.8、残差自由度=2。
        f = fit_line(np.array([0, 1, 2, 3]), np.array([1, 2, 1, 4]))
        self.assertAlmostEqual(f.a, 0.8)
        self.assertAlmostEqual(f.b, 0.8)
        self.assertAlmostEqual(f.s_y, math.sqrt(1.4))
        np.testing.assert_allclose(f.residuals, [0.2, 0.4, -1.4, 0.8])
        np.testing.assert_allclose(f.covariance, [[0.28, -0.42], [-0.42, 0.98]])
        self.assertAlmostEqual(f.r_squared, 1 - 2.8 / 6)

    def test_rectangular_voltage_uncertainty_hand_calculation(self):
        # 灵敏系数：a=(-.3,-.1,.1,.3)，b=(.7,.4,.1,-.2)。
        # 各电压方差为 0.03²*y_i²/3，手算协方差矩阵如下。
        cb = instrument_covariance(np.array([0., 1., 2., 3.]),
                                    np.array([1., 2., 1., 4.]), 0.03)
        np.testing.assert_allclose(cb, [[0.000474, -0.000396],
                                       [-0.000396, 0.000534]], rtol=1e-13)

    def test_instrument_component_does_not_shrink_with_repetitions(self):
        waves = (365, 405, 436, 546, 577)
        y = self.data.voltage[0]
        results = [analyze(Data(waves, tuple(range(1, n + 1)), np.tile(y, (n, 1))))
                   for n in (2, 10)]
        for method in ("ols", "repeat"):
            np.testing.assert_allclose(results[0][method].u_b, results[1][method].u_b, rtol=1e-12)
        zero_b = analyze(self.data, (365,), relative_tolerance=0)
        np.testing.assert_array_equal(zero_b["ols"].u_b, np.zeros(5))
        np.testing.assert_array_equal(zero_b["ols"].u_c, zero_b["ols"].u_a)

    def test_combined_uncertainty_and_nonlinear_B_propagation(self):
        r = analyze(self.data, (365,))
        x = self.data.x[r["keep"]]
        mean = self.data.cutoff[:, r["keep"]].mean(axis=0)
        design = np.column_stack([x, np.ones(len(x))])
        step = 1e-6
        derivatives = []
        # 独立最小二乘求解 + 电压逐点有限差分，检查红限的B类传播。
        for i in range(len(x)):
            offset = np.zeros(len(x))
            offset[i] = step
            plus = np.linalg.lstsq(design, mean + offset, rcond=None)[0]
            minus = np.linalg.lstsq(design, mean - offset, rcond=None)[0]
            derivatives.append(((-plus[1] / plus[0]) - (-minus[1] / minus[0]))
                               * FREQUENCY_SCALE / (2 * step))
        expected = np.linalg.norm(np.array(derivatives) * (0.03 * mean / math.sqrt(3)))
        self.assertTrue(math.isclose(r["ols"].u_b[4], expected, rel_tol=1e-7))
        for method in ("ols", "repeat"):
            estimate = r[method]
            np.testing.assert_allclose(estimate.u_c**2, estimate.u_a**2 + estimate.u_b**2,
                                       rtol=1e-13)
        np.testing.assert_allclose(propagate(r["mean_fit"], r["covariance_c"]),
                                   r["ols"].u_c, rtol=1e-12)
        self.assertAlmostEqual(r["mean_fit"].r_squared, 0.9999540067950643, places=12)

    def test_real_data_reference_values(self):
        r = analyze(self.data)
        self.assertEqual(self.data.voltage.shape, (5, 5))
        np.testing.assert_allclose(self.data.cutoff.mean(axis=0),
                                   [1.8284, 1.4646, 1.2564, 0.7316, 0.6178])
        self.assertAlmostEqual(r["mean_fit"].a, 0.39572542853185205, places=12)
        self.assertAlmostEqual(r["mean_fit"].b, -1.4468279593373152, places=12)
        for actual, expected in [
            (r["ols"].values[2], 6.340220350733702e-34),
            (r["repeat"].u_a[2], 3.999481742086845e-37),
            (r["ols"].u_a[2], 1.393320583336619e-35),
        ]:
            self.assertTrue(math.isclose(actual, expected, rel_tol=1e-10))
        # 默认全部保留；诊断只比较，不删除任何波长。
        self.assertTrue(r["keep"].all())
        self.assertEqual(len(r["leave_one_out"]), 5)

    def test_repeat_standard_deviation_is_not_standard_uncertainty(self):
        # 五组数据各自严格成直线，但斜率不同。
        waves = (365, 405, 436, 546, 577)
        x = np.array([FREQUENCIES[w] for w in waves])
        voltages = -np.array([a * x - 1 for a in (0.2, 0.3, 0.4, 0.5, 0.6)])
        r = analyze(Data(waves, (1, 2, 3, 4, 5), voltages))
        self.assertAlmostEqual(r["repeat"].values[0], 0.4)
        self.assertAlmostEqual(r["repeat"].between_trial_s[0], math.sqrt(0.025))
        self.assertAlmostEqual(r["repeat"].u_a[0], math.sqrt(0.005))
        self.assertLess(r["ols"].u_a[0], 1e-12)

    def test_exclusion_refits_both_methods_and_preserves_input(self):
        before = self.data.voltage.copy()
        r = analyze(self.data, (365,))
        keep = r["keep"]
        self.assertEqual(keep.tolist(), [False, True, True, True, True])
        design = np.column_stack([self.data.x[keep], np.ones(4)])
        # 使用线性代数库独立验证解析公式，逐次与均值点均检查。
        for row, fit in zip(self.data.cutoff[:, keep], r["fits"]):
            expected = np.linalg.lstsq(design, row, rcond=None)[0]
            np.testing.assert_allclose([fit.a, fit.b], expected, rtol=1e-12)
        expected = np.linalg.lstsq(design, self.data.cutoff[:, keep].mean(axis=0), rcond=None)[0]
        np.testing.assert_allclose(r["ols"].values[:2], expected, rtol=1e-12)
        np.testing.assert_allclose(r["repeat"].values[:2], expected, rtol=1e-12)
        np.testing.assert_array_equal(self.data.voltage, before)
        self.assertEqual(len(r["mean_fit"].residuals), 4)
        self.assertEqual(len(r["leave_one_out"]), 4)
        with self.assertRaisesRegex(ValueError, "至少保留三个"):
            analyze(self.data, (365, 405, 436))
        with self.assertRaisesRegex(ValueError, "不在原始表"):
            analyze(self.data, (999,))

    def test_red_limit_uncertainty_retains_covariance(self):
        r = analyze(self.data)
        f = r["mean_fit"]
        x = self.data.x
        x_zero = -f.b / f.a
        # 与中心化坐标下的等价公式交叉核对，避免照抄实现中的协方差传播式。
        expected = (FREQUENCY_SCALE * f.s_y / abs(f.a)
                    * math.sqrt(1 / len(x) + (x_zero - x.mean())**2
                                / np.sum((x - x.mean())**2)))
        self.assertTrue(math.isclose(propagate(f)[4], expected, rel_tol=1e-12))

    def test_parser_rejects_incomplete_or_duplicate_readings(self):
        original = DEFAULT_INPUT.read_text(encoding="utf-8-sig")
        cases = [
            original.replace("-1.829 | -1.464", "nan | -1.464", 1),
            original.replace("| 2            |", "| 1            |", 1),
            original.replace("-1.829 | -1.464", "-1.829", 1),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.md"
            for content in cases:
                with self.subTest(content=content[:20]):
                    path.write_text(content, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        read_data(path)


if __name__ == "__main__":
    unittest.main()
