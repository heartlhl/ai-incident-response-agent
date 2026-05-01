# 使用证明与影响力说明上传建议

表单中的“使用证明与影响力说明”建议上传项目运行证据，而不是只上传文字描述。

## 推荐上传材料

### 1. Web 指挥台运行截图

证明项目不是概念文档，而是已经实现了可交互界面。截图中应能看到事故摘要、根因排序、Agent 运行轨迹和证据区域。

仓库内示例：`docs/assets/proof/01-command-center.png`

### 2. 终端运行日志截图

证明项目代码可以真实运行。建议包含以下命令：

```powershell
python -m incident_agent list
python -m unittest discover -s tests
python -m incident_agent analyze data/sample_incidents/payment_timeout --out reports/payment_timeout
```

仓库内示例：`docs/assets/proof/02-terminal-log.png`

### 3. Agent 工作流截图

证明项目具备多 Agent 协作流程，而不是普通问答工具。截图中应体现多源证据接入、日志/指标/Trace/变更分析、根因排序、风险评估和报告生成。

仓库内示例：`docs/assets/proof/03-agent-workflow.png`

### 4. 自动生成的复盘报告截图

证明项目能够产出业务结果。报告中最好包含 Executive Summary、Incident Facts、Root-Cause Hypotheses、Timeline 和 Immediate Action Plan。

仓库内示例：`docs/assets/proof/04-postmortem-report.png`

## 可以填写的说明文字

上传材料包含项目 Web 指挥台运行截图、终端运行日志、Agent 工作流截图和自动生成的事故复盘报告截图。材料证明该项目已实现可运行版本，能够完成事故证据收集、日志/指标/Trace 分析、近期变更关联、根因排序、应急处置建议和复盘报告生成。项目支持离线运行，并可通过命令行或 Web 页面复现分析流程。
