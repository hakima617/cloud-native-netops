#!/usr/bin/env python3
import os, requests, glob
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor, white
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_LEFT

PRIMARY    = HexColor('#176543')
ACCENT     = HexColor('#00A950')
BG_ACCENT  = HexColor('#E6F7EE')
RED        = HexColor('#DC2626')
ORANGE     = HexColor('#D97706')
TEXT_DARK  = HexColor('#0F172A')
TEXT_GRAY  = HexColor('#475569')
TEXT_MUTED = HexColor('#94A3B8')
BORDER     = HexColor('#E2E8E4')
BG_PAGE    = HexColor('#EEF2F0')
SURFACE    = HexColor('#FFFFFF')

PROMETHEUS_URL   = "http://prometheus-service.monitoring.svc.cluster.local:9090"
ALERTMANAGER_URL = "http://alertmanager-service.monitoring.svc.cluster.local:9093"

def prometheus_query(promql):
    try:
        resp = requests.get(f"{PROMETHEUS_URL}/api/v1/query", params={"query": promql}, timeout=5)
        data = resp.json()
        if data.get("status") == "success":
            return data["data"]["result"]
        return []
    except Exception:
        return []

def get_alertes():
    try:
        resp = requests.get(f"{ALERTMANAGER_URL}/api/v2/alerts", timeout=5)
        return [a for a in resp.json() if a.get("status", {}).get("state") == "active"]
    except Exception:
        return []

def get_equipements():
    try:
        import sys
        sys.path.insert(0, '/app')
        from database import lister_equipements
        return lister_equipements()
    except Exception:
        return []

def get_derniers_backups():
    try:
        backups_dir = "/app/ansible/backups"
        fichiers = sorted(glob.glob(f"{backups_dir}/*.conf"), key=os.path.getmtime, reverse=True)[:5]
        result = []
        for f in fichiers:
            nom = os.path.basename(f)
            parties = nom.rsplit(".", 1)[0].rsplit("_", 2)
            if len(parties) == 3:
                eq, d, h = parties
                horodatage = f"{d[6:8]}/{d[4:6]}/{d[0:4]} {h[0:2]}:{h[2:4]}"
            else:
                eq, horodatage = nom, "Inconnu"
            result.append({"equipement": eq, "date": horodatage, "taille": round(os.path.getsize(f)/1024, 1)})
        return result
    except Exception:
        return []

