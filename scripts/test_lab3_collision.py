"""验证单位换算、两种碰撞、配对最小二乘及本次数据的独立复核。"""
from decimal import Decimal as D
import unittest

import numpy as np

from lab3_collision import DEFAULT_INPUT, fit_air, least_squares, process_air, process_collision, read_data


class CollisionTests(unittest.TestCase):
    def test_air_units_and_pair_mean(self):
        result = process_air([dict(trial=1, m1_g="250", u1_cm_s="50", u2_cm_s="40", a_cm_s2="-2")])[0]
        self.assertAlmostEqual(result["v_mean_m_s"], .45)
        self.assertAlmostEqual(result["a_m_s2"], -.02)
        self.assertAlmostEqual(result["f_N"], -.005)

    def test_ideal_elastic(self):
        row = dict(trial=1, m1_g="1000", m2_g="2000", v10_cm_s="300", v20_cm_s="0",
                   v11_cm_s="-100", v21_cm_s="200")
        result = process_collision([row], "a")[0]
        for field in ("delta_P_kg_m_s", "delta_E_J", "delta_P_over_P1_percent", "delta_E_over_E1_percent"):
            self.assertAlmostEqual(result[field], 0)
        self.assertAlmostEqual(result["e"], 1)

    def test_inelastic_common_velocity_and_zero_initial_momentum(self):
        row = dict(trial=1, m1_g="1000", m2_g="1000", v10_cm_s="100", v20_cm_s="-100",
                   v11_cm_s="", v21_cm_s="0")
        result = process_collision([row], "b")[0]
        self.assertEqual(result["v11_m_s"], result["v21_m_s"])
        self.assertEqual(result["e"], 0)
        self.assertIsNone(result["delta_P_over_P1_percent"])
        self.assertAlmostEqual(result["delta_E_over_E1_percent"], -100)
        row["v11_cm_s"] = "1"
        with self.assertRaises(ValueError):
            process_collision([row], "b")

    def test_real_data_with_decimal_arithmetic(self):
        groups = read_data(DEFAULT_INPUT)
        for kind in ("a", "b"):
            calculated = process_collision(groups[kind], kind)
            for raw, result in zip(groups[kind], calculated):
                m1, m2 = D(raw["m1_g"]) / 1000, D(raw["m2_g"]) / 1000
                u1, u2 = D(raw["v10_cm_s"]) / 100, D(raw["v20_cm_s"]) / 100
                w1 = D(raw["v11_cm_s"] or raw["v21_cm_s"]) / 100
                w2 = D(raw["v21_cm_s"]) / 100 if kind == "a" else w1
                p1, p2 = m1*u1+m2*u2, m1*w1+m2*w2
                e1, e2 = (m1*u1*u1+m2*u2*u2)/2, (m1*w1*w1+m2*w2*w2)/2
                expected = {"P1_kg_m_s": p1, "P2_kg_m_s": p2, "E1_J": e1, "E2_J": e2,
                            "delta_P_kg_m_s": p2-p1, "delta_E_J": e2-e1,
                            "delta_P_over_P1_percent": (p2-p1)/p1*100,
                            "delta_E_over_E1_percent": (e2-e1)/e1*100, "e": (w2-w1)/(u1-u2)}
                for field, value in expected.items():
                    self.assertAlmostEqual(result[field], float(value), places=11, msg=f"{kind}{raw['trial']} {field}")

    def test_fit_against_independent_matrix_solution(self):
        air = process_air(read_data(DEFAULT_INPUT)["air"])
        x = np.array([r["v_mean_m_s"] for r in air])
        y = np.array([r["f_N"] for r in air])
        result = least_squares(x, y)
        beta = np.linalg.lstsq(np.column_stack([x, np.ones(len(x))]), y, rcond=None)[0]
        np.testing.assert_allclose([result["slope"], result["intercept"]], beta, rtol=1e-12)
        self.assertAlmostEqual(result["r_squared"], .4432116551963635, places=12)
        self.assertAlmostEqual(result["residual"].sum(), 0, places=14)
        self.assertAlmostEqual(x @ result["residual"], 0, places=14)

    def test_air_excludes_trial_five_without_deleting_record(self):
        air = process_air(read_data(DEFAULT_INPUT)["air"])
        result = fit_air(air)
        self.assertEqual(result["included_trials"], [1, 2, 3, 4, 6])
        self.assertEqual(result["n"], 5)
        self.assertEqual(len(air), 6)
        self.assertEqual(air[4]["fit_used"], 0)
        self.assertIsNone(air[4]["f_fit_N"])
        self.assertIsNone(air[4]["residual_f_N"])
        selected = [r for r in air if r["fit_used"]]
        x = np.array([r["v_mean_m_s"] for r in selected])
        y = np.array([r["f_N"] for r in selected])
        beta = np.linalg.lstsq(np.column_stack([x, np.ones(5)]), y, rcond=None)[0]
        np.testing.assert_allclose([result["slope"], result["intercept"]], beta, rtol=1e-12)
        self.assertAlmostEqual(result["r_squared"], .8375913927773103, places=12)
        self.assertAlmostEqual(result["a_mean"], -.00552)
        self.assertAlmostEqual(fit_air(air, [])['r_squared'], .4432116551963635, places=12)


if __name__ == "__main__":
    unittest.main()
