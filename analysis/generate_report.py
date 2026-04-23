"""
Generuje zprávu o lodních náklonech z CSV dat do analysis/reports/report.docx.
Spuštění: python3 generate_report.py
"""

import pandas as pd
import numpy as np
import glob
import os
import warnings
from datetime import datetime
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL

warnings.filterwarnings('ignore')

# ── KONFIGURACE ──────────────────────────────────────────────────────────────
BASE       = os.path.dirname(os.path.abspath(__file__))
FOLDER     = os.path.join(BASE, 'data', 'raw')
LIMIT_DEG  = 50
OUT_PATH   = os.path.join(BASE, 'reports', 'report.docx')

# ── NAČTENÍ DAT ───────────────────────────────────────────────────────────────
print("Načítám data...")
all_files = sorted([f for f in glob.glob(f'{FOLDER}/Lod_Log_*.csv') if 'Max' not in f])
frames = []
for f in all_files:
    try:
        df = pd.read_csv(f, sep=';', decimal='.')
        df.rename(columns={df.columns[0]: 'Cas'}, inplace=True)
        df['Cas'] = pd.to_datetime(df['Cas'])
        frames.append(df[df.columns[:7]])
    except Exception as e:
        print(f"  Chyba: {f} — {e}")

full = pd.concat(frames, ignore_index=True).sort_values('Cas').reset_index(drop=True)

# ── ČIŠTĚNÍ DAT ───────────────────────────────────────────────────────────────
full = full[~((full['Cas'] >= '2026-02-14 18:10:51') & (full['Cas'] <= '2026-02-14 18:10:52'))]

ext = full[(full['Beta'].abs() > LIMIT_DEG) | (full['Gamma'].abs() > LIMIT_DEG)].copy()
ext['gap']      = ext['Cas'].diff() > pd.Timedelta(seconds=1)
ext['event_id'] = ext['gap'].cumsum()
extreme_events  = []
for eid, g in ext.groupby('event_id'):
    od, do = g['Cas'].min(), g['Cas'].max()
    extreme_events.append({
        'od': od, 'do': do,
        'delka': (do - od).total_seconds(),
        'b_min': g['Beta'].min(),  'b_max': g['Beta'].max(),
        'g_min': g['Gamma'].min(), 'g_max': g['Gamma'].max(),
    })
    full = full[~((full['Cas'] >= od) & (full['Cas'] <= do))]

# ── STATISTIKY ────────────────────────────────────────────────────────────────
print("Počítám statistiky...")
n          = len(full)
cas_od     = full['Cas'].min()
cas_do     = full['Cas'].max()
total_days = (cas_do - cas_od).total_seconds() / 86400

gamma_mean = full['Gamma'].mean()
gamma_std  = full['Gamma'].std()
gamma_min  = full['Gamma'].min()
gamma_max  = full['Gamma'].max()

beta_mean  = full['Beta'].mean()
beta_std   = full['Beta'].std()
beta_min   = full['Beta'].min()
beta_max   = full['Beta'].max()

g_mean     = full['TotalG'].mean()
g_max_val  = full['TotalG'].max()

full['date'] = full['Cas'].dt.date
daily_gamma  = full.groupby('date')['Gamma'].agg(['mean', 'std', 'min', 'max']).round(2)

# Fáze — detekce skoku v průměru Gamma
phase_shift_date = None
means = daily_gamma['mean']
for i in range(1, len(means)):
    if abs(means.iloc[i] - means.iloc[i-1]) > 0.3:
        phase_shift_date = means.index[i]
        break

# Distribuce Gamma
bins_g   = [-90, -20, -10, -5, -2, -1, 0, 1, 2, 5, 10, 20, 90]
labels_g = ['< −20°','−20/−10°','−10/−5°','−5/−2°','−2/−1°','−1/0°',
            '0/+1°','+1/+2°','+2/+5°','+5/+10°','+10/+20°','> +20°']
full['gamma_bin'] = pd.cut(full['Gamma'], bins=bins_g, labels=labels_g)
dist_g = full['gamma_bin'].value_counts().sort_index()

# ── DOKUMENT ──────────────────────────────────────────────────────────────────
print("Generuji dokument...")
doc = Document()

# Styly
style_normal = doc.styles['Normal']
style_normal.font.name = 'Calibri'
style_normal.font.size = Pt(11)

