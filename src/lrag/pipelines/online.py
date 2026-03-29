from __future__ import annotations

from pathlib import Path
from typing import Optional

from lrag.config.models import AppConfig
from lrag.indexing.models import KeywordIndex
from lrag.indexing.store import load_keyword_index
from lrag.retrieval.keyword import search_keyword_index
from lrag.retrieval.models import RetrievalResult

from .offline import build_minimal_index

from lrag.llms.codex import CodexClient


class RAGResult:
    def __init__(self, answer: str, citations: list[dict]):
        self.answer = answer
        self.citations = citations


SMALL_TALK_PATTERNS = {
    "你好",
    "您好",
    "hi",
    "hello",
    "hey",
    "嗨",
    "哈喽",
    "在吗",
    "你是谁",
    "你是",
    "早上好",
    "中午好",
    "下午好",
    "晚上好",
    "晚安",
    "谢谢",
    "thanks",
    "thank you",
}

CURRENT_FILE_PATTERNS = (
    "这个文件",
    "这份文件",
    "这个文档",
    "这份文档",
    "这个pdf",
    "这份pdf",
    "该文件",
    "刚上传",
    "上传的文件",
)

FILE_SUMMARY_PATTERNS = (
    "内容",
    "全文",
    "摘要",
    "总结",
    "概括",
    "讲了什么",
    "说了什么",
    "看一下",
    "看下",
    "看看",
    "介绍一下",
)


def _is_small_talk(question: str) -> bool:
    normalized = "".join(question.lower().split())
    if not normalized:
        return False
    if normalized in SMALL_TALK_PATTERNS:
        return True
    if len(normalized) <= 16 and any(
        phrase in normalized
        for phrase in ("你好", "您好", "hi", "hello", "hey", "嗨", "哈喽", "你是谁", "在吗", "谢谢")
    ):
        return True
    return len(normalized) <= 12 and any(
        normalized.startswith(prefix)
        for prefix in ("你好", "您好", "hi", "hello", "hey", "嗨", "哈喽", "你是谁", "在吗")
    )


def _build_unique_citations(retrieved: list, limit: int) -> list[dict]:
    citations = []
    seen_paths: set[str] = set()
    top_score = retrieved[0].score if retrieved else 0.0
    min_score = top_score * 0.5 if top_score > 0 else 0.0

    for item in retrieved:
        source_path = item.chunk.source_path
        if item.score < min_score:
            continue
        if source_path in seen_paths:
            continue
        seen_paths.add(source_path)

        citations.append({
            "title": Path(source_path).name,
            "source_path": source_path,
            "score": round(item.score, 2),
            "snippet": item.chunk.text[:120],
        })
        if len(citations) >= limit:
            break

    return citations


def _question_refers_to_current_file(question: str) -> bool:
    normalized = "".join(question.lower().split())
    if any(pattern in normalized for pattern in CURRENT_FILE_PATTERNS):
        return True
    return (
        any(token in normalized for token in ("这个", "这份", "该"))
        and any(token in normalized for token in ("文件", "文档", "pdf", "内容", "全文", "摘要"))
    )


def _subset_index_for_file(index: KeywordIndex, current_file: str) -> Optional[KeywordIndex]:
    target = current_file.strip().lower()
    if not target:
        return None

    chunks = [
        chunk
        for chunk in index.chunks
        if chunk.source_path.lower() == target
        or Path(chunk.source_path).name.lower() == target
        or Path(chunk.source_path).stem.lower() == Path(target).stem.lower()
    ]
    if not chunks:
        return None

    document_frequency: dict[str, int] = {}
    for chunk in chunks:
        for token in chunk.token_counts:
            document_frequency[token] = document_frequency.get(token, 0) + 1

    average_chunk_length = sum(chunk.token_length for chunk in chunks) / len(chunks)
    return KeywordIndex(
        created_at=index.created_at,
        average_chunk_length=average_chunk_length,
        document_count=len({chunk.doc_id for chunk in chunks}),
        chunk_count=len(chunks),
        document_frequency=document_frequency,
        chunks=chunks,
    )


