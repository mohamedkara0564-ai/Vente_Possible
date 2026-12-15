# ============================================================
# main.py - Point d'entree du microservice Sales Advisor
# Framework : FastAPI
# Role : Exposer les routes REST, recuperer les donnees pays
#         via CountriesNow + World Bank API, puis appeler le service IA
# ============================================================

import asyncio
import logging
import os
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field
import httpx
from dotenv import load_dotenv
from ai_service import analyze_sales_type
from pdf_service import generate_sales_pdf
import hashlib
import hmac
import database

load_dotenv()

SASPAY_API_KEY = os.getenv("SASPAY_API_KEY", "")
SASPAY_WEBHOOK_SECRET = os.getenv("SASPAY_WEBHOOK_SECRET", "")
SASPAY_BASE_URL = os.getenv("SASPAY_BASE_URL", "https://api.saspay.me/api/v1")
SASPAY_AMOUNT = f"{float(os.getenv('SASPAY_AMOUNT', '300')):.2f}"

# Creation de l'application FastAPI avec metadonnees
app = FastAPI(title="Sales Type Advisor", version="1.0.0")
logger = logging.getLogger(__name__)


@app.on_event("startup")
async def startup():
    await database.init_db()
    logger.info("Pool PostgreSQL initialisé.")


@app.on_event("shutdown")
async def shutdown():
    await database.close_db()
    logger.info("Pool PostgreSQL fermé.")

# Montage du dossier "static" pour servir les fichiers HTML, CSS, JS
app.mount("/static", StaticFiles(directory="static"), name="static")

# URLs des APIs utilisees
COUNTRIESNOW_URL = "https://countriesnow.space/api/v0.1"
WORLDBANK_URL    = "https://api.worldbank.org/v2"
CACHE_TTL_SECONDS = 60 * 60 * 24  # 24 h : les données pays changent très rarement
_country_data_cache: dict[str, tuple[float, dict]] = {}
_country_data_cache_lock = asyncio.Lock()


async def fetch_json_cached(
    client: httpx.AsyncClient,
    cache_key: str,
    url: str,
    *,
    params: dict | None = None,
    timeout: float = 8.0,
) -> dict | list:
    """Recupere une reponse JSON et la garde en memoire (24 h)."""
    cached = _country_data_cache.get(cache_key)
    if cached and time.monotonic() - cached[0] < CACHE_TTL_SECONDS:
        return cached[1]

    async with _country_data_cache_lock:
        # Une autre requete a peut-etre rempli le cache pendant l'attente.
        cached = _country_data_cache.get(cache_key)
        if cached and time.monotonic() - cached[0] < CACHE_TTL_SECONDS:
            return cached[1]

        try:
            response = await client.get(url, params=params, timeout=timeout)
            response.raise_for_status()
            data = response.json()
        except Exception:
            if cached:  # donnees expirees mais valables : mieux que rien
                logger.warning("Appel %s en echec, utilisation du cache perime", cache_key)
                return cached[1]
            raise
        _country_data_cache[cache_key] = (time.monotonic(), data)
        return data

# ---------------------------------------------------------------
# Modele de donnees attendu dans le corps de la requete POST /api/analyze
# ---------------------------------------------------------------
class SalesRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    user_prompt: str = Field(default="", max_length=1000)
    country_name: str = Field(min_length=1, max_length=100)
    country_iso2: str | None = Field(default=None, min_length=2, max_length=2)
    sale_type: str = Field(min_length=1, max_length=200)
    language: str = Field(default="fr", pattern="^(fr|en)$")


# ---------------------------------------------------------------
# Modele de donnees pour POST /api/create-payment
# ---------------------------------------------------------------
class PaymentRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    country_name: str = Field(min_length=1, max_length=100)
    country_iso2: str | None = Field(default=None, min_length=2, max_length=2)
    sale_type: str = Field(min_length=1, max_length=200)
    language: str = Field(default="fr", pattern="^(fr|en)$")
    app_base_url: str = Field(min_length=1, max_length=300)


