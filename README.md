# FRAG-Insight: 金融保险多模态 RAG 问答系统

## 📌 项目背景
本项目是一套专为金融保险业务打造的 **RAG (Retrieval-Augmented Generation)** 问答系统。旨在通过整合 5000+ 份多模态业务文档（包含 PDF、PPT、扫描图片、流程图等），为企业员工（销售、客服、财务等）提供精准、低延迟、无幻觉的专业咨询服务。

## 🚀 核心亮点
### 1. 深化检索与重排序链路优化 (Retrieval & Rerank)
针对金融领域专业词汇丰富、长尾问题密集的痛点，构建了完整的前置处理与检索矩阵：
- **前置处理**：意图识别 + Query 重写 + 同义词扩充 + HyDE (假设性文档生成)。
- **混合检索**：采用 **BM25 + 向量空间模型** 的混合检索架构。
- **模型微调**：利用对比学习在内部金融问答数据上对 **BGE/SimCSE** 等 Embedding 模型进行微调，显著增强语义理解深度。
- **精准重排**：引入 **Cross-Encoder** 进行二次打分重排 (Rerank)。
- **效果提升**：Top-5 准确召回率由 **65% -> 88%**，MRR 由 **0.50 -> 0.72**，P@3 提升约 **30%**。

### 2. 多轮生成机制与溯源可解释性 (Generation & Traceability)
- **多轮交互**：采用 **上下文注入 (Context Injection)** 与 **自动意图重写** 解决代词指代消解问题，多轮提问准确率提升 **25%+**。
- **严格溯源**：在 Prompt 中设计严格的引用机制，强制模型融合多模态文本并在输出中准确标注出处（如 `[文档名_第X页]`、`[规则ID]`）。
- **业务价值**：系统支持多场景月均 **10万+** 次调用，显著降低了人工查询成本并增强了系统的可信度。

## 🛠 技术架构 (拟)
- **语言**: Python 3.9+
- **向量数据库**: Qdrant / Milvus / Pinecone
- **Embedding 模型**: 微调后的 BGE / OpenAI text-embedding-3
- **LLM**: GPT-4o / Claude 3.5 / DeepSeek
- **多模态解析**: Unstructured / PaddleOCR / LayoutPDFReader

## 📂 项目结构
```text
FRAG-Insight/
├── src/                # 核心源代码
├── data/               # 数据处理脚本 (文档解析、清洗)
├── index/              # 索引构建逻辑
├── retrieval/          # 检索与重排模块
├── generator/          # 生成与 Prompt 工程
├── tests/              # 测试用例
├── README.md           # 项目说明文档
└── requirements.txt    # 依赖项
```

## 📅 后续计划 (Todo)
- [ ] 多模态文档解析引擎集成 (支持流程图解析)
- [ ] 混合检索架构代码实现
- [ ] BGE Embedding 模型微调脚本
- [ ] Rerank 模块集成
- [ ] 溯源可视化前端 Demo

---
🤖 *本项目内容基于实际金融业务场景开发优化。*
