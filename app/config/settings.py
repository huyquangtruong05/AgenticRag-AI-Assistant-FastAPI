# Copyright 2024
# Directory: yt-agentic-rag/app/config/settings.py

"""
Application Settings - Environment Variable Management.

Loads and validates all configuration from environment variables:
- Supabase credentials for vector database
- OpenAI/Anthropic API keys for LLM
- Per-user Google OAuth credentials for calendar/email tools
- Application settings (log level, environment, etc.)

Uses Pydantic Settings for automatic .env file loading and validation.
"""

from typing import Literal
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    
    Required environment variables:
    - SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY
    - GROQ_API_KEY when AI_PROVIDER=groq
    
    Optional environment variables:
    - ANTHROPIC_API_KEY (for Claude support)
    - Google OAuth client configuration for per-user tools
    """
    
    # =========================================================================
    # Supabase Configuration
    # =========================================================================
    supabase_url: str = Field(..., env="SUPABASE_URL")
    supabase_anon_key: str = Field(..., env="SUPABASE_ANON_KEY")
    supabase_service_role_key: str = Field(..., env="SUPABASE_SERVICE_ROLE_KEY")
    
    # =========================================================================
    # AI Provider Configuration
    # =========================================================================
    ai_provider: Literal["openai", "anthropic", "groq"] = Field(
        default="groq", 
        env="AI_PROVIDER"
    )
    
    # OpenAI Configuration
    openai_api_key: str = Field(default="", env="OPENAI_API_KEY")
    openai_embed_model: str = Field(
        default="text-embedding-3-small",
        env="OPENAI_EMBED_MODEL",
        description="Legacy setting; local embeddings use multilingual E5.",
    )
    openai_chat_model: str = Field(
        default="gpt-4o", 
        env="OPENAI_CHAT_MODEL"
    )
    
    # Anthropic Configuration (optional)
    anthropic_api_key: str = Field(default="", env="ANTHROPIC_API_KEY")
    anthropic_chat_model: str = Field(
        default="claude-3-5-sonnet-20240620", 
        env="ANTHROPIC_CHAT_MODEL"
    )

    # Groq Configuration
    groq_api_key: str = Field(
        default="",
        env="GROQ_API_KEY"
    )

    groq_chat_model: str = Field(
        default="openai/gpt-oss-120b",
        env="GROQ_CHAT_MODEL"
    )
    
    # =========================================================================
    # Google API Configuration (for Agentic Tools)
    # =========================================================================
    # Calendar ID to create events on (use 'primary' for main calendar)
    google_calendar_id: str = Field(
        default="primary",
        env="GOOGLE_CALENDAR_ID"
    )
    google_oauth_client_id: str = Field(default="", env="GOOGLE_OAUTH_CLIENT_ID")
    google_oauth_client_secret: str = Field(
        default="", env="GOOGLE_OAUTH_CLIENT_SECRET"
    )
    google_oauth_redirect_uri: str = Field(
        default="", env="GOOGLE_OAUTH_REDIRECT_URI"
    )
    integration_encryption_key: str = Field(
        default="", env="INTEGRATION_ENCRYPTION_KEY"
    )
    google_calendar_email: str = Field(
        default="",
        env="GOOGLE_CALENDAR_EMAIL",
        description="Legacy setting; per-user Google tools do not use this value.",
    )
    google_service_account_path: str = Field(
        default="",
        env="GOOGLE_SERVICE_ACCOUNT_PATH",
        description="Legacy setting; per-user Google tools do not use this file.",
    )
    
    # =========================================================================
    # Application Configuration
    # =========================================================================
    environment: str = Field(default="development", env="ENVIRONMENT")
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    
    # =========================================================================
    # RAG Configuration
    # =========================================================================
    default_top_k: int = Field(default=6)
    chunk_size: int = Field(default=400)  # Approximate tokens per chunk
    chunk_overlap: int = Field(default=60)  # 15% overlap between chunks
    temperature: float = Field(default=0.1)  # LLM temperature
    embedding_model_path: str = Field(
        default="models/multilingual-e5-small",
        env="EMBEDDING_MODEL_PATH",
    )
    embedding_dimensions: int = Field(default=384)
    
    # =========================================================================
    # Agent Configuration
    # =========================================================================
    # Maximum iterations for the agent loop to prevent infinite loops
    max_agent_iterations: int = Field(default=5)
    max_tool_executions_per_minute: int = Field(default=10, ge=1, le=100)
    
    class Config:
        """Pydantic configuration."""
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """
    Get application settings instance.
    
    Returns:
        Settings instance with all configuration values
    """
    return settings
