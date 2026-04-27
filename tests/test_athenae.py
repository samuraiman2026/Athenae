"""
Athenae test suite — covers all pure-logic functions without making API calls.

Run: pytest tests/ -v
"""
import json
import pytest
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from agents import _trim_context, _build_handoff, _invoke_with_retry, _extract_file_tree, _is_resume_passthrough
from state import AthenaeState, Stage, MAX_QA_ATTEMPTS
from codex_handler import CodexHandler


# ─── helpers ──────────────────────────────────────────────────────────────────

def _msgs(n):
    return [HumanMessage(content=f"msg {i}") for i in range(n)]


class MockLLM:
    """LLM stub that fails `fail_times` before succeeding."""
    def __init__(self, fail_times=0, error_msg="429 rate limit exceeded"):
        self.call_count = 0
        self.fail_times = fail_times
        self.error_msg  = error_msg

    def invoke(self, messages):
        self.call_count += 1
        if self.call_count <= self.fail_times:
            raise Exception(self.error_msg)
        return "ok"


# ─── context trimming ─────────────────────────────────────────────────────────

class TestTrimContext:
    def test_empty_list_unchanged(self):
        assert _trim_context([]) == []

    def test_short_list_unchanged(self):
        msgs = _msgs(3)
        assert _trim_context(msgs, keep_last=4) == msgs

    def test_exactly_at_boundary_unchanged(self):
        # 1 (first) + 4 (last) = 5 messages — should not trim
        msgs = _msgs(5)
        assert _trim_context(msgs, keep_last=4) == msgs

    def test_over_boundary_is_trimmed(self):
        msgs = _msgs(10)
        result = _trim_context(msgs, keep_last=4)
        assert len(result) == 5          # 1 first + 4 last

    def test_always_preserves_first_message(self):
        msgs = _msgs(20)
        result = _trim_context(msgs, keep_last=4)
        assert result[0] == msgs[0]

    def test_always_preserves_last_n(self):
        msgs = _msgs(20)
        result = _trim_context(msgs, keep_last=4)
        assert result[-4:] == msgs[-4:]

    def test_middle_messages_are_dropped(self):
        msgs = _msgs(10)
        result = _trim_context(msgs, keep_last=4)
        # msg 1 through msg 5 should not appear
        dropped = set(m.content for m in msgs[1:6])
        present = set(m.content for m in result)
        assert not dropped & present


# ─── file tree extraction ─────────────────────────────────────────────────────

class TestExtractFileTree:
    _DIR_CTX = (
        "=== EXISTING CODEBASE: myapp/ ===\n"
        "\n─── src/main.py ───\nprint('hello')\n"
        "\n─── src/utils.py ───\ndef helper(): pass\n"
        "\n=== END CODEBASE (2 files) ==="
    )
    _FILE_CTX = "=== FILE: auth.py ===\n\ncontent here\n\n=== END: auth.py ==="

    def test_empty_returns_empty(self):
        assert _extract_file_tree("") == ""

    def test_extracts_dir_paths(self):
        result = _extract_file_tree(self._DIR_CTX)
        assert "src/main.py" in result
        assert "src/utils.py" in result

    def test_extracts_single_file(self):
        result = _extract_file_tree(self._FILE_CTX)
        assert "auth.py" in result

    def test_no_code_content_in_tree(self):
        result = _extract_file_tree(self._DIR_CTX)
        assert "print('hello')" not in result
        assert "def helper" not in result

    def test_fallback_for_unknown_format(self):
        result = _extract_file_tree("some random context string")
        assert len(result) <= 300


# ─── structured handoff ───────────────────────────────────────────────────────