def heading(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    h.style.font.color.rgb = RGBColor(0x1a, 0x5c, 0x8a)
    return h

def para(doc, text, bold=False, italic=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.bold  = bold
    run.italic = italic
    return p

def add_table(doc, headers, rows):
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style = 'Table Grid'
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = h
        hdr[i].paragraphs[0].runs[0].bold = True
        hdr[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for r_idx, row in enumerate(rows):
        cells = t.rows[r_idx + 1].cells
        for c_idx, val in enumerate(row):
            cells[c_idx].text = str(val)
            cells[c_idx].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    return t

# ── TITULNÍ STRANA ────────────────────────────────────────────────────────────
doc.add_heading('Zpráva o náklonech plavidla', 0).alignment = WD_ALIGN_PARAGRAPH.CENTER
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run(f'Zpracováno: {datetime.now().strftime("%d. %m. %Y")}')
doc.add_paragraph()

# ── 1. ÚVOD ───────────────────────────────────────────────────────────────────
heading(doc, '1. Úvod')
para(doc,
    f'Tato zpráva shrnuje výsledky záznamu pohybu plavidla pomocí akcelerometru a gyroskopu '
    f'mobilního telefonu. Měření probíhalo od {cas_od.strftime("%d. %m. %Y %H:%M")} '
    f'do {cas_do.strftime("%d. %m. %Y %H:%M")}, celkem {total_days:.1f} dní. '
    f'V průběhu záznamu bylo pořízeno {n:,} vzorků při intervalu snímání 100 ms.')

# ── 2. METODIKA ───────────────────────────────────────────────────────────────
heading(doc, '2. Metodika měření')
para(doc,
    'Mobilní telefon byl umístěn pevně na plavidle a zaznamenával tato data:')
doc.add_paragraph('Gamma — boční náklon (port–starboard), kladné hodnoty = pravý bok výše', style='List Bullet')
doc.add_paragraph('Beta — předozadní náklon (fore–aft), záporné hodnoty = příď níže', style='List Bullet')
doc.add_paragraph('TotalG — celkové přetížení v násobcích tíhového zrychlení', style='List Bullet')
para(doc,
    f'Z datasetu byly odstraněny krátkodobé anomálie (spike 14. 2. 2026) a {len(extreme_events)} události, '
    f'kdy náklon překročil ±{LIMIT_DEG}°, pravděpodobně způsobené manipulací s telefonem.')

# ── 3. ZÁKLADNÍ STATISTIKY ────────────────────────────────────────────────────
heading(doc, '3. Základní statistiky')

heading(doc, '3.1 Boční náklon (Gamma)', level=2)
add_table(doc,
    ['Veličina', 'Hodnota'],
    [
        ['Průměr',                f'{gamma_mean:+.3f}°'],
        ['Směrodatná odchylka',   f'{gamma_std:.3f}°'],
        ['Minimum',               f'{gamma_min:.2f}°'],
        ['Maximum',               f'{gamma_max:.2f}°'],
    ]
)
doc.add_paragraph()
para(doc,
    f'Plavidlo bylo po drtivou většinu doby téměř v rovnováze. Průměrný boční náklon '
    f'{gamma_mean:+.3f}° je zanedbatelný. Naprostá většina vzorků spadá do pásma ±2°, '
    f'což odpovídá klidnému kotvení nebo plavbě v minimálním vlnění.')

if phase_shift_date:
    before = daily_gamma.loc[daily_gamma.index < phase_shift_date, 'mean'].mean()
    after  = daily_gamma.loc[daily_gamma.index >= phase_shift_date, 'mean'].mean()
    para(doc,
        f'Pozornost zasluhuje trvalá změna průměrné hodnoty Gamma kolem {phase_shift_date.strftime("%d. %m. %Y")}: '
        f'před tímto datem byl průměr {before:+.2f}°, po něm {after:+.2f}°. '
        f'Příčinou je pravděpodobně přemístění nebo natočení telefonu.', italic=True)

heading(doc, '3.2 Předozadní náklon (Beta)', level=2)
add_table(doc,
    ['Veličina', 'Hodnota'],
    [
        ['Průměr',                f'{beta_mean:+.3f}°'],
        ['Směrodatná odchylka',   f'{beta_std:.3f}°'],
        ['Minimum',               f'{beta_min:.2f}°'],
        ['Maximum',               f'{beta_max:.2f}°'],
    ]
)
doc.add_paragraph()
para(doc,
    f'Plavidlo vykazuje stálý mírný trim příďí dolů (průměr {beta_mean:+.3f}°). '
    f'Hodnota je konzistentní po celou dobu záznamu a odpovídá typickému zatížení lodi v klidné vodě.')

heading(doc, '3.3 Celkové přetížení (TotalG)', level=2)
add_table(doc,
    ['Veličina', 'Hodnota'],
    [
        ['Průměr', f'{g_mean:.4f} G'],
        ['Maximum', f'{g_max_val:.3f} G'],
    ]
)
doc.add_paragraph()
para(doc,
    f'Průměrné přetížení {g_mean:.4f} G se prakticky rovná tíhovému zrychlení, '
    f'což potvrzuje, že plavidlo bylo po celou dobu v klidném stavu. '
    f'Maximální naměřená hodnota {g_max_val:.3f} G zachycuje okamžik krátké dynamické události.')

# ── 4. DISTRIBUCE BOČNÍHO NÁKLONU ─────────────────────────────────────────────
heading(doc, '4. Distribuce bočního náklonu (Gamma)')
para(doc, 'Rozložení času stráveného v jednotlivých pásmech bočního náklonu:')
total_min = n * 0.1 / 60
dist_rows = []
for b, c in dist_g.items():
    if c > 0:
        pct  = 100 * c / n
        mins = c * 0.1 / 60
        dist_rows.append([str(b), f'{pct:.1f} %', f'{mins:.0f} min'])
add_table(doc, ['Rozsah náklonu', '% času', 'Minuty'], dist_rows)
doc.add_paragraph()
para(doc,
    'Z distribuce je patrné, že plavidlo strávilo téměř veškerý čas v pásmu ±2°. '
    'Mírná asymetrie ve prospěch kladných hodnot Gamma (pravý bok výše) je konzistentní '
    'se zjištěným průměrným náklonem.')

# ── 5. EXTRÉMNÍ UDÁLOSTI ──────────────────────────────────────────────────────
heading(doc, f'5. Extrémní události (náklon > ±{LIMIT_DEG}°)')
if not extreme_events:
    para(doc, 'Žádné extrémní události nebyly zaznamenány.')
else:
    para(doc,
        f'Celkem byly identifikovány {len(extreme_events)} události s náklonem překračujícím '
        f'±{LIMIT_DEG}°. Všechny jsou krátkodobé (sekundy) a s největší pravděpodobností '
        f'způsobeny manipulací s telefonem, nikoli skutečným pohybem plavidla:')
    doc.add_paragraph()
    ev_rows = []
    for i, ev in enumerate(extreme_events):
        delka_s = ev['delka']
        ev_rows.append([
            str(i + 1),
            ev['od'].strftime('%d. %m. %Y %H:%M:%S'),
            f'{delka_s:.1f} s',
            f"{ev['b_min']:.1f}° / {ev['b_max']:.1f}°",
            f"{ev['g_min']:.1f}° / {ev['g_max']:.1f}°",
        ])
    add_table(doc,
        ['#', 'Čas', 'Délka', 'Beta min/max', 'Gamma min/max'],
        ev_rows)

# ── 6. DENNÍ PŘEHLED ──────────────────────────────────────────────────────────
heading(doc, '6. Denní přehled — boční náklon Gamma')
day_rows = []
for date, row in daily_gamma.iterrows():
    day_rows.append([
        str(date),
        f'{row["mean"]:+.2f}°',
        f'{row["std"]:.2f}°',
        f'{row["min"]:.2f}°',
        f'{row["max"]:.2f}°',
    ])
add_table(doc, ['Datum', 'Průměr', 'Std. odch.', 'Minimum', 'Maximum'], day_rows)

# ── 7. ZÁVĚR ──────────────────────────────────────────────────────────────────
heading(doc, '7. Závěr')
para(doc,
    f'Za celé sledované období {total_days:.0f} dní bylo plavidlo ve velmi stabilní poloze. '
    f'Boční náklon (Gamma) se pohyboval v průměru kolem {gamma_mean:+.2f}° se standardní '
    f'odchylkou pouhých {gamma_std:.2f}°, přičemž naprostá většina vzorků spadala do '
    f'pásma ±2°. Předozadní trim (Beta) byl stabilní na hodnotě {beta_mean:+.2f}°, '
    f'odpovídající mírnému sklonu příďí dolů.')
para(doc,
    f'Zaznamenané extrémní události ({len(extreme_events)}×) jsou s největší '
    f'pravděpodobností artefakty způsobené manipulací se záznamovým zařízením. '
    f'Skutečný pohyb plavidla nevykazoval žádné znepokojivé výkyvy.')
if phase_shift_date:
    para(doc,
        f'Doporučení: prověřit okolnosti přemístění telefonu kolem {phase_shift_date.strftime("%d. %m. %Y")}, '
        f'které způsobilo trvalý posun průměrné hodnoty Gamma o přibližně '
        f'{abs(after - before):.2f}°. Při porovnávání dat před a po tomto datu '
        f'je nutné zohlednit tuto systematickou chybu.')

# ── ULOŽENÍ ───────────────────────────────────────────────────────────────────
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
doc.save(OUT_PATH)
print(f"\nZpráva uložena: {OUT_PATH}")
