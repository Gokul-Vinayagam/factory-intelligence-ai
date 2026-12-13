"""Original reproducible SVG identity and exact architecture diagrams."""

from html import escape

from core.config import ROOT


def text(x, y, value, size=20, color="#e8eff7", weight=400):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" font-family="Arial,sans-serif">{escape(value)}</text>'


def box(x, y, width, height, color="#111f32"):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="14" fill="{color}"/>'


def svg(width, height, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img"><rect width="100%" height="100%" fill="#09121f"/>{body}</svg>'


def line(x, y, end_x, end_y):
    return f'<path d="M{x} {y} L{end_x} {end_y}" stroke="#34d3bd" stroke-width="2"/><circle cx="{end_x}" cy="{end_y}" r="4" fill="#34d3bd"/>'


def main():
    folder = ROOT / "assets"
    folder.mkdir(exist_ok=True)
    icon = (
        box(0, 0, 112, 112)
        + '<path d="M26 82V47l20-12v15l20-12v44M66 58h18v24M78 23v25" fill="none" stroke="#34d3bd" stroke-width="7" stroke-linejoin="round"/><circle cx="80" cy="20" r="5" fill="#69a7ff"/>'
    )
    (folder / "logo.svg").write_text(svg(112, 112, icon))
    body = f'<g transform="translate(54 54)">{icon}</g>'
    body += text(196, 91, "FACTORY INTELLIGENCE AI", 40, weight=700)
    body += text(198, 132, "Evidence-first maintenance intelligence", 24, "#9bb0c6")
    body += text(56, 234, "Turn incident history into a better investigation.", 30, weight=700)
    body += text(
        56,
        279,
        "AI-powered industrial breakdown intelligence & predictive maintenance assistant",
        20,
        "#9bb0c6",
    )
    body += text(
        56,
        315,
        "Retrieval + evidence-derived downtime · No validated failure forecasting",
        18,
        "#9bb0c6",
    )
    for x, label in [(56, "CNC"), (242, "CONVEYORS"), (428, "PRESSES"), (614, "COMPRESSORS")]:
        body += box(x, 350, 168, 45) + text(x + 16, 379, label, 14, "#34d3bd", 700)
    body += text(1060, 382, "SYNTHETIC DEMO", 13, "#34d3bd", 700)
    (folder / "hero.svg").write_text(svg(1280, 440, body))
    body = text(40, 52, "A small, explicit architecture", 28, weight=700)
    for x, y, title, sub in [
        (40, 100, "Technician dashboard", "Streamlit · six pages"),
        (400, 100, "Validated API", "FastAPI · Pydantic"),
        (760, 100, "Evidence engine", "Filters · rank · abstain"),
        (400, 310, "Local embeddings", "Hash / MiniLM + cache"),
        (760, 310, "Incident repository", "SQLite / Astra vector collection"),
    ]:
        body += (
            box(x, y, 310, 116)
            + text(x + 20, y + 42, title, 23, weight=700)
            + text(x + 20, y + 78, sub, 17, "#9bb0c6")
        )
    body += (
        line(350, 158, 400, 158)
        + line(710, 158, 760, 158)
        + line(850, 216, 850, 310)
        + line(780, 216, 620, 310)
    )
    body += text(
        40,
        485,
        "Optional LLM selects retrieved IDs. Actions and downtime remain evidence-derived.",
        18,
        "#9bb0c6",
    )
    (folder / "architecture.svg").write_text(svg(1120, 535, body))
    body = text(40, 50, "From symptom to a cited evidence brief", 28, weight=700)
    for i, (title, subtitle) in enumerate(
        [
            ("01  Validate & normalize", "Bounded query and metadata filters"),
            ("02  Embed & retrieve", "Cached vectors; filtered candidate search"),
            ("03  Rank & gate evidence", "Cosine threshold + lexical reranking"),
            ("04  Compose & validate", "Retrieved citations; observed downtime"),
        ]
    ):
        y = 90 + i * 120
        body += (
            box(40, y, 600, 92)
            + text(62, y + 35, title, 21, weight=700)
            + text(62, y + 66, subtitle, 17, "#9bb0c6")
        )
        if i < 3:
            body += line(340, y + 92, 340, y + 120)
    body += (
        box(710, 330, 330, 110)
        + text(730, 369, "No close match?", 24, "#34d3bd", 700)
        + text(730, 404, "Abstain. No invented diagnosis.", 17, "#9bb0c6")
        + line(640, 375, 710, 375)
    )
    body += text(
        40,
        600,
        "Synthetic evidence is labelled. Qualified personnel must validate maintenance decisions.",
        18,
        "#9bb0c6",
    )
    (folder / "rag-pipeline.svg").write_text(svg(1100, 640, body))
    print("Created four reproducible SVG assets")


if __name__ == "__main__":
    main()
