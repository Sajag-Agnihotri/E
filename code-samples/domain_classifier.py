"""
Two-Tier Domain Classifier

Routes user queries to the correct pipeline (food ordering vs. grocery).
Users naturally switch contexts mid-conversation:
  "Order me a biryani... actually, I'll cook at home — get me basmati rice."

Tier 1 — Fast keyword matching (no LLM call, instant, handles 90%+ of queries)
Tier 2 — LLM fallback for genuinely ambiguous terms ("rice", "butter", "paneer")
"""

import logging
from typing import Optional, List

logger = logging.getLogger(__name__)


# --- Signal Dictionaries ---

GROCERY_SIGNALS = {
    "eggs", "milk", "vegetables", "flour", "atta", "onions", "fruits",
    "grocery", "groceries", "supermarket", "produce",
    "kg", "litre", "packet", "dozen",
    "cooking oil", "salt", "sugar",
    "ingredient", "ingredients", "shopping list", "daily essentials",
}

FOOD_SIGNALS = {
    "hungry", "craving", "order food", "food delivery", "restaurant",
    "biryani", "pizza", "burger", "thali", "naan", "curry", "masala",
    "tikka", "dosa", "momos", "delivery", "eat", "meal", "dinner", "lunch",
}

# Words that are genuinely ambiguous without context
AMBIGUOUS_WORDS = {"rice", "butter", "dal", "bread", "paneer", "oil", "ghee"}


class DomainClassifier:
    """Classifies a user query into a domain: food, grocery, or unknown."""

    def __init__(self, llm=None):
        self.llm = llm

    def should_override(self, query: str, current_domain: str) -> Optional[str]:
        """
        Detects mid-session domain switches.

        Example: User was ordering food, then says
        "I'll cook at home, need basmati rice and spices" → switch to grocery.
        """
        qlow = query.lower().strip()
        grocery_hits = sum(1 for sig in GROCERY_SIGNALS if sig in qlow)
        food_hits = sum(1 for sig in FOOD_SIGNALS if sig in qlow)

        # Explicit "cook at home" phrases — strongest override signal
        home_cook_phrases = [
            "cook at home", "make at home", "prepare at home",
            "need ingredients", "buy ingredients", "get groceries",
        ]
        if current_domain == "food" and any(p in qlow for p in home_cook_phrases):
            logger.info("Domain override: food → grocery (home-cook phrase)")
            return "grocery"

        # Strong opposing-domain signal: 2+ hits vs 0 on current side
        if current_domain == "food" and grocery_hits >= 2 and food_hits == 0:
            return "grocery"
        if current_domain == "grocery" and food_hits >= 2 and grocery_hits == 0:
            return "food"

        return None  # No override needed

    async def classify(self, query: str, history: list) -> str:
        """
        Two-tier classification:
          Tier 1: Fast keyword scoring (no LLM, < 1ms)
          Tier 2: LLM fallback for ambiguous queries
        """
        qlow = query.lower().strip()

        # Priority override: "ingredients for X" is always grocery
        if "ingredient" in qlow or "ingredients" in qlow:
            return "grocery"

        # Tier 1 — keyword fast-path
        grocery_hits = sum(1 for sig in GROCERY_SIGNALS if sig in qlow)
        food_hits = sum(1 for sig in FOOD_SIGNALS if sig in qlow)

        if grocery_hits > food_hits and grocery_hits > 0:
            return "grocery"
        if food_hits > grocery_hits and food_hits > 0:
            return "food"

        # Check for ambiguous terms that need LLM resolution
        query_words = set(qlow.split())
        has_ambiguous = bool(query_words & AMBIGUOUS_WORDS)

        if has_ambiguous and self.llm:
            # Tier 2 — LLM disambiguates based on conversation context
            return await self._llm_classify(query, history)

        # Default: if no strong signal, assume food (primary use case)
        return "food"

    async def _llm_classify(self, query: str, history: list) -> str:
        """
        LLM fallback for ambiguous queries.

        "I need rice" → Could be ordering biryani rice OR buying a rice bag.
        The LLM uses conversation history to resolve the ambiguity.
        """
        context = "\n".join(
            f"{msg['role']}: {msg['content']}" for msg in history[-4:]
        )

        prompt = f"""Classify this query as "food" (restaurant ordering) or "grocery" (buying ingredients/supplies).

Conversation context:
{context}

Current query: "{query}"

Consider: Is the user ordering a prepared dish or buying raw ingredients?
Reply with exactly one word: food OR grocery"""

        # Call LLM with low temperature for deterministic classification
        result = await self.llm.generate(prompt, temperature=0.1, max_tokens=10)
        classification = result.strip().lower()

        if classification in ("food", "grocery"):
            return classification
        return "food"  # Safe default
