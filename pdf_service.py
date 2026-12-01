# ============================================================
# pdf_service.py - Generation du rapport PDF d'une analyse
# Bibliotheque : reportlab (polices Helvetica integrees, aucun
#                fichier de police a deployer)
# ============================================================

import io
import unicodedata
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ACCENT = colors.HexColor("#6c63ff")
GREEN = colors.HexColor("#0a9f80")
RED = colors.HexColor("#d63b3b")
MUTED = colors.HexColor("#5f6488")
LIGHT = colors.HexColor("#eef0fb")

LABELS = {
    "fr": {
        "title": "Rapport d'analyse de vente",
        "generated": "Généré le",
        "country": "Pays",
        "region": "Région",
        "capital": "Capitale",
        "population": "Population",
        "languages": "Langues",
        "currencies": "Monnaie",
        "income": "Niveau de revenu",
        "gdp": "PIB par habitant",
        "internet": "Internautes",
        "sale_type": "Type de vente analysé",
        "estimation": "Estimation indicative",
        "success": "Taux de succès",
        "failure": "Taux d'échec",
        "fav_yes": "Verdict : ce type de vente est favorable dans ce pays.",
        "fav_no": "Verdict : ce type de vente est peu favorable dans ce pays.",
        "analysis": "Analyse",
        "opportunities": "Opportunités",
        "risks": "Risques",
        "factors": "Facteurs clés",
        "reco": "Recommandation",
        "disclaimer": (
            "Indice généré par l'IA : ce n'est ni une probabilité statistique "
            "ni une garantie de résultat."
        ),
        "page": "Page",
    },
    "en": {
        "title": "Sales Analysis Report",
        "generated": "Generated on",
        "country": "Country",
        "region": "Region",
        "capital": "Capital",
        "population": "Population",
        "languages": "Languages",
        "currencies": "Currency",
        "income": "Income level",
        "gdp": "GDP per capita",
        "internet": "Internet users",
        "sale_type": "Sales type analyzed",
        "estimation": "Indicative estimate",
        "success": "Success rate",
        "failure": "Failure rate",
        "fav_yes": "Verdict: this sales type is favorable in this country.",
        "fav_no": "Verdict: this sales type is not very favorable in this country.",
        "analysis": "Analysis",
        "opportunities": "Opportunities",
        "risks": "Risks",
        "factors": "Key factors",
        "reco": "Recommendation",
        "disclaimer": (
            "AI-generated index: this is not a statistical probability "
            "or a guarantee of results."
        ),
        "page": "Page",
    },
}


def safe(value, max_len: int = 2000) -> str:
    """
    Rend un texte sur pour reportlab :
    - convertit en str et tronque
    - garde uniquement les caracteres supportes par Helvetica (cp1252) ;
      les accents sont conserves, les emojis/caracteres exotiques sont
      remplaces par leur version sans accent ou supprimes
    - echappe &, <, > car Paragraph interprete un mini-XML
    """
    text = "" if value is None else str(value)[:max_len]
    out = []
    for ch in text:
        try:
            ch.encode("cp1252")
            out.append(ch)
        except UnicodeEncodeError:
            base = unicodedata.normalize("NFKD", ch)
            base = "".join(c for c in base if not unicodedata.combining(c))
            try:
                base.encode("cp1252")
                out.append(base)
            except UnicodeEncodeError:
                pass  # emoji, drapeau, etc. : ignores
    return escape("".join(out).strip())


def _as_list(value, limit: int = 15) -> list:
    return list(value)[:limit] if isinstance(value, (list, tuple)) else []


def _pct(value) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return 0


def _fmt_number(value, locale: str, decimals: int = 0, suffix: str = "") -> str:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return "N/A"
    text = f"{value:,.{decimals}f}"
    if locale == "fr":
        text = text.replace(",", " ").replace(".", ",")
        text = text.replace(" ", "\u00a0")
    return text + suffix


def _bar(label: str, percent: int, color) -> Drawing:
    width, height = 220, 22
    d = Drawing(width, height + 14)
    d.add(String(0, height + 3, f"{label} : {percent}%", fontName="Helvetica-Bold",
                 fontSize=9, fillColor=MUTED))
    d.add(Rect(0, 0, width, height - 8, fillColor=LIGHT, strokeColor=None))
    d.add(Rect(0, 0, width * percent / 100, height - 8, fillColor=color, strokeColor=None))
    return d


