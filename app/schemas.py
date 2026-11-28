from typing import Dict, List, Literal

from pydantic import BaseModel, Field, field_validator

SLOTS = ("morning", "afternoon", "evening", "night")
Slot = Literal["morning", "afternoon", "evening", "night"]
Level = Literal["high", "medium", "low"]


def unique_names(values):
    out = []
    for value in values:
        name = str(value).strip()[:120]
        if name and name.lower() not in [x.lower() for x in out]:
            out.append(name)
    return out


class Medicine(BaseModel):
    name: str
    generic_name: str = ""
    ingredients: List[str] = Field(default_factory=list)
    strength: str = ""
    purpose: str = ""
    how_to_take: str = ""
    times_per_day: int = 0
    timing: List[Slot] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    expiry: str = ""
    confidence: Level = "medium"

    @field_validator("generic_name", "strength", "purpose", "how_to_take", "expiry", mode="before")
    @classmethod
    def text_or_empty(cls, value):
        return "" if value is None else str(value)

    @field_validator("times_per_day", mode="before")
    @classmethod
    def clamp_times(cls, value):
        try:
            return max(0, min(6, int(value)))
        except (TypeError, ValueError):
            return 0

    @field_validator("timing", mode="before")
    @classmethod
    def clean_timing(cls, value):
        if not isinstance(value, list):
            return []
        out = []
        for item in value:
            slot = str(item).strip().lower()
            if slot in SLOTS and slot not in out:
                out.append(slot)
        return out

    @field_validator("warnings", mode="before")
    @classmethod
    def clean_warnings(cls, value):
        if not isinstance(value, list):
            return []
        return [str(x) for x in value if x][:6]

    @field_validator("ingredients", mode="before")
    @classmethod
    def clean_ingredients(cls, value):
        if not isinstance(value, list):
            return []
        return unique_names([str(x).lower() for x in value if str(x).strip()])[:8]

    @field_validator("confidence", mode="before")
    @classmethod
    def clean_confidence(cls, value):
        level = str(value).strip().lower()
        return level if level in ("high", "medium", "low") else "medium"


class Analysis(BaseModel):
    readable: bool
    medicines: List[Medicine] = Field(default_factory=list)
    note: str = ""
    language: str = "en"
    source: str = "ai"


class InteractionRequest(BaseModel):
    names: List[str] = Field(min_length=2, max_length=10)
    language: str = "en"

    @field_validator("names")
    @classmethod
    def at_least_two_distinct(cls, value):
        out = unique_names(value)
        if len(out) < 2:
            raise ValueError("at least two different medicines are required")
        return out


class Interaction(BaseModel):
    medicines: List[str]
    severity: Literal["low", "moderate", "high"]
    message: str


class InteractionResult(BaseModel):
    interactions: List[Interaction] = Field(default_factory=list)
    note: str = ""
    source: str = "ai"


class AskRequest(BaseModel):
    medicine: str = Field(min_length=1, max_length=120)
    question: str = Field(min_length=3, max_length=300)
    context: str = Field(default="", max_length=1500)
    language: str = "en"


class AskResult(BaseModel):
    answer: str
    source: str = "ai"


class QuestionsRequest(BaseModel):
    names: List[str] = Field(min_length=1, max_length=10)
    language: str = "en"

    @field_validator("names")
    @classmethod
    def at_least_one(cls, value):
        out = unique_names(value)
        if not out:
            raise ValueError("at least one medicine is required")
        return out


class QuestionsResult(BaseModel):
    questions: List[str] = Field(min_length=1)
    source: str = "ai"

    @field_validator("questions", mode="before")
    @classmethod
    def clean_questions(cls, value):
        if not isinstance(value, list):
            return []
        return [str(x).strip() for x in value if str(x).strip()][:8]


class UiRequest(BaseModel):
    language: str
    strings: Dict[str, str] = Field(min_length=1, max_length=250)

    @field_validator("strings")
    @classmethod
    def limit_size(cls, value):
        if any(len(k) > 40 for k in value) or sum(len(k) + len(v) for k, v in value.items()) > 12000:
            raise ValueError("too much text")
        return value


class UiResult(BaseModel):
    strings: Dict[str, str]
    source: str = "ai"
