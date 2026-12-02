import os
from collections.abc import Sequence
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont, TTFError
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import City, Country, Trip, TripCity, TripPlanItem
from app.services.trip_access import require_trip_access


INK = colors.HexColor("#183936")
ACCENT = colors.HexColor("#306E66")
MUTED = colors.HexColor("#536D68")
PALE = colors.HexColor("#EAF3EF")


@lru_cache(maxsize=1)
def register_fonts() -> None:
    fonts = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    default_regular = fonts / "DejaVuSans.ttf"
    default_bold = fonts / "DejaVuSans-Bold.ttf"
    try:
        pdfmetrics.registerFont(TTFont("TravelBook", os.getenv("PDF_FONT_REGULAR", str(default_regular))))
        pdfmetrics.registerFont(TTFont("TravelBookBold", os.getenv("PDF_FONT_BOLD", str(default_bold))))
    except (OSError, TTFError) as error:
        raise ApiError(503, "pdf_fonts_unavailable", "PDF export fonts are unavailable") from error


def paragraph(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def decorate_page(canvas, document) -> None:
    width, height = A4
    canvas.saveState()
    canvas.setFillColor(ACCENT)
    canvas.rect(0, height - 8, width, 8, fill=1, stroke=0)
    canvas.setStrokeColor(PALE)
    canvas.line(48, 48, width - 48, 48)
    canvas.setFillColor(MUTED)
    canvas.setFont("TravelBook", 9)
    canvas.drawString(48, 32, "TravelBook  /  Путеводитель")
    canvas.drawRightString(width - 48, 32, f"{document.page}")
    canvas.restoreState()


def export_trip_pdf(db: Session, user_id: int, trip_id: int) -> bytes:
    trip, _ = require_trip_access(db, user_id, trip_id, "read")
    destinations = db.execute(
        select(Country.name, City.name)
        .join(City, City.country_id == Country.id)
        .join(TripCity, TripCity.city_id == City.id)
        .where(TripCity.trip_id == trip_id)
        .order_by(Country.name, City.name, City.id)
    ).all()
    plan = db.scalars(
        select(TripPlanItem).where(TripPlanItem.trip_id == trip_id).order_by(
            TripPlanItem.day_date, case((TripPlanItem.starts_at.is_(None), 1), else_=0),
            TripPlanItem.starts_at, TripPlanItem.id,
        )
    ).all()
    return render_trip_pdf(trip, [(country, city) for country, city in destinations], plan)


def render_trip_pdf(
    trip: Trip, destinations: Sequence[tuple[str, str]], plan: Sequence[TripPlanItem]
) -> bytes:
    register_fonts()
    body = ParagraphStyle("Body", fontName="TravelBook", fontSize=11, leading=17, textColor=INK, spaceAfter=7)
    heading = ParagraphStyle(
        "Heading", parent=body, fontName="TravelBookBold", fontSize=16, leading=22,
        textColor=ACCENT, spaceBefore=18, keepWithNext=True,
    )
    eyebrow = ParagraphStyle("Eyebrow", parent=body, fontName="TravelBookBold", textColor=ACCENT)
    title = ParagraphStyle(
        "Title", parent=body, fontName="TravelBookBold", fontSize=30, leading=36, spaceAfter=18,
    )
    facts = ParagraphStyle(
        "Facts", parent=body, backColor=PALE, borderPadding=12, spaceBefore=8, spaceAfter=10,
    )
    day = ParagraphStyle("Day", parent=heading, fontSize=12, leading=17, spaceBefore=9)
    notes = ParagraphStyle("Notes", parent=body, textColor=MUTED, leftIndent=12)

    dates = (
        f"{trip.start_date:%d.%m.%Y} — {trip.end_date:%d.%m.%Y}"
        if trip.start_date and trip.end_date else "Не указаны"
    )
    budget = f"{trip.budget:,.2f} {trip.currency}".replace(",", " ") if trip.budget is not None else (
        f"Не указан  /  Валюта: {trip.currency}"
    )
    story = [
        paragraph("TRAVELBOOK  /  ПУТЕВОДИТЕЛЬ", eyebrow),
        paragraph(trip.title, title),
        paragraph("Маршрут", heading),
        paragraph("\n".join(f"{country} — {city}" for country, city in destinations) or "Не указан", body),
        paragraph(f"Даты: {dates}\nБюджет: {budget}", facts),
        paragraph("О путешествии", heading),
        paragraph(trip.description or "Описание пока не добавлено.", body),
    ]
    if plan:
        story.append(paragraph("Программа по дням", heading))
        current_day = None
        for item in plan:
            if item.day_date != current_day:
                current_day = item.day_date
                story.append(paragraph(f"{current_day:%d.%m.%Y}", day))
            time = f"{item.starts_at:%H:%M}  /  " if item.starts_at else ""
            story.append(paragraph(time + item.title, body))
            if item.notes:
                story.append(paragraph(item.notes, notes))
    story.append(Spacer(1, 8))
    output = BytesIO()
    document = SimpleDocTemplate(
        output, pagesize=A4, leftMargin=48, rightMargin=48, topMargin=46,
        bottomMargin=60, title=trip.title, author="TravelBook",
    )
    document.build(story, onFirstPage=decorate_page, onLaterPages=decorate_page)
    return output.getvalue()
