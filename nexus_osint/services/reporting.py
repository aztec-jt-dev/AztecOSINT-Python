import os
from datetime import datetime, timezone
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle
from reportlab.lib import colors
import markdown

class ReportingService:
    @staticmethod
    def generate_dossier(case_name: str, case_data: dict, notes: list, entities: list, output_path: str):
        """
        Generates a professional PDF dossier for a case.
        """
        doc = SimpleDocTemplate(output_path, pagesize=letter)
        styles = getSampleStyleSheet()
        story = []

        # Title
        story.append(Paragraph(f"INTELLIGENCE DOSSIER: {case_name.upper()}", styles['Title']))
        story.append(Paragraph(f"Generated on: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC", styles['Normal']))
        story.append(Spacer(1, 20))

        # Case Summary
        story.append(Paragraph("CASE SUMMARY", styles['Heading2']))
        summary_text = f"<b>Description:</b> {case_data.get('description', 'N/A')}<br/>"
        summary_text += f"<b>Status:</b> {case_data.get('status', 'Active')}<br/>"
        story.append(Paragraph(summary_text, styles['Normal']))
        story.append(Spacer(1, 15))

        # Entities Table
        story.append(Paragraph("LINKED ENTITIES", styles['Heading2']))
        if entities:
            data = [["Type", "Name", "ID"]]
            for e in entities:
                name = e.get('names', [{}])[0].get('val', 'Unknown')
                data.append([e.get('type', ''), name, str(e.get('_id', ''))])
            
            t = Table(data, colWidths=[80, 250, 150])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0,0), (-1,-1), 1, colors.black)
            ]))
            story.append(t)
        else:
            story.append(Paragraph("No entities linked to this case.", styles['Italic']))
        story.append(Spacer(1, 20))

        # Case Notes (Markdown Rendered)
        story.append(PageBreak())
        story.append(Paragraph("CHRONOLOGICAL CASE NOTES", styles['Heading2']))
        
        if notes:
            for note in notes:
                author = note.get('author', 'Analyst')
                ts = note.get('timestamp', '')
                content_md = note.get('content', '')
                
                # Convert Markdown to basic HTML for ReportLab (Simple conversion)
                content_html = markdown.markdown(content_md)
                
                header = f"<b>{author}</b> ({ts}):"
                story.append(Paragraph(header, styles['Normal']))
                story.append(Paragraph(content_html, styles['Normal']))
                story.append(Spacer(1, 10))
        else:
            story.append(Paragraph("No notes available for this case.", styles['Italic']))

        # Build PDF
        doc.build(story)
        return output_path