def _fallback_results_for_subset(subset_index: KeywordIndex, limit: int) -> list[RetrievalResult]:
    return [
        RetrievalResult(chunk=chunk, score=1.0)
        for chunk in subset_index.chunks[:limit]
    ]


def _question_requests_file_summary(question: str) -> bool:
    normalized = "".join(question.lower().split())
    return any(pattern in normalized for pattern in FILE_SUMMARY_PATTERNS)


def answer_question_with_codex(
    question: str,
    config: AppConfig,
    project_root: Path,
    rebuild_if_missing: bool = True,
    current_file: Optional[str] = None,
) -> RAGResult:
    print(f"--- 开始 RAG 流程: {question} ---")
    codex = CodexClient()

    if _is_small_talk(question):
        print("识别为问候或闲聊，跳过检索流程")
        try:
            answer = codex.generate_answer(question, "")
            return RAGResult(answer=answer, citations=[])
        except Exception as e:
            print(f"Small talk generation failed: {e}")
            return RAGResult(answer="你好，我是法律合规助手。你可以直接问我合规、合同或制度相关问题。", citations=[])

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
    subset_index = _subset_index_for_file(index, current_file or "") if current_file else None
    refer_to_current_file = bool(current_file and _question_refers_to_current_file(question))

    effective_question = question
    search_index = index
    if subset_index and refer_to_current_file:
        effective_question = f"{question} {current_file}"
        search_index = subset_index
        print(f"检测到当前文件指代，优先在文件内检索: {current_file}")

    retrieved = search_keyword_index(
        index=search_index,
        question=effective_question if search_index is subset_index else rewritten_query,
        top_k=config.retrieval.top_k_recall,
        algorithm=config.retrieval.algorithm,
        bm25_plus_delta=config.retrieval.bm25_plus_delta,
    )

    if subset_index and refer_to_current_file and not retrieved:
        print("文件内未检索到命中，回退到当前文件摘要模式")
        retrieved = _fallback_results_for_subset(
            subset_index,
            config.generation.max_context_chunks,
        )

    print(f"检索到 {len(retrieved)} 个片段")

    if not retrieved:
        print("未检索到相关内容，将提示模型使用通用知识回答...")
        context_text = "现有材料主要聚焦于数据安全、供应商管理和内部制度要求，与用户当前问题不直接对应。回答时请转为一般法律与合规分析，并提示用户优先查看更相关的合同、结算、付款或责任条款。"
        has_direct_context = False
    else:
        context_text = "\n\n".join([item.chunk.text for item in retrieved[:config.generation.max_context_chunks]])
        has_direct_context = True

    generation_question = question
    if subset_index and refer_to_current_file and _question_requests_file_summary(question):
        generation_question = f"请基于当前文件《{current_file}》概括主要内容，并回答用户请求：{question}"
        context_text = f"当前文件：{current_file}\n\n{context_text}"

    # 3. Generation
    print("步骤 3: 正在调用 LLM 生成最终回答...")
    try:
        answer = codex.generate_answer(
            generation_question,
            context_text,
            has_direct_context=has_direct_context,
        )
        print("LLM 生成成功")
    except Exception as e:
        print(f"Generation failed: {e}")
        return RAGResult(answer="抱歉，由于模型响应超时，无法生成回答。", citations=[])

    # 4. Build structured citations
    citations = _build_unique_citations(
        retrieved=retrieved,
        limit=config.generation.max_context_chunks,
    )

    return RAGResult(answer=answer, citations=citations)


def answer_question(
    question: str,
    config: AppConfig,
    project_root: Path,
    rebuild_if_missing: bool = True,
) -> RAGResult:
    return answer_question_with_codex(
        question=question,
        config=config,
        project_root=project_root,
        rebuild_if_missing=rebuild_if_missing,
    )
