
import pytest
from pydantic import ValidationError

from app.ai_service import (
    ReviewFinding,
    StructuredCodeReview,
    review_code_structured,
)


def test_valid_structured_review():
    review = StructuredCodeReview(
        summary="The function has a potential correctness issue.",
        findings=[
            ReviewFinding(
                severity="Medium",
                category="Correctness",
                location="example.py, line 2",
                issue="Division by zero is not handled.",
                evidence="return a / b",
                explanation="A zero divisor raises ZeroDivisionError.",
                suggested_fix="Check the divisor before dividing.",
            )
        ],
    )

    assert review.summary
    assert len(review.findings) == 1
    assert review.findings[0].severity == "Medium"


def test_invalid_severity_is_rejected():
    with pytest.raises(ValidationError):
        ReviewFinding(
            severity="Critical",
            category="Correctness",
            location="example.py, line 2",
            issue="Example issue",
            evidence="Example evidence",
            explanation="Example explanation",
            suggested_fix="Example fix",
        )


def test_empty_source_code_is_rejected(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with pytest.raises(ValueError, match="source code"):
        review_code_structured("", "example.py")
