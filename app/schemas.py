from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class Category(str, Enum):
    # Physical / local tasks (the bulk of Airtasker)
    handyman = "handyman"
    cleaning = "cleaning"
    moving_delivery = "moving_delivery"
    furniture_assembly = "furniture_assembly"
    gardening = "gardening"
    painting = "painting"
    pet_care = "pet_care"
    # Digital / skilled tasks
    web_development = "web_development"
    design = "design"
    writing = "writing"
    marketing = "marketing"
    admin = "admin"
    photography_video = "photography_video"
    tutoring = "tutoring"
    events = "events"
    # White-collar / professional services
    accounting = "accounting"
    legal = "legal"
    consulting = "consulting"
    it_support = "it_support"
    data_analytics = "data_analytics"
    translation = "translation"
    architecture_design = "architecture_design"
    hr_recruiting = "hr_recruiting"
    general = "general"


class SkillLevel(str, Enum):
    junior = "junior"
    mid = "mid"
    senior = "senior"


class Complexity(str, Enum):
    simple = "simple"
    medium = "medium"
    complex = "complex"
    very_complex = "very_complex"


class PredictRequest(BaseModel):
    task: str = Field(..., min_length=3, examples=["Need someone to build a landing page"])


class CostComponent(BaseModel):
    """A single line item in the cost decomposition."""

    name: str = Field(..., description="What this cost is, e.g. 'Labour', 'Materials', 'Permits'")
    low: float = Field(0.0, description="Low estimate for this component")
    high: float = Field(0.0, description="High estimate for this component")
    basis: str = Field("", description="Short explanation of how this number was derived")


class TaskEstimate(BaseModel):
    """Raw structured estimate produced by the LLM (before deterministic post-processing)."""

    summary: str = Field("", description="One-line description of what is being priced")
    category: str = Field("general", description="Short free-form label for the task type")
    currency: str = Field("CAD", description="Currency of the estimate")
    onsite: bool = Field(
        True,
        description="True if a tasker must physically attend/travel; False for remote/online tasks",
    )
    components: List[CostComponent] = Field(default_factory=list)
    price_low: Optional[float] = None
    price_typical: Optional[float] = None
    price_high: Optional[float] = None
    confidence: float = Field(0.5, ge=0, le=1)
    reasoning: str = Field("", description="Step-by-step reasoning behind the estimate")
    drivers: List[str] = Field(default_factory=list, description="Key factors that drive the price")
    assumptions: List[str] = Field(default_factory=list)
    deliverables: List[str] = Field(default_factory=list)


class PredictResponse(BaseModel):
    task: str
    market: str
    currency: str
    category: str = "general"
    summary: str = ""
    price_low: float
    price_typical: float
    price_high: float
    confidence: float
    components: List[CostComponent] = Field(default_factory=list)
    drivers: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    deliverables: List[str] = Field(default_factory=list)
    reasoning: str = ""