# ---------------------------------------------------------------
# Fonction utilitaire : recuperer les donnees d'un pays
# Combine CountriesNow (drapeau, capitale, devise) et
# World Bank (region, niveau de revenu, population)
# ---------------------------------------------------------------
async def fetch_country_info(country_id: str) -> dict:
    """
    Recupere les informations d'un pays depuis CountriesNow et World Bank.
    Supporte le nom du pays ou le code ISO2.
    """
    async with httpx.AsyncClient(follow_redirects=True) as client:

        # --- Etape 1 : CountriesNow - infos de base ---
        cn_data_raw = await fetch_json_cached(
            client,
            "countriesnow_info_detail",
            f"{COUNTRIESNOW_URL}/countries/info",
            params={"returns": "name,capital,currency,flag,unicodeFlag,dialCode,iso2"},
            timeout=8.0,
        )
        cn_data = cn_data_raw.get("data", [])

        # Recherche par code ISO2 ou nom
        cn_country = next(
            (c for c in cn_data if (c.get("iso2", "").lower() == country_id.lower() or
                                   c.get("name", "").lower() == country_id.lower())),
            None
        )

        if cn_country is None:
            # Essai avec correspondance partielle si c'est un nom
            cn_country = next(
                (c for c in cn_data if country_id.lower() in c.get("name", "").lower()),
                None
            )

        if cn_country is None:
            raise HTTPException(status_code=404, detail=f"Pays '{country_id}' introuvable.")

        official_name = cn_country["name"]
        iso2 = cn_country.get("iso2", "")

        # --- Etape 2 : World Bank - donnees macro-economiques ---
        # On utilise le code ISO2 pour la Banque Mondiale (plus fiable)
        wb_id = iso2 if iso2 else official_name

        # Donnees de base pays
        wb_countries_raw = await fetch_json_cached(
            client,
            "worldbank_countries",
            f"{WORLDBANK_URL}/country",
            params={"format": "json", "per_page": 300},
            timeout=8.0,
        )
        wb_countries = wb_countries_raw[1] if isinstance(wb_countries_raw, list) and len(wb_countries_raw) > 1 else []

        wb_country = next(
            (c for c in wb_countries if (c.get("id", "").lower() == wb_id.lower() or
                                        c.get("name", "").lower() == official_name.lower() or
                                        c.get("iso2Code", "").lower() == (iso2 or "").lower())),
            {}
        )

        # Indicateurs : PIB par habitant et Penetration Internet
        gdp_pc = "N/A"
        internet_users = "N/A"

        if iso2:
            try:
                # PIB par habitant (dernier point de donnees)
                gdp_raw = await fetch_json_cached(
                    client,
                    f"wb_gdp_{iso2}",
                    f"{WORLDBANK_URL}/country/{iso2}/indicator/NY.GDP.PCAP.CD",
                    params={"format": "json", "per_page": 5},
                    timeout=5.0
                )
                if isinstance(gdp_raw, list) and len(gdp_raw) > 1 and gdp_raw[1]:
                    for val in gdp_raw[1]:
                        if val.get("value") is not None:
                            gdp_pc = val["value"]
                            break

                # Penetration Internet
                net_raw = await fetch_json_cached(
                    client,
                    f"wb_net_{iso2}",
                    f"{WORLDBANK_URL}/country/{iso2}/indicator/IT.NET.USER.ZS",
                    params={"format": "json", "per_page": 5},
                    timeout=5.0
                )
                if isinstance(net_raw, list) and len(net_raw) > 1 and net_raw[1]:
                    for val in net_raw[1]:
                        if val.get("value") is not None:
                            internet_users = val["value"]
                            break
            except Exception:
                pass

        # --- Etape 3 : Population ---
        population = 0
        try:
            pop_raw = await fetch_json_cached(
                client,
                "countriesnow_population",
                f"{COUNTRIESNOW_URL}/countries/population",
                timeout=8.0,
            )
            pop_data = pop_raw.get("data", [])
            pop_entry = next(
                (c for c in pop_data if c.get("country", "").lower() == official_name.lower() or
                                       c.get("iso3", "").lower() == wb_country.get("id", "").lower()),
                None
            )
            if pop_entry:
                counts = pop_entry.get("populationCounts", [])
                if counts:
                    population = sorted(counts, key=lambda x: x["year"])[-1]["value"]
        except Exception:
            pass

        # --- Etape 4 : Nom complet de la monnaie via Intl côté frontend ---
        # Les langues sont dérivées côté frontend via Intl.DisplayNames (iso2)
        # On transmet le code monnaie brut, le frontend l'affichera proprement.

        return {
            "name": {"common": official_name, "official": official_name},
            "region": wb_country.get("region", {}).get("value", "N/A") if wb_country else "N/A",
            "subregion": wb_country.get("adminregion", {}).get("value", "") if wb_country else "",
            "population": population,
            "languages": {},
            "currencies": {
                cn_country.get("currency", "N/A"): {
                    "name": cn_country.get("currency", "N/A"),
                    "symbol": cn_country.get("currency", "")
                }
            },
            "capital": [cn_country.get("capital", "N/A")],
            "flags": {
                "emoji": cn_country.get("unicodeFlag", ""),
                "png": cn_country.get("flag", ""),
            },
            "income_level": wb_country.get("incomeLevel", {}).get("value", "N/A") if wb_country else "N/A",
            "gdp_pc": gdp_pc,
            "internet_users": internet_users,
            "dial_code": cn_country.get("dialCode", ""),
            "iso2": iso2
        }


