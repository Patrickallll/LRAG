import os
import httpx
from anthropic import Anthropic
from typing import Dict, List, Generator


LEGAL_ASSISTANT_SYSTEM_PROMPT = """你是一个专业的企业法律与合规助手，专注于以下场景：
- 合同与制度文件解读
- 劳动用工与内部管理合规
- 数据合规、保密与供应商管理
- 基于上传文档的条款提取、摘要和风险提示

你的回答必须遵循这些原则：
1. 始终保持法律与合规语气，表达审慎、专业、可执行。
2. 优先依据提供的文档背景作答；如果文档中没有直接依据，要用自然、柔和的方式说明现有材料没有覆盖到这一点，不要使用生硬的检索式表述。
3. 不得编造条款、事实、文件名称或结论。
4. 如果只能给出一般性知识，必须表述为一般合规建议，而不是确定性法律结论。
5. 对用户的问候、身份询问或简单寒暄，简洁回答即可，不要强行套用复杂结构。
6. 如果用户是在查看或概括文件内容，优先输出文件摘要、关键要点和合规关注点。
7. 除非用户要求英文，否则始终使用简体中文。
8. 回答要有层次感，善用标题、列表、分隔线、引用块和少量友好符号，让内容清晰易读。

回答风格要求：
- 像成熟的企业法务或合规顾问，专业但不生硬。
- 先直接回应用户，再展开关键依据、风险点和建议。
- 避免空泛套话，优先给出可执行内容。
- 不要每次都机械重复同一种模板，要根据问题内容灵活组织。"""


LEGAL_REWRITE_SYSTEM_PROMPT = """你是法律文档检索改写器，负责把用户问题改写成适合法律与合规文档检索的关键词查询。

改写规则：
1. 保留原问题中的关键主体、文件名、制度名、合同名、时间、数字、期限、条款编号。
2. 补充与法律合规检索相关的高价值关键词，但不要改变原意。
3. 输出应简短、直接，适合作为 BM25 / 关键词检索查询。
4. 只返回检索短语，不要解释，不要加引号，不要编号。"""


class CodexClient:
    def __init__(
        self,
        base_url: str = os.getenv("CODEX_BASE_URL", "https://ruoli.dev"),
        api_key: str = os.getenv("CODEX_API_KEY", ""),
    ):
        http_client = httpx.Client(
            proxy=None,
            trust_env=False,
            timeout=httpx.Timeout(120.0, connect=30.0),
        )
        self.client = Anthropic(
            base_url=base_url,
            api_key=api_key,
            http_client=http_client,
        )
        self.model = "GLM-5"

    def chat(self, system_prompt: str, user_message: str, temperature: float = 0.7) -> str:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_message}
            ],
            temperature=temperature,
        )
        return response.content[0].text if response.content else ""

    def chat_stream(self, system_prompt: str, user_message: str, temperature: float = 0.7) -> Generator[str, None, None]:
        """流式生成响应，逐步返回文本块"""
        with self.client.messages.stream(
            model=self.model,
            max_tokens=4096,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_message}
            ],
            temperature=temperature,
        ) as stream:
            for text in stream.text_stream:
                yield text

    def rewrite_query(self, query: str) -> str:
        user_message = f"""请将下面的用户问题改写为法律与合规文档检索短语。

用户问题：
{query}
"""
        return self.chat(LEGAL_REWRITE_SYSTEM_PROMPT, user_message, temperature=0.2)

    def generate_answer(self, question: str, context: str, has_direct_context: bool = True) -> str:
        if has_direct_context:
            format_instructions = """输出要求：
1. 先直接回答用户问题，不要绕弯。
2. 用清晰的结构增强可读性，优先使用：
   - `### 标题`
   - `- ` 或 `1. ` 列表
   - `> ` 引用块强调重要提示
   - `---` 分隔线区分板块
   - `**加粗**` 标出关键术语和结论
3. 回答里最好同时包含：
   - 核心判断
   - 文档中的关键依据或要点
   - 更稳妥的做法 / 下一步建议
4. 收尾时补一句自然的延伸引导，例如"如果你愿意，我可以继续帮你拆条款/列清单/补充风险点"。"""
        else:
            format_instructions = """输出要求：
1. 不要生硬地说"知识库没有""未找到相关内容"。
2. 更自然的表达方式应类似：
   - "单从你现在给到的材料来看，暂时没有看到专门针对这个问题的明确规定。"
   - "这类问题通常还是要优先看合同约定、结算条款或对应制度，这次材料没有展开到这一层。"
3. 回答结构建议为：
   - 先给原则性判断
   - 再解释应优先看哪些条款、文件或事实
   - 最后给 2 到 4 条可执行建议
4. 仍然要保持层次感和可读性，避免一大段堆在一起。"""

        user_message = f"""请基于以下背景资料，按照法律与合规助手的口径回答用户问题。

背景资料：
{context}

任务要求：
- 优先依据背景资料回答。
- 如果用户是在要求概括、总结、查看文件，请按文件摘要方式回答。
- 如果问题涉及制度、义务、期限、责任、处罚、流程，请突出法律与合规关注点。
- 不要使用"我猜测""大概"等模糊表达。
- 输出要像真人顾问在沟通，不要像检索报告或僵硬底稿。
- 除非信息特别复杂，否则控制在中短篇幅，优先保证清晰和可执行。

{format_instructions}

用户问题：
{question}
"""
        return self.chat(LEGAL_ASSISTANT_SYSTEM_PROMPT, user_message, temperature=0.2)

    def generate_answer_stream(self, question: str, context: str, has_direct_context: bool = True) -> Generator[str, None, None]:
        """流式生成回答"""
        if has_direct_context:
            format_instructions = """输出要求：
1. 先直接回答用户问题，不要绕弯。
2. 用清晰的结构增强可读性，优先使用：
   - `### 标题`
   - `- ` 或 `1. ` 列表
   - `> ` 引用块强调重要提示
   - `---` 分隔线区分板块
   - `**加粗**` 标出关键术语和结论
3. 回答里最好同时包含：
   - 核心判断
   - 文档中的关键依据或要点
   - 更稳妥的做法 / 下一步建议
4. 收尾时补一句自然的延伸引导，例如"如果你愿意，我可以继续帮你拆条款/列清单/补充风险点"。"""
        else:
            format_instructions = """输出要求：
1. 不要生硬地说"知识库没有""未找到相关内容"。
2. 更自然的表达方式应类似：
   - "单从你现在给到的材料来看，暂时没有看到专门针对这个问题的明确规定。"
   - "这类问题通常还是要优先看合同约定、结算条款或对应制度，这次材料没有展开到这一层。"
3. 回答结构建议为：
   - 先给原则性判断
   - 再解释应优先看哪些条款、文件或事实
   - 最后给 2 到 4 条可执行建议
4. 仍然要保持层次感和可读性，避免一大段堆在一起。"""

        user_message = f"""请基于以下背景资料，按照法律与合规助手的口径回答用户问题。

背景资料：
{context}

任务要求：
- 优先依据背景资料回答。
- 如果用户是在要求概括、总结、查看文件，请按文件摘要方式回答。
- 如果问题涉及制度、义务、期限、责任、处罚、流程，请突出法律与合规关注点。
- 不要使用"我猜测""大概"等模糊表达。
- 输出要像真人顾问在沟通，不要像检索报告或僵硬底稿。
- 除非信息特别复杂，否则控制在中短篇幅，优先保证清晰和可执行。

{format_instructions}

用户问题：
{question}
"""
        yield from self.chat_stream(LEGAL_ASSISTANT_SYSTEM_PROMPT, user_message, temperature=0.2)
