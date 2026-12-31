import instructor
import httpx
from openai import AsyncOpenAI

from wtat.settings import settings
from wtat.llm.models import DualProfiles
from wtat.llm.prompts import SYSTEM_MESSAGE, PROMPT_DUAL_PROFILES_EXTRACTION

class LLMClient:
    def __init__(self):
        if not settings.llm_model:
            raise ValueError("LLM_MODEL is missing in .env")

        raw_client = AsyncOpenAI(
            base_url=settings.llm_api_base or "http://localhost:11434/v1",
            api_key=settings.llm_api_key or "ollama",
            timeout=httpx.Timeout(
                connect=10.0,
                read=settings.llm_timeout,
                write=30.0,
                pool=10.0,
            ),
        )
        self.client = instructor.from_openai(raw_client, mode=instructor.Mode.JSON)
        self.model = settings.llm_model

    async def extract_profile(self, ad_text: str) -> DualProfiles:
        prompt = PROMPT_DUAL_PROFILES_EXTRACTION.replace("{ad_text}", ad_text)

        return await self.client.chat.completions.create(
            model=self.model,
            response_model=DualProfiles,
            max_retries=3,
            temperature=0.1,
            messages=[
                {"role": "system", "content": SYSTEM_MESSAGE},
                {"role": "user", "content": prompt}
            ]
        )
