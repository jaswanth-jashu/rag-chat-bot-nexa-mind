import uuid
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from groq import Groq

from app.core.config import get_settings
from app.models.conversation import Conversation, Message

logger = logging.getLogger("rag.memory")


def generate_conversation_id() -> str:
    """
    Generates a unique 12-character conversation session ID.
    """
    return uuid.uuid4().hex[:12]


class ConversationMemory:
    """
    Hybrid persistent conversation store: persists in PostgreSQL while maintaining
    an in-memory cache for fast conversational query contextualization.
    """
    def __init__(self):
        self._sessions: Dict[str, List[Dict[str, str]]] = {}

    def get_history(
        self,
        conversation_id: str,
        db: Optional[Session] = None,
        max_turns: Optional[int] = None
    ) -> List[Dict[str, str]]:
        """
        Retrieves recent message history from PostgreSQL if database session provided,
        falling back to in-memory store.
        """
        settings = get_settings()
        turns = max_turns or settings.MAX_CONVERSATION_TURNS
        max_messages = turns * 2

        if db:
            messages = db.query(Message).filter(
                Message.conversation_id == conversation_id
            ).order_by(Message.created_at.asc()).all()

            if messages:
                history = [{"role": m.role, "content": m.content} for m in messages]
                return history[-max_messages:]

        return self._sessions.get(conversation_id, []).copy()

    def add_turn(
        self,
        conversation_id: str,
        user_msg: str,
        assistant_msg: str,
        mode: Optional[str] = None,
        sources: Optional[List[Dict[str, Any]]] = None,
        user_id: Optional[str] = None,
        db: Optional[Session] = None
    ) -> None:
        """
        Appends a user/assistant turn to PostgreSQL and updates memory cache.
        """
        settings = get_settings()
        max_messages = settings.MAX_CONVERSATION_TURNS * 2

        # 1. Update in-memory session cache
        if conversation_id not in self._sessions:
            self._sessions[conversation_id] = []

        cached_history = self._sessions[conversation_id]
        cached_history.append({"role": "user", "content": user_msg})
        cached_history.append({"role": "assistant", "content": assistant_msg})

        if len(cached_history) > max_messages:
            self._sessions[conversation_id] = cached_history[-max_messages:]

        # 2. Persist turn to PostgreSQL if DB session provided
        if db and user_id:
            conv = db.query(Conversation).filter(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id
            ).first()

            if not conv:
                title = user_msg[:45].strip()
                if len(user_msg) > 45:
                    title += "..."
                conv = Conversation(
                    id=conversation_id,
                    user_id=user_id,
                    title=title or "New Conversation"
                )
                db.add(conv)
                db.flush()

            user_record = Message(
                conversation_id=conversation_id,
                role="user",
                content=user_msg
            )
            asst_record = Message(
                conversation_id=conversation_id,
                role="assistant",
                content=assistant_msg,
                mode=mode,
                sources=sources
            )
            db.add(user_record)
            db.add(asst_record)
            db.commit()

    def clear(self, conversation_id: Optional[str] = None) -> None:
        """
        Clears history cache for a given session or all sessions.
        """
        if conversation_id:
            self._sessions.pop(conversation_id, None)
        else:
            self._sessions.clear()

    def contextualize_query(
        self,
        question: str,
        history: List[Dict[str, str]],
        groq_client: Groq,
        model: str
    ) -> str:
        """
        Transforms follow-up questions containing pronouns or implicit references
        into a standalone search query for vector retrieval using conversation history.
        """
        if not history:
            return question

        keywords = [
            "it", "its", "they", "them", "this", "that", "these", "those",
            "he", "him", "his", "she", "her", "previous", "second", "first",
            "third", "one", "above", "which", "which of", "how about", "what about"
        ]

        lower_q = question.lower()
        has_reference = any(kw in lower_q.split() or kw in lower_q for kw in keywords)

        if not has_reference and len(question.split()) > 6:
            return question

        # Build clean history text string
        recent_history = history[-4:]  # Use last 2 turns
        formatted_history = "\n".join([
            f"{msg['role'].capitalize()}: {msg['content']}"
            for msg in recent_history
        ])

        prompt = f"""Given the following conversation history and a follow-up question, rephrase the follow-up question into a standalone search query suitable for document vector search.
Do NOT answer the question. Only output the rephrased standalone query.

Conversation History:
{formatted_history}

Follow-up Question:
{question}

Standalone Query:"""

        try:
            response = groq_client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0
            )
            standalone = response.choices[0].message.content.strip()
            logger.info(f"Contextualized follow-up: '{question}' -> '{standalone}'")
            return standalone if standalone else question
        except Exception as e:
            logger.warning(f"Failed to contextualize query: {e}. Falling back to raw question.")
            return question


memory_service = ConversationMemory()
