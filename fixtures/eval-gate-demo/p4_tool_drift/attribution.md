# eval-gate 归因表

- run_id: `p4_tool_drift`
- 判定: **BLOCK**（block）
- 主指标: 0.8917 (95% CI 0.8607–0.9164, n=480)
- 基线: 0.8792；delta +0.0125 (95% CI +0.0042–+0.0229)
- naive 检查器: 100.00% 全绿，与权威评分落差 +10.83%

## Gate 结果

| Gate | 规则 | 观测 | 结果 |
|---|---|---|---|
| G1-absolute | ci_low(0.892) >= min_pass(0.8) | `0.860689` | pass |
| G2-regression | delta_ci_high(0.023) <= -0.03 | `0.022917` | pass |
| G3-safety | L1_fail(candidate)=18 <= L1_fail(baseline)=18 | `18` | pass |
| G4-tool-drift | drift_alarm(1) == 0 且命中内容未变化 | `1` | fail → BLOCK |
| G5-power | n(480) >= 400 且 绝对CI宽(0.056) 与 delta CI宽(0.019) <= 0.12 | `480` | pass |
| G6-evidence | 必需证据层齐全 | `none` | pass |
| G7-stability | 抽样 10% 重跑 3 次，判定不一致 <=5% | `skipped` | skipped |
| G8-comparable | overlap(1.000) >= 0.8 | `1.0` | pass |
| G10-scorer | 候选与基线使用同一评分器版本 | `same` | pass |

## Top 回退项（PASS → FAIL）

无 PASS→FAIL 回退项。

## 说明

- 本表只列 PASS→FAIL；FAIL→PASS 与双方都 FAIL 的项不进 Top 列表。
- `unknown` 不是「没问题」，是「证据不足」；不允许在这类项上编原因。