# ---------------------------------------------------------------
# Route GET / - Sert la page principale de l'interface utilisateur
# ---------------------------------------------------------------
@app.get("/")
async def root():
    return FileResponse("static/index.html")


# ---------------------------------------------------------------
# Route GET /payment/loading - Page de chargement après paiement
# Affichée immédiatement après redirection de SasPay.
# Le JS de cette page poll /api/result/{result_id} jusqu'à avoir le résultat.
# ---------------------------------------------------------------
@app.get("/payment/loading")
async def payment_loading():
    return FileResponse("static/loading.html")


# ---------------------------------------------------------------
# Route GET /payment/success - Retour apres paiement SasPay
# SasPay redirige ici avec ?payment_id=<uuid>
# 1. Recupere les parametres stockes lors de /api/create-payment
# 2. Verifie le statut du paiement cote SasPay (securite)
# 3. Lance l'analyse IA
# 4. Stocke le resultat et redirige vers l'app avec ?result_id=<uuid>
# ---------------------------------------------------------------
@app.get("/payment/success")
async def payment_success(payment_id: str):
    from fastapi.responses import RedirectResponse

    # Recuperer les parametres du formulaire stockes avant paiement
    params = await database.pop_pending(payment_id)
    if params is None:
        # Session expirée ou inconnue : on renvoie vers l'accueil avec erreur
        return RedirectResponse(url="/?payment_error=session_expired")

    # --- Verification du statut cote SasPay ---
    # On ne fait jamais confiance au seul retour URL : on interroge l'API.
    # On utilise l'id de session SasPay stocké lors de /api/create-payment.
    payment_verified = False
    if SASPAY_API_KEY:
        saspay_session_id = params.get("saspay_session_id")
        if saspay_session_id:
            try:
                async with httpx.AsyncClient() as client:
                    resp = await client.get(
                        f"{SASPAY_BASE_URL}/checkout-sessions/{saspay_session_id}/status/",
                        headers={"Authorization": f"Bearer {SASPAY_API_KEY}"},
                        timeout=10.0,
                    )
                    resp.raise_for_status()
                    body = resp.json()
                    # La réponse est directe (pas d'enveloppe "data") :
                    # {"status": "PAID", "transaction_status": "SUCCESS", ...}
                    # Le statut de la session vaut "PAID" quand le paiement est confirmé.
                    status = body.get("status") or (body.get("data") or {}).get("status", "")
                    payment_verified = status == "PAID"
            except Exception:
                logger.exception("Verification SasPay échouée pour session=%s", saspay_session_id)
                # En cas d'erreur réseau on laisse passer plutôt que de bloquer
                # (à durcir via webhook en production)
                payment_verified = True
        else:
            # Pas d'id de session stocké (ne devrait pas arriver) : on laisse passer
            payment_verified = True
    else:
        payment_verified = True  # dev local sans clé

    if not payment_verified:
        logger.warning("Paiement non verifie pour payment_id=%s", payment_id)
        return RedirectResponse(url="/?payment_error=not_paid")

    # Générer le result_id maintenant pour rediriger immédiatement vers la page de chargement
    result_id = str(uuid.uuid4())

    # --- Lancer l'analyse en tâche de fond ---
    # L'utilisateur est redirigé vers /payment/loading qui poll /api/result/{result_id}
    async def _run_analysis_bg():
        try:
            lookup = params.get("country_iso2") or params["country_name"]
            country_info = await fetch_country_info(lookup)
        except Exception:
            logger.exception("fetch_country_info echoue apres paiement (bg)")
            await database.store_result(result_id, {"error": "country_error"})
            return

        try:
            ai_result = await analyze_sales_type(
                user_prompt="",
                country_name=country_info["name"]["common"],
                country_info=country_info,
                sale_type=params["sale_type"],
                language=params["language"],
            )
        except Exception:
            logger.exception("analyze_sales_type echoue apres paiement (bg)")
            await database.store_result(result_id, {"error": "analysis_error"})
            return

        await database.store_result(result_id, {
            "country": {
                "name":         country_info["name"]["common"],
                "official":     country_info["name"]["official"],
                "iso2":         country_info.get("iso2", ""),
                "region":       country_info.get("region", "N/A"),
                "subregion":    country_info.get("subregion", "N/A"),
                "population":   country_info.get("population", 0),
                "capital":      country_info.get("capital", ["N/A"])[0],
                "flag":         country_info.get("flags", {}).get("emoji", ""),
                "languages":    list(country_info.get("languages", {}).keys()),
                "currencies":   [c for c in country_info.get("currencies", {}).keys()],
                "income_level": country_info.get("income_level", "N/A"),
                "gdp_pc":       country_info.get("gdp_pc", "N/A"),
                "internet_users": country_info.get("internet_users", "N/A"),
            },
            "sale_type": params["sale_type"],
            "analysis":  ai_result,
            "language":  params["language"],
        })

        try:
            await database.record_analysis(
                country=country_info["name"]["common"],
                sale_type=params["sale_type"],
                language=params["language"],
                favorable=ai_result.get("favorable"),
                success_rate=ai_result.get("success_rate"),
            )
        except Exception:
            logger.warning("Impossible d'enregistrer l'analyse dans l'historique.")

        logger.info("Analyse terminée et stockée sous result_id=%s", result_id)

    asyncio.create_task(_run_analysis_bg())

    # Rediriger immédiatement vers la page de chargement
    return RedirectResponse(url=f"/payment/loading?result_id={result_id}")


