# ============================================================
# ai_service.py - Service d'analyse IA via Google Gemini
# Role : Construire le prompt, appeler l'API Gemini et
#         retourner une analyse structuree en JSON
# ============================================================

import asyncio
import os
import json
from google import genai
from google.genai import types
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError, model_validator

# Charger les variables d'environnement depuis le fichier .env
load_dotenv()

# Initialiser le client Gemini avec la cle API
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

class SalesAnalysis(BaseModel):
    success_rate: int = Field(ge=0, le=100)
    failure_rate: int = Field(ge=0, le=100)
    favorable: bool
    analysis: str = Field(min_length=1)
    key_factors: list[str] = Field(min_length=1)
    recommendation: str = Field(min_length=1)
    risks: list[str] = Field(min_length=1)
    opportunities: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def rates_must_sum_to_100(self):
        if self.success_rate + self.failure_rate != 100:
            raise ValueError("Les taux doivent totaliser 100.")
        return self

async def analyze_sales_type(
    user_prompt: str,
    country_name: str,
    country_info: dict,
    sale_type: str,
    language: str = "fr"
) -> dict:
    """
    Analyse la viabilite d'un type de vente dans un pays donne.

    Parametres:
        user_prompt   : contexte optionnel fourni par l'utilisateur
        country_name  : nom du pays (ex: "France")
        country_info  : dictionnaire de donnees du pays (RestCountries)
        sale_type     : type de vente a analyser (ex: "e-commerce")
        language      : langue de la reponse ("fr" ou "en")

    Retourne:
        dict avec success_rate, failure_rate, favorable, analysis,
        key_factors, recommendation, risks, opportunities
    """

    # --- Construction du contexte pays a injecter dans le prompt ---
    currencies = ', '.join(
        [c.get('name', '') for c in country_info.get('currencies', {}).values()]
    ) if country_info.get('currencies') else 'N/A'

    languages = ', '.join(country_info.get('languages', {}).values()) \
        if country_info.get('languages') else 'N/A'

    country_context = f"""
Country: {country_name}
Region: {country_info.get('region', 'N/A')}
Sub-region: {country_info.get('subregion', 'N/A')}
Population: {country_info.get('population', 0):,}
Income Level: {country_info.get('income_level', 'N/A')}
GDP per Capita: {country_info.get('gdp_pc', 'N/A')} USD
Internet Penetration: {country_info.get('internet_users', 'N/A')}%
Capital: {country_info.get('capital', ['N/A'])[0] if country_info.get('capital') else 'N/A'}
Currencies: {currencies}
Languages: {languages}
"""

    # --- Construction du prompt envoyé à Gemini ---
    # Adapter le prompt en fonction de la langue demandée
    if language == "en":
        prompt = f"""You are an expert in international business strategy and market analysis.
Analyze the viability of the following sales type in the specified country.

Country Context:
{country_context}

Sales Type to Analyze: {sale_type}

User Question: {user_prompt}

IMPORTANT: You must respond ONLY in English. Provide a complete analysis in English.

Respond ONLY as valid JSON (no markdown, no backticks) with this exact structure:
{{
  "success_rate": <integer between 0 and 100>,
  "failure_rate": <integer between 0 and 100>,
  "favorable": <true or false>,
  "analysis": "<detailed analysis in 3-4 sentences in English>",
  "key_factors": ["<factor 1>", "<factor 2>", "<factor 3>"],
  "recommendation": "<concrete recommendation in 2-3 sentences in English>",
  "risks": ["<risk 1>", "<risk 2>"],
  "opportunities": ["<opportunity 1>", "<opportunity 2>"]
}}
Important: success_rate + failure_rate must equal 100."""
    else:
        prompt = f"""Tu es un expert en strategie commerciale internationale et en analyse de marches.
Analyse la viabilite du type de vente suivant dans le pays indique.

Contexte du pays:
{country_context}

Type de vente a analyser: {sale_type}

Question de l'utilisateur: {user_prompt}

IMPORTANT: Tu dois repondre UNIQUEMENT en francais. Fournis une analyse complete en francais.

Reponds UNIQUEMENT en JSON valide (sans markdown, sans backticks) avec cette structure exacte:
{{
  "success_rate": <nombre entier entre 0 et 100>,
  "failure_rate": <nombre entier entre 0 et 100>,
  "favorable": <true ou false>,
  "analysis": "<analyse detaillee en 3-4 phrases en francais>",
  "key_factors": ["<facteur 1>", "<facteur 2>", "<facteur 3>"],
  "recommendation": "<recommandation concrete en 2-3 phrases en francais>",
  "risks": ["<risque 1>", "<risque 2>"],
  "opportunities": ["<opportunite 1>", "<opportunite 2>"]
}}
Important: success_rate + failure_rate doit etre egal a 100."""

    # --- Strategie de fallback sur les modeles Gemini ---
    # Chaque modele est tente jusqu'a MAX_RETRIES fois avant de passer au suivant.
    # Un delai croissant est applique entre chaque tentative (backoff).
    models_fallback = [
        "gemini-flash-lite-latest",  # Alias lite le plus recent
        "gemini-2.5-flash-lite",     # 2.5 lite stable
        "gemini-3.5-flash-lite",     # 3.5 lite
        "gemini-flash-latest",       # Alias flash le plus recent
        "gemini-2.5-flash",          # 2.5 standard
        "gemini-3.5-flash",          # 3.5 standard
        "gemini-3.8-flash",          # Dernier modele disponible
    ]

    MAX_RETRIES = 2       # Nombre de tentatives par modele
    RETRY_DELAY = 2.0     # Secondes entre deux tentatives du meme modele

    last_error = None
    response = None

    for model_name in models_fallback:
        for attempt in range(MAX_RETRIES):
            try:
                response = await asyncio.wait_for(
                    client.aio.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            temperature=0.3,
                            response_mime_type="application/json"
                        )
                    ),
                    timeout=30
                )
                break  # Succes : on sort de la boucle de tentatives
            except Exception as e:
                last_error = e
                err_str = str(e)
                import logging
                logging.getLogger(__name__).warning(
                    f"Modele {model_name} tentative {attempt+1} echoue: {err_str[:120]}"
                )
                # Erreur fatale : inutile de retenter
                if "400" in err_str or "404" in err_str or "INVALID_ARGUMENT" in err_str or "API_KEY" in err_str or "NOT_FOUND" in err_str:
                    break  # Passe directement au modele suivant
                # Surcharge ou quota : on attend avant de retenter
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(RETRY_DELAY * (attempt + 1))
                continue

        if response is not None:
            break  # Succes sur ce modele : on sort de la boucle de fallback

    # Si tous les modeles ont echoue, on remonte une erreur lisible
    if response is None:
        err_str = str(last_error)
        if "503" in err_str or "UNAVAILABLE" in err_str:
            raise ValueError(
                "Le service IA est temporairement surchargé. Veuillez réessayer dans quelques secondes."
            )
        if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
            raise ValueError(
                "Quota de requêtes IA atteint. Veuillez réessayer dans une minute."
            )
        raise last_error

    # Parser la reponse JSON de Gemini et la retourner comme dictionnaire Python
    try:
        # Verifier si Gemini a bloque la reponse pour des raisons de securite
        candidate = response.candidates[0] if response.candidates else None
        if candidate and str(getattr(candidate, 'finish_reason', '')).upper() in ('SAFETY', 'RECITATION', 'PROHIBITED_CONTENT', 'SPII'):
            raise ValueError(
                "Ce type de vente ne peut pas être analysé car il touche à un domaine sensible ou réglementé."
            )

        if not response.text:
            raise ValueError("Reponse vide.")

        result = SalesAnalysis.model_validate_json(response.text)
        return result.model_dump()
    except (ValidationError, TypeError) as exc:
        raise ValueError(
            "La reponse generee par l'IA ne respecte pas le format attendu."
        ) from exc

