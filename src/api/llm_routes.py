"""
LLM API Routes
LLM 差异摘要相关 API 路由
"""
import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.backend.llm_summary import generate_diff_summary, is_llm_available

logger = logging.getLogger(__name__)
router = APIRouter()


class ModificationFields(BaseModel):
    """修改字段模型"""
    drug: str = Field(default="", description="药品名称")
    dosage: str = Field(default="", description="剂量")
    route: str = Field(default="", description="给药途径")
    frequency: str = Field(default="", description="给药频率")


class SummarizeRequest(BaseModel):
    """差异摘要请求模型"""
    original: ModificationFields = Field(default_factory=ModificationFields)
    modified: ModificationFields = Field(default_factory=ModificationFields)


class SummarizeResponse(BaseModel):
    """差异摘要响应模型"""
    summary: str = Field(default="", description="差异摘要")
    success: bool = Field(default=True, description="是否成功")
    error: str | None = Field(default=None, description="错误信息（如有）")


@router.post("/summarize", response_model=SummarizeResponse)
async def summarize_diff(request: SummarizeRequest):
    """
    调用 LLM 生成一句话差异说明
    POST /llm/summarize

    请求示例：
    {
        "original": {"drug": "阿莫西林", "dosage": "500mg", "route": "口服", "frequency": "tid"},
        "modified": {"drug": "头孢克洛", "dosage": "250mg", "route": "口服", "frequency": "bid"}
    }

    响应示例：
    {
        "summary": "药品名从「阿莫西林」改为「头孢克洛」，剂量从 500mg 改为 250mg",
        "success": true,
        "error": null
    }
    """
    # Check if LLM is available
    if not is_llm_available():
        logger.warning("LLM service unavailable (no API key)")
        return SummarizeResponse(
            summary="",
            success=False,
            error="LLM API Key 未配置"
        )

    try:
        # Extract fields from original and modified
        original = request.original
        modified = request.modified

        # Generate diff summary by calling LLM
        summary = generate_diff_summary(
            original_drug=original.drug,
            modified_drug=modified.drug,
            original_dosage=original.dosage,
            modified_dosage=modified.dosage,
            original_route=original.route,
            modified_route=modified.route,
            original_frequency=original.frequency,
            modified_frequency=modified.frequency,
        )

        logger.info(f"Diff summary generated: {summary[:50] if summary else '(empty)'}...")
        return SummarizeResponse(
            summary=summary,
            success=True,
            error=None
        )

    except Exception as e:
        logger.error(f"Failed to generate diff summary: {e}")
        return SummarizeResponse(
            summary="",
            success=False,
            error=str(e)
        )


@router.get("/summarize")
async def get_summarize():
    """
    GET /llm/summarize - 健康检查
    """
    return {
        "status": "ok",
        "llm_available": is_llm_available()
    }