from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    invite_code: str | None = Field(default=None, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    created_at: datetime


class QuotaOut(BaseModel):
    used: int
    limit: int
    remaining: int


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    source_filename: str
    page_count: int
    chunk_count: int
    status: str
    error: str
    created_at: datetime


class Citation(BaseModel):
    number: int
    chunk_id: int
    page: int
    excerpt: str


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class AnswerOut(BaseModel):
    answer: str
    citations: list[Citation]


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    citations: list = []
    created_at: datetime


class GenerateCardsRequest(BaseModel):
    count: int = Field(default=10, ge=4, le=30)
    focus: str = Field(default="", max_length=300)


class CardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    front: str
    back: str
    source_page: int
    rating: str | None
    review_count: int
    due_date: date | None


class RateCardRequest(BaseModel):
    rating: str = Field(pattern="^(hard|medium|easy)$")


class DeckStatsOut(BaseModel):
    total: int
    reviewed: int
    due: int
    hard: int
    medium: int
    easy: int


class GenerateQuizRequest(BaseModel):
    count: int = Field(default=8, ge=3, le=20)
    difficulty: str = Field(default="Medium", pattern="^(Easy|Medium|Hard|Mixed)$")


class QuizQuestion(BaseModel):
    question: str
    options: list[str]
    correct_answer: str
    explanation: str
    source_page: int = 0


class QuizOut(BaseModel):
    questions: list[QuizQuestion]


class SubmitQuizRequest(BaseModel):
    questions: list[QuizQuestion]
    answers: dict[str, str]


class QuizResultOut(BaseModel):
    score: int
    total: int
    percentage: int


class QuizAttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    score: int
    total: int
    created_at: datetime


class SummaryRequest(BaseModel):
    detail: str = Field(default="Balanced", pattern="^(Brief|Balanced|Detailed)$")


class SummaryOut(BaseModel):
    summary: str
    citations: list[Citation]


class GeneratePlanRequest(BaseModel):
    exam_date: date
    hours_per_day: int = Field(default=2, ge=1, le=12)


class PlanOut(BaseModel):
    plan: dict
    exam_date: date | None