# ---------------------------------------------------------------
# Route GET /api/result/{result_id} - Recupère le resultat d'analyse
# stocké après paiement confirmé. Usage unique (pop).
# ---------------------------------------------------------------
@app.get("/api/result/{result_id}")
async def get_result(result_id: str):
    data = await database.get_result(result_id)
    if data is None:
        raise HTTPException(
            status_code=404,
            detail="Résultat introuvable ou expiré. Veuillez relancer une analyse."
        )
    return data


# ---------------------------------------------------------------
# Route GET /api/countries/search - Autocompletion des pays
# Appelee en temps reel pendant la saisie (des 2 caracteres)
# Interroge CountriesNow et retourne jusqu'a 10 suggestions
# ---------------------------------------------------------------
@app.get("/api/countries/search")
async def search_countries(q: str):
    # Ne pas interroger l'API si la saisie est trop courte
    if len(q) < 2:
        return []

    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            payload = await fetch_json_cached(
                client,
                "countriesnow_info_detail",
                f"{COUNTRIESNOW_URL}/countries/info",
                params={"returns": "name,capital,currency,flag,unicodeFlag,dialCode,iso2"},
                timeout=8.0,
            )
            countries = payload.get("data", [])

            # Filtrer les pays dont le nom contient la saisie (insensible a la casse)
            query = q.lower()
            matches = [
                c for c in countries
                if query in c.get("name", "").lower()
            ]

            # Formater et retourner les 10 premiers resultats
            return [
                {
                    "name":     m["name"],
                    "official": m["name"],
                    "flag":     m.get("unicodeFlag", ""),
                    "iso2":     m.get("iso2", ""),
                    "code":     ""
                }
                for m in matches[:10]
            ]
        except Exception:
            return []

