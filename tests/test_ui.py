from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

UI_SCRIPT = Path(__file__).parents[1] / "src" / "smartassist_ai_support_agent" / "ui.py"


@pytest.mark.parametrize("reset_label", ["New chat / reset", "Reset"])
def test_reset_buttons_clear_widget_state_without_errors(
    monkeypatch: pytest.MonkeyPatch, reset_label: str
) -> None:
    monkeypatch.setenv("SMARTASSIST_API_URL", "http://127.0.0.1:1")
    app = AppTest.from_file(str(UI_SCRIPT), default_timeout=10).run()

    app.text_input[0].set_value("conversation-123")
    app.text_input[1].set_value("ticket-123")
    app.checkbox[0].set_value(True)
    app.checkbox[1].set_value(True)
    app.run()

    reset_button = next(button for button in app.button if button.label == reset_label)
    reset_button.click().run()

    assert not app.exception
    assert app.text_input[0].value == ""
    assert app.text_input[1].value == ""
    assert [checkbox.value for checkbox in app.checkbox] == [False, False]
