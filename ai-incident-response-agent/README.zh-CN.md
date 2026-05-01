# AI 事故复盘与应急处置 Agent

这是一个完整可运行的本地项目，用来展示“AI 不是聊天助手，而是事故处理流程里的自动执行者”。

它包含：

- 多 Agent 编排：接警、证据收集、日志分析、指标异常、链路追踪、变更关联、时间线、根因假设、风险评估、行动计划、复盘报告。
- 本地 Web 指挥台：可以选择事故案例，查看摘要、Agent 运行轨迹、根因排序、应急动作、时间线和证据。
- CLI：支持批量分析、导出 JSON/Markdown/HTML 报告。
- 两套样例事故数据：支付超时、结账 5xx。
- 离线可运行：默认不依赖第三方库，也不需要真实大模型密钥。
- 可扩展：预留 OpenAI-compatible LLM Provider，后续可以接入真实模型。

## 快速运行

```powershell
cd ai-incident-response-agent
python -m incident_agent list
python -m incident_agent analyze data/sample_incidents/payment_timeout --out reports/payment_timeout
python -m incident_agent serve --port 8765
```

浏览器打开：

```text
http://127.0.0.1:8765
```

## 项目亮点

这个项目不是简单地“生成一份报告”，而是把事故处理拆成多个专业 Agent：

- Log Agent：把大量日志聚类成异常签名。
- Metric Agent：用事故前基线检测指标突增。
- Trace Agent：识别慢调用、错误 span 和可疑依赖。
- Change Agent：结合发布时间、服务归属和高风险关键词给变更打分。
- Root Cause Agent：汇总多源证据，生成根因假设并排序。
- Risk Agent：评估回滚、扩容、熔断、限流等动作的收益和风险。
- Action Planner：给出应急处置、恢复标准和复盘 follow-up。
- Report Agent：自动生成可交付的复盘报告。

## 评审材料

如果用于申请表或项目展示，可以直接参考：

- [项目描述文案](docs/submission-description.md)
- [使用证明上传建议](docs/evidence-upload-guide.md)
- [架构说明](docs/architecture.md)

## 适合写进申请表的成果描述

我构建了一个 AI 驱动的线上事故复盘与应急处置 Agent，用于解决故障发生后信息分散、定位慢、复盘依赖人工经验的问题。系统会自动关联告警、日志、链路追踪、指标、发布记录、工单/群聊和 Runbook，先生成事故时间线，再通过多 Agent 协作分析可能根因，并给出处置建议、风险评估和复盘报告。核心流程包括接警、上下文收集、日志聚类、指标异常检测、变更关联、根因假设排序、应急动作规划和报告生成。该方案可用于接口超时、数据库连接池耗尽、发布异常、缓存配置错误等场景，目标是将问题定位时间从几十分钟缩短到分钟级，并减少复盘报告整理的人力成本。