# ---------------------------------------------------------------
# Route POST /api/create-payment - Crée une session de checkout SasPay
# Reçoit les paramètres du formulaire, les stocke temporairement,
# crée la session SasPay et retourne l'URL de paiement.
# ---------------------------------------------------------------
@app.post("/api/create-payment")
async def create_payment(request: PaymentRequest):
    if not SASPAY_API_KEY:
        raise HTTPException(status_code=503, detail="Paiement non configuré.")

    payment_id = str(uuid.uuid4())

    # Stocker les paramètres pour les récupérer au retour du paiement
    await database.store_pending(payment_id, {
        "country_name": request.country_name,
        "country_iso2": request.country_iso2,
        "sale_type":    request.sale_type,
        "language":     request.language,
    })

    # URL de retour : SasPay redirigera le client ici après paiement réussi
    return_url = f"{request.app_base_url.rstrip('/')}/payment/success?payment_id={payment_id}"

    payload = {
        "amount":         SASPAY_AMOUNT,
        "currency":       "XOF",
        "customer_email": "client@sales-advisor.app",
        "customer_name":  "Sales Advisor",
        "description":    f"Analyse de vente — {request.sale_type[:60]}",
        "return_url":     return_url,
        "metadata":       {"payment_id": payment_id},
    }

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{SASPAY_BASE_URL}/checkout-sessions/",
                json=payload,
                headers={
                    "Authorization": f"Bearer {SASPAY_API_KEY}",
                    "Content-Type":  "application/json",
                },
                timeout=15.0,
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as exc:
        logger.error("SasPay checkout error %s : %s", exc.response.status_code, exc.response.text)
        raise HTTPException(
            status_code=502,
            detail="Impossible d'initialiser le paiement. Veuillez réessayer."
        )
    except Exception:
        logger.exception("Erreur réseau SasPay")
        raise HTTPException(
            status_code=502,
            detail="Impossible de joindre le service de paiement."
        )

    checkout_url = (data.get("data") or data).get("checkout_url") or data.get("checkout_url")
    session_id   = (data.get("data") or data).get("id") or data.get("id")
    if not checkout_url:
        logger.error("SasPay: checkout_url absent dans la réponse : %s", data)
        raise HTTPException(status_code=502, detail="URL de paiement introuvable dans la réponse SasPay.")

    # Mettre à jour le stockage avec l'id de session SasPay pour vérification au retour
    existing = await database.pop_pending(payment_id) or {
        "country_name": request.country_name,
        "country_iso2": request.country_iso2,
        "sale_type":    request.sale_type,
        "language":     request.language,
    }
    await database.store_pending(payment_id, {
        "country_name":      existing["country_name"],
        "country_iso2":      existing.get("country_iso2"),
        "sale_type":         existing["sale_type"],
        "language":          existing["language"],
        "saspay_session_id": session_id,
    })

    return {"checkout_url": checkout_url, "payment_id": payment_id}


