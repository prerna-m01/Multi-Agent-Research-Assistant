from google import genai
from groq import Groq

from core.config import settings


class LLMService:

    def __init__(self):

        # Gemini
        self.gemini_client = genai.Client(
            api_key=settings.GOOGLE_API_KEY
        )

        self.gemini_model = "gemini-2.0-flash"

        # Groq
        self.groq_client = Groq(
            api_key=settings.GROQ_API_KEY
        )

        self.groq_model = "llama-3.3-70b-versatile"

    def _generate_gemini(self, prompt: str):

        response = self.gemini_client.models.generate_content(
            model=self.gemini_model,
            contents=prompt
        )

        return response.text

    def _generate_groq(self, prompt: str):

        response = self.groq_client.chat.completions.create(
            model=self.groq_model,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2,
            max_tokens=1024
        )

        return response.choices[0].message.content

    def generate(self, prompt: str):

        try:
            return self._generate_gemini(prompt)

        except Exception as gemini_error:

            error = str(gemini_error).lower()

            # Fallback only for quota/rate-limit errors
            if (
                "429" in error
                or "resource_exhausted" in error
                or "quota" in error
                or "rate limit" in error
            ):

                print("Gemini quota exceeded. Switching to Groq...")

                try:
                    return self._generate_groq(prompt)

                except Exception as groq_error:

                    return (
                        f"Gemini Error: {gemini_error}\n\n"
                        f"Groq Error: {groq_error}"
                    )

            return f"LLM Error: {gemini_error}"

    def generate_plan(self, query: str):

        prompt = f"""
Create a research plan for:

{query}

Return ONLY a numbered list.
"""

        try:

            response = self.generate(prompt)

            if response.startswith("Gemini Error") or response.startswith("LLM Error"):
                return [response]

            plan = [
                line.strip()
                for line in response.split("\n")
                if line.strip()
            ]

            return plan

        except Exception as e:

            return [
                f"Planning Error: {e}"
            ]