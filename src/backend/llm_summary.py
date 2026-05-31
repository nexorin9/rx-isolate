"""LLM 差异摘要调用封装

支持 OpenAI 兼容接口的 LLM 调用封装，用于生成医师修改 AI 建议时的一句话差异说明。
"""

import os
import logging
from typing import Optional
import openai
from openai import OpenAIError, APIError, Timeout
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_API_BASE = os.getenv("LLM_API_BASE", "https://api.openai.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "10"))
LLM_MAX_RETRIES = 2


def call_llm(prompt: str, max_tokens: int = 50) -> str:
    """调用 LLM 生成差异摘要

    Args:
        prompt: 输入提示词
        max_tokens: 最大生成 token 数

    Returns:
        LLM 生成的摘要文本，失败时返回空字符串
    """
    if not LLM_API_KEY:
        logger.warning("LLM_API_KEY 未设置，跳过 LLM 调用")
        return ""

    client = openai.OpenAI(
        api_key=LLM_API_KEY,
        base_url=LLM_API_BASE,
        timeout=LLM_TIMEOUT,
    )

    for attempt in range(LLM_MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": "你是一个医疗处方差异说明助手。当医师修改了 AI 处方建议时，"
                                   "请用一句话简洁说明修改内容。输出必须为中文，不超过 50 字。",
                    },
                    {"role": "user", "content": prompt},
                ],
                max_tokens=max_tokens,
                temperature=0.3,
            )
            summary = response.choices[0].message.content.strip()
            logger.info(f"LLM 差异摘要生成成功: {summary[:30]}...")
            return summary

        except Timeout as e:
            logger.warning(f"LLM 调用超时（第 {attempt + 1} 次尝试）: {e}")
            if attempt >= LLM_MAX_RETRIES:
                logger.error("LLM 调用失败，已达到最大重试次数")
                return ""

        except APIError as e:
            logger.warning(f"LLM API 错误（第 {attempt + 1} 次尝试）: {e}")
            if attempt >= LLM_MAX_RETRIES:
                logger.error("LLM API 调用失败，已达到最大重试次数")
                return ""

        except Exception as e:
            logger.error(f"LLM 调用未知错误: {e}")
            return ""

    return ""


def generate_diff_summary(
    original_drug: str,
    modified_drug: str,
    original_dosage: str,
    modified_dosage: str,
    original_route: str,
    modified_route: str,
    original_frequency: str,
    modified_frequency: str,
) -> str:
    """生成处方修改差异摘要

    Args:
        original_drug: 原药品名
        modified_drug: 修改后药品名
        original_dosage: 原剂量
        modified_dosage: 修改后剂量
        original_route: 原给药途径
        modified_route: 修改后给药途径
        original_frequency: 原给药频率
        modified_frequency: 修改后给药频率

    Returns:
        一句话差异说明
    """
    changes = []
    if original_drug != modified_drug:
        changes.append(f"药品名从「{original_drug}」改为「{modified_drug}」")
    if original_dosage != modified_dosage:
        changes.append(f"剂量从 {original_dosage} 改为 {modified_dosage}")
    if original_route != modified_route:
        changes.append(f"给药途径从 {original_route} 改为 {modified_route}")
    if original_frequency != modified_frequency:
        changes.append(f"给药频率从 {original_frequency} 改为 {modified_frequency}")

    if not changes:
        return "无变更"

    prompt = "、".join(changes) + "。请用一句话说明差异。"
    return call_llm(prompt)


def is_llm_available() -> bool:
    """检查 LLM 是否可用（API Key 是否已配置）"""
    return bool(LLM_API_KEY)