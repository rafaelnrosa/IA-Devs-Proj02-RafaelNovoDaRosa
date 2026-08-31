"""PDF export utility using ReportLab."""
from __future__ import annotations

import io
from datetime import datetime

from app.models.responses import Relatorio


def export_pdf(relatorio: Relatorio) -> bytes:
    """Generate a PDF from a Relatorio object.

    Args:
        relatorio: The financial analysis report.

    Returns:
        PDF content as bytes.

    Raises:
        Exception: If PDF generation fails.
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )
    from reportlab.lib import colors

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                            topMargin=2 * cm, bottomMargin=2 * cm)
    styles = getSampleStyleSheet()
    story = []

    # Title
    story.append(Paragraph("Relatório de Análise Financeira", styles["Title"]))
    story.append(Spacer(1, 0.5 * cm))

    # Summary table
    data = [
        ["Job ID", relatorio.job_id],
        ["Empresa", relatorio.empresa],
        ["Data da Análise", relatorio.data_analise.strftime("%Y-%m-%d %H:%M UTC") if isinstance(
            relatorio.data_analise, datetime) else str(relatorio.data_analise)],
        ["Status", relatorio.status],
        ["Fonte de Dados", relatorio.fonte_dados],
        ["Classificação de Risco", relatorio.risco],
    ]
    table = Table(data, colWidths=[5 * cm, 11 * cm])
    table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(table)
    story.append(Spacer(1, 0.5 * cm))

    # Metrics
    story.append(Paragraph("Métricas Financeiras", styles["Heading2"]))
    metrics_data = [
        ["Preço de Fechamento",
            f"R$ {relatorio.metricas.preco_fechamento:.2f}"],
        ["Volume", f"{relatorio.metricas.volume:,}"],
        ["Variação %",
            f"{relatorio.metricas.variacao_percentual:.2f}%" if relatorio.metricas.variacao_percentual is not None else "N/A"],
        ["P/E Ratio",
            f"{relatorio.metricas.pe_ratio:.2f}" if relatorio.metricas.pe_ratio is not None else "N/A"],
    ]
    m_table = Table(metrics_data, colWidths=[8 * cm, 8 * cm])
    m_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(m_table)
    story.append(Spacer(1, 0.5 * cm))

    # Anomalias
    story.append(Paragraph("Anomalias Detectadas", styles["Heading2"]))
    if relatorio.anomalias:
        for item in relatorio.anomalias:
            story.append(Paragraph(f"• {item}", styles["Normal"]))
    else:
        story.append(
            Paragraph("Nenhuma anomalia detectada.", styles["Normal"]))
    story.append(Spacer(1, 0.5 * cm))

    # Recomendações
    story.append(Paragraph("Recomendações", styles["Heading2"]))
    if relatorio.recomendacoes:
        for item in relatorio.recomendacoes:
            story.append(Paragraph(f"• {item}", styles["Normal"]))
    else:
        story.append(
            Paragraph("Nenhuma recomendação disponível.", styles["Normal"]))

    doc.build(story)
    buffer.seek(0)
    return buffer.read()
