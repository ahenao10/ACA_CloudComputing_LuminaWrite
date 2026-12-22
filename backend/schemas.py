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
    is_default_prompt: bool = Field(
        default=False,
        description="Whether the answered prompt came from the default login prompt pool",
    )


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
# Quiz Schemas
# ==========================================

class QuizOption(BaseModel):
    value: Literal["a", "b", "c"]
    label: str = Field(description="Option text starting with 'A) ', 'B) ', or 'C) '")


class QuizQuestionItem(BaseModel):
    id: int = Field(ge=1, le=5)
    topic: str = Field(description="Short grammar or vocabulary skill label in English")
    question: str = Field(description="Clear multiple-choice question in simple English")
    options: List[QuizOption] = Field(description="Exactly 3 options (a, b, c)")
    correct: Literal["a", "b", "c"]
    successMsg: str = Field(description="1 short sentence explaining why the answer is right")
    errorMsg: str = Field(description="1 short sentence explaining why the other choices are wrong")


class GenerateQuizRequest(BaseModel):
    entry_id: Optional[str] = Field(default=None, description="Optional writing_entries row id")
    prompt_question: str = Field(description="The Daily Practice writing prompt question")
    user_text: Optional[str] = Field(default=None, description="The learner's original text")
    enhanced_text: Optional[str] = Field(default=None, description="The AI enhanced version")
    corrections: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="List of feedback corrections given to the learner",
    )
    cefr_level: Optional[str] = Field(default="B1", description="CEFR level")
    topic: Optional[str] = Field(default="General", description="Writing topic")


class GenerateQuizResponse(BaseModel):
    quiz_questions: List[QuizQuestionItem] = Field(
        description="Exactly 5 concise multiple-choice questions based on the prompt and feedback"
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


class UpdateEntryQuizRequest(BaseModel):
    correct: int = Field(ge=0)
    total: int = Field(ge=1)
    answered: int = Field(ge=0)
    answers: Dict[str, str] = Field(default_factory=dict)
    checked: Dict[str, bool] = Field(default_factory=dict)


# ==========================================
# Vocabulary Practice Schemas (ES -> EN)
# ==========================================

class VocabGenerateRequest(BaseModel):
    cefr_level: str = Field(default="B1")
    focus_areas: Optional[List[str]] = Field(default=None)
    recent_items: Optional[List[str]] = Field(default=None)


class VocabGenerateResponse(BaseModel):
    spanish_text: str = Field(description="Word, expression, or short phrase in Spanish")
    item_type: Literal["word", "expression", "phrase"] = Field(
        description="Whether the item is a single word, expression, or short phrase"
    )
    hint: str = Field(description="Brief context hint in simple English without revealing the translation")
    cefr_level: str


class VocabEvaluateRequest(BaseModel):
    spanish_text: str
    user_translation: str = Field(default="")
    cefr_level: str = Field(default="B1")
    focus_areas: Optional[List[str]] = Field(default=None)
    skipped: bool = Field(default=False)


class VocabEvaluateAISchema(BaseModel):
    score: int = Field(ge=0, le=100)
    expected_translation: str = Field(description="Natural English translation of the Spanish text")
    feedback: str = Field(description="Brief, clear explanation in simple English")


class VocabEvaluateResponse(VocabEvaluateAISchema):
    accuracy: Literal["low", "medium", "standard", "high"]
    saved_entry: Optional[Dict[str, Any]] = None
