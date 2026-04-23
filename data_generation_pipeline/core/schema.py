# Core Data Models
from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any, Literal
from enum import Enum
import hashlib
import uuid

class IntentLabel(str, Enum):
    CarControl = "CarControl"
    Navigation = "Navigation"
    Music = "Music"
    Refuse = "Refuse"
    CarQA = "CarQA"
    ChatQA = "ChatQA"
    Other = "Other"

class TurnData(BaseModel):
    query: str
    label: IntentLabel
    carType: Optional[str] = None  # Only for CarQA
    
    class Config:
        use_enum_values = False

class ConversationData(BaseModel):
    qaId: str
    history: List[List[str]]  # [[query, label], ...]
    carType: Optional[str] = None
    
    @validator('qaId', pre=True, always=True)
    def set_qaid(cls, v):
        if not v:
            return str(uuid.uuid4())
        return v
    
    @validator('history')
    def validate_history(cls, v):
        for turn in v:
            if len(turn) != 2:
                raise ValueError("Each turn must be [query, label]")
            # Validate label format
            label = turn[1]
            if not (label.startswith("<label>") and label.endswith("</label>")):
                raise ValueError(f"Label must be wrapped in <label></label>: {label}")
        return v

class PipelineConfig(BaseModel):
    # LLM API Configuration
    api_url: str = Field(..., description="Local Qwen API URL")
    auth_token: str = Field("", description="Authentication token")
    host_header: str = Field("", description="Host header")
    model_name: str = Field("qwen2.5-72b", description="Model name")
    
    # Generation Configuration
    seed_count_per_intent: int = Field(20, description="Seed samples per intent")
    augmentation_ratio: float = Field(1.5, description="Augmentation multiplier")
    noise_ratio: float = Field(0.05, description="Label noise ratio")
    
    # Distribution Weights
    single_turn_weight: float = 0.25
    same_domain_weight: float = 0.20
    cross_domain_weight: float = 0.20
    pattern_shift_weight: float = 0.15
    bilingual_weight: float = 0.10
    negative_weight: float = 0.10
    
    # Concurrency
    max_workers: int = Field(48, description="Max concurrent API calls")
    
    # Output Paths
    output_dir: str = "outputs"

class IntentDefinition(BaseModel):
    name: IntentLabel
    description: str
    slots: Dict[str, List[str]]  # slot_name -> [possible_values]
    templates: List[str]  # Template strings with {slot} placeholders
    examples: List[str]
