from .base_explainer import BaseExplainer
from .claude_explainer import ClaudeExplainer
from .openai_explainer import OpenAIExplainer
from .template_explainer import TemplateExplainer

__all__ = ["BaseExplainer", "ClaudeExplainer", "OpenAIExplainer", "TemplateExplainer"]


def get_explainer(provider: str, config):
    provider = provider.lower()
    if provider == "claude":
        return ClaudeExplainer(model=config.ai_model)
    if provider == "openai":
        return OpenAIExplainer(model=config.ai_model)
    return TemplateExplainer()