def generate_sales_pdf(data: dict, language: str = "fr") -> bytes:
    """Construit le PDF a partir de la reponse de /api/analyze et le retourne en bytes."""
    lang = language if language in LABELS else "fr"
    L = LABELS[lang]

    country = data.get("country") or {}
    analysis = data.get("analysis") or {}
    sale_type = data.get("sale_type", "")

    # ---------- Styles ----------
    base = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=base["Normal"], fontName="Helvetica",
                          fontSize=10, leading=15)
    small = ParagraphStyle("small", parent=body, fontSize=8, leading=11, textColor=MUTED)
    title = ParagraphStyle("title", parent=base["Title"], fontName="Helvetica-Bold",
                           fontSize=22, leading=26, textColor=ACCENT, alignment=TA_CENTER)
    subtitle = ParagraphStyle("subtitle", parent=body, alignment=TA_CENTER, textColor=MUTED)
    h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=13,
                        leading=17, textColor=ACCENT, spaceBefore=14, spaceAfter=6)
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=14, bulletIndent=2,
                            spaceAfter=3)
    verdict_ok = ParagraphStyle("vok", parent=body, fontName="Helvetica-Bold", textColor=GREEN)
    verdict_ko = ParagraphStyle("vko", parent=body, fontName="Helvetica-Bold", textColor=RED)

    story = []

    # ---------- En-tete ----------
    story.append(Paragraph(safe(L["title"]), title))
    story.append(Paragraph(
        f"{safe(country.get('name', ''))} &mdash; {safe(sale_type)}", subtitle))
    story.append(Paragraph(
        f"{L['generated']} {datetime.now().strftime('%d/%m/%Y' if lang == 'fr' else '%Y-%m-%d')}",
        subtitle))
    story.append(Spacer(1, 12))

    # ---------- Fiche pays ----------
    languages = ", ".join(safe(x) for x in _as_list(country.get("languages"))) or "N/A"
    currencies = ", ".join(safe(x) for x in _as_list(country.get("currencies"))) or "N/A"
    region = " - ".join(
        safe(x) for x in (country.get("region"), country.get("subregion")) if x and x != "N/A"
    ) or "N/A"

    rows = [
        (L["country"], safe(country.get("name")) or "N/A"),
        (L["region"], region),
        (L["capital"], safe(country.get("capital")) or "N/A"),
        (L["population"], _fmt_number(country.get("population"), lang)),
        (L["languages"], languages),
        (L["currencies"], currencies),
        (L["income"], safe(country.get("income_level")) or "N/A"),
        (L["gdp"], _fmt_number(country.get("gdp_pc"), lang, 0, " USD")),
        (L["internet"], _fmt_number(country.get("internet_users"), lang, 1, " %")),
    ]
    table_data = [
        [Paragraph(f"<b>{safe(k)}</b>", body), Paragraph(v, body)] for k, v in rows
    ]
    table = Table(table_data, colWidths=[5 * cm, 11.5 * cm])
    table.setStyle(TableStyle([
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#d8dbef")),
    ]))
    story.append(table)

    # ---------- Estimation ----------
    success = _pct(analysis.get("success_rate"))
    failure = _pct(analysis.get("failure_rate"))
    favorable = bool(analysis.get("favorable"))

    story.append(KeepTogether([
        Paragraph(f"{safe(L['estimation'])} - {safe(sale_type)}", h2),
        Paragraph(safe(L["disclaimer"]), small),
        Spacer(1, 6),
        Table([[_bar(L["success"], success, GREEN), _bar(L["failure"], failure, RED)]],
              colWidths=[8.4 * cm, 8.4 * cm]),
        Spacer(1, 4),
        Paragraph(safe(L["fav_yes"] if favorable else L["fav_no"]),
                  verdict_ok if favorable else verdict_ko),
    ]))

    # ---------- Sections texte ----------
    story.append(Paragraph(safe(L["analysis"]), h2))
    story.append(Paragraph(safe(analysis.get("analysis")) or "N/A", body))

    def bullets(heading, items):
        block = [Paragraph(safe(heading), h2)]
        for item in _as_list(items):
            block.append(Paragraph(safe(item), bullet, bulletText="\u2022"))
        story.append(KeepTogether(block))

    bullets(L["opportunities"], analysis.get("opportunities"))
    bullets(L["risks"], analysis.get("risks"))
    bullets(L["factors"], analysis.get("key_factors"))

    story.append(Paragraph(safe(L["reco"]), h2))
    story.append(Paragraph(safe(analysis.get("recommendation")) or "N/A", body))

    # ---------- Pied de page ----------
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(2 * cm, 1.2 * cm, "Sales Advisor")
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"{L['page']} {doc.page}")
        canvas.restoreState()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
        title=f"{L['title']} - {country.get('name', '')}", author="Sales Advisor",
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()