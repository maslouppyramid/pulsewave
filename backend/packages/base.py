"""Shared standardized output schema for all PulseWave technical analysis packages."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

StatusType = Literal["bullish", "neutral", "bearish"]


class RuleCheck(BaseModel):
    label: str
    passed: bool
    detail: str = ""


class Levels(BaseModel):
    target: float | None = None
    target_zone: list[float] | None = None
    support: float | None = None
    support_zone: list[float] | None = None
    invalidation: float | None = None
    invalidation_basis: str = "close"


class Scorecard(BaseModel):
    title: str
    score: int
    total: int
    threshold_alert: str | None = None
    items: list[RuleCheck] = Field(default_factory=list)


class PreBuyCategory(BaseModel):
    category: str
    items: list[RuleCheck] = Field(default_factory=list)


class CommentaryBlock(BaseModel):
    phase_label: str
    reminder: str
    warning: str | None = None
    action_plan: list[str] = Field(default_factory=list)
    failed_level_protocol: str | None = None


class PackageResult(BaseModel):
    package_id: str
    package_num: int
    name: str
    status: StatusType
    badge: str
    a_plus_setup: bool = False
    wave_phase: str | None = None
    correction_type: str | None = None
    alternation_note: str | None = None
    scale_mode: str | None = None
    title: str
    summary: str
    levels: Levels = Field(default_factory=Levels)
    rules: list[RuleCheck] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    scorecards: dict[str, Scorecard] = Field(default_factory=dict)
    pre_buy_checklist: list[PreBuyCategory] = Field(default_factory=list)
    commentary: CommentaryBlock | None = None
    wave_history: list[dict[str, Any]] = Field(default_factory=list)
    backtest: dict[str, Any] | None = None
    trade_plan: dict[str, Any] | None = None
    overlays: dict[str, Any] = Field(default_factory=dict)
    variants: dict[str, dict[str, Any]] | None = None
