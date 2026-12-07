"""核验电桥完整式、课件不确定度以及指定剔除点后的拟合。"""
from copy import deepcopy
from decimal import Decimal as D, localcontext
import math
from pathlib import Path
import unittest

import numpy as np

from lab7_bridge import RAW, read_raw, balance_result, resistance_from_voltage, calculate


class BridgeTests(unittest.TestCase):
    def test_complete_transfer_inverse(self):
        for change in (0.0, 0.02, 0.2, -0.01):
            voltage = 3.0*change/(4+2*change)
            delta, resistance = resistance_from_voltage(voltage*1000, 50.0, 3.0)
            self.assertAlmostEqual(delta, 50.0*change, places=12)
            self.assertAlmostEqual(resistance, 50.0*(1+change), places=12)

    def test_uncertainty_matches_independent_decimal_calculation(self):
        raw = read_raw(RAW)
        actual = balance_result(raw["balance"])
        with localcontext() as c:
            c.prec = 45
            r = D("224.3")
            sensitivity = D("30")/(D("0.1")/r)
            uncertainty = r*((D("0.001")+D("0.002")*6/r)**2+(D("0.2")/sensitivity)**2).sqrt()
        self.assertEqual(actual["resistance_ohm"], 224.3)
        self.assertEqual(actual["sensitivity_div"], 67290.0)
        self.assertAlmostEqual(actual["uncertainty_ohm"], float(uncertainty), places=14)

    def test_reference_and_eight_heating_points_are_separate(self):
        raw = read_raw(RAW)
        self.assertEqual(raw["reference"], {"temperature_C": 21.1, "voltage_mV": 0.4, "resistance_ohm": 54.8})
        self.assertEqual(len(raw["measurements"]), 8)
        result = calculate(raw)
        self.assertEqual(result["temperature_fit"]["n"], 6)
        self.assertEqual(len(result["temperature_rows"]), 8)
        self.assertEqual([r["index"] for r in result["temperature_rows"] if not r["included_in_fit"]], [6, 7])
        self.assertEqual(result["temperature_rows"][0]["temperature_C"], 33.1)

    def test_least_squares_matches_matrix_solution(self):
        result = calculate(read_raw(RAW))
        rows = [r for r in result["temperature_rows"] if r["included_in_fit"]]
        x = np.array([[r["temperature_C"], 1.0] for r in rows])
        y = np.array([r["resistance_ohm"] for r in rows])
        slope, intercept = np.linalg.lstsq(x, y, rcond=None)[0]
        f = result["temperature_fit"]
        self.assertTrue(math.isclose(slope, f["slope_ohm_per_C"], rel_tol=1e-13))
        self.assertTrue(math.isclose(intercept, f["intercept_ohm"], rel_tol=1e-13))
        self.assertTrue(math.isclose(slope/intercept, f["alpha_per_C"], rel_tol=1e-13))
        residual = y-x@np.array([slope,intercept])
        r_squared = 1-float(np.sum(residual**2)/np.sum((y-y.mean())**2))
        self.assertAlmostEqual(r_squared, f["r_squared"], places=14)

    def test_excluded_values_do_not_change_the_fit(self):
        raw = read_raw(RAW)
        baseline = calculate(raw)
        changed = deepcopy(raw)
        changed["measurements"][5]["voltage_mV"] = 1.0
        changed["measurements"][6]["voltage_mV"] = 200.0
        self.assertEqual(calculate(changed)["temperature_fit"], baseline["temperature_fit"])

    def test_all_points_option_reproduces_previous_result(self):
        result = calculate(read_raw(RAW), exclude_temperature=[])
        self.assertEqual(result["temperature_fit"]["n"], 8)
        self.assertAlmostEqual(result["temperature_fit"]["alpha_per_C"], 0.004047746499987472, places=14)
        self.assertAlmostEqual(result["temperature_fit"]["r_squared"], 0.9884942554744062, places=14)

    def test_reference_resistance_scale_cancels_in_alpha(self):
        raw = read_raw(RAW)
        baseline = calculate(raw)
        scaled = deepcopy(raw)
        scaled["reference"]["resistance_ohm"] *= 1.01
        changed = calculate(scaled)
        self.assertAlmostEqual(changed["temperature_fit"]["alpha_per_C"], baseline["temperature_fit"]["alpha_per_C"], places=14)
        self.assertAlmostEqual(changed["temperature_fit"]["intercept_ohm"], baseline["temperature_fit"]["intercept_ohm"]*1.01, places=12)


if __name__ == "__main__":
    unittest.main()
