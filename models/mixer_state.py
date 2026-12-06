from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, Signal

from sources.base import BaseSource


class MixerState(QObject):
    preview_changed = Signal(object)
    program_changed = Signal(object)
    home_changed = Signal(object)
    output_active_changed = Signal(bool)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._preview_source: Optional[BaseSource] = None
        self._program_source: Optional[BaseSource] = None
        self._home_source: Optional[BaseSource] = None
        self._sources: list[BaseSource] = []
        self._output_active = False
        self._pause_incoming_after_transition = False
        self._preview_rendering = True
        self._program_rendering = True

    @property
    def sources(self) -> list[BaseSource]:
        return self._sources

    @sources.setter
    def sources(self, value: list[BaseSource]) -> None:
        self._sources = list(value)

    @property
    def preview_source(self) -> Optional[BaseSource]:
        return self._preview_source

    @preview_source.setter
    def preview_source(self, value: Optional[BaseSource]) -> None:
        if self._preview_source is value:
            return
        self._preview_source = value
        self.preview_changed.emit(value)

    @property
    def program_source(self) -> Optional[BaseSource]:
        return self._program_source

    @program_source.setter
    def program_source(self, value: Optional[BaseSource]) -> None:
        if self._program_source is value:
            return
        self._program_source = value
        self.program_changed.emit(value)

    @property
    def home_source(self) -> Optional[BaseSource]:
        return self._home_source

    @home_source.setter
    def home_source(self, value: Optional[BaseSource]) -> None:
        if self._home_source is value:
            return
        self._home_source = value
        self.home_changed.emit(value)

    @property
    def output_active(self) -> bool:
        return self._output_active

    @output_active.setter
    def output_active(self, value: bool) -> None:
        value = bool(value)
        if self._output_active == value:
            return
        self._output_active = value
        self.output_active_changed.emit(value)

    @property
    def pause_incoming_after_transition(self) -> bool:
        return self._pause_incoming_after_transition

    @pause_incoming_after_transition.setter
    def pause_incoming_after_transition(self, value: bool) -> None:
        self._pause_incoming_after_transition = bool(value)

    @property
    def preview_rendering(self) -> bool:
        return self._preview_rendering

    @preview_rendering.setter
    def preview_rendering(self, value: bool) -> None:
        self._preview_rendering = bool(value)

    @property
    def program_rendering(self) -> bool:
        return self._program_rendering

    @program_rendering.setter
    def program_rendering(self, value: bool) -> None:
        self._program_rendering = bool(value)
