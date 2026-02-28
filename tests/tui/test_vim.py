"""Tests for the vim mode state machine."""

import pytest

from ideaflow.tui.vim import VimMode, VimState


class TestVimState:
    def setup_method(self):
        self.vim = VimState()

    def test_initial_mode_is_normal(self):
        assert self.vim.mode == VimMode.NORMAL

    def test_i_enters_insert_mode(self):
        action = self.vim.handle_key("i")
        assert self.vim.mode == VimMode.INSERT
        assert action == "enter_insert"

    def test_e_enters_insert_mode(self):
        action = self.vim.handle_key("e")
        assert self.vim.mode == VimMode.INSERT
        assert action == "edit"

    def test_escape_from_insert_returns_to_normal(self):
        self.vim.handle_key("i")
        action = self.vim.handle_key("escape")
        assert self.vim.mode == VimMode.NORMAL
        assert action == "exit_insert"

    def test_colon_enters_command_mode(self):
        action = self.vim.handle_key("colon")
        assert self.vim.mode == VimMode.COMMAND
        assert action == "enter_command"

    def test_escape_from_command_returns_to_normal(self):
        self.vim.handle_key("colon")
        action = self.vim.handle_key("escape")
        assert self.vim.mode == VimMode.NORMAL
        assert action == "exit_command"

    def test_j_in_normal_mode(self):
        action = self.vim.handle_key("j")
        assert action == "cursor_down"

    def test_k_in_normal_mode(self):
        action = self.vim.handle_key("k")
        assert action == "cursor_up"

    def test_gg_jumps_to_top(self):
        action = self.vim.handle_key("g")
        assert action is None  # buffered
        action = self.vim.handle_key("g")
        assert action == "jump_top"

    def test_g_timeout_clears_buffer(self):
        action = self.vim.handle_key("g")
        assert action is None
        # A non-g key after g should clear buffer and process normally
        action = self.vim.handle_key("j")
        assert action == "cursor_down"

    def test_G_jumps_to_bottom(self):
        action = self.vim.handle_key("G")
        assert action == "jump_bottom"

    def test_dd_deletes(self):
        action = self.vim.handle_key("d")
        assert action is None
        action = self.vim.handle_key("d")
        assert action == "delete"

    def test_d_then_other_clears_buffer(self):
        self.vim.handle_key("d")
        action = self.vim.handle_key("j")
        assert action == "cursor_down"

    def test_slash_starts_search(self):
        action = self.vim.handle_key("slash")
        assert action == "search"

    def test_a_adds_idea(self):
        action = self.vim.handle_key("a")
        assert self.vim.mode == VimMode.INSERT
        assert action == "add"

    def test_t_cycles_todo(self):
        action = self.vim.handle_key("t")
        assert action == "cycle_todo"

    def test_enter_focuses_detail(self):
        action = self.vim.handle_key("enter")
        assert action == "focus_detail"

    def test_gl_shows_graph(self):
        action = self.vim.handle_key("g")
        assert action is None
        action = self.vim.handle_key("l")
        assert action == "graph"

    def test_gf_follows_link(self):
        self.vim.handle_key("g")
        action = self.vim.handle_key("f")
        assert action == "follow_link"

    def test_ctrl_d_half_page_down(self):
        action = self.vim.handle_key("ctrl+d")
        assert action == "half_page_down"

    def test_ctrl_u_half_page_up(self):
        action = self.vim.handle_key("ctrl+u")
        assert action == "half_page_up"

    def test_n_next_search_result(self):
        action = self.vim.handle_key("n")
        assert action == "next_result"

    def test_N_prev_search_result(self):
        action = self.vim.handle_key("N")
        assert action == "prev_result"

    def test_question_mark_shows_help(self):
        action = self.vim.handle_key("question_mark")
        assert action == "help"

    def test_keys_in_insert_mode_are_passthrough(self):
        self.vim.handle_key("i")
        action = self.vim.handle_key("j")
        assert action is None  # passthrough to widget

    def test_command_input_accumulates(self):
        self.vim.handle_key("colon")
        self.vim.handle_key("q")
        assert self.vim.command_buffer == "q"

    def test_command_enter_executes(self):
        self.vim.handle_key("colon")
        self.vim.handle_key("q")
        action = self.vim.handle_key("enter")
        assert action == "command_exec"
        assert self.vim.last_command == "q"
        assert self.vim.mode == VimMode.NORMAL