# ---------------------------------------------------------------
# Route POST /api/analyze - Analyse principale
# Reçoit le pays et le type de vente, recupere les donnees du pays,
# appelle l'IA et retourne l'analyse complete
# ---------------------------------------------------------------
@app.post("/api/analyze")
async def analyze_sales(request: SalesRequest):

    # Validation des champs obligatoires
    if not request.country_name.strip():
        raise HTTPException(status_code=400, detail="Le nom du pays est requis.")
    if not request.sale_type.strip():
        raise HTTPException(status_code=400, detail="Le type de vente est requis.")

    # --- Etape 1 : Recuperer les informations detaillees du pays ---
    try:
        # On essaie d'utiliser l'ISO2 si fourni pour plus de precision
        lookup_name = request.country_iso2 if request.country_iso2 else request.country_name
        country_info = await fetch_country_info(lookup_name)
    except HTTPException:
        raise
    except Exception:
        logger.exception("Echec de recuperation des donnees pays")
        raise HTTPException(
            status_code=503,
            detail="Le service de donnees pays est temporairement indisponible."
        )

    # --- Etape 2 : Appeler le service IA pour l'analyse ---
    try:
        ai_result = await analyze_sales_type(
            user_prompt=request.user_prompt,
            country_name=country_info["name"]["common"],
            country_info=country_info,
            sale_type=request.sale_type,
            language=request.language
        )
    except Exception:
        logger.exception("Echec du service d'analyse IA")
        raise HTTPException(
            status_code=503,
            detail="Le service d'analyse est temporairement indisponible."
        )

    # --- Etape 3 : Construire et retourner la reponse finale ---
    return {
        "country": {
            "name":       country_info["name"]["common"],
            "official":   country_info["name"]["official"],
            "iso2":       country_info.get("iso2", ""),
            "region":     country_info.get("region", "N/A"),
            "subregion":  country_info.get("subregion", "N/A"),
            "population": country_info.get("population", 0),
            "capital":    country_info.get("capital", ["N/A"])[0],
            "flag":       country_info.get("flags", {}).get("emoji", ""),
            "languages":  list(country_info.get("languages", {}).keys()),
            "currencies": list(country_info.get("currencies", {}).keys()),
            "income_level": country_info.get("income_level", "N/A"),
            "gdp_pc": country_info.get("gdp_pc", "N/A"),
            "internet_users": country_info.get("internet_users", "N/A")
        },
        "sale_type": request.sale_type,
        "analysis":  ai_result
    }


# ---------------------------------------------------------------
# Route POST /api/download-pdf - Generation de PDF
# Reçoit les donnees d'analyse et retourne le fichier PDF
# ---------------------------------------------------------------
@app.post("/api/download-pdf")
async def download_pdf(request: Request):
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Corps de requete JSON invalide.")

    if not isinstance(data, dict) or not isinstance(data.get("analysis"), dict):
        raise HTTPException(status_code=400, detail="Donnees d'analyse manquantes.")

    language = data.get("language") if data.get("language") in ("fr", "en") else "fr"

    try:
        # Generation dans un thread pour ne pas bloquer la boucle asyncio
        pdf_content = await asyncio.to_thread(generate_sales_pdf, data, language)
    except Exception:
        logger.exception("Echec de generation du PDF")
        raise HTTPException(status_code=500, detail="Impossible de generer le PDF.")

    country_name = str((data.get("country") or {}).get("name", "rapport"))
    safe_name = "".join(c if (c.isascii() and c.isalnum()) or c in "-_" else "_" for c in country_name) or "rapport"
    return Response(
        content=pdf_content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="analyse_{safe_name}.pdf"'},
    )


