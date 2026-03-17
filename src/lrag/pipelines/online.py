from __future__ import annotations

from pathlib import Path

from lrag.citation.formatter import format_answer_with_citations
from lrag.config.models import AppConfig
from lrag.generation.simple_answer import generate_answer
from lrag.indexing.store import load_keyword_index
from lrag.retrieval.keyword import search_keyword_index

from .offline import build_minimal_index


from lrag.llms.codex import CodexClient

def answer_question_with_codex(
    question: str,
    config: AppConfig,
    project_root: Path,
    rebuild_if_missing: bool = True,
) -> str:
    print(f"--- 开始 RAG 流程: {question} ---")
    codex = CodexClient()

    # 1. Query Rewrite
    print("步骤 1: 正在进行 Query Rewrite...")
    try:
        rewritten_query = codex.rewrite_query(question)
        print(f"重写结果: {rewritten_query}")
    except Exception as e:
        print(f"Query rewrite failed: {e}")
        rewritten_query = question

    # 2. Retrieval
    print("步骤 2: 正在检索文档...")
    index_path = config.paths.index_path(project_root)
    if not index_path.exists():
        print("未发现索引，正在构建...")
        build_minimal_index(config, project_root)

    if not index_path.exists():
        raise FileNotFoundError(f"Index file does not exist: {index_path}")

    index = load_keyword_index(index_path)
    retrieved = search_keyword_index(
        index=index,
        question=rewritten_query,
        top_k=config.retrieval.top_k_recall,
    )
    print(f"检索到 {len(retrieved)} 个片段")

    if not retrieved:
        print("未检索到相关内容，将提示模型使用通用知识回答...")
        context_text = "（当前文档库中未找到与此问题相关的具体条款）"
    else:
        # 3. Context Preparation
        # 修改点：真实属性名是 item.chunk.text
        context_text = "\n\n".join([item.chunk.text for item in retrieved[:config.generation.max_context_chunks]])

    # 4. Generation via Codex
    print("步骤 3: 正在调用 LLM 生成最终回答...")
    try:
        answer = codex.generate_answer(question, context_text)
        print("LLM 生成成功")
    except Exception as e:
        print(f"Generation failed: {e}")
        return "抱歉，由于模型响应超时，无法生成回答。"

    # 5. Format
    if not retrieved:
        return answer

    citation_text = "\n\n参考来源:\n"
    for i, item in enumerate(retrieved[:config.generation.max_context_chunks], 1):
        citation_text += f"[{i}] {item.chunk.source_path} (得分: {item.score:.2f})\n"
        citation_text += f"   内容摘录: {item.chunk.text[:100]}...\n"

    return answer + citation_text
