# Test Report

Generated: 15 Dec 2026

## pytest
```
============================= test session starts ==============================
collecting ... collected 14 items

tests/test_chat.py::test_chat_returns_answer_and_metadata PASSED         [  7%]
tests/test_chat.py::test_chat_rejects_blank_message PASSED               [ 14%]
tests/test_chat.py::test_chat_rate_limit_returns_429 PASSED              [ 21%]
tests/test_chat.py::test_chat_timeout_returns_504 PASSED                 [ 28%]
tests/test_chat.py::test_agent_tools_match_brief_sample_data PASSED      [ 35%]
tests/test_chat.py::test_graph_builds_with_expected_nodes PASSED         [ 42%]
tests/test_chat.py::test_session_memory_keeps_earlier_context PASSED     [ 50%]
tests/test_chat.py::test_delete_pauses_for_confirmation_and_executes_only_after_approval PASSED [ 57%]
tests/test_expenses.py::test_create_and_get_expense PASSED               [ 64%]
tests/test_expenses.py::test_invalid_amount_is_rejected PASSED           [ 71%]
tests/test_expenses.py::test_delete_then_missing PASSED                  [ 78%]
tests/test_summary.py::test_november_matches_the_brief PASSED            [ 85%]
tests/test_summary.py::test_budget_warnings PASSED                       [ 92%]
tests/test_summary.py::test_invalid_month_is_rejected PASSED             [100%]

============================== 14 passed in 0.18s ==============================
```

## ruff
```
All checks passed!
```
