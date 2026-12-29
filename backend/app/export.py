import io
import textwrap

from fastapi import Response
from reportlab.pdfgen import canvas


def download(run, report, sources, fmt):
    lines = [f"# Investigation {run['id']} ({run['mode']})"]
    for key, value in report.items():
        lines += ["", "## " + key.replace("_", " ").title()]
        for item in value if isinstance(value, list) else [value]:
            if isinstance(item, dict):
                item = (
                    item["description"] + " [" + ", ".join(item["evidence_ids"]) + "]"
                )
            lines.append(str(item or "Insufficient evidence"))
    lines += ["", "## Sources"] + [
        e["code"] + " " + e["source"]["text"] for e in sources
    ]
    data = "\n".join(lines)
    if fmt == "pdf":
        stream = io.BytesIO()
        pdf = canvas.Canvas(stream, pagesize=(612, 792))
        y = 745
        for line in data.splitlines():
            for chunk in textwrap.wrap(line, 85) or [""]:
                if y < 48:
                    pdf.showPage()
                    y = 745
                pdf.setFont(
                    "Helvetica-Bold" if chunk.startswith("#") else "Helvetica", 11
                )
                pdf.drawString(42, y, chunk.lstrip("# "))
                y -= 16
        pdf.save()
        data = stream.getvalue()
    return Response(
        data,
        media_type="application/pdf" if fmt == "pdf" else "text/markdown",
        headers={
            "Content-Disposition": f"attachment; filename=investigation-{run['id']}.{fmt}"
        },
    )