class TestBuildHandoff:
    def test_empty_state_returns_none(self):
        assert _build_handoff(AthenaeState()) is None

    def test_returns_system_message(self):
        state = AthenaeState(stage_results={"Research": "Looks feasible."})
        assert isinstance(_build_handoff(state), SystemMessage)

    def test_maps_stage_to_agent_name(self):
        cases = {
            "Research": "HERACLITUS",
            "Scope":    "EUCLID",
            "Plan":     "PLATO",
            "Build":    "PYTHAGORAS",
            "QA":       "DIOGENES",
        }
        for stage, agent in cases.items():
            state = AthenaeState(stage_results={stage: "some output"})
            assert agent in _build_handoff(state).content

    def test_includes_stage_name(self):
        state = AthenaeState(stage_results={"Scope": "Three modules."})
        assert "Scope" in _build_handoff(state).content

    def test_includes_output_content(self):
        state = AthenaeState(stage_results={"Research": "Use PostgreSQL."})
        assert "Use PostgreSQL." in _build_handoff(state).content

    def test_truncates_long_output(self):
        state = AthenaeState(stage_results={"Research": "x" * 2000})
        content = _build_handoff(state).content
        # 1500-char cap + "...\n(truncated)"
        assert "x" * 1501 not in content
        assert "(truncated)" in content

    def test_build_stage_never_truncated(self):
        long_code = "print('hello world')\n" * 500  # ~10,000 chars
        state = AthenaeState(stage_results={"Build": long_code})
        content = _build_handoff(state).content
        assert long_code in content
        assert "(truncated)" not in content

    def test_multiple_stages_all_present(self):
        state = AthenaeState(stage_results={
            "Research": "Research done.",
            "Scope":    "Scope done.",
            "Plan":     "Plan done.",
        })
        content = _build_handoff(state).content
        assert "ARISTOTLE" in content
        assert "EUCLID"    in content
        assert "PLATO"     in content


# ─── retry logic ──────────────────────────────────────────────────────────────

class TestInvokeWithRetry:
    def test_succeeds_first_try(self):
        llm = MockLLM(fail_times=0)
        assert _invoke_with_retry(llm, []) == "ok"
        assert llm.call_count == 1

    def test_retries_on_rate_limit(self, monkeypatch):
        monkeypatch.setattr("agents.time.sleep", lambda _: None)
        llm = MockLLM(fail_times=2, error_msg="429 rate limit exceeded")
        assert _invoke_with_retry(llm, [], max_attempts=3) == "ok"
        assert llm.call_count == 3

    def test_retries_on_quota_error(self, monkeypatch):
        monkeypatch.setattr("agents.time.sleep", lambda _: None)
        llm = MockLLM(fail_times=1, error_msg="resource exhausted quota")
        assert _invoke_with_retry(llm, [], max_attempts=3) == "ok"
        assert llm.call_count == 2

    def test_retries_on_timeout(self, monkeypatch):
        monkeypatch.setattr("agents.time.sleep", lambda _: None)
        llm = MockLLM(fail_times=1, error_msg="timeout reading from server")
        assert _invoke_with_retry(llm, [], max_attempts=3) == "ok"

    def test_raises_after_max_attempts(self, monkeypatch):
        monkeypatch.setattr("agents.time.sleep", lambda _: None)
        llm = MockLLM(fail_times=99, error_msg="quota exceeded")
        with pytest.raises(Exception, match="quota exceeded"):
            _invoke_with_retry(llm, [], max_attempts=3)
        assert llm.call_count == 3

    def test_no_retry_on_non_retryable_error(self):
        llm = MockLLM(fail_times=1, error_msg="AttributeError: unexpected keyword")
        with pytest.raises(Exception):
            _invoke_with_retry(llm, [], max_attempts=3)
        assert llm.call_count == 1   # bails immediately, no retry


# ─── transition gate ──────────────────────────────────────────────────────────

