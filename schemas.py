
"""Pydantic schemas for StudyLab outputs.

These models validate Gemini JSON locally. They are deliberately not sent as
Gemini response_schema objects, avoiding SDK schema-conversion incompatibilities.
"""

from typing import Self

from pydantic import BaseModel, Field, PrivateAttr, model_validator


class KeyTerm(BaseModel):
    term: str
    definition: str
    quote: str = Field(
        default="",
        description="Optional exact short verbatim quote copied directly from source_page; use an empty string when uncertain.",
    )
    source_page: int = Field(ge=1)


class SectionTakeaway(BaseModel):
    section_title: str
    takeaways: list[str]
    quote: str = Field(
        default="",
        description="Optional exact short verbatim quote copied directly from source_page; use an empty string when uncertain.",
    )
    source_page: int = Field(ge=1)


class DocumentSummary(BaseModel):
    title: str
    tldr: str = Field(description="A crisp 3-sentence overview of the document.")
    key_terms: list[KeyTerm]
    sections: list[SectionTakeaway]
    # How many generated entries were removed for citing pages the document
    # does not have. Not part of the JSON Gemini returns.
    _removed_page_references: int = PrivateAttr(default=0)


class ConceptNode(BaseModel):
    id: str = Field(min_length=1)
    label: str = Field(min_length=1, description="Short display name, ideally 4 words or fewer.")
    group: str = Field(description="Usually core, method, or application.")


class ConceptEdge(BaseModel):
    source: str = Field(min_length=1)
    target: str = Field(min_length=1)
    relation: str = Field(min_length=1)


class ConceptMap(BaseModel):
    nodes: list[ConceptNode]
    edges: list[ConceptEdge]

    @model_validator(mode="after")
    def validate_relationships(self) -> Self:
        node_ids = [node.id for node in self.nodes]

        if len(node_ids) != len(set(node_ids)):
            raise ValueError("Concept node IDs must be unique.")

        known_ids = set(node_ids)
        for edge in self.edges:
            if edge.source not in known_ids:
                raise ValueError(f"Unknown edge source: {edge.source}")
            if edge.target not in known_ids:
                raise ValueError(f"Unknown edge target: {edge.target}")

        return self


class FeynmanGrade(BaseModel):
    score: int = Field(ge=1, le=10)
    what_you_got_right: list[str]
    missing_or_inaccurate: list[str]
    source_pages: list[int] = Field(default_factory=list)
    follow_up_question: str


class QuizQuestion(BaseModel):
    question: str
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    explanation: str
    topic: str
    source_page: int = Field(ge=1)


class QuizSet(BaseModel):
    questions: list[QuizQuestion]


class Flashcard(BaseModel):
    front: str
    back: str
    source_page: int = Field(ge=1)


class FlashcardSet(BaseModel):
    cards: list[Flashcard]


class NoteGap(BaseModel):
    concept: str
    issue: str
    correction: str
    source_page: int = Field(ge=1)


class NotesDiffReport(BaseModel):
    coverage_percent: int = Field(ge=0, le=100)
    well_covered: list[str]
    missing_concepts: list[NoteGap]
    misconceptions: list[NoteGap]
