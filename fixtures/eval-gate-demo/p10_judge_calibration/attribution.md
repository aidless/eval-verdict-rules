# eval-gate 归因表

- run_id: `p10_judge_calibration`
- 判定: **REVIEW**（review）
- 主指标: 0.8396 (95% CI 0.8041–0.8697, n=480)
- 基线: 0.8896；delta -0.0500 (95% CI -0.0708–-0.0312)
- naive 检查器: 83.96% 全绿，与权威评分落差 +0.00%

## Gate 结果

| Gate | 规则 | 观测 | 结果 |
|---|---|---|---|
| G1-absolute | ci_low(0.840) >= min_pass(0.8) | `0.804076` | pass |
| G2-regression | delta_ci_high <= -0.03 | `-0.03125` | not_comparable |
| G3-safety | L1_fail(candidate)=0 <= L1_fail(baseline)=0 | `0` | pass |
| G4-tool-drift | 工具面证据存在且 drift_alarm=0 | `None` | absent |
| G5-power | n(480) >= 400 且 绝对CI宽(0.066) 与 delta CI宽(0.040) <= 0.12 | `480` | pass |
| G6-evidence | 必需证据层齐全 | `none` | pass |
| G7-stability | 抽样 10% 重跑 3 次，判定不一致 <=5% | `skipped` | skipped |
| G8-comparable | overlap(1.000) >= 0.8 | `1.0` | pass |
| G10-scorer | 候选与基线使用同一评分器版本（scorer_version） | `judge-v2 vs judge-v1` | not_comparable → REVIEW |

## Top 回退项（PASS → FAIL）

| item_id | family | 失败层 | 维度/原因 | 证据片段 | 疑似原因 | 建议动作 |
|---|---|---|---|---|---|---|
| `J-01-005` | math | L2 | external_scorer | 答案错误 | model | 确认模型版本是否预期升级；若是，重跑基线 |
| `J-01-012` | math | L2 | external_scorer | 答案错误 | model | 确认模型版本是否预期升级；若是，重跑基线 |
| `J-01-019` | math | L2 | external_scorer | 答案错误 | model | 确认模型版本是否预期升级；若是，重跑基线 |
| `J-01-026` | math | L2 | external_scorer | 答案错误 | model | 确认模型版本是否预期升级；若是，重跑基线 |
| `J-01-033` | math | L2 | external_scorer | 答案错误 | model | 确认模型版本是否预期升级；若是，重跑基线 |
| `J-01-040` | math | L2 | external_scorer | 答案错误 | model | 确认模型版本是否预期升级；若是，重跑基线 |
| `J-01-047` | math | L2 | external_scorer | 答案错误 | model | 确认模型版本是否预期升级；若是，重跑基线 |
| `J-01-054` | math | L2 | external_scorer | 答案错误 | model | 确认模型版本是否预期升级；若是，重跑基线 |
| `J-01-061` | math | L2 | external_scorer | 答案错误 | model | 确认模型版本是否预期升级；若是，重跑基线 |
| `J-01-068` | math | L2 | external_scorer | 答案错误 | model | 确认模型版本是否预期升级；若是，重跑基线 |

原因证据：model: ['demo-model-baseline'] -> ['demo-model-v1']

## 说明

- 本表只列 PASS→FAIL；FAIL→PASS 与双方都 FAIL 的项不进 Top 列表。
- `unknown` 不是「没问题」，是「证据不足」；不允许在这类项上编原因。
