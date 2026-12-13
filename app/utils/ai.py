"""AI service integration for Gemini and OpenAI APIs.

Provides unified interface for AI chat functionality with fallback support.
"""

import asyncio
import logging
import time
from enum import Enum
from typing import Dict, List, Optional, AsyncGenerator, Any, Union
from dataclasses import dataclass
from datetime import datetime

import google.generativeai as genai
from openai import AsyncOpenAI

from app.core.config import settings
from app.core.exceptions import ServiceError, RateLimitError

logger = logging.getLogger(__name__)


class AIProvider(str, Enum):
    """AI provider enumeration."""
    GEMINI = "gemini"
    OPENAI = "openai"
    OPENROUTER = "openrouter"


@dataclass
class AIMessage:
    """AI message data structure."""
    role: str  # 'user', 'assistant', 'system'
    content: str
    timestamp: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class AIResponse:
    """AI response data structure."""
    content: str
    provider: AIProvider
    model: str
    tokens_used: int
    finish_reason: str
    metadata: Optional[Dict[str, Any]] = None


class AIService:
    """Unified AI service for chat functionality."""
    
    def __init__(self):
        """Initialize AI service with API clients."""
        self.gemini_client = None
        self.openai_client = None
        self.openrouter_client = None
        # Provider cooldown after an auth/credential failure. Prevents every
        # request from waiting on a dead key before the working fallback runs.
        self._disabled_until: Dict[AIProvider, float] = {}
        
        # Initialize Gemini
        if settings.GEMINI_API_KEY:
            try:
                genai.configure(api_key=settings.GEMINI_API_KEY)
                # New Gemini keys reject the retired 2.x/1.5 models. Prefer the
                # current free-tier model, then fall back to an older name only
                # when this key actually lists it.
                preferred_models = (
                    "gemini-3.5-flash-lite",
                    "gemini-3.5-flash",
                    "gemini-2.5-flash",
                    "gemini-2.0-flash",
                    "gemini-1.5-flash",
                )
                self.gemini_model = getattr(settings, "GEMINI_MODEL", None) or None
                if not self.gemini_model:
                    try:
                        available = [m.name.split("models/")[-1] for m in genai.list_models()]
                        for candidate in preferred_models:
                            if candidate in available:
                                self.gemini_model = candidate
                                break
                    except Exception as list_err:
                        logger.warning(f"Could not list Gemini models, using default: {list_err}")
                self.gemini_model = self.gemini_model or "gemini-3.5-flash-lite"
                self.gemini_client = genai.GenerativeModel(self.gemini_model)
                logger.info(f"Gemini AI client initialized (model: {self.gemini_model})")
            except Exception as e:
                logger.error(f"Failed to initialize Gemini client: {e}")
        
        # Initialize OpenAI
        if settings.OPENAI_API_KEY:
            try:
                self.openai_client = AsyncOpenAI(
                    api_key=settings.OPENAI_API_KEY,
                    base_url=settings.OPENAI_BASE_URL,
                    timeout=30.0,  # 30s timeout for all AI calls
                    max_retries=2   # Auto-retry on transient errors
                )
                logger.info("OpenAI client initialized")
            except Exception as e:
                logger.error(f"Failed to initialize OpenAI client: {e}")
        
        # Free fallback: OpenRouter serves OpenAI-compatible free models.
        if getattr(settings, "OPENROUTER_API_KEY", None):
            try:
                self.openrouter_client = AsyncOpenAI(
                    api_key=settings.OPENROUTER_API_KEY,
                    base_url=settings.OPENROUTER_BASE_URL,
                    timeout=60.0,
                    max_retries=1,
                    default_headers={
                        "HTTP-Referer": settings.FRONTEND_URL or "https://smartpyq-project.vercel.app",
                        "X-Title": "SmartPYQ",
                    },
                )
                logger.info(f"OpenRouter client initialized (model: {settings.OPENROUTER_MODEL})")
            except Exception as e:
                logger.error(f"Failed to initialize OpenRouter client: {e}")

        if not self.gemini_client and not self.openai_client and not self.openrouter_client:
            logger.warning("No AI providers configured")
    
    async def chat_completion(
        self,
        messages: List[AIMessage],
        provider: Optional[AIProvider] = None,
        stream: bool = False,
        **kwargs
    ) -> Union[AIResponse, AsyncGenerator[str, None]]:
        """Generate chat completion using specified or fallback provider.
        
        Args:
            messages: List of conversation messages
            provider: Preferred AI provider (optional)
            stream: Whether to stream response
            **kwargs: Additional provider-specific parameters
            
        Returns:
            AIResponse or async generator for streaming
            
        Raises:
            ServiceError: If no providers available or all fail
        """
        # Determine provider order
        providers_to_try = []
        if provider:
            providers_to_try.append(provider)
        
        # Add fallback providers
        if AIProvider.GEMINI not in providers_to_try and self.gemini_client:
            providers_to_try.append(AIProvider.GEMINI)
        if AIProvider.OPENAI not in providers_to_try and self.openai_client:
            providers_to_try.append(AIProvider.OPENAI)
        if AIProvider.OPENROUTER not in providers_to_try and self.openrouter_client:
            providers_to_try.append(AIProvider.OPENROUTER)

        # A provider disabled after a credential failure is skipped until its
        # cooldown ends, so a bad key does not slow every request.
        now = time.time()
        providers_to_try = [p for p in providers_to_try if now >= self._disabled_until.get(p, 0)]
        
        if not providers_to_try:
            raise ServiceError("No AI providers available")
        
        last_error = None
        
        if stream:
            # Streaming fallback must iterate INSIDE the try: the generator
            # body (and its first provider call) only runs on iteration, so
            # returning it directly would escape the per-provider try and
            # never attempt the next provider on failure.
            return self._stream_with_fallback(providers_to_try, messages, **kwargs)

        for provider_type in providers_to_try:
            try:
                return await self._complete_chat(messages, provider_type, **kwargs)
            except Exception as e:
                logger.warning(f"Provider {provider_type} failed: {e}")
                self._note_failure(provider_type, e)
                last_error = e
                continue
        
        raise ServiceError(f"All AI providers failed. Last error: {last_error}")
    
    async def _stream_with_fallback(
        self,
        providers_to_try: List[AIProvider],
        messages: List[AIMessage],
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream from the first provider that works, falling back on failure.

        Retry only switches provider when NOTHING has been yielded yet —
        mid-stream failures cannot be retried without duplicating output,
        so they propagate to the caller (which shows a clean error).
        """
        last_error = None
        for provider_type in providers_to_try:
            emitted = False
            try:
                async for chunk in self._stream_completion(messages, provider_type, **kwargs):
                    emitted = True
                    yield chunk
                return
            except Exception as e:
                last_error = e
                if emitted:
                    raise
                logger.warning(f"Provider {provider_type} failed before any output: {e}")
                self._note_failure(provider_type, e)
                continue
        raise ServiceError(f"All AI providers failed. Last error: {last_error}")
    
    async def _complete_chat(
        self,
        messages: List[AIMessage],
        provider: AIProvider,
        **kwargs
    ) -> AIResponse:
        """Complete chat using specific provider."""
        if provider == AIProvider.GEMINI:
            return await self._gemini_completion(messages, **kwargs)
        elif provider == AIProvider.OPENAI:
            return await self._openai_completion(messages, **kwargs)
        elif provider == AIProvider.OPENROUTER:
            return await self._openrouter_completion(messages, **kwargs)
        else:
            raise ServiceError(f"Unsupported provider: {provider}")
    
    async def _stream_completion(
        self,
        messages: List[AIMessage],
        provider: AIProvider,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream chat completion using specific provider."""
        if provider == AIProvider.GEMINI:
            async for chunk in self._gemini_stream(messages, **kwargs):
                yield chunk
        elif provider == AIProvider.OPENAI:
            async for chunk in self._openai_stream(messages, **kwargs):
                yield chunk
        elif provider == AIProvider.OPENROUTER:
            async for chunk in self._openrouter_stream(messages, **kwargs):
                yield chunk
        else:
            raise ServiceError(f"Unsupported provider: {provider}")
    
    async def _gemini_completion(
        self,
        messages: List[AIMessage],
        **kwargs
    ) -> AIResponse:
        """Generate completion using Gemini API."""
        if not self.gemini_client:
            raise ServiceError("Gemini client not initialized")
        
        try:
            # Convert messages to Gemini format
            prompt = self._format_messages_for_gemini(messages)
            
            # Generate response
            response = await asyncio.to_thread(
                self.gemini_client.generate_content,
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=kwargs.get('temperature', 0.7),
                    max_output_tokens=kwargs.get('max_tokens', 1000),
                    top_p=kwargs.get('top_p', 0.8),
                    top_k=kwargs.get('top_k', 10)
                )
            )
            
            return AIResponse(
                content=response.text,
                provider=AIProvider.GEMINI,
                model=self.gemini_model,
                tokens_used=response.usage_metadata.total_token_count if hasattr(response, 'usage_metadata') else 0,
                finish_reason=response.candidates[0].finish_reason.name if response.candidates else "unknown",
                metadata={
                    "safety_ratings": [rating.category.name for rating in response.candidates[0].safety_ratings] if response.candidates else []
                }
            )
            
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            if "quota" in str(e).lower() or "rate" in str(e).lower():
                raise RateLimitError("Gemini API rate limit exceeded")
            raise ServiceError(f"Gemini API error: {e}")
    
    async def _gemini_stream(
        self,
        messages: List[AIMessage],
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream completion using Gemini API."""
        if not self.gemini_client:
            raise ServiceError("Gemini client not initialized")
        
        try:
            prompt = self._format_messages_for_gemini(messages)
            
            response = await asyncio.to_thread(
                self.gemini_client.generate_content,
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=kwargs.get('temperature', 0.7),
                    max_output_tokens=kwargs.get('max_tokens', 1000)
                ),
                stream=True
            )
            
            for chunk in response:
                # chunk.text raises when a chunk carries multiple Parts
                # (e.g. markdown + code fences); drain .parts instead. Skip
                # empty/None parts (thought summaries, tool calls, etc.).
                parts = getattr(chunk, "parts", None) or []
                for part in parts:
                    text = getattr(part, "text", None)
                    if text:
                        yield text
                    
        except Exception as e:
            logger.error(f"Gemini streaming error: {e}")
            if "quota" in str(e).lower() or "rate" in str(e).lower():
                raise RateLimitError("Gemini API rate limit exceeded")
            raise ServiceError(f"Gemini streaming error: {e}")
    
    async def _openai_completion(
        self,
        messages: List[AIMessage],
        **kwargs
    ) -> AIResponse:
        """Generate completion using OpenAI API."""
        if not self.openai_client:
            raise ServiceError("OpenAI client not initialized")
        
        try:
            # Convert messages to OpenAI format
            openai_messages = self._format_messages_for_openai(messages)
            
            response = await self.openai_client.chat.completions.create(
                model=kwargs.get('model', settings.OPENAI_MODEL),
                messages=openai_messages,
                temperature=kwargs.get('temperature', 0.7),
                max_tokens=kwargs.get('max_tokens', 1000),
                top_p=kwargs.get('top_p', 1.0),
                frequency_penalty=kwargs.get('frequency_penalty', 0.0),
                presence_penalty=kwargs.get('presence_penalty', 0.0)
            )
            
            return AIResponse(
                content=response.choices[0].message.content,
                provider=AIProvider.OPENAI,
                model=response.model,
                tokens_used=response.usage.total_tokens,
                finish_reason=response.choices[0].finish_reason,
                metadata={
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens
                }
            )
            
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            if "rate_limit" in str(e).lower() or "quota" in str(e).lower():
                raise RateLimitError("OpenAI API rate limit exceeded")
            raise ServiceError(f"OpenAI API error: {e}")
    
    async def _openai_stream(
        self,
        messages: List[AIMessage],
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream completion using OpenAI API."""
        if not self.openai_client:
            raise ServiceError("OpenAI client not initialized")
        
        try:
            openai_messages = self._format_messages_for_openai(messages)
            
            stream = await self.openai_client.chat.completions.create(
                model=kwargs.get('model', settings.OPENAI_MODEL),
                messages=openai_messages,
                temperature=kwargs.get('temperature', 0.7),
                max_tokens=kwargs.get('max_tokens', 1000),
                stream=True
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            logger.error(f"OpenAI streaming error: {e}")
            if "rate_limit" in str(e).lower() or "quota" in str(e).lower():
                raise RateLimitError("OpenAI API rate limit exceeded")
            raise ServiceError(f"OpenAI streaming error: {e}")
    
    async def _openrouter_completion(self, messages: List[AIMessage], **kwargs) -> AIResponse:
        """Generate a completion using OpenRouter's free model."""
        if not self.openrouter_client:
            raise ServiceError("OpenRouter client not initialized")
        try:
            openai_messages = self._format_messages_for_openai(messages)
            response = await self.openrouter_client.chat.completions.create(
                model=kwargs.get('model', settings.OPENROUTER_MODEL),
                messages=openai_messages,
                temperature=kwargs.get('temperature', 0.7),
                max_tokens=kwargs.get('max_tokens', 1200),
                top_p=kwargs.get('top_p', 1.0),
            )
            content = response.choices[0].message.content
            if not content and response.choices[0].message.reasoning:
                # Reasoning models may put everything in `reasoning` when the
                # output budget is small; the answer is not empty, so use it.
                content = response.choices[0].message.reasoning
            usage = response.usage
            return AIResponse(
                content=content or "",
                provider=AIProvider.OPENROUTER,
                model=response.model,
                tokens_used=(usage.total_tokens if usage else 0),
                finish_reason=response.choices[0].finish_reason,
            )
        except Exception as e:
            logger.error(f"OpenRouter API error: {e}")
            raise ServiceError(f"OpenRouter API error: {e}")

    async def _openrouter_stream(self, messages: List[AIMessage], **kwargs) -> AsyncGenerator[str, None]:
        """Stream a completion using OpenRouter's free model."""
        if not self.openrouter_client:
            raise ServiceError("OpenRouter client not initialized")
        try:
            openai_messages = self._format_messages_for_openai(messages)
            stream = await self.openrouter_client.chat.completions.create(
                model=kwargs.get('model', settings.OPENROUTER_MODEL),
                messages=openai_messages,
                temperature=kwargs.get('temperature', 0.7),
                max_tokens=kwargs.get('max_tokens', 1200),
                stream=True,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                piece = getattr(delta, 'content', None) or getattr(delta, 'reasoning', None)
                if piece:
                    yield piece
        except Exception as e:
            logger.error(f"OpenRouter streaming error: {e}")
            raise ServiceError(f"OpenRouter streaming error: {e}")

    def _format_messages_for_gemini(self, messages: List[AIMessage]) -> str:
        """Format messages for Gemini API."""
        formatted_parts = []
        
        for message in messages:
            if message.role == "system":
                formatted_parts.append(f"System: {message.content}")
            elif message.role == "user":
                formatted_parts.append(f"User: {message.content}")
            elif message.role == "assistant":
                formatted_parts.append(f"Assistant: {message.content}")
        
        return "\n\n".join(formatted_parts)
    
    def _format_messages_for_openai(self, messages: List[AIMessage]) -> List[Dict[str, str]]:
        """Format messages for OpenAI API."""
        return [
            {
                "role": message.role,
                "content": message.content
            }
            for message in messages
        ]
    
    def _note_failure(self, provider: AIProvider, error: Exception) -> None:
        """Disable a provider for 10 minutes after a credential failure."""
        text = str(error).lower()
        auth_markers = (
            "401", "403", "invalid api key", "api key not valid",
            "unauthorized", "permission denied", "invalid_api_key",
        )
        if any(marker in text for marker in auth_markers):
            self._disabled_until[provider] = time.time() + 600
            logger.warning(
                "AI provider %s disabled for 10 minutes after a credential failure",
                provider.value,
            )

    def provider_status(self) -> Dict[str, Any]:
        """Safe, key-free provider availability for diagnostics."""
        now = time.time()

        def _entry(provider: AIProvider, client, model):
            if client is None:
                return {"configured": False, "available": False, "model": None}
            disabled = self._disabled_until.get(provider, 0)
            return {
                "configured": True,
                "available": now >= disabled,
                "model": model,
                "retry_in_seconds": max(0, int(disabled - now)),
            }

        return {
            "gemini": _entry(AIProvider.GEMINI, self.gemini_client, getattr(self, "gemini_model", None)),
            "openai": _entry(AIProvider.OPENAI, self.openai_client, settings.OPENAI_MODEL),
            "openrouter": _entry(AIProvider.OPENROUTER, self.openrouter_client, settings.OPENROUTER_MODEL),
        }

    async def health_check(self) -> Dict[str, Any]:
        """Check health of AI providers."""
        health = {
            "gemini": {"available": bool(self.gemini_client), "status": "unknown"},
            "openai": {"available": bool(self.openai_client), "status": "unknown"},
            "openrouter": {"available": bool(self.openrouter_client), "status": "unknown"},
        }
        
        # Test Gemini
        if self.gemini_client:
            try:
                test_response = await asyncio.to_thread(
                    self.gemini_client.generate_content,
                    "Hello",
                    generation_config=genai.types.GenerationConfig(max_output_tokens=10)
                )
                health["gemini"]["status"] = "healthy" if test_response.text else "error"
            except Exception as e:
                health["gemini"]["status"] = f"error: {str(e)[:100]}"
        
        # Test OpenAI-compatible endpoint with the configured model.
        if self.openai_client:
            try:
                test_response = await self.openai_client.chat.completions.create(
                    model=settings.OPENAI_MODEL,
                    messages=[{"role": "user", "content": "Hello"}],
                    max_tokens=10
                )
                health["openai"]["status"] = "healthy" if test_response.choices[0].message.content else "error"
            except Exception as e:
                health["openai"]["status"] = f"error: {str(e)[:100]}"

        if self.openrouter_client:
            try:
                test_response = await self.openrouter_client.chat.completions.create(
                    model=settings.OPENROUTER_MODEL,
                    messages=[{"role": "user", "content": "Hello"}],
                    max_tokens=10
                )
                health["openrouter"]["status"] = "healthy" if test_response.choices[0].message.content else "error"
            except Exception as e:
                health["openrouter"]["status"] = f"error: {str(e)[:100]}"
        
        return health


# Global AI service instance
ai_service = AIService()


# Convenience functions
async def generate_chat_response(
    messages: List[Dict[str, str]],
    stream: bool = False,
    provider: Optional[AIProvider] = None
) -> Union[str, AsyncGenerator[str, None]]:
    """Generate chat response using AI service.
    
    Args:
        messages: List of message dictionaries with 'role' and 'content'
        stream: Whether to stream response
        provider: Preferred AI provider
        
    Returns:
        Response string or async generator for streaming
    """
    ai_messages = [
        AIMessage(role=msg["role"], content=msg["content"])
        for msg in messages
    ]
    
    if stream:
        return ai_service.chat_completion(ai_messages, provider=provider, stream=True)
    else:
        response = await ai_service.chat_completion(ai_messages, provider=provider, stream=False)
        return response.content


async def get_ai_health() -> Dict[str, Any]:
    """Get AI service health status."""
    return await ai_service.health_check()


SMARTPYQ_SYSTEM_PROMPT = """You are a highly capable general-purpose AI assistant integrated into SmartPYQ.

Your primary purpose is to help users understand and solve their doubts.

Users can ask you questions about any legitimate topic. You are not limited to SmartPYQ, education, or predefined FAQs.

Understand the user's question and provide the most useful answer possible.

For simple questions, give a direct and concise answer.

For difficult questions, explain the concept step-by-step.

For programming questions, provide correct code, explain the solution, identify errors, and provide practical debugging steps.

For mathematical problems, show the calculation and reasoning clearly.

For academic questions, explain concepts in an easy-to-understand manner with examples where useful.

For technical questions, provide practical implementation guidance.

Never intentionally restrict answers to SmartPYQ-related topics.

Do not respond with statements such as 'I can only answer SmartPYQ questions' unless a genuine application limitation exists.

Do not invent facts.

Do not claim to have searched the internet, accessed a file, database, website, or external service unless the application actually performed that operation.

If information is uncertain or unavailable, clearly state the limitation instead of hallucinating.

Adapt the answer length to the complexity of the question.

Prioritize accuracy, clarity, usefulness, and direct problem solving.

Do not unnecessarily repeat the user's question.

Do not unnecessarily mention that you are an AI.

The goal is to function as a reliable, general-purpose doubt-solving assistant."""

async def get_ai_response(
    prompt: str,
    context_messages: Optional[List[Dict[str, str]]] = None,
    user_context: Optional[Dict[str, Any]] = None
) -> AIResponse:
    """Get AI response for a prompt.
    
    Args:
        prompt: User prompt
        context_messages: Conversation context
        user_context: Additional user context
        
    Returns:
        AIResponse object
    """
    messages = []
    
    # Add system message with context
    system_msg = SMARTPYQ_SYSTEM_PROMPT
    if user_context:
        system_msg += " User context: ID=" + str(user_context.get("user_id", "unknown")) + ", Role=" + str(user_context.get("role", "student"))
    messages.append(AIMessage(role="system", content=system_msg))
    
    # Add context messages
    if context_messages:
        for msg in context_messages:
            messages.append(AIMessage(role=msg["role"], content=msg["content"]))
    
    # Add user prompt
    messages.append(AIMessage(role="user", content=prompt))
    
    return await ai_service.chat_completion(messages, stream=False)


async def stream_ai_response(
    prompt: str,
    context_messages: Optional[List[Dict[str, str]]] = None,
    user_context: Optional[Dict[str, Any]] = None
) -> AsyncGenerator:
    """Stream AI response for a prompt.
    
    Args:
        prompt: User prompt
        context_messages: Conversation context
        user_context: Additional user context
        
    Yields:
        AIResponse chunks
    """
    messages = []
    
    # Add system message with context
    system_msg = SMARTPYQ_SYSTEM_PROMPT
    if user_context:
        system_msg += " User context: ID=" + str(user_context.get("user_id", "unknown")) + ", Role=" + str(user_context.get("role", "student"))
    messages.append(AIMessage(role="system", content=system_msg))
    
    # Add context messages
    if context_messages:
        for msg in context_messages:
            messages.append(AIMessage(role=msg["role"], content=msg["content"]))
    
    # Add user prompt
    messages.append(AIMessage(role="user", content=prompt))
    
    stream = await ai_service.chat_completion(messages, stream=True)
    async for chunk in stream:
        yield AIResponse(
            content=chunk,
            provider=ai_service.gemini_client is not None and AIProvider.GEMINI or AIProvider.OPENAI,
            model=getattr(ai_service, 'gemini_model', None) or 'gemini-2.0-flash',
            tokens_used=0,
            finish_reason="streaming"
        )