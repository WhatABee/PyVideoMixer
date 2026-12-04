import unittest
from unittest.mock import Mock

from models.mixer_state import MixerState


class MixerStateTests(unittest.TestCase):
    def setUp(self):
        self.state = MixerState()

    def assert_signal_for_change(self, attribute, signal_name, value):
        signal = Mock()
        getattr(self.state, signal_name).connect(signal)
        setattr(self.state, attribute, value)
        signal.assert_called_once_with(value)

    def test_preview_changed_and_same_value_is_not_emitted(self):
        signal = Mock()
        self.state.preview_changed.connect(signal)
        self.state.preview_source = "preview-a"
        self.state.preview_source = "preview-a"
        signal.assert_called_once_with("preview-a")

    def test_program_changed_and_same_value_is_not_emitted(self):
        signal = Mock()
        self.state.program_changed.connect(signal)
        self.state.program_source = "program-a"
        self.state.program_source = "program-a"
        signal.assert_called_once_with("program-a")

    def test_home_changed_and_same_value_is_not_emitted(self):
        signal = Mock()
        self.state.home_changed.connect(signal)
        self.state.home_source = "home-a"
        self.state.home_source = "home-a"
        signal.assert_called_once_with("home-a")

    def test_output_active_changed_and_same_value_is_not_emitted(self):
        self.state.output_active = False
        signal = Mock()
        self.state.output_active_changed.connect(signal)
        self.state.output_active = True
        self.state.output_active = True
        signal.assert_called_once_with(True)


if __name__ == "__main__":
    unittest.main()
