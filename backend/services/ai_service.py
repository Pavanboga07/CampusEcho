"""
services/ai_service.py
AI abstraction layer — switch between Gemini (cloud) and Ollama (local LLM)
by changing AI_PROVIDER in .env. No code changes needed.
"""

import abc
import httpx
import google.generativeai as genai
from backend.config import get_settings

settings = get_settings()


# ──────────────────────────────────────────────
# Abstract Base
# ──────────────────────────────────────────────

class AIProvider(abc.ABC):
    """Base class — every AI provider must implement generate()."""

    @abc.abstractmethod
    async def generate(self, prompt: str) -> str:
        pass

    @abc.abstractmethod
    def provider_name(self) -> str:
        pass


# ──────────────────────────────────────────────
# Gemini Provider (Cloud — Free Tier)
# ──────────────────────────────────────────────

class GeminiProvider(AIProvider):
    """Uses Google Gemini API. Free tier: 15 req/min, 1M tokens/day."""

    def __init__(self):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.model = genai.GenerativeModel(settings.GEMINI_MODEL)

    async def generate(self, prompt: str) -> str:
        response = self.model.generate_content(prompt)
        return response.text.strip()

    def provider_name(self) -> str:
        return f"Gemini ({settings.GEMINI_MODEL})"


# ──────────────────────────────────────────────
# Ollama Provider (Local LLM — Powerful PC)
# ──────────────────────────────────────────────

class OllamaProvider(AIProvider):
    """
    Uses Ollama REST API running locally.
    Switch to this when on a powerful PC:
      1. Install Ollama: https://ollama.com
      2. Run: ollama pull llama3.1
      3. Set AI_PROVIDER=ollama in .env
    """

    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL
        self.model = settings.OLLAMA_MODEL

    async def generate(self, prompt: str) -> str:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                },
            )
            response.raise_for_status()
            return response.json()["response"].strip()

    def provider_name(self) -> str:
        return f"Ollama ({self.model})"


# ──────────────────────────────────────────────
# AI Service (main interface used by the app)
# ──────────────────────────────────────────────

class AIService:
    """
    High-level AI service. Loads the correct provider from config.
    Use this class everywhere — never import providers directly.
    """

    SYSTEM_PROMPT = f"""You are the official AI assistant for 
{settings.COLLEGE_NAME}, AIDS (Artificial Intelligence & Data Science) department.

Your role:
- Answer student queries about exams, assignments, notices, schedules, and college events.
- Be concise, friendly, and professional.
- If you don't have enough information, say: "Please contact the college admin for more details."
- Never make up exam dates or marks.
- Always respond in English unless the student writes in another language.
"""

    def __init__(self):
        if settings.AI_PROVIDER == "ollama":
            self._provider = OllamaProvider()
        else:
            self._provider = GeminiProvider()

        print(f"[AI] Provider: {self._provider.provider_name()}")

    async def answer_query(
        self,
        query: str,
        student_name: str = "Student",
        upcoming_events: list[dict] = None,
    ) -> tuple[str, str]:
        """
        Process a student query and return (ai_response, priority).
        priority: "low" | "medium" | "high"
        """
        events_context = ""
        if upcoming_events:
            events_context = "Upcoming events:\n" + "\n".join(
                f"- {e['title']} ({e['event_type']}) on {e['event_date']}"
                for e in upcoming_events
            )

        prompt = f"""{self.SYSTEM_PROMPT}

{events_context}

Student Name: {student_name}
Student Query: {query}

Reply helpfully and concisely. If this is urgent/complaint, start your reply with [URGENT].
"""
        response = await self._provider.generate(prompt)

        # Priority detection
        priority = self._detect_priority(query, response)

        # Strip internal [URGENT] tag from response shown to student
        clean_response = response.replace("[URGENT]", "").strip()

        return clean_response, priority

    async def generate_message(
        self,
        event_title: str,
        event_type: str,
        event_date: str,
        student_name: str,
        tone: str = "friendly",
        extra_context: str = "",
    ) -> str:
        """Generate a personalized reminder message for an event."""
        prompt = f"""{self.SYSTEM_PROMPT}

Generate a {tone} reminder message for a student about an upcoming {event_type}.

Event: {event_title}
Date: {event_date}
Student Name: {student_name}
{extra_context}

Keep it under 100 words. Include a relevant emoji. Do NOT include subject line.
"""
        return await self._provider.generate(prompt)

    async def generate_email_body(
        self,
        event_title: str,
        event_type: str,
        event_date: str,
        student_name: str,
        venue: str = "",
    ) -> str:
        """Generate a professional HTML email body for a reminder."""
        prompt = f"""{self.SYSTEM_PROMPT}

Write a formal HTML email body for a student reminder.

Event: {event_title}
Type: {event_type}
Date/Time: {event_date}
Venue: {venue or 'To be announced'}
Student Name: {student_name}

Format as clean HTML (no <html>/<body> tags, just the inner content).
Keep it professional and under 150 words.
"""
        return await self._provider.generate(prompt)

    def _detect_priority(self, query: str, response: str) -> str:
        """Classify urgency based on keywords in query and AI response."""
        high_keywords = [
            "urgent", "complaint", "problem", "error", "fail", "failing",
            "failed", "issue", "wrong", "not working", "help", "emergency",
            "grievance", "unfair", "mistake", "incorrect",
        ]
        query_lower = query.lower()
        if "[URGENT]" in response or any(kw in query_lower for kw in high_keywords):
            return "high"

        medium_keywords = ["when", "how", "what", "where", "deadline", "date", "time"]
        if any(kw in query_lower for kw in medium_keywords):
            return "medium"

        return "low"

    @property
    def active_provider(self) -> str:
        return self._provider.provider_name()


# Global singleton
ai_service = AIService()
