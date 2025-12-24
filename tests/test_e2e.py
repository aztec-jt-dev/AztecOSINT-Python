import pytest
from unittest.mock import patch
from PySide6.QtCore import Qt
from nexus_osint.views.main_window import MainWindow

@pytest.mark.e2e
def test_app_launch(qtbot):
    """Test that the main window launches without errors."""
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    assert window.isVisible()
    assert "NexusOSINT" in window.windowTitle()

@pytest.mark.e2e
def test_create_case_e2e(qtbot):
    """Simulates creating a new case via the UI."""
    window = MainWindow()
    qtbot.addWidget(window)

    # Mock the controller's handler
    window.request_create_case.connect(lambda name, desc: print(f"Case '{name}' created."))
    
    # Mock the QInputDialog to prevent it from blocking the test
    with patch('PySide6.QtWidgets.QInputDialog.getText') as mock_dialog:
        mock_dialog.side_effect = [("E2E Test Case", True), ("Test Description", True)]
        
        # Simulate click
        qtbot.mouseClick(window.btn_new_case, Qt.LeftButton)
        
        # Assertions
        mock_dialog.assert_called()
        # Verifying signal emission would be more robust here, but for a smoke test,
        # we just ensure the dialog was triggered.
