from pydantic import BaseModel, Field


class KeyTerm(BaseModel):
    term: str
    definition: str
    source_page: int


class SectionTakeaway(BaseModel):
    section_title: str
    takeaways: list[str]
    source_page: int


class DocumentSummary(BaseModel):
    title: str
    tldr: str = Field(description="A crisp 3-sentence overview of the entire document.")
    key_terms: list[KeyTerm]
    sections: list[SectionTakeaway]


class ConceptNode(BaseModel):
    id: str = Field(description="Short unique snake_case ID, e.g. 'error_analysis'")
    label: str = Field(description="Short display name, max 4 words")
    group: str = Field(description="Category: 'core', 'method', or 'application'")


class ConceptEdge(BaseModel):
    source: str = Field(description="Must match an existing ConceptNode.id")
    target: str = Field(description="Must match an existing ConceptNode.id")
    relation: str = Field(description="2-3 word relationship, e.g. 'uses', 'approximates'")


class ConceptMap(BaseModel):
    nodes: list[ConceptNode]
    edges: list[ConceptEdge]

class FeynmanGrade(BaseModel):
    score: int = Field(description="Accuracy and completeness score from 1 to 10")
    what_you_got_right: list[str]
    missing_or_inaccurate: list[str]
    source_pages: list[int]
    follow_up_question: str = Field(
        description="One targeted question to help the student fill the gap"
    )