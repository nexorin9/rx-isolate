from pydantic import BaseModel, Field, field_validator
from typing import Optional, Literal
from datetime import datetime


class ModificationDetail(BaseModel):
    original_drug: str = Field(default="", description="原始药品名称")
    modified_drug: str = Field(default="", description="修改后药品名称")
    original_dosage: str = Field(default="", description="原始剂量")
    modified_dosage: str = Field(default="", description="修改后剂量")
    original_route: str = Field(default="", description="原始给药途径")
    modified_route: str = Field(default="", description="修改后给药途径")
    original_frequency: str = Field(default="", description="原始频率")
    modified_frequency: str = Field(default="", description="修改后频率")


class AIReport(BaseModel):
    drug_name: str = Field(default="", description="药品名称")
    dosage: str = Field(default="", description="剂量")
    route: str = Field(default="", description="给药途径")
    frequency: str = Field(default="", description="频率")
    severity: Literal["high", "medium", "low"] = Field(default="low", description="严重度")


class AuditLogEntry(BaseModel):
    prescription_id: str = Field(..., description="处方ID")
    session_id: str = Field(..., description="会话ID")
    doctor_id: str = Field(..., description="医师ID")
    timestamp: str = Field(..., description="操作时间戳")
    patient_id: Optional[str] = Field(default=None, description="患者ID")
    ai_suggestion: AIReport = Field(..., description="AI建议内容")
    doctor_action: Literal["confirm", "modify"] = Field(..., description="医师操作")
    modification_detail: Optional[ModificationDetail] = Field(default=None, description="修改详情")
    session_duration_seconds: Optional[int] = Field(default=None, description="会话持续时间（秒）")
    llm_summary: Optional[str] = Field(default=None, description="LLM生成的差异摘要")
    llm_summary_timestamp: Optional[str] = Field(default=None, description="摘要生成时间戳")

    @field_validator("doctor_action")
    @classmethod
    def validate_action(cls, v: str) -> str:
        if v not in ("confirm", "modify"):
            raise ValueError(f"doctor_action must be 'confirm' or 'modify', got '{v}'")
        return v

    def to_json(self) -> str:
        return self.model_dump_json()

    @classmethod
    def from_json(cls, json_str: str) -> "AuditLogEntry":
        return cls.model_validate_json(json_str)

    def to_jsonl_dict(self) -> dict:
        data = self.model_dump()
        if isinstance(data.get("ai_suggestion"), AIReport):
            data["ai_suggestion"] = data["ai_suggestion"].model_dump()
        if isinstance(data.get("modification_detail"), ModificationDetail):
            data["modification_detail"] = data["modification_detail"].model_dump()
        return data


class SuspiciousCase(BaseModel):
    prescription_id: str = Field(..., description="处方ID")
    session_id: str = Field(..., description="会话ID")
    time_diff_seconds: float = Field(..., description="AI建议到医师操作的时间差（秒）")
    severity: Literal["high", "medium", "low"] = Field(default="medium", description="严重度")


class AdoptionStats(BaseModel):
    department: str = Field(..., description="科室名称")
    total: int = Field(default=0, description="总操作数")
    confirmed: int = Field(default=0, description="采纳数")
    adoption_rate: float = Field(default=0.0, description="采纳率")

    @property
    def adoption_rate_percent(self) -> float:
        if self.total == 0:
            return 0.0
        return round(self.confirmed / self.total * 100, 2)
