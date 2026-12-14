#!/usr/bin/env python3
"""
Rapport quotidien NetOps — génère le PDF et l'envoie par email.
"""
import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from dotenv import load_dotenv

load_dotenv()

SMTP_HOST     = "smtp.gmail.com"
SMTP_PORT     = 587
SMTP_USER     = "netops@example.com"
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD")
EMAIL_TO      = "netops@example.com"


def send_email_with_pdf(pdf_path: str):
    if not SMTP_PASSWORD:
        print("[ERREUR] SMTP_PASSWORD absent — abandon.")
        return False

    date_str  = datetime.now().strftime("%d/%m/%Y")
    heure_str = datetime.now().strftime("%H:%M")

    msg = MIMEMultipart()
    msg["Subject"] = f"Rapport NetOps — {date_str}"
    msg["From"]    = SMTP_USER
    msg["To"]      = EMAIL_TO

    body = f"""
    <html>
    <body style="font-family:Arial,sans-serif;background:#EEF2F0;margin:0;padding:20px;">
      <div style="max-width:600px;margin:0 auto;background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,0.1);">
        <div style="background:#176543;padding:24px 30px;">
          <h1 style="color:#fff;margin:0;font-size:20px;">📊 Rapport NetOps Quotidien</h1>
          <p style="color:#E6F7EE;margin:6px 0 0;font-size:13px;">{date_str} à {heure_str} — OCP Group / Site Gantour</p>
        </div>
        <div style="padding:24px 30px;">
          <p style="color:#0F172A;font-size:14px;">Bonjour,</p>
          <p style="color:#475569;font-size:13px;">
            Veuillez trouver ci-joint le rapport quotidien de supervision de l'infrastructure réseau OCP Gantour.<br><br>
            Ce rapport contient :
          </p>
          <ul style="color:#475569;font-size:13px;line-height:1.8;">
            <li>Résumé exécutif (équipements actifs, uptime, alertes)</li>
            <li>Inventaire complet des équipements réseau</li>
            <li>Statistiques Ansible (backups, rollbacks, scans)</li>
            <li>Derniers backups effectués</li>
            <li>Alertes actives Alertmanager</li>
          </ul>
          <p style="color:#475569;font-size:13px;">Cordialement,<br><strong style="color:#176543;">Plateforme NetOps Central — OCP Gantour</strong></p>
        </div>
        <div style="background:#EEF2F0;padding:14px 30px;text-align:center;border-top:1px solid #E2E8E4;">
          <p style="color:#94A3B8;font-size:11px;margin:0;">Rapport généré automatiquement — NetOps Central — OCP Group / Site Gantour</p>
        </div>
      </div>
    </body>
    </html>
    """

    msg.attach(MIMEText(body, "html"))

    # Pièce jointe PDF
    with open(pdf_path, "rb") as f:
        pdf_attachment = MIMEApplication(f.read(), _subtype="pdf")
        pdf_attachment.add_header(
            "Content-Disposition", "attachment",
            filename=f"rapport-netops-{datetime.now().strftime('%Y%m%d')}.pdf"
        )
        msg.attach(pdf_attachment)

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_USER, EMAIL_TO, msg.as_string())
        print("[OK] Email envoyé avec succès.")
        return True
    except smtplib.SMTPException as e:
        print(f"[ERREUR] Envoi SMTP échoué: {e}")
        return False


def main():
    print("Génération du rapport PDF...")
    import sys
    sys.path.insert(0, '/app')
    from reporting.generate_pdf import generate_pdf
    pdf_path = generate_pdf("/tmp/rapport-netops.pdf")
    print(f"PDF généré : {pdf_path}")
    print("Envoi de l'email...")
    send_email_with_pdf(pdf_path)


if __name__ == "__main__":
    main()
