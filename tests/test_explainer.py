from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from jasus_pulse.ai.claude_explainer import ClaudeExplainer
from jasus_pulse.ai.template_explainer import TemplateExplainer
from jasus_pulse.models import AnomalyResult, MetricDeviation


def _make_anomaly() -> AnomalyResult:
    return AnomalyResult(
        pipeline_name="test_pipe",
        stage="full",
        composite_score=0.82,
        severity="CRITICAL",
        top_contributors=[
            MetricDeviation(
                metric_name="row_count",
                current_value=500.0,
                baseline_mean=1000.0,
                baseline_std=50.0,
                deviation_pct=-50.0,
                z_score=-10.0,
                direction="below",
            )
        ],
    )


def test_template_explainer_basic():
    anomaly = _make_anomaly()
    explainer = TemplateExplainer()
    exp = explainer.explain(anomaly)
    assert exp.source == "template"
    assert "row_count" in exp.summary or "row_count" in exp.primary_issue
    assert exp.confidence == 0.5


def test_template_explainer_no_contributors():
    anomaly = AnomalyResult(
        pipeline_name="p", stage="s", composite_score=0.6, severity="WARNING"
    )
    explainer = TemplateExplainer()
    exp = explainer.explain(anomaly)
    assert exp.summary
    assert exp.source == "template"


def test_claude_explainer_valid_response(mock_claude_response):
    # mock_claude_response patches Anthropic; mock returns numbers (500, 50, 1000) present in input
    anomaly = _make_anomaly()
    explainer = ClaudeExplainer(api_key="fake-key", model="claude-sonnet-4-6")
    exp = explainer.explain(anomaly)
    assert exp.source == "claude"
    assert exp.primary_issue == "row_count"
    assert abs(exp.confidence - 0.85) < 1e-6


def test_validation_rejects_hallucinated_numbers():
    """When response contains numbers not in input, should fall back to template."""
    anomaly = _make_anomaly()

    hallucinated_content = MagicMock()
    # Use a number (99999) that's not in the input data (500, 1000, 50, etc.)
    hallucinated_content.text = json.dumps({
        "summary": "Row count is 99999 which is anomalous.",
        "primary_issue": "row_count",
        "suggested_action": "Check source.",
        "confidence": 0.9,
    })
    second_hallucinated = MagicMock()
    second_hallucinated.text = json.dumps({
        "summary": "Row count is 88888 which is wrong.",
        "primary_issue": "row_count",
        "suggested_action": "Check source.",
        "confidence": 0.9,
    })

    fake_response_1 = MagicMock()
    fake_response_1.content = [hallucinated_content]
    fake_response_2 = MagicMock()
    fake_response_2.content = [second_hallucinated]

    mock_client = MagicMock()
    mock_client.messages.create.side_effect = [fake_response_1, fake_response_2]

    with patch("jasus_pulse.ai.claude_explainer.Anthropic", return_value=mock_client):
        explainer = ClaudeExplainer(api_key="fake-key")
        exp = explainer.explain(anomaly)

    # After two failures, must fall back to template
    assert exp.source == "template"


def test_fallback_on_api_error():
    """API exception → RuntimeError propagates (caller handles fallback at orchestrator level)."""
    anomaly = _make_anomaly()
    mock_client = MagicMock()
    mock_client.messages.create.side_effect = Exception("connection error")

    with patch("jasus_pulse.ai.claude_explainer.Anthropic", return_value=mock_client):
        explainer = ClaudeExplainer(api_key="fake-key")
        with pytest.raises(Exception, match="connection error"):
            explainer.explain(anomaly)
