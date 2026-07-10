"""LLM factory for creating model instances based on configuration."""

from langchain_core.globals import set_llm_cache
from langchain_core.caches import InMemoryCache
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import AzureChatOpenAI

from config.settings import get_settings

_cache_initialized = False


def init_cache():
    """Initialize the LLM in-memory cache (call once at startup)."""
    global _cache_initialized
    if not _cache_initialized:
        set_llm_cache(InMemoryCache())
        _cache_initialized = True


def get_llm(model_name: str):
    """Return the appropriate LLM instance based on model_name.

    Args:
        model_name: One of "azure", "gemini", or "llama".

    Returns:
        A LangChain chat model instance.

    Raises:
        ValueError: If model_name is not recognized.
    """
    settings = get_settings()

    if model_name == "azure":
        return AzureChatOpenAI(
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            azure_deployment=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            api_key=settings.AZURE_OPENAI_API_KEY,
            temperature=0,
            max_tokens=500,
            max_retries=3,
        )
    elif model_name == "gemini":
        return ChatGoogleGenerativeAI(
            model=settings.GEMINI_MODEL,
            google_api_key=settings.GOOGLE_API_KEY,
            temperature=0,
            max_output_tokens=500,
        )
    elif model_name == "llama":
        try:
            from langchain_ollama import ChatOllama
        except ImportError as exc:
            raise ImportError(
                "Llama model support requires 'langchain-ollama'. "
                "Install with: pip install langchain-ollama"
            ) from exc

        return ChatOllama(
            base_url=settings.OLLAMA_BASE_URL,
            model=settings.OLLAMA_MODEL,
            temperature=0,
            num_predict=500,
        )
    else:
        raise ValueError(
            f"Unknown model_name: '{model_name}'. Must be 'azure', 'gemini', or 'llama'."
        )