class TestTransitionGate:
    @pytest.fixture(autouse=True)
    def _import(self):
        from graph import transition_gate
        from langgraph.graph import END
        self.gate = transition_gate
        self.END  = END

    def _s(self, stage, approved=False, pivot=False, qa=0):
        return AthenaeState(current_stage=stage, is_approved=approved,
                            pivot_requested=pivot, qa_attempts=qa)

    def test_pivot_flag_overrides_all_stages(self):
        for stage in [Stage.COMPLEXITY, Stage.RESEARCH, Stage.SCOPE, Stage.BUILD, Stage.RETRO]:
            assert self.gate(self._s(stage, pivot=True)) == "Agora"

    def test_sequential_pipeline_routing(self):
        expected = [
            (Stage.COMPLEXITY, "Research"),
            (Stage.RESEARCH, "Scope"),
            (Stage.SCOPE,    "Plan"),
            (Stage.PLAN,     "Build"),
            (Stage.BUILD,    "QA"),
            (Stage.RETRO,    self.END),
        ]
        for stage, dest in expected:
            assert self.gate(self._s(stage)) == dest, f"Failed at {stage}"

    def test_qa_fail_sends_back_to_build(self):
        assert self.gate(self._s(Stage.QA, approved=False, qa=1)) == "Build"
        assert self.gate(self._s(Stage.QA, approved=False, qa=2)) == "Build"

    def test_qa_approved_advances_to_retro(self):
        assert self.gate(self._s(Stage.QA, approved=True, qa=1)) == "Retro"

    def test_qa_max_attempts_forces_retro_even_without_approval(self):
        assert self.gate(self._s(Stage.QA, approved=False, qa=MAX_QA_ATTEMPTS)) == "Retro"

    def test_agora_routes_to_build(self):
        assert self.gate(self._s(Stage.AGORA)) == "Build"


# ─── codex handler ────────────────────────────────────────────────────────────

class TestCodexHandler:
    @pytest.fixture
    def codex(self, tmp_path):
        return CodexHandler(session_id="test-session", log_dir=str(tmp_path))

    def test_commit_returns_hash(self, codex):
        h = codex.commit("Research", {"output": "hello"})
        assert isinstance(h, str) and len(h) == 64

    def test_commit_and_retrieve(self, codex):
        h = codex.commit("Research", {"output": "hello"})
        logs = codex.get_logs()
        assert len(logs) == 1
        assert logs[0]["hash"] == h
        assert logs[0]["content"]["data"]["output"] == "hello"

    def test_multiple_commits_ordered(self, codex):
        codex.commit("Research", {"output": "r"})
        codex.commit("Scope",    {"output": "s"})
        logs = codex.get_logs()
        assert len(logs) == 2
        assert logs[0]["content"]["stage"] == "Research"
        assert logs[1]["content"]["stage"] == "Scope"

    def test_rollback_finds_correct_entry(self, codex):
        h = codex.commit("Plan", {"output": "the plan", "is_approved": False})
        result = codex.rollback(h)
        assert result["output"] == "the plan"

    def test_rollback_missing_hash_returns_none(self, codex):
        assert codex.rollback("deadbeef" * 8) is None

    def test_get_logs_empty_file(self, codex):
        assert codex.get_logs() == []

    def test_session_meta_saved_correctly(self, codex):
        codex.save_session_meta(task="build a todo app")
        meta = json.load(open(codex.meta_file))
        assert meta["task"] == "build a todo app"
        assert meta["session_id"] == "test-session"
        assert meta["completed"] is False
        assert meta["completed_at"] is None

    def test_complete_session_marks_done(self, codex):
        codex.save_session_meta(task="build something")
        codex.commit("Research", {"output": "done"})
        codex.complete_session()
        meta = json.load(open(codex.meta_file))
        assert meta["completed"] is True
        assert meta["completed_at"] is not None
        assert meta["stage_count"] == 1

    def test_complete_session_without_meta_is_safe(self, codex):
        # Should not raise even if save_session_meta was never called
        codex.complete_session()

    def test_list_sessions_returns_all(self, tmp_path):
        for sid, task in [("s1", "task one"), ("s2", "task two")]:
            ch = CodexHandler(session_id=sid, log_dir=str(tmp_path))
            ch.save_session_meta(task=task)
        sessions = CodexHandler.list_sessions(log_dir=str(tmp_path))
        assert len(sessions) == 2
        assert {s["task"] for s in sessions} == {"task one", "task two"}

    def test_list_sessions_newest_first(self, tmp_path):
        import time
        ch1 = CodexHandler(session_id="older", log_dir=str(tmp_path))
        ch1.save_session_meta(task="older task")
        time.sleep(0.01)
        ch2 = CodexHandler(session_id="newer", log_dir=str(tmp_path))
        ch2.save_session_meta(task="newer task")
        sessions = CodexHandler.list_sessions(log_dir=str(tmp_path))
        assert sessions[0]["task"] == "newer task"

    def test_list_sessions_empty_dir(self, tmp_path):
        assert CodexHandler.list_sessions(log_dir=str(tmp_path)) == []

    def test_list_sessions_ignores_dirs_without_meta(self, tmp_path):
        # A session dir that has a codex but no session.json
        (tmp_path / "orphan").mkdir()
        (tmp_path / "orphan" / "codex.jsonl").write_text("")
        assert CodexHandler.list_sessions(log_dir=str(tmp_path)) == []

    def test_load_for_resume_returns_stage_results(self, tmp_path):
        ch = CodexHandler(session_id="r1", log_dir=str(tmp_path))
        ch.save_session_meta(task="build a thing")
        ch.commit("Complexity", {"output": "Complexity Assessment: COMPLEX\nReasoning: deep", "agent": "PLATO",    "is_approved": False, "qa_attempts": 0, "current_stage": "Complexity"})
        ch.commit("Research",   {"output": "Research findings",                                "agent": "ARISTOTLE","is_approved": False, "qa_attempts": 0, "current_stage": "Research"})
        result = CodexHandler.load_for_resume("r1", log_dir=str(tmp_path))
        assert result is not None
        assert result["stage_results"]["Complexity"] == "Complexity Assessment: COMPLEX\nReasoning: deep"
        assert result["stage_results"]["Research"]   == "Research findings"
        assert result["stage_results"]["complexity_score"] is True
        assert result["task"] == "build a thing"
        assert len(result["hashed_logs"]) == 2

    def test_load_for_resume_complexity_score_simple(self, tmp_path):
        ch = CodexHandler(session_id="r2", log_dir=str(tmp_path))
        ch.save_session_meta(task="write docs")
        ch.commit("Complexity", {"output": "Complexity Assessment: SIMPLE\nReasoning: just docs", "agent": "PLATO", "is_approved": False, "qa_attempts": 0, "current_stage": "Complexity"})
        result = CodexHandler.load_for_resume("r2", log_dir=str(tmp_path))
        assert result["stage_results"]["complexity_score"] is False

    def test_load_for_resume_nonexistent_returns_none(self, tmp_path):
        assert CodexHandler.load_for_resume("no-such-session", log_dir=str(tmp_path)) is None


