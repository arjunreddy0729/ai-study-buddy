from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, get_owned_document
from app.models import Document, QuizAttempt, StudyPlan, User
from app.schemas import (
    GeneratePlanRequest,
    GenerateQuizRequest,
    PlanOut,
    QuizAttemptOut,
    QuizOut,
    QuizResultOut,
    SubmitQuizRequest,
    SummaryOut,
    SummaryRequest,
)
from app.services.generate import generate_plan, generate_quiz, generate_summary
from app.services.quota import enforce_quota, record_usage

router = APIRouter(prefix="/api/documents/{document_id}", tags=["study"])


@router.post("/summary", response_model=SummaryOut)
def summarise(
    payload: SummaryRequest,
    document: Document = Depends(get_owned_document),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_quota(db, user.id)
    summary, citations, tokens = generate_summary(db, document.id, payload.detail)
    record_usage(db, user.id, tokens)

    if not summary:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not produce a summary")
    return SummaryOut(summary=summary, citations=citations)


@router.post("/quiz", response_model=QuizOut)
def create_quiz(
    payload: GenerateQuizRequest,
    document: Document = Depends(get_owned_document),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_quota(db, user.id)
    questions, tokens = generate_quiz(db, document.id, payload.count, payload.difficulty)
    record_usage(db, user.id, tokens)

    if not questions:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The model returned no usable questions")
    return QuizOut(questions=questions)


@router.post("/quiz/submit", response_model=QuizResultOut)
def submit_quiz(
    payload: SubmitQuizRequest,
    document: Document = Depends(get_owned_document),
    db: Session = Depends(get_db),
):
    score = 0
    for index, question in enumerate(payload.questions):
        given = payload.answers.get(str(index), "")
        if given and given.strip().upper().startswith(question.correct_answer.strip().upper()):
            score += 1

    total = len(payload.questions)
    db.add(
        QuizAttempt(
            document_id=document.id,
            questions=[q.model_dump() for q in payload.questions],
            answers=payload.answers,
            score=score,
            total=total,
        )
    )
    db.commit()

    percentage = round((score / total) * 100) if total else 0
    return QuizResultOut(score=score, total=total, percentage=percentage)


@router.get("/quiz/attempts", response_model=list[QuizAttemptOut])
def quiz_attempts(
    document: Document = Depends(get_owned_document), db: Session = Depends(get_db)
):
    return list(
        db.scalars(
            select(QuizAttempt)
            .where(QuizAttempt.document_id == document.id)
            .order_by(QuizAttempt.id.desc())
            .limit(20)
        )
    )


@router.get("/plan", response_model=PlanOut)
def get_plan(document: Document = Depends(get_owned_document), db: Session = Depends(get_db)):
    saved = db.scalar(
        select(StudyPlan)
        .where(StudyPlan.document_id == document.id)
        .order_by(StudyPlan.id.desc())
        .limit(1)
    )
    if saved is None:
        return PlanOut(plan={}, exam_date=None)
    return PlanOut(plan=saved.plan, exam_date=saved.exam_date)


@router.post("/plan", response_model=PlanOut)
def create_plan(
    payload: GeneratePlanRequest,
    document: Document = Depends(get_owned_document),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    days_until_exam = (payload.exam_date - date.today()).days
    if days_until_exam < 1:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Pick an exam date in the future")

    enforce_quota(db, user.id)
    plan, tokens = generate_plan(db, document.id, days_until_exam, payload.hours_per_day)
    record_usage(db, user.id, tokens)

    if not plan:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not build a study plan")

    db.add(StudyPlan(document_id=document.id, plan=plan, exam_date=payload.exam_date))
    db.commit()
    return PlanOut(plan=plan, exam_date=payload.exam_date)
