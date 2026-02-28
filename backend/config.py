from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    # Pydantic v2 settings configuration
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"  # Ignore unexpected env vars like GROQ_API_KEY
    )
    # MongoDB Configuration
    mongodb_url: str = "mongodb://localhost:27017"
    database_name: str = "simbli_content_creation"
    
    # SQL Configuration (for MySQL via XAMPP)
    use_sql: bool = False
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = ""
    mysql_db: str = "simbli_content_creation"
    
    # Async SQLAlchemy DSN (mysql+asyncmy)
    @property
    def sqlalchemy_async_url(self) -> str:
        password = self.mysql_password or ""
        return (
            f"mysql+asyncmy://{self.mysql_user}:{password}@{self.mysql_host}:{self.mysql_port}/"
            f"{self.mysql_db}"
        )
    
    # Sync SQLAlchemy DSN (optional, for utilities/migrations)
    @property
    def sqlalchemy_sync_url(self) -> str:
        password = self.mysql_password or ""
        return (
            f"mysql+pymysql://{self.mysql_user}:{password}@{self.mysql_host}:{self.mysql_port}/"
            f"{self.mysql_db}"
        )
    
    # JWT Configuration
    secret_key: str = "a_default_secret_key_for_development_only"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    # When true, if signature verification fails, decode token without verifying signature (dev only)
    allow_unverified_jwt: bool = True
    
    # Google OAuth Configuration
    google_client_id: Optional[str] = None
    google_client_secret: Optional[str] = None
    
    # LinkedIn OAuth Configuration
    linkedin_client_id: Optional[str] = None
    linkedin_client_secret: Optional[str] = None
    linkedin_redirect_uri: str = "http://localhost:8000/auth/linkedin/callback"
    
    # X (Twitter) OAuth Configuration
    x_client_id: Optional[str] = None
    x_client_secret: Optional[str] = None
    x_redirect_uri: str = "http://localhost:8000/auth/x/callback"
    
    # Facebook OAuth Configuration
    facebook_client_id: Optional[str] = None
    facebook_client_secret: Optional[str] = None
    facebook_redirect_uri: str = "http://localhost:8000/auth/facebook/callback"
    
    # OpenAI API Configuration (REQUIRED for AI content generation)
    openai_api_key: Optional[str] = None
    
    # Gemini API Configuration (REQUIRED for image analysis)
    gemini_api_key: Optional[str] = None
    
    # Stability AI Configuration (OPTIONAL for high-quality image generation)
    stability_api_key: Optional[str] = None
    
    # GNews API Configuration (for real-time news fetching)
    gnews_api_key: Optional[str] = None
    gnews_base_url: str = "https://gnews.io/api/v4"
    
    # Frontend URL for CORS
    frontend_url: str = "http://localhost:5173"
    
    

settings = Settings()