def generate_pdf(output_path="/tmp/netops_report.pdf"):
    doc = SimpleDocTemplate(output_path, pagesize=A4,
        rightMargin=1.8*cm, leftMargin=1.8*cm,
        topMargin=1.5*cm, bottomMargin=1.5*cm,
        title="Rapport NetOps — OCP Group")
    elements = []
    W = 17.4 * cm

    def ps(name, **kw):
        return ParagraphStyle(name, **kw)

    s_title  = ps('title',  fontSize=20, textColor=white,      fontName='Helvetica-Bold')
    s_sub    = ps('sub',    fontSize=9,  textColor=BG_ACCENT,  fontName='Helvetica')
    s_h2     = ps('h2',     fontSize=12, textColor=PRIMARY,    fontName='Helvetica-Bold', spaceBefore=14, spaceAfter=6)
    s_normal = ps('normal', fontSize=9,  textColor=TEXT_DARK,  fontName='Helvetica')
    s_bold   = ps('bold',   fontSize=9,  textColor=TEXT_DARK,  fontName='Helvetica-Bold')
    s_center = ps('center', fontSize=9,  textColor=TEXT_DARK,  fontName='Helvetica', alignment=TA_CENTER)
    s_footer = ps('footer', fontSize=8,  textColor=TEXT_MUTED, fontName='Helvetica', alignment=TA_CENTER)
    s_muted  = ps('muted',  fontSize=8,  textColor=TEXT_GRAY,  fontName='Helvetica')

    date_str = datetime.now().strftime("%d/%m/%Y à %H:%M")

    # HEADER
    header = Table([[
        Paragraph("<b>Rapport NetOps</b>", s_title),
        Paragraph(f"<b>{date_str}</b><br/>OCP Group — Site Gantour<br/>Plateforme Cloud-Native NetOps", s_sub)
    ]], colWidths=[9*cm, 8.4*cm])
    header.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), PRIMARY),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 18),
        ('RIGHTPADDING', (0,0), (-1,-1), 18),
        ('TOPPADDING', (0,0), (-1,-1), 18),
        ('BOTTOMPADDING', (0,0), (-1,-1), 18),
        ('ALIGN', (1,0), (1,0), 'RIGHT'),
    ]))
    elements.append(header)
    elements.append(Spacer(1, 0.4*cm))

    # MÉTRIQUES
    actifs_r     = prometheus_query("netops_equipements_actifs")
    inactifs_r   = prometheus_query("netops_equipements_inactifs")
    scans_r      = prometheus_query("netops_scans_total")
    backups_ok_r = prometheus_query('sum(netops_backups_total{statut="succes"})')
    backups_ko_r = prometheus_query('sum(netops_backups_total{statut="echec"})')
    rollbacks_r  = prometheus_query('netops_rollbacks_total{statut="succes"}')
    rollbacks_ko_r = prometheus_query('netops_rollbacks_total{statut="echec"}')
    up_targets_r = prometheus_query("up")
    alertes      = get_alertes()
    equipements  = get_equipements()
    derniers_bk  = get_derniers_backups()

    nb_actifs    = int(float(actifs_r[0]["value"][1]))     if actifs_r    else 0
    nb_inactifs  = int(float(inactifs_r[0]["value"][1]))   if inactifs_r  else 0
    nb_scans     = int(float(scans_r[0]["value"][1]))      if scans_r     else 0
    nb_bk_ok     = int(float(backups_ok_r[0]["value"][1])) if backups_ok_r else 0
    nb_bk_ko     = int(float(backups_ko_r[0]["value"][1])) if backups_ko_r else 0
    nb_rollbacks = int(float(rollbacks_r[0]["value"][1]))  if rollbacks_r else 0
    nb_rollbacks_ko = int(float(rollbacks_ko_r[0]["value"][1])) if rollbacks_ko_r else 0
    nb_up        = sum(1 for r in up_targets_r if r["value"][1] == "1")
    nb_total_t   = len(up_targets_r)
    total_eq     = nb_actifs + nb_inactifs
    uptime_pct   = round((nb_actifs / total_eq) * 100, 1) if total_eq > 0 else 0

    # 1. RÉSUMÉ EXÉCUTIF
    elements.append(Paragraph("1. Résumé exécutif", s_h2))
    elements.append(HRFlowable(width=W, thickness=1, color=BG_ACCENT, spaceAfter=6))
    kpi = Table([
        [Paragraph('<b>Équipements actifs</b>', s_center), Paragraph('<b>Équipements inactifs</b>', s_center),
         Paragraph('<b>Uptime global</b>', s_center), Paragraph('<b>Alertes actives</b>', s_center)],
        [Paragraph(f'<font size=16 color="#00A950"><b>{nb_actifs}</b></font>', s_center),
         Paragraph(f'<font size=16 color="#DC2626"><b>{nb_inactifs}</b></font>', s_center),
         Paragraph(f'<font size=16 color="#00A950"><b>{uptime_pct}%</b></font>', s_center),
         Paragraph(f'<font size=16 color="{"#DC2626" if alertes else "#00A950"}"><b>{len(alertes)}</b></font>', s_center)],
    ], colWidths=[W/4]*4)
    kpi.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),PRIMARY),('TEXTCOLOR',(0,0),(-1,0),white),
        ('BACKGROUND',(0,1),(-1,1),BG_PAGE),('ALIGN',(0,0),(-1,-1),'CENTER'),
        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('TOPPADDING',(0,0),(-1,-1),10),
        ('BOTTOMPADDING',(0,0),(-1,-1),10),('GRID',(0,0),(-1,-1),0.5,BORDER),
    ]))
    elements.append(kpi)
    elements.append(Spacer(1, 0.3*cm))

    # 2. INVENTAIRE
    elements.append(Paragraph("2. Inventaire des équipements réseau", s_h2))
    elements.append(HRFlowable(width=W, thickness=1, color=BG_ACCENT, spaceAfter=6))
    if equipements:
        inv = [[Paragraph('<b>Équipement</b>',s_bold),Paragraph('<b>Adresse IP</b>',s_bold),
                Paragraph('<b>Type</b>',s_bold),Paragraph('<b>VLAN</b>',s_bold),Paragraph('<b>Statut</b>',s_bold)]]
        for eq in equipements:
            ips   = eq[2] if isinstance(eq[2],list) else [eq[2]]
            vlans = [v for v in (eq[3] if isinstance(eq[3],list) else [eq[3]]) if v and 'Lien' not in str(v)]
            statut= str(eq[6]) if len(eq)>6 else "N/A"
            sc    = "#00A950" if statut=='actif' else "#DC2626"
            inv.append([
                Paragraph(f'<b>{eq[0]}</b>',s_normal),
                Paragraph(f'<font color="#176543">{", ".join(str(i) for i in ips)}</font>',s_normal),
                Paragraph(str(eq[1]),s_normal),
                Paragraph(", ".join(str(v) for v in set(vlans)) or "—",s_normal),
                Paragraph(f'<font color="{sc}"><b>{statut}</b></font>',s_normal),
            ])
        t=Table(inv,colWidths=[4.2*cm,3.2*cm,3.8*cm,4.4*cm,1.8*cm])
        t.setStyle(TableStyle([
            ('BACKGROUND',(0,0),(-1,0),PRIMARY),('TEXTCOLOR',(0,0),(-1,0),white),
            ('FONTSIZE',(0,0),(-1,-1),8),('ALIGN',(0,0),(-1,-1),'LEFT'),
            ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('TOPPADDING',(0,0),(-1,-1),6),
            ('BOTTOMPADDING',(0,0),(-1,-1),6),('LEFTPADDING',(0,0),(-1,-1),5),
            ('ROWBACKGROUNDS',(0,1),(-1,-1),[SURFACE,BG_PAGE]),('GRID',(0,0),(-1,-1),0.4,BORDER),
        ]))
        elements.append(t)
    elements.append(Spacer(1, 0.3*cm))

    # 3. ANSIBLE
    elements.append(Paragraph("3. Automatisation Ansible", s_h2))
    elements.append(HRFlowable(width=W, thickness=1, color=BG_ACCENT, spaceAfter=6))
    ans=Table([
        [Paragraph('<b>Backups réussis</b>',s_center),Paragraph('<b>Backups échoués</b>',s_center),
         Paragraph('<b>Rollbacks réussis</b>',s_center),Paragraph('<b>Rollbacks échoués</b>',s_center),
         Paragraph('<b>Scans réseau</b>',s_center)],
        [Paragraph(f'<font size=14 color="#00A950"><b>{nb_bk_ok}</b></font>',s_center),
         Paragraph(f'<font size=14 color="#DC2626"><b>{nb_bk_ko}</b></font>',s_center),
         Paragraph(f'<font size=14 color="#00A950"><b>{nb_rollbacks}</b></font>',s_center),
         Paragraph(f'<font size=14 color="#DC2626"><b>{nb_rollbacks_ko}</b></font>',s_center),
         Paragraph(f'<font size=14 color="#176543"><b>{nb_scans}</b></font>',s_center)],
    ],colWidths=[W/5]*5)
    ans.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),PRIMARY),('TEXTCOLOR',(0,0),(-1,0),white),
        ('BACKGROUND',(0,1),(-1,1),BG_PAGE),('ALIGN',(0,0),(-1,-1),'CENTER'),
        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('TOPPADDING',(0,0),(-1,-1),10),
        ('BOTTOMPADDING',(0,0),(-1,-1),10),('GRID',(0,0),(-1,-1),0.5,BORDER),
    ]))
    elements.append(ans)
    elements.append(Spacer(1, 0.3*cm))

    # 4. DERNIERS BACKUPS
    elements.append(Paragraph("4. Derniers backups effectués", s_h2))
    elements.append(HRFlowable(width=W, thickness=1, color=BG_ACCENT, spaceAfter=6))
    if derniers_bk:
        bk=[[Paragraph('<b>Équipement</b>',s_bold),Paragraph('<b>Date / Heure</b>',s_bold),Paragraph('<b>Taille</b>',s_bold)]]
        for b in derniers_bk:
            bk.append([Paragraph(f'<font color="#176543"><b>{b["equipement"]}</b></font>',s_normal),
                       Paragraph(b["date"],s_normal),Paragraph(f'{b["taille"]} Ko',s_normal)])
        t=Table(bk,colWidths=[7*cm,6*cm,4.4*cm])
        t.setStyle(TableStyle([
            ('BACKGROUND',(0,0),(-1,0),PRIMARY),('TEXTCOLOR',(0,0),(-1,0),white),
            ('FONTSIZE',(0,0),(-1,-1),9),('ALIGN',(0,0),(-1,-1),'LEFT'),
            ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('TOPPADDING',(0,0),(-1,-1),7),
            ('BOTTOMPADDING',(0,0),(-1,-1),7),('LEFTPADDING',(0,0),(-1,-1),6),
            ('ROWBACKGROUNDS',(0,1),(-1,-1),[SURFACE,BG_PAGE]),('GRID',(0,0),(-1,-1),0.4,BORDER),
        ]))
        elements.append(t)
    else:
        elements.append(Paragraph("Aucun backup disponible.", s_normal))
    elements.append(Spacer(1, 0.3*cm))

    # 5. ALERTES
    elements.append(Paragraph("5. Alertes actives (Alertmanager)", s_h2))
    elements.append(HRFlowable(width=W, thickness=1, color=BG_ACCENT, spaceAfter=6))
    if alertes:
        alt=[[Paragraph('<b>Message</b>',s_bold),Paragraph('<b>Équipement</b>',s_bold),
              Paragraph('<b>Sévérité</b>',s_bold),Paragraph('<b>Depuis</b>',s_bold)]]
        for a in alertes:
            sev    = a.get("labels",{}).get("severity","N/A")
            summary= a.get("annotations",{}).get("summary",a.get("labels",{}).get("alertname","N/A"))
            equip  = a.get("labels",{}).get("equipement",a.get("labels",{}).get("instance","N/A"))
            starts = a.get("startsAt","")[:16].replace("T"," ")
            sc     = "#DC2626" if sev=="critical" else "#D97706"
            alt.append([Paragraph(summary,s_normal),
                       Paragraph(f'<font color="#176543">{equip}</font>',s_normal),
                       Paragraph(f'<font color="{sc}"><b>{"CRITIQUE" if sev=="critical" else "AVERT."}</b></font>',s_normal),
                       Paragraph(starts,s_muted)])
        t=Table(alt,colWidths=[5.5*cm,4.5*cm,3.2*cm,4.2*cm])
        t.setStyle(TableStyle([
            ('BACKGROUND',(0,0),(-1,0),PRIMARY),('TEXTCOLOR',(0,0),(-1,0),white),
            ('FONTSIZE',(0,0),(-1,-1),9),('ALIGN',(0,0),(-1,-1),'LEFT'),
            ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('TOPPADDING',(0,0),(-1,-1),7),
            ('BOTTOMPADDING',(0,0),(-1,-1),7),('LEFTPADDING',(0,0),(-1,-1),6),
            ('ROWBACKGROUNDS',(0,1),(-1,-1),[SURFACE,BG_PAGE]),('GRID',(0,0),(-1,-1),0.4,BORDER),
        ]))
        elements.append(t)
    else:
        elements.append(Paragraph("✅ Aucune alerte active — tous les systèmes fonctionnent normalement.",
            ParagraphStyle('ok2',fontSize=10,textColor=ACCENT,fontName='Helvetica-Bold')))

    # FOOTER
    elements.append(Spacer(1, 0.6*cm))
    elements.append(HRFlowable(width=W, thickness=0.5, color=BORDER, spaceAfter=6))
    elements.append(Paragraph(
        f"Rapport généré automatiquement le {date_str} — Plateforme Cloud-Native NetOps — OCP Group / Site Gantour",
        s_footer))
    doc.build(elements)
    return output_path

if __name__ == "__main__":
    print(f"PDF généré : {generate_pdf()}")
