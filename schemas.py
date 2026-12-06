"""
schemas.py
----------
Pydantic data models used to enforce structured JSON outputs from Gemini.
"""

from pydantic import BaseModel, Field


class KeyTerm(BaseModel):
    """A key concept with its definition, source page, and verbatim quote."""
    term: str
    definition: str
    quote: str = Field(
        description="Exact short verbatim quote (5-15 words) copied directly from source_page"
    )
    source_page: int


class SectionTakeaway(BaseModel):
    """Bullet-point takeaways for a document section with a verified quote."""
    section_title: str
    takeaways: list[str]
    quote: str = Field(
        description="Exact short verbatim quote (5-15 words) copied directly from source_page"
    )
    source_page: int


class DocumentSummary(BaseModel):
    """Complete structured study guide for a document."""
    title: str
    tldr: str = Field(description="A crisp 3-sentence overview of the entire document.")
    key_terms: list[KeyTerm]
    sections: list[SectionTakeaway]


class ConceptNode(BaseModel):
    """A single node in the interactive concept mind map."""
    id: str = Field(description="Short unique snake_case ID, e.g. 'error_analysis'")
    label: str = Field(description="Short display name, max 4 words")
    group: str = Field(description="Category: 'core', 'method', or 'application'")


class ConceptEdge(BaseModel):
    """A directed relationship between two ConceptNodes."""
    source: str = Field(description="Must match an existing ConceptNode.id")
    target: str = Field(description="Must match an existing ConceptNode.id")
    relation: str = Field(description="2-3 word relationship, e.g. 'uses', 'approximates'")


class ConceptMap(BaseModel):
    """Graph of concepts and relationships extracted from the document."""
    nodes: list[ConceptNode]
    edges: list[ConceptEdge]


class FeynmanGrade(BaseModel):
    """Evaluation of a student's own-words explanation."""
    score: int = Field(description="Accuracy and completeness score from 1 to 10")
    what_you_got_right: list[str]
    missing_or_inaccurate: list[str]
    source_pages: list[int]
    follow_up_question: str = Field(
        description="One targeted question to help the student fill the gap"
    )


class QuizQuestion(BaseModel):
    """A single multiple-choice question with 4 options and page citation."""
    question: str
    options: list[str] = Field(description="Exactly 4 answer choices")
    correct_index: int = Field(description="0-based index (0, 1, 2, or 3) of the correct option")
    explanation: str = Field(description="Short explanation citing why the answer is right")
    topic: str = Field(description="Short 2-4 word subtopic name")
    source_page: int


class QuizSet(BaseModel):
    """Collection of generated quiz questions."""
    questions: list[QuizQuestion]


class Flashcard(BaseModel):
    """A single front/back study flashcard."""
    front: str = Field(description="Question or concept prompt")
    back: str = Field(description="Clear, concise answer")
    source_page: int


class FlashcardSet(BaseModel):
    """Collection of generated flashcards."""
    cards: list[Flashcard]


class NoteGap(BaseModel):
    """A missing concept or misconception found when auditing student notes."""
    concept: str
    issue: str = Field(description="What is missing or inaccurate in the student's notes")
    correction: str = Field(description="Accurate explanation grounded in the textbook")
    source_page: int


class NotesDiffReport(BaseModel):
    """Comparison report between student notes and the official document."""
    coverage_percent: int = Field(description="Estimated percentage (0-100) of key textbook concepts covered")
    well_covered: list[str]
    missing_concepts: list[NoteGap]
    misconceptions: list[NoteGap]