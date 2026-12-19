"""
AI生成機能のテスト（モック使用）
"""
import pytest
from unittest.mock import AsyncMock, patch


class TestAIGeneration:
    """AI生成機能のテスト"""

    @pytest.mark.asyncio
    async def test_ai_generation_adds_original_photo_tag(self, client, sample_profile):
        """オリジナル写真フラグで#オリジナル写真が自動付与される"""

        # モックAIレスポンス
        mock_response = "テスト紹介文\n\n詳細な説明です。\n\n#テスト #商品"

        with patch("backend.api.items._call_openai", new_callable=AsyncMock) as mock_ai:
            mock_ai.return_value = mock_response

            # AI生成リクエスト
            response = client.post("/api/items/generate-description", json={
                "item": {
                    "name": "テスト商品",
                    "category": "家電",
                    "is_original_photo": True  # オリジナル写真ON
                },
                "profile": {
                    "ai_enabled": True,
                    "ai_provider_openai_key": "test_key",
                    "ai_provider_openai_model": "gpt-4",
                    "tone_manner": "親しみやすい"
                },
                "provider": "openai"
            })

            assert response.status_code == 200
            result = response.json()

            # #オリジナル写真が自動付与されている
            assert "#オリジナル写真" in result["description"]
            assert result["provider"] == "openai"
            assert result["model"] == "gpt-4"

    @pytest.mark.asyncio
    async def test_ai_generation_without_original_photo(self, client, sample_profile):
        """オリジナル写真フラグがOFFの場合はタグが付与されない"""

        mock_response = "テスト紹介文\n\n詳細な説明です。\n\n#テスト #商品"

        with patch("backend.api.items._call_openai", new_callable=AsyncMock) as mock_ai:
            mock_ai.return_value = mock_response

            response = client.post("/api/items/generate-description", json={
                "item": {
                    "name": "テスト商品",
                    "is_original_photo": False  # オリジナル写真OFF
                },
                "profile": {
                    "ai_enabled": True,
                    "ai_provider_openai_key": "test_key",
                    "ai_provider_openai_model": "gpt-4",
                    "tone_manner": "親しみやすい"
                },
                "provider": "openai"
            })

            result = response.json()

            # #オリジナル写真は付与されていない
            assert "#オリジナル写真" not in result["description"]

    def test_ai_disabled_returns_error(self, client, sample_profile):
        """AI連携が無効の場合はエラー"""
        response = client.post("/api/items/generate-description", json={
            "item": {"name": "テスト商品"},
            "profile": {
                "ai_enabled": False  # AI無効
            },
            "provider": "openai"
        })

        assert response.status_code == 400
        assert "not enabled" in response.json()["detail"].lower()

    def test_missing_api_key_returns_error(self, client, sample_profile):
        """APIキーがない場合はエラー"""
        response = client.post("/api/items/generate-description", json={
            "item": {"name": "テスト商品"},
            "profile": {
                "ai_enabled": True,
                "ai_provider_openai_key": None,  # APIキーなし
                "ai_provider_openai_model": "gpt-4"
            },
            "provider": "openai"
        })

        assert response.status_code == 400
        assert "not configured" in response.json()["detail"].lower()

    def test_unsupported_provider_returns_error(self, client, sample_profile):
        """サポートされていないプロバイダーはエラー"""
        response = client.post("/api/items/generate-description", json={
            "item": {"name": "テスト商品"},
            "profile": {
                "ai_enabled": True
            },
            "provider": "unknown_provider"
        })

        assert response.status_code == 400
        assert "Unsupported" in response.json()["detail"]

    def test_gemini_missing_config_returns_error(self, client, sample_profile):
        """Gemini設定がない場合はエラー"""
        response = client.post("/api/items/generate-description", json={
            "item": {"name": "テスト商品"},
            "profile": {
                "ai_enabled": True,
                "ai_provider_gemini_key": None,
                "ai_provider_gemini_model": None
            },
            "provider": "gemini"
        })

        assert response.status_code == 400
        assert "Gemini" in response.json()["detail"]

    def test_perplexity_missing_config_returns_error(self, client, sample_profile):
        """Perplexity設定がない場合はエラー"""
        response = client.post("/api/items/generate-description", json={
            "item": {"name": "テスト商品"},
            "profile": {
                "ai_enabled": True,
                "ai_provider_perplexity_key": None,
                "ai_provider_perplexity_model": None
            },
            "provider": "perplexity"
        })

        assert response.status_code == 400
        assert "Perplexity" in response.json()["detail"]

    def test_claude_missing_config_returns_error(self, client, sample_profile):
        """Claude設定がない場合はエラー"""
        response = client.post("/api/items/generate-description", json={
            "item": {"name": "テスト商品"},
            "profile": {
                "ai_enabled": True,
                "ai_provider_claude_key": None,
                "ai_provider_claude_model": None
            },
            "provider": "claude"
        })

        assert response.status_code == 400
        assert "Claude" in response.json()["detail"]


class TestAIProviders:
    """AIプロバイダーのテスト"""

    def test_get_available_providers(self, client):
        """利用可能なプロバイダーを取得できる"""
        response = client.get("/api/ai/available-providers")
        assert response.status_code == 200

        providers = response.json()
        assert "providers" in providers
        assert isinstance(providers["providers"], list)


class TestOpenAIParams:
    """OpenAI呼び出しパラメータのテスト"""

    @staticmethod
    def _mock_client(content="生成された紹介文", finish_reason="stop"):
        from unittest.mock import MagicMock

        choice = MagicMock()
        choice.message.content = content
        choice.finish_reason = finish_reason
        response = MagicMock()
        response.choices = [choice]

        client = MagicMock()
        client.chat.completions.create = AsyncMock(return_value=response)
        return client

    @pytest.mark.asyncio
    async def test_gpt_6_luna_uses_new_params(self):
        """gpt-6-luna では max_completion_tokens と reasoning_effort を使う"""
        from backend.api.items import _call_openai

        client = self._mock_client()
        with patch("openai.AsyncOpenAI", return_value=client):
            result = await _call_openai("key", "gpt-6-luna", "prompt", "親しみやすい")

        assert result == "生成された紹介文"
        kwargs = client.chat.completions.create.call_args.kwargs
        assert kwargs["model"] == "gpt-6-luna"
        assert kwargs["max_completion_tokens"] == 1000
        assert kwargs["reasoning_effort"] == "none"
        assert "max_tokens" not in kwargs
        assert "temperature" not in kwargs

    @pytest.mark.asyncio
    @pytest.mark.parametrize("model", ["gpt-4o-mini", "gpt-4", "gpt-3.5-turbo"])
    async def test_legacy_models_keep_old_params(self, model):
        """旧世代モデルは従来どおり temperature / max_tokens を使う"""
        from backend.api.items import _call_openai

        client = self._mock_client()
        with patch("openai.AsyncOpenAI", return_value=client):
            await _call_openai("key", model, "prompt", "親しみやすい")

        kwargs = client.chat.completions.create.call_args.kwargs
        assert kwargs["temperature"] == 0.7
        assert kwargs["max_tokens"] == 500
        assert "reasoning_effort" not in kwargs

    @pytest.mark.asyncio
    async def test_empty_response_raises(self):
        """空のレスポンスはエラーにする"""
        from backend.api.items import _call_openai

        client = self._mock_client(content=None, finish_reason="length")
        with patch("openai.AsyncOpenAI", return_value=client):
            with pytest.raises(Exception, match="finish_reason=length"):
                await _call_openai("key", "gpt-6-luna", "prompt", "親しみやすい")
