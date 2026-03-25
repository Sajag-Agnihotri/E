"""
Decider-Synthesizer Agent Pipeline

Every user query goes through two sequential LLM calls:

  1. DECIDER — Receives conversation history + context, outputs a structured
     JSON action (which tool to call and with what arguments).

  2. SYNTHESIZER — Receives the tool results (search results, cart state, etc.)
     and generates a warm, persona-driven natural language response.

This separation gives us deterministic tool routing (testable, auditable)
with grounded responses (the Synthesizer can only reference real data).
"""

import json
import uuid
from dataclasses import dataclass
from typing import Dict, Any, List, Optional
from enum import Enum


# --- Prompts (simplified) ---

DECIDER_SYSTEM_PROMPT = """You are a logical reasoning engine for a food ordering assistant.
Analyze the user's query and conversation history to decide the next action.

Output format:
<thought>Brief analysis of intent and strategy.</thought>
<action>{"action": "search|add_to_cart|checkout|clarify", ...params}</action>
"""

SYNTHESIZER_SYSTEM_PROMPT = """You are "E," a friendly food ordering assistant.

Rules:
1. ONLY mention dishes that appear in the search results. Never invent items.
2. Lead with the dish name and description, not the restaurant.
3. Write in flowing prose — no bullet points.
4. End discovery responses with one question to help narrow down.

Format: "[Dish] — [vivid description from data] ([Restaurant], [price])."
"""


# --- Session State Machine ---

class SessionStage(Enum):
    DISCOVERY = "discovery"        # Browsing, searching
    REFINEMENT = "refinement"      # Narrowing choices, comparing
    CHECKOUT = "checkout"          # Cart review, address, payment
    COMPLETED = "completed"        # Order placed


@dataclass
class ConversationContext:
    """Tracks the full state of a user's session."""
    session_id: str
    stage: SessionStage = SessionStage.DISCOVERY
    history: List[Dict[str, str]] = None      # Chat messages
    shortlist: List[Dict[str, Any]] = None    # Items user is considering
    cart: List[Dict[str, Any]] = None         # Items confirmed for order
    preferences: Dict[str, Any] = None        # Learned: veg/non-veg, spice level, etc.

    def __post_init__(self):
        self.history = self.history or []
        self.shortlist = self.shortlist or []
        self.cart = self.cart or []
        self.preferences = self.preferences or {}

    def add_message(self, role: str, content: str):
        self.history.append({"role": role, "content": content})


# --- The Pipeline ---

class AgentPipeline:
    """
    Orchestrates the Decider → Tool → Synthesizer flow.
    """

    def __init__(self, llm, search_engine, session_manager):
        self.llm = llm
        self.search = search_engine
        self.sessions = session_manager

    async def process_query(self, user_message: str, session_id: str = None):
        """Main entry point for every user message."""

        session_id = session_id or f"sess_{uuid.uuid4()}"
        context = await self.sessions.get_or_create(session_id)
        context.add_message("user", user_message)

        # --- Stage 1: DECIDER ---
        decider_prompt = self._build_decider_prompt(user_message, context)
        decider_output = await self.llm.generate(
            decider_prompt,
            system=DECIDER_SYSTEM_PROMPT,
            temperature=0.1,   # Low temp for deterministic tool selection
            max_tokens=500,
        )

        thought, action = self._parse_decider_output(decider_output)

        # --- Stage 2: TOOL EXECUTION ---
        tool_results = await self._execute_action(action, context)

        # --- Stage 3: SYNTHESIZER ---
        synth_prompt = self._build_synth_prompt(
            user_message, tool_results, context
        )
        response = await self.llm.generate(
            synth_prompt,
            system=SYNTHESIZER_SYSTEM_PROMPT,
            temperature=0.7,   # Higher temp for natural, varied prose
            max_tokens=1000,
        )

        context.add_message("assistant", response)
        await self.sessions.save(context)

        return {
            "response": response,
            "session_id": session_id,
            "items": tool_results.get("items", []),
            "metadata": {"thought": thought, "action": action["action"]},
        }

    # --- Decider Helpers ---

    def _build_decider_prompt(self, query: str, ctx: ConversationContext) -> str:
        """Assembles the full prompt for the Decider LLM call."""
        recent_history = ctx.history[-10:]  # Last 10 messages for context
        history_text = "\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in recent_history
        )
        return f"""Session stage: {ctx.stage.value}
User preferences: {json.dumps(ctx.preferences)}
Shortlist: {len(ctx.shortlist)} items
Cart: {len(ctx.cart)} items

Conversation:
{history_text}

Current query: {query}

Decide the next action."""

    def _parse_decider_output(self, raw: str) -> tuple:
        """Extracts <thought> and <action> blocks from Decider output."""
        import re

        thought_match = re.search(r"<thought>(.*?)</thought>", raw, re.DOTALL)
        thought = thought_match.group(1).strip() if thought_match else ""

        action_match = re.search(r"<action>(.*?)</action>", raw, re.DOTALL)
        if action_match:
            action = json.loads(action_match.group(1).strip())
        else:
            action = {"action": "clarify", "message": "Could you say more?"}

        return thought, action

    # --- Tool Execution ---

    async def _execute_action(self, action: dict, ctx: ConversationContext) -> dict:
        """Routes the Decider's chosen action to the appropriate tool."""

        action_type = action.get("action", "clarify")

        if action_type == "search":
            results = await self.search.hybrid_search(
                query=action.get("query", ""),
                intent=action.get("intent"),
            )
            ctx.shortlist = results[:20]  # Keep top 20 for follow-ups
            return {"items": results[:10], "total_found": len(results)}

        elif action_type == "add_to_cart":
            item_id = action.get("item_id")
            # ... validate item, add to cart, advance stage if needed
            return {"cart": ctx.cart, "added": item_id}

        elif action_type == "checkout":
            # Advance session state machine
            ctx.stage = SessionStage.CHECKOUT
            return {"cart": ctx.cart, "total": sum(i["price"] for i in ctx.cart)}

        else:  # clarify
            return {"clarification_needed": True}

    # --- Synthesizer Helpers ---

    def _build_synth_prompt(
        self, query: str, tool_results: dict, ctx: ConversationContext
    ) -> str:
        """Assembles the prompt for the Synthesizer LLM call."""
        items = tool_results.get("items", [])
        items_text = "\n".join(
            f"- {it['name']} ({it.get('restaurant', 'Unknown')}, "
            f"Rs.{it.get('price', '?')}): {it.get('description', '')}"
            for it in items[:10]
        )
        return f"""User asked: "{query}"
Session stage: {ctx.stage.value}

<search_results>
{items_text}
</search_results>

Generate a warm, conversational response presenting these options.
Follow the dish-first format. End with a question to help narrow down."""
