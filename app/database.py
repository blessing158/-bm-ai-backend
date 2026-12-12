
import psycopg
from app.config import settings


async def init_db():
    if not settings.DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is not configured."
        )

    async with await psycopg.AsyncConnection.connect(
        settings.DATABASE_URL
    ) as conn:

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id UUID PRIMARY KEY,
                email VARCHAR(255) UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id UUID PRIMARY KEY,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                updated_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)

        await conn.execute("""
            ALTER TABLE conversations
            ADD COLUMN IF NOT EXISTS user_id UUID
            REFERENCES users(id) ON DELETE CASCADE;
        """)

        await conn.execute("""
            ALTER TABLE conversations
            ADD COLUMN IF NOT EXISTS title VARCHAR(200)
            DEFAULT 'New conversation';
        """)

        await conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id BIGSERIAL PRIMARY KEY,
                conversation_id UUID NOT NULL
                    REFERENCES conversations(id)
                    ON DELETE CASCADE,
                role VARCHAR(20) NOT NULL,
                content TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)

        await conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_messages_conversation
            ON messages(conversation_id, id);
        """)

        await conn.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_conversations_user
            ON conversations(user_id, updated_at DESC);
        """)

        await conn.commit()

    return True
        
