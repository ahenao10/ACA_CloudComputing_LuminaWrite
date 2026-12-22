from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


# ==========================================
# Auth & Profile Schemas
# ==========================================

class AuthCredentialsRequest(BaseModel):
    email: str
    password: str
    display_name: Optional[str] = None


class ProfileUpdateRequest(BaseModel):
    display_name: Optional[str] = None
    target_cefr: Optional[str] = None
    daily_word_goal: Optional[int] = Field(default=None, ge=15, le=2000)


# ==========================================
# Writing Prompt & Evaluation Schemas
# ==========================================

class GeneratePromptRequest(BaseModel):
    cefr_level: str = Field(
        default="B1",
        description="Target CEFR level (A1, A2, B1, B2, C1, C2)",
    )
    topic: Optional[str] = Field(
        default=None,
        description="Optional topic or theme for the writing prompt",
    )
    focus_areas: Optional[List[str]] = Field(
        default=None,
        description="Optional specific grammar or language skills to practice",
    )
    previous_question: Optional[str] = Field(
        default=None,
        description="Previous prompt question to avoid repeating",
    )


class GeneratePromptResponse(BaseModel):
    topic: str = Field(description="Short title or category of the writing topic in English")
    suggested_title: str = Field(
        description="A short, natural, engaging essay title in English matching the prompt and CEFR level"
    )
    question: str = Field(description="Engaging writing prompt question in English tailored to the CEFR level")
    min_words: int = Field(description="Recommended minimum word count (at least 15 words)")
    tips: List[str] = Field(
        description="3 practical writing tips (vocabulary, grammar, or discourse markers) in clear, simple English"
    )


class EvaluateRequest(BaseModel):
    prompt_question: str = Field(description="The writing prompt question answered by the user")
    user_text: str = Field(description="The original text submitted by the user")
    title: Optional[str] = Field(default=None, description="Optional essay title for saving")
    topic: Optional[str] = Field(default="General", description="Optional topic name for saving")
    cefr_level: Optional[str] = Field(default="B1", description="Target CEFR level")
    focus_areas: Optional[List[str]] = Field(default=None, description="Optional focus areas")


class RubricScores(BaseModel):
    grammar: int = Field(ge=0, le=100, description="Grammar and syntax accuracy score (0-100)")
    vocabulary: int = Field(ge=0, le=100, description="Vocabulary range and precision score (0-100)")
    cohesion: int = Field(ge=0, le=100, description="Cohesion, structure, and flow score (0-100)")
    task_achievement: int = Field(ge=0, le=100, description="Task achievement and relevance score (0-100)")


class CorrectionItem(BaseModel):
    original_snippet: str = Field(
        description="EXACT character-by-character substring from user_text containing the error or weak phrasing"
    )
    corrected_snippet: str = Field(
        description="EXACT character-by-character substring from enhanced_text that replaces original_snippet"
    )
    explanation: str = Field(
        description="Clear, simple, and concise explanation in English of why it was corrected"
    )
    category: str = Field(
        description="Category of correction: Grammar, Vocabulary, Spelling, Punctuation, Cohesion, or Style"
    )


class EvaluateAISchema(BaseModel):
    score: int = Field(ge=0, le=100, description="Overall writing score from 0 to 100")
    cefr_level: Literal["A1", "A2", "B1", "B2", "C1", "C2"] = Field(
        description="Detected CEFR proficiency level of the submission"
    )
    rubric: RubricScores
    enhanced_text: str = Field(
        description="Full corrected and polished version of the user's text"
    )
    corrections: List[CorrectionItem] = Field(
        description="List of specific character-exact corrections between user_text and enhanced_text"
    )


class EvaluateResponse(EvaluateAISchema):
    saved_entry: Optional[Dict[str, Any]] = Field(
        default=None,
        description="The persisted MariaDB writing_entries row if authenticated",
    )


# ==========================================
# Writing Entries CRUD Schemas
# ==========================================

class CreateEntryRequest(BaseModel):
    title: Optional[str] = None
    topic: str = "General"
    prompt_question: str
    original_text: str
    enhanced_text: Optional[str] = None
    word_count: int = 0
    score: Optional[int] = Field(default=None, ge=0, le=100)
    cefr_level: Optional[str] = None
    rubric: Optional[Dict[str, Any]] = None
    corrections: Optional[List[Dict[str, Any]]] = None
    status: Literal["draft", "reviewed", "perfected"] = "draft"
