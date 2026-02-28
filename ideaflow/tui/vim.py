"""Vim mode state machine for the TUI.

Tracks Normal/Insert/Command mode, buffers multi-key sequences,
and translates key events into semantic action strings.
"""

from enum import Enum


class VimMode(Enum):
    NORMAL = "NORMAL"
    INSERT = "INSERT"
    COMMAND = "COMMAND"


# Single-key actions in normal mode
_NORMAL_ACTIONS: dict[str, str] = {
    "j": "cursor_down",
    "k": "cursor_up",
    "G": "jump_bottom",
    "t": "cycle_todo",
    "enter": "focus_detail",
    "n": "next_result",
    "N": "prev_result",
    "question_mark": "help",
    "ctrl+d": "half_page_down",
    "ctrl+u": "half_page_up",
}

# Keys that enter insert mode
_INSERT_TRIGGERS: dict[str, str] = {
    "i": "enter_insert",
    "e": "edit",
    "a": "add",
}

# Two-key sequences starting with 'g'
_G_SEQUENCES: dict[str, str] = {
    "g": "jump_top",
    "l": "graph",
    "f": "follow_link",
}


class VimState:
    """Vim keybinding state machine."""

    def __init__(self) -> None:
        self.mode = VimMode.NORMAL
        self._pending: str | None = None
        self.command_buffer: str = ""
        self.last_command: str = ""

    def handle_key(self, key: str) -> str | None:
        """Process a key event and return an action string, or None.

        Args:
            key: Key name as a string (e.g. "j", "escape", "ctrl+d", "colon").

        Returns:
            Action string if the key triggers an action, None otherwise.
        """
        if self.mode == VimMode.INSERT:
            return self._handle_insert(key)
        if self.mode == VimMode.COMMAND:
            return self._handle_command(key)
        return self._handle_normal(key)

    def _handle_normal(self, key: str) -> str | None:
        # Check pending multi-key sequences
        if self._pending == "g":
            self._pending = None
            if key in _G_SEQUENCES:
                return _G_SEQUENCES[key]
            # Fallthrough: process key as if no pending
            return self._process_normal_key(key)

        if self._pending == "d":
            self._pending = None
            if key == "d":
                return "delete"
            return self._process_normal_key(key)

        return self._process_normal_key(key)

    def _process_normal_key(self, key: str) -> str | None:
        # Multi-key sequence starters
        if key == "g":
            self._pending = "g"
            return None
        if key == "d":
            self._pending = "d"
            return None

        # Mode transitions
        if key in _INSERT_TRIGGERS:
            self.mode = VimMode.INSERT
            return _INSERT_TRIGGERS[key]
        if key == "colon":
            self.mode = VimMode.COMMAND
            self.command_buffer = ""
            return "enter_command"
        if key == "slash":
            return "search"

        return _NORMAL_ACTIONS.get(key)

    def _handle_insert(self, key: str) -> str | None:
        if key == "escape":
            self.mode = VimMode.NORMAL
            return "exit_insert"
        return None  # passthrough to widget

    def _handle_command(self, key: str) -> str | None:
        if key == "escape":
            self.mode = VimMode.NORMAL
            self.command_buffer = ""
            return "exit_command"
        if key == "enter":
            self.last_command = self.command_buffer
            self.command_buffer = ""
            self.mode = VimMode.NORMAL
            return "command_exec"
        # Accumulate command input
        if len(key) == 1:
            self.command_buffer += key
        return None
