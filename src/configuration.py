import os
from pydantic import BaseModel, Field
from typing import Any, Optional
from langchain_core.runnables import RunnableConfig
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
from dotenv import load_dotenv
load_dotenv()

"""Configuration settings for the application."""
class Settings(BaseSettings):
    """Application settings."""
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)

    # LLM Configuration
    api_keys: list[str] = []
    api_key_index: int = 0
    model_name: str = "openai/gpt-oss-120b"
    base_url: str = "https://integrate.api.nvidia.com/v1"
    reasoning_effort: str = "high"

    # Embedding Model Configuration
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_model_device: str = "cpu"
    embedding_model_cache_folder: str = "./models"

    # Database Configuration
    db_host: str = "localhost"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = "root"
    db_name: str = "tcs_forecast"

    # Application Settings
    documents_dir: str = "documents"
    chroma_db_path: str = "chroma_financial_db"

    # Chroma Collection Names
    annual_collection_name: str = "annual_reports"
    quarterly_collection_name: str = "quarterly_reports"
    conference_meet_ppt_collection_name: str = "conference_meet_ppt"
    conference_meet_transcript_collection_name: str = "conference_meet_transcript"

    langfuse_tracing_enabled: bool = False
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_endpoint: str = "https://cloud.langfuse.com"


settings = Settings()

"""Configuration class for the financial forecasting agent workflow"""
class Configuration(BaseModel):
    """The configuration for the agent workflow"""

    number_of_initial_queries: int = Field(
        default=6,
        metadata={"description": "The number of initial search queries to generate."},
    )

    max_research_loops: int = Field(
        default=1,
        metadata={"description": "The maximum number of research loops to perform."},
    )

    @classmethod
    def from_runnable_config(
        cls, config: Optional[RunnableConfig] = None
    ) -> "Configuration":
        """Create a Configuration instance from a RunnableConfig."""
        configurable = (
            config["configurable"] if config and "configurable" in config else {}
        )

        # Get raw values from environment or config
        raw_values: dict[str, Any] = {
            name: os.environ.get(name.upper(), configurable.get(name))
            for name in cls.model_fields.keys()
        }

        # Filter out None values
        values = {k: v for k, v in raw_values.items() if v is not None}

        return cls(**values)
