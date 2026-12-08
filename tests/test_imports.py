"""Import smoke tests for modular app modules and compatibility adapters."""


def test_core_and_ai_modules_import_without_api_key():
    import ai
    import ai_service.context
    import ai_service.generators
    import ai_service.validators
    import core.state
    import document.extractor
    import pages.home
    import pages.mind_map
    import pages.notes_diff
    import pages.quiz_flashcards
    import pages.summary_audio
    import pages.teach_back

    assert ai.MODEL_ID == "gemini-3.5-flash-lite"