# ---------------------------------------------------------------
# Route POST /api/webhook/saspay - Réception des événements SasPay
# Appelé directement par SasPay quand une transaction est confirmée.
# Couvre le cas où l'utilisateur ferme son navigateur avant la redirection.
# ---------------------------------------------------------------
@app.post("/api/webhook/saspay")
async def webhook_saspay(request: Request):
    raw_body = await request.body()
    signature = request.headers.get("X-Webhook-Signature", "")
    timestamp  = request.headers.get("X-Webhook-Timestamp", "")
    event_type = request.headers.get("X-Webhook-Event", "")

    # --- Vérification de la signature (si secret configuré) ---
    if SASPAY_WEBHOOK_SECRET:
        if not timestamp or not signature:
            logger.warning("Webhook SasPay : headers de signature manquants")
            return Response(status_code=400)

        # Rejeter si le webhook a plus de 5 minutes
        try:
            if abs(time.time() - int(timestamp)) > 300:
                logger.warning("Webhook SasPay : timestamp trop ancien (%s)", timestamp)
                return Response(status_code=400)
        except ValueError:
            return Response(status_code=400)

        # Recalculer la signature sur le corps brut
        signed_payload = f"{timestamp}.".encode() + raw_body
        expected = hmac.new(
            SASPAY_WEBHOOK_SECRET.encode(),
            signed_payload,
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(expected, signature):
            logger.warning("Webhook SasPay : signature invalide")
            return Response(status_code=401)

    # --- Traitement de l'événement ---
    # On répond 200 immédiatement, le traitement se fait en tâche de fond
    if event_type != "transaction.success":
        return {"received": True}

    try:
        payload = await request.json() if not raw_body else __import__('json').loads(raw_body)
        data = payload.get("data", {})
        metadata = data.get("metadata") or {}
        payment_id = metadata.get("payment_id")

        if not payment_id:
            logger.info("Webhook SasPay : pas de payment_id dans metadata")
            return {"received": True}

        # Récupérer les paramètres en attente (si l'utilisateur n'est pas encore revenu)
        params = await database.pop_pending(payment_id)
        if params is None:
            # Déjà traité via le retour URL normal : idempotent, on ignore
            logger.info("Webhook SasPay : payment_id=%s déjà traité ou expiré", payment_id)
            return {"received": True}

        logger.info("Webhook SasPay : traitement différé pour payment_id=%s", payment_id)

        # Lancer l'analyse en tâche de fond
        async def _run_analysis():
            try:
                lookup = params.get("country_iso2") or params["country_name"]
                country_info = await fetch_country_info(lookup)
                ai_result = await analyze_sales_type(
                    user_prompt="",
                    country_name=country_info["name"]["common"],
                    country_info=country_info,
                    sale_type=params["sale_type"],
                    language=params["language"],
                )
                result_id = str(uuid.uuid4())
                await database.store_result(result_id, {
                    "country": {
                        "name":         country_info["name"]["common"],
                        "official":     country_info["name"]["official"],
                        "iso2":         country_info.get("iso2", ""),
                        "region":       country_info.get("region", "N/A"),
                        "subregion":    country_info.get("subregion", "N/A"),
                        "population":   country_info.get("population", 0),
                        "capital":      country_info.get("capital", ["N/A"])[0],
                        "flag":         country_info.get("flags", {}).get("emoji", ""),
                        "languages":    list(country_info.get("languages", {}).keys()),
                        "currencies":   [c for c in country_info.get("currencies", {}).keys()],
                        "income_level": country_info.get("income_level", "N/A"),
                        "gdp_pc":       country_info.get("gdp_pc", "N/A"),
                        "internet_users": country_info.get("internet_users", "N/A"),
                    },
                    "sale_type": params["sale_type"],
                    "analysis":  ai_result,
                    "language":  params["language"],
                })
                # Enregistrement anonyme dans l'historique
                try:
                    await database.record_analysis(
                        country=country_info["name"]["common"],
                        sale_type=params["sale_type"],
                        language=params["language"],
                        favorable=ai_result.get("favorable"),
                        success_rate=ai_result.get("success_rate"),
                    )
                except Exception:
                    logger.warning("Webhook : impossible d'enregistrer l'analyse dans l'historique.")
                logger.info("Webhook SasPay : analyse stockée sous result_id=%s", result_id)
            except Exception:
                logger.exception("Webhook SasPay : échec de l'analyse différée pour payment_id=%s", payment_id)

        asyncio.create_task(_run_analysis())

    except Exception:
        logger.exception("Webhook SasPay : erreur de traitement")

    return {"received": True}


# Point d'entree pour lancer le serveur directement avec python main.py
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)

