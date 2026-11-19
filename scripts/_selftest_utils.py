# -*- coding: utf-8 -*-
"""utils 包自检：四类功能各验证一遍。"""
import sys, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import load_csv, save_csv, compute_column, compute
from utils import formulas as F, uncertainty as U, physics as P, table as T

ok = lambda name, cond, extra="": print(f"  {'PASS' if cond else 'FAIL'}  {name} {extra}")

print("① io.load_csv")
df = load_csv("data/raw/lab1/lab1_apex_angle.csv")
ok("载入", df.shape == (6, 12), df.shape)
ok("utf-8-sig 中文列名", "序号" in df.columns and "φ_度" in df.columns)
df2 = load_csv("data/raw/lab1/lab1_apex_angle.csv", columns=["序号", "L1", "L2", "R1", "R2"])
ok("columns 筛选", list(df2.columns) == ["序号", "L1", "L2", "R1", "R2"])
df3 = load_csv("data/raw/lab1/lab1_apex_angle.csv", dms_cols=["L1"], numeric_cols=["φ_度"])
ok("dms_cols 解析", abs(df3["L1_deg"].iloc[0] - (81 + 17/60)) < 1e-9, f"L1_deg={df3['L1_deg'].iloc[0]:.4f}")
ok("numeric_cols", df3["φ_度"].dtype.kind == "f")

print("\n② table.compute_column / compute")
df["L1_a"] = df["L1"].map(F.dms_to_arcsec)
df["L2_a"] = df["L2"].map(F.dms_to_arcsec)
df["R1_a"] = df["R1"].map(F.dms_to_arcsec)
df["R2_a"] = df["R2"].map(F.dms_to_arcsec)
out = compute(df, "apex_angle", ["L1_a", "L2_a", "R1_a", "R2_a"],
              result_col="A", outputs=("A", "d1", "d2", "L1c"))
ok("字符串公式名 + 多返回值", {"A", "d1", "d2", "L1c"} <= set(out.columns))
ok("A 数值正确", out["A"].iloc[0] == 214470.0, out["A"].iloc[0])
out2 = compute_column(out, P.apex_angle_auto, ["L1_a", "L2_a", "R1_a", "R2_a"],
                      result_col="A_auto", attach=False)
ok("传函数对象 + attach=False", (out2 == out["A"]).all())
ok("auto 与显式补偿一致", math.isclose(out2.iloc[3], 216525.0))
out3 = compute_column(out, lambda a, b: a + b, ["A", "d1"], result_col="s", attach=False)
ok("匿名函数(2 参数)", out3.iloc[0] == 214470.0 + 428580.0)
import pandas as pd
df_err = pd.DataFrame({"x": [1.0, 0.0]})


def _risky(x):
    if x == 0:
        raise ValueError("div by zero")
    return 1 / x


compute_column(df_err, _risky, ["x"], result_col="inv", on_error="nan")
ok("on_error=nan 不中断", pd.isna(df_err["inv"].iloc[1])
   and df_err["inv"].iloc[0] == 1.0
   and len(df_err.attrs["compute_errors"]) == 1)
try:
    compute_column(pd.DataFrame({"x": [0.0]}), _risky, ["x"], result_col="inv", on_error="raise")
    ok("on_error=raise 抛出", False)
except ValueError:
    ok("on_error=raise 抛出", True)

print("\n③ formulas")
ok("dms_to_arcsec('81°17′')", F.dms_to_arcsec("81°17′") == 81*3600 + 17*60)
ok("dms_to_arcsec(142°9′)", F.dms_to_arcsec("142°9′") == 142*3600 + 9*60)
ok("format_dms 往返", F.format_dms(F.dms_to_arcsec("322\u00b014\u2032")) == "322°14′")
ok("format_dms 带秒", F.format_dms(214470) == "59°34′30″")
ok("零宽字符容错", F.dms_to_arcsec("81\u200b°17\u2032") == 81*3600 + 17*60)
ok("acos_deg 越界裁剪", abs(F.acos_deg(1.0000001)) < 1e-6)
fit = F.linear_fit([1, 2, 3, 4], [2.1, 3.9, 6.2, 7.8])
ok("linear_fit 斜率≈1.9", abs(fit["k"] - 1.9) < 0.05, f"k={fit['k']:.4f} r={fit['r']:.5f}")
ok("注册表可列举", set(F.list_formulas()) == {"apex_angle", "apex_angle_auto", "apex_angle_uB"})
try:
    F.register_formula("apex_angle")(lambda: None); ok("重名报错", False)
except KeyError:
    ok("重名报错", True)

print("\n④ uncertainty")
vals = out["A"].tolist()
r = U.analyze(vals, tolerance=None, b_override=P.apex_angle_uB(60.0), scale=60, step=1)
ok("标准差 s", abs(r.std - 788.2877) < 1e-3, f"s={r.std:.4f}")
ok("u_A = s/√n", abs(r.u_a - 321.8171) < 1e-3, f"u_A={r.u_a:.4f}")
ok("u_B = Δ/(2√3)", abs(r.u_b - 17.3205) < 1e-3, f"u_B={r.u_b:.4f}")
ok("u_C 合成", abs(r.u_c - math.hypot(r.u_a, r.u_b)) < 1e-9)
ok("报告修约", U.arcsec_result(r) == "59°46′ ± 5′", U.arcsec_result(r))
ok("round_sig(322.28)=300", U.round_sig(322.28) == 300.0, U.round_sig(322.28))
ok("round_to_step(215142.5,60)=215160", U.round_to_step(215142.5, 60) == 215160)
ok("std_dev([1,2,3])=1", abs(U.std_dev([1, 2, 3]) - 1.0) < 1e-12)
ok("relative", abs(r.relative - r.u_c / r.mean) < 1e-12)

print("\n⑤ 写回 CSV")
out.to_csv("out/_selftest.csv", index=False, encoding="utf-8-sig")
back = load_csv("out/_selftest.csv")
ok("往返一致", abs(back["A"].iloc[0] - out["A"].iloc[0]) < 1e-9)
import os; os.remove("out/_selftest.csv")
print("\n完成。")
