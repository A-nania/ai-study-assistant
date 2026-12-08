"""Strict Pydantic models for Gemini's structured study outputs."""

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class KeyTerm(StrictModel):
    term: str = Field(min_length=1, max_length=120)
    definition: str = Field(min_length=1, max_length=1200)
    quote: str = Field(min_length=8, max_length=300, description="Short verbatim source excerpt")
    source_page: int = Field(ge=1)


class SectionTakeaway(StrictModel):
    section_title: str = Field(min_length=1, max_length=160)
    takeaways: list[str] = Field(min_length=1, max_length=12)
    quote: str = Field(min_length=8, max_length=300, description="Short verbatim source excerpt")
    source_page: int = Field(ge=1)


class DocumentSummary(StrictModel):
    title: str = Field(min_length=1, max_length=200)
    tldr: str = Field(min_length=1, max_length=1200, description="A crisp three-sentence overview")
    key_terms: list[KeyTerm] = Field(min_length=1, max_length=40)
    sections: list[SectionTakeaway] = Field(min_length=1, max_length=30)


class ConceptNode(StrictModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{1,39}$")
    label: str = Field(min_length=1, max_length=60)
    group: str = Field(pattern=r"^(core|method|application)$")


class ConceptEdge(StrictModel):
    source: str = Field(min_length=2, max_length=40)
    target: str = Field(min_length=2, max_length=40)
    relation: str = Field(min_length=1, max_length=60)


class ConceptMap(StrictModel):
    nodes: list[ConceptNode] = Field(min_length=3, max_length=20)
    edges: list[ConceptEdge] = Field(min_length=1, max_length=50)


class FeynmanGrade(StrictModel):
    score: int = Field(ge=1, le=10)
    what_you_got_right: list[str] = Field(max_length=12)
    missing_or_inaccurate: list[str] = Field(max_length=12)
    source_pages: list[int] = Field(max_length=30)
    follow_up_question: str = Field(min_length=1, max_length=500)


class QuizQuestion(StrictModel):
    question: str = Field(min_length=5, max_length=600)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str = Field(min_length=1, max_length=1200)
    topic: str = Field(min_length=1, max_length=100)
    source_page: int = Field(ge=1)

    @field_validator("options")
    @classmethod
    def options_must_be_distinct(cls, options: list[str]) -> list[str]:
        if len({option.strip().casefold() for option in options}) != 4:
            raise ValueError("All four answer options must be distinct.")
        return options


class QuizSet(StrictModel):
    questions: list[QuizQuestion] = Field(min_length=1, max_length=10)


class Flashcard(StrictModel):
    front: str = Field(min_length=1, max_length=500)
    back: str = Field(min_length=1, max_length=1200)
    source_page: int = Field(ge=1)


class FlashcardSet(StrictModel):
    cards: list[Flashcard] = Field(min_length=1, max_length=20)


class NoteGap(StrictModel):
    concept: str = Field(min_length=1, max_length=160)
    issue: str = Field(min_length=1, max_length=1200)
    correction: str = Field(min_length=1, max_length=1600)
    source_page: int = Field(ge=1)


class NotesDiffReport(StrictModel):
    coverage_percent: int = Field(ge=0, le=100)
    well_covered: list[str] = Field(max_length=40)
    missing_concepts: list[NoteGap] = Field(max_length=30)
    misconceptions: list[NoteGap] = Field(max_length=30)
