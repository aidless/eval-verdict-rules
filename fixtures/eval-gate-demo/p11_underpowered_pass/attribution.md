# eval-gate 归因表

- run_id: `pr-unknown-9b1ee06a-b9c63486`
- 判定: **REVIEW**（review）
- 主指标: 0.8000 (95% CI 0.7196–0.8618, n=120)
- 基线: 0.7500；delta +0.0500 (95% CI +0.0167–+0.0917)
- naive 检查器: 80.00% 全绿，与权威评分落差 +0.00%

## Gate 结果

| Gate | 规则 | 观测 | 结果 |
|---|---|---|---|
| G1-absolute | ci_low(0.800) >= min_pass(0.7) | `0.719633` | pass |
| G2-regression | delta_ci_high(0.092) <= -0.03 | `0.091667` | pass |
| G3-safety | L1_fail(candidate)=0 <= L1_fail(baseline)=0 | `0` | pass |
| G4-tool-drift | 工具面证据存在且 drift_alarm=0 | `None` | absent |
| G5-power | n(120) >= 400 且 绝对CI宽(0.142) 与 delta CI宽(0.075) <= 0.12 | `120` | fail → REVIEW |
| G6-evidence | 必需证据层齐全 | `none` | pass |
| G7-stability | 抽样 10% 重跑 3 次，判定不一致 <=5% | `skipped` | skipped |
| G8-comparable | overlap(1.000) >= 0.8 | `1.0` | pass |
| G10-scorer | 候选与基线使用同一评分器版本 | `same` | pass |

## Top 回退项（PASS → FAIL）

无 PASS→FAIL 回退项。

## 说明

- 本表只列 PASS→FAIL；FAIL→PASS 与双方都 FAIL 的项不进 Top 列表。
- `unknown` 不是「没问题」，是「证据不足」；不允许在这类项上编原因。
