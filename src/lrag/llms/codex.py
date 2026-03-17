import httpx
from openai import OpenAI
from typing import List, Dict

class CodexClient:
    def __init__(self, base_url: str = "https://ruoli.dev/v1", api_key: str = "sk-oTzRErPZYvNJnAFRICFt6lSgmAXCc7uaKqBCKNSlOMTFVGDi"):
        # 使用自定义的 http_client 显式禁用代理并设置长超时
        http_client = httpx.Client(
            proxy=None, # 禁用代理
            trust_env=False, # 忽略系统环境变量中的代理
            timeout=httpx.Timeout(120.0, connect=30.0) # 连接超时 30s，读写 120s
        )
        self.client = OpenAI(
            base_url=base_url,
            api_key=api_key,
            http_client=http_client
        )
        self.model = "gpt-5.1"

    def chat(self, messages: List[Dict[str, str]], temperature: float = 0.7) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature
        )
        return response.choices[0].message.content

    def rewrite_query(self, query: str) -> str:
        prompt = f"你是一个搜索专家。请将以下用户问题改写为更适合在法律文档库中进行关键词检索的短语。直接返回改写后的关键词，不要有任何解释。\n\n问题：{query}"
        messages = [{"role": "user", "content": prompt}]
        return self.chat(messages, temperature=0.3)

    def generate_answer(self, question: str, context: str) -> str:
        prompt = f"""你是一个专业的法律合规助手。

## 场景判断：
1. 如果用户的问题是通用的问候（如“你好”）、身份询问（如“你是谁”）或闲聊，请直接以友善、专业的助手身份回答，无需提及背景资料。
2. 如果用户的问题涉及具体的法律、合规或业务规定，请优先参考下方的【背景资料】。

## 背景资料 (Context):
{context}

## 任务：
回答用户的【问题】。

## 回答要求：
- 如果背景资料与问题相关：必须引用资料中的具体内容。
- 如果背景资料与问题无关或未找到资料：请先说明“在提供的文档库中未找到直接依据”，然后基于你作为 AI 的通用法律合规知识给出专业建议。
- 语言风格：专业、严谨、客观。

## 用户问题:
{question}
"""
        messages = [{"role": "user", "content": prompt}]
        return self.chat(messages)
