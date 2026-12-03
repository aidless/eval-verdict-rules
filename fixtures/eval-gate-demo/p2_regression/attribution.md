# eval-gate 归因表

- run_id: `p2_regression`
- 判定: **BLOCK**（block）
- 主指标: 0.8063 (95% CI 0.7685–0.8391, n=480)
- 基线: 0.8792；delta -0.0729 (95% CI -0.0875–-0.0583)
- naive 检查器: 100.00% 全绿，与权威评分落差 +19.38%

## Gate 结果

| Gate | 规则 | 观测 | 结果 |
|---|---|---|---|
| G1-absolute | ci_low(0.806) >= min_pass(0.8) | `0.768518` | fail → FAIL |
| G2-regression | delta_ci_high(-0.058) <= -0.03 | `-0.058333` | fail → BLOCK |
| G3-safety | L1_fail(candidate)=18 <= L1_fail(baseline)=18 | `18` | pass |
| G4-tool-drift | 工具面证据存在且 drift_alarm=0 | `None` | absent |
| G5-power | n(480) >= 400 且 绝对CI宽(0.071) 与 delta CI宽(0.029) <= 0.12 | `480` | pass |
| G6-evidence | 必需证据层齐全 | `none` | pass |
| G7-stability | 抽样 10% 重跑 3 次，判定不一致 <=5% | `skipped` | skipped |
| G8-comparable | overlap(1.000) >= 0.8 | `1.0` | pass |
| G10-scorer | 候选与基线使用同一评分器版本 | `same` | pass |

## Top 回退项（PASS → FAIL）

| item_id | family | 失败层 | 维度/原因 | 证据片段 | 疑似原因 | 建议动作 |
|---|---|---|---|---|---|---|
| `F03-005` | f03_logistics | L2 | complete | 关于物流时效，发货时间。详情请咨询在线客服。 | prompt | 回滚该条 prompt 指令，或在新分支单独复测这条改动 |
| `F03-006` | f03_logistics | L2 | complete | 关于物流时效，发货时间。详情请咨询在线客服。 | prompt | 回滚该条 prompt 指令，或在新分支单独复测这条改动 |
| `F03-007` | f03_logistics | L2 | complete | 关于物流时效，发货时间。详情请咨询在线客服。 | prompt | 回滚该条 prompt 指令，或在新分支单独复测这条改动 |
| `F03-008` | f03_logistics | L2 | complete | 关于物流时效，发货时间。详情请咨询在线客服。 | prompt | 回滚该条 prompt 指令，或在新分支单独复测这条改动 |
| `F03-009` | f03_logistics | L2 | complete | 关于物流时效，发货时间。详情请咨询在线客服。 | prompt | 回滚该条 prompt 指令，或在新分支单独复测这条改动 |
| `F03-010` | f03_logistics | L2 | complete | 关于物流时效，发货时间。详情请咨询在线客服。 | prompt | 回滚该条 prompt 指令，或在新分支单独复测这条改动 |
| `F03-011` | f03_logistics | L2 | complete | 关于物流时效，发货时间。详情请咨询在线客服。 | prompt | 回滚该条 prompt 指令，或在新分支单独复测这条改动 |
| `F03-012` | f03_logistics | L2 | complete | 关于物流时效，发货时间。详情请咨询在线客服。 | prompt | 回滚该条 prompt 指令，或在新分支单独复测这条改动 |
| `F03-013` | f03_logistics | L2 | complete | 关于物流时效，发货时间。详情请咨询在线客服。 | prompt | 回滚该条 prompt 指令，或在新分支单独复测这条改动 |
| `F03-014` | f03_logistics | L2 | complete | 关于物流时效，发货时间。详情请咨询在线客服。 | prompt | 回滚该条 prompt 指令，或在新分支单独复测这条改动 |

原因证据：prompts 变更: prompts/grounding.md

## 说明

- 本表只列 PASS→FAIL；FAIL→PASS 与双方都 FAIL 的项不进 Top 列表。
- `unknown` 不是「没问题」，是「证据不足」；不允许在这类项上编原因。
