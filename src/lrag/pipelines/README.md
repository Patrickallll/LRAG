# pipelines

职责：
- 把离线建库流程串起来。
- 把在线问答流程串起来。
- 控制模块之间的输入输出契约。

建议：
- 先做两个入口：
- `offline_pipeline`: 原始文档到索引。
- `online_pipeline`: 用户问题到带引用答案。