# ─── resume pass-through logic ────────────────────────────────────────────────

class TestResumePassthrough:
    def _state(self, start_stage=None, stage_results=None):
        return AthenaeState(start_stage=start_stage, stage_results=stage_results or {})

    def test_no_passthrough_without_start_stage(self):
        s = self._state()
        assert _is_resume_passthrough(s, Stage.COMPLEXITY) is False
        assert _is_resume_passthrough(s, Stage.BUILD)      is False

    def test_stages_before_start_are_passthrough(self):
        s = self._state(start_stage="Build")
        assert _is_resume_passthrough(s, Stage.COMPLEXITY) is True
        assert _is_resume_passthrough(s, Stage.RESEARCH)   is True
        assert _is_resume_passthrough(s, Stage.SCOPE)      is True
        assert _is_resume_passthrough(s, Stage.PLAN)       is True

    def test_start_stage_itself_is_not_passthrough(self):
        s = self._state(start_stage="Build")
        assert _is_resume_passthrough(s, Stage.BUILD) is False

    def test_stages_after_start_are_not_passthrough(self):
        s = self._state(start_stage="Build")
        assert _is_resume_passthrough(s, Stage.QA)   is False
        assert _is_resume_passthrough(s, Stage.RETRO) is False

    def test_unknown_stage_value_returns_false(self):
        s = self._state(start_stage="Build")
        # AGORA is not in _STAGE_ORDER — should not raise, should return False
        assert _is_resume_passthrough(s, Stage.AGORA) is False
