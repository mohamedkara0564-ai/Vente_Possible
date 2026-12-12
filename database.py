# ============================================================
# database.py — Connexion PostgreSQL (Neon) via asyncpg
# Rôle :
#   - Gérer le pool de connexions
#   - Créer les tables au démarrage
#   - Fournir les helpers pour les sessions de paiement,
#     les résultats d'analyse et l'historique anonyme
# ============================================================

import asyncpg
import os
import time
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "")

# Pool global, initialisé au démarrage de FastAPI
_pool: asyncpg.Pool | None = None


async def init_db() -> None:
    """Crée le pool et les tables si elles n'existent pas."""
    global _pool
    _pool = await asyncpg.create_pool(
        DATABASE_URL,
        min_size=1,
        max_size=5,
        statement_cache_size=0,   # Neon pooler (pgBouncer) ne supporte pas les prepared statements
    )
    async with _pool.acquire() as conn:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS payment_sessions (
                payment_id      TEXT PRIMARY KEY,
                country_name    TEXT NOT NULL,
                country_iso2    TEXT,
                sale_type       TEXT NOT NULL,
                language        TEXT NOT NULL DEFAULT 'fr',
                saspay_session_id TEXT,
                created_at      TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS analysis_results (
                result_id   TEXT PRIMARY KEY,
                payload     JSONB NOT NULL,
                created_at  TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS analyses (
                id           SERIAL PRIMARY KEY,
                country      TEXT NOT NULL,
                sale_type    TEXT NOT NULL,
                language     TEXT NOT NULL DEFAULT 'fr',
                favorable    BOOLEAN,
                success_rate INT,
                created_at   TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        # Index pour les requêtes analytiques futures
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_analyses_country
            ON analyses (country);
        """)
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_analyses_sale_type
            ON analyses (sale_type);
        """)


async def close_db() -> None:
    """Ferme le pool proprement à l'arrêt du serveur."""
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


def get_pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("Le pool de base de données n'est pas initialisé.")
    return _pool


# ---------------------------------------------------------------
# Sessions de paiement en attente
# ---------------------------------------------------------------

async def store_pending(payment_id: str, data: dict) -> None:
    """Enregistre les paramètres d'une session en attente de paiement."""
    pool = get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO payment_sessions
                (payment_id, country_name, country_iso2, sale_type, language, saspay_session_id)
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (payment_id) DO UPDATE SET
                country_name      = EXCLUDED.country_name,
                country_iso2      = EXCLUDED.country_iso2,
                sale_type         = EXCLUDED.sale_type,
                language          = EXCLUDED.language,
                saspay_session_id = EXCLUDED.saspay_session_id;
        """,
            payment_id,
            data.get("country_name"),
            data.get("country_iso2"),
            data.get("sale_type"),
            data.get("language", "fr"),
            data.get("saspay_session_id"),
        )


async def pop_pending(payment_id: str) -> dict | None:
    """Récupère et supprime une session en attente. Retourne None si absente."""
    pool = get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("""
            DELETE FROM payment_sessions
            WHERE payment_id = $1
            RETURNING country_name, country_iso2, sale_type, language, saspay_session_id, created_at;
        """, payment_id)
    if row is None:
        return None
    # Vérifier que la session n'a pas plus de 30 minutes
    import datetime
    age = datetime.datetime.now(datetime.timezone.utc) - row["created_at"]
    if age.total_seconds() > 30 * 60:
        return None
    return dict(row)


# ---------------------------------------------------------------
# Résultats d'analyse temporaires (10 min)
# ---------------------------------------------------------------

async def store_result(result_id: str, payload: dict) -> None:
    """Stocke le résultat d'une analyse pour lecture par le frontend."""
    pool = get_pool()
    import json
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO analysis_results (result_id, payload)
            VALUES ($1, $2)
            ON CONFLICT (result_id) DO UPDATE SET payload = EXCLUDED.payload;
        """, result_id, json.dumps(payload))


async def get_result(result_id: str) -> dict | None:
    """Retourne le résultat stocké. Retourne None s'il est absent ou expiré (> 10 min)."""
    pool = get_pool()
    import json
    async with pool.acquire() as conn:
        row = await conn.fetchrow("""
            SELECT payload, created_at FROM analysis_results WHERE result_id = $1;
        """, result_id)
    if row is None:
        return None
    import datetime
    age = datetime.datetime.now(datetime.timezone.utc) - row["created_at"]
    if age.total_seconds() > 10 * 60:
        # Expiré : on nettoie
        async with pool.acquire() as conn:
            await conn.execute("DELETE FROM analysis_results WHERE result_id = $1;", result_id)
        return None
    return json.loads(row["payload"])


# ---------------------------------------------------------------
# Historique anonyme des analyses
# ---------------------------------------------------------------

async def record_analysis(
    country: str,
    sale_type: str,
    language: str,
    favorable: bool | None,
    success_rate: int | None,
) -> None:
    """Enregistre une analyse dans l'historique anonyme."""
    pool = get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO analyses (country, sale_type, language, favorable, success_rate)
            VALUES ($1, $2, $3, $4, $5);
        """, country, sale_type, language, favorable, success_rate)
