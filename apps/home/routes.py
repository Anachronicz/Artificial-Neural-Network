# -*- encoding: utf-8 -*-
"""
Home Blueprint – Routes
=======================
Serves the Dashboard, Tables, Upload, and DSS pages.
Also exposes API endpoints for ANN-based waste prediction and
scenario-based emission comparison.
"""

from apps.home import blueprint
from flask import render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required
from jinja2 import TemplateNotFound
from sqlalchemy import text
from apps import db
from markupsafe import Markup
import pandas as pd
import numpy as np
import joblib
import json
import os

# =========================================================================
# 1. Global Configuration
# =========================================================================
BASE_DIR = os.getcwd()

# Feature order the trained ANN expects
FEATURE_COLUMNS = ['ward_no', 'population', 'year', 'season', 'day']


# =========================================================================
# 2. Population Fetching & Estimation
# =========================================================================
def get_ward_populations(target_year, ward_list=None):
    """
    Fetch population from kundrathur_wards (years 2023-2025).
    For forecast years 2026-2030, estimate via linear growth rate per ward.

    Returns:
        dict: {ward_no: estimated_population}
    """
    target_year = int(target_year)

    ward_filter = ""
    if ward_list:
        ward_filter = f"AND ward_no IN ({','.join(str(w) for w in ward_list)})"

    sql = text(f"""
        SELECT ward_no, year, persons
        FROM kundrathur_wards
        WHERE 1=1 {ward_filter}
        ORDER BY ward_no, year
    """)
    rows = db.session.execute(sql).fetchall()

    # Organise: {ward_no: {year: population}}
    ward_pop = {}
    for row in rows:
        wno = int(row[0])
        yr  = int(row[1])
        pop = int(row[2]) if row[2] else 0
        ward_pop.setdefault(wno, {})[yr] = pop

    result = {}
    for wno, year_pops in ward_pop.items():
        if target_year in year_pops:
            result[wno] = year_pops[target_year]
        else:
            years = sorted(year_pops.keys())
            pops  = [year_pops[y] for y in years]

            if len(years) >= 2:
                total_growth  = pops[-1] - pops[0]
                num_years     = years[-1] - years[0]
                annual_growth = total_growth / num_years if num_years > 0 else 0
                estimated = int(pops[-1] + annual_growth * (target_year - years[-1]))
                result[wno] = max(estimated, 0)
            elif len(years) == 1:
                estimated = int(pops[0] * (1.02 ** (target_year - years[0])))
                result[wno] = max(estimated, 0)
            else:
                result[wno] = 0

    return result


# =========================================================================
# 3. AI Prediction API (subprocess to avoid TF DLL crash)
# =========================================================================
@blueprint.route('/api/predict_map', methods=['POST'])
def predict_map():
    """
    Accept JSON with year, season, day, ward_no / all_wards.
    Runs ANN inference in a subprocess and returns GeoJSON.
    """
    try:
        import subprocess
        import sys

        data = request.json
        if not data:
            return jsonify({'error': 'No JSON data received'}), 400

        target_year = int(data['year'])
        season      = data['season']
        day         = data['day']
        all_wards   = data.get('all_wards', False)
        ward_no     = data.get('ward_no', None)

        if all_wards:
            ward_list = list(range(1, 19))
        elif ward_no is not None:
            ward_list = [int(ward_no)]
        else:
            return jsonify({'error': 'Either ward_no or all_wards must be provided'}), 400

        pop_map = get_ward_populations(target_year, ward_list)

        wards_data = [
            {'ward_no': wno, 'population': pop_map.get(wno, 0)}
            for wno in ward_list
        ]

        worker_input = json.dumps({
            'year':   target_year,
            'season': season,
            'day':    day,
            'wards':  wards_data,
        })

        worker_script = os.path.join(BASE_DIR, 'apps', 'predict_worker.py')
        python_exe    = sys.executable

        result = subprocess.run(
            [python_exe, worker_script],
            input=worker_input,
            capture_output=True,
            text=True,
            timeout=120,
            cwd=BASE_DIR,
        )

        if result.returncode != 0:
            err_msg = result.stderr.strip() if result.stderr else 'Unknown error'
            return jsonify({'error': f'Prediction failed: {err_msg[-500:]}'}), 500

        geojson_str = result.stdout.strip()
        if not geojson_str:
            return jsonify({'error': 'Worker returned empty output'}), 500

        return geojson_str, 200, {'Content-Type': 'application/json'}

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# =========================================================================
# 4. Scenario Emission Comparison API
# =========================================================================
@blueprint.route('/api/scenario_emissions', methods=['POST'])
def scenario_emissions():
    """Compare two LCA emission scenarios across all wards."""
    data = request.json
    year        = int(data.get('year', 2025))
    scenario_a  = int(data.get('scenario_a', 1))
    scenario_b  = int(data.get('scenario_b', 2))
    emission_type = data.get('emission_type', 'co2_kg')

    allowed_emissions = [
        'acetone_kg', 'ammonia_kg', 'co2_kg', 'co_kg',
        'ethanol_kg', 'phosphate_kg', 'so2_kg', 'toluene_kg',
    ]
    if emission_type not in allowed_emissions:
        return jsonify({'error': 'Invalid emission type'}), 400

    try:
        import geopandas as gpd

        ward_pops = get_ward_populations(year)
        if not ward_pops:
            return jsonify({'error': f'No population data for year {year}'}), 404

        query_a = text(f"SELECT SUM({emission_type}) FROM scenario_{scenario_a}_inventory_data")
        sum_a = float(db.session.execute(query_a).scalar() or 0)

        query_b = text(f"SELECT SUM({emission_type}) FROM scenario_{scenario_b}_inventory_data")
        sum_b = float(db.session.execute(query_b).scalar() or 0)

        records = [
            {
                'ward_no': ward_no,
                'population': pop,
                'scenario_a_val': round(sum_a * pop, 2),
                'scenario_b_val': round(sum_b * pop, 2),
            }
            for ward_no, pop in ward_pops.items()
        ]
        df_emissions = pd.DataFrame(records)

        gpkg_path = os.path.join(BASE_DIR, 'kundrathur.gpkg')
        gdf = gpd.read_file(gpkg_path, engine='pyogrio')
        gdf['ward_no'] = gdf['ward_no'].astype(int)

        merged_gdf = gdf.merge(df_emissions, on='ward_no', how='inner')
        return merged_gdf.to_json(), 200, {'Content-Type': 'application/json'}

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# =========================================================================
# 5. Dashboard API – KPIs for the command-centre cards
# =========================================================================
@blueprint.route('/api/dashboard_kpis')
@login_required
def dashboard_kpis():
    """Return headline KPIs for the Dashboard cards."""
    try:
        total_waste = db.session.execute(
            text("SELECT COALESCE(SUM(total_waste_kg), 0) FROM mcc_collection_daily")
        ).scalar()
        total_records = db.session.execute(
            text("SELECT COUNT(*) FROM mcc_collection_daily")
        ).scalar()
        distinct_wards = db.session.execute(
            text("SELECT COUNT(DISTINCT ward_no) FROM mcc_collection_daily")
        ).scalar()

        return jsonify({
            'total_waste_kg': float(total_waste),
            'total_records':  int(total_records),
            'active_wards':   int(distinct_wards),
        })
    except Exception:
        return jsonify({
            'total_waste_kg': 0,
            'total_records':  0,
            'active_wards':   0,
        })


# =========================================================================
# 6. Tables API – Historical waste records with pagination
# =========================================================================
@blueprint.route('/api/waste_records')
@login_required
def waste_records():
    """Return paginated waste collection records as JSON."""
    page     = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 25))
    offset   = (page - 1) * per_page

    try:
        total = db.session.execute(
            text("SELECT COUNT(*) FROM mcc_collection_daily")
        ).scalar()

        rows = db.session.execute(text(
            "SELECT record_date, ward_no, vehicle_type, workers, "
            "total_households, total_waste_kg, wet_generated_kg, "
            "wet_received_kg, dry_received_kg "
            "FROM mcc_collection_daily "
            "ORDER BY record_date DESC "
            f"LIMIT {per_page} OFFSET {offset}"
        )).fetchall()

        records = [
            {
                'record_date':      str(r[0]),
                'ward_no':          r[1],
                'vehicle_type':     r[2],
                'workers':          r[3],
                'total_households': r[4],
                'total_waste_kg':   float(r[5]) if r[5] else 0,
                'wet_generated_kg': float(r[6]) if r[6] else 0,
                'wet_received_kg':  float(r[7]) if r[7] else 0,
                'dry_received_kg':  float(r[8]) if r[8] else 0,
            }
            for r in rows
        ]

        return jsonify({
            'records':  records,
            'total':    int(total),
            'page':     page,
            'per_page': per_page,
            'pages':    (int(total) + per_page - 1) // per_page,
        })
    except Exception as e:
        return jsonify({'error': str(e), 'records': [], 'total': 0})


# =========================================================================
# 7. Page Routes
# =========================================================================
@blueprint.route('/index')
@login_required
def index():
    """Main Dashboard – command-centre view."""
    return render_template('home/index.html', segment='index')


@blueprint.route('/tables.html')
@login_required
def tables():
    """Historical waste data table view."""
    return render_template('home/tables.html', segment='tables')


@blueprint.route('/upload.html', methods=['GET'])
@login_required
def upload_page():
    """Render the .xlsx upload interface."""
    return render_template('home/upload.html', segment='upload')


@blueprint.route('/upload-mcc-register', methods=['POST'])
@login_required
def upload_mcc_register():
    """
    Parse an uploaded .xlsx workbook, validate columns,
    clean data, and persist records to the database.
    """
    files = request.files.getlist('files')
    if not files:
        flash('No files uploaded', 'danger')
        return redirect(url_for('home_blueprint.upload_page'))

    total_rows = 0

    try:
        for file in files:
            # Read MCC sheet
            df = pd.read_excel(
                file,
                sheet_name='MCC',
                skiprows=[0, 1, 3, 4],
                engine='openpyxl',
            )
            # Also read Dry sheet for preview
            file.seek(0)
            dfd = pd.read_excel(
                file,
                sheet_name='Dry',
                skiprows=[0, 1, 2],
                engine='openpyxl',
            )

            # Clean both DataFrames
            df  = df.dropna(how='all')
            dfd = dfd.dropna(how='all')
            df  = df.loc[:, ~df.columns.str.startswith('Unnamed')]
            dfd = dfd.loc[:, ~dfd.columns.str.startswith('Unnamed')]
            df  = df.loc[:, ~df.columns.str.contains('Sign', case=False, na=False)]
            df  = df.loc[:, ~df.columns.str.contains('Waste feeded TUB no.', case=False, na=False)]

            df.columns  = df.columns.astype(str).str.strip()
            dfd.columns = dfd.columns.astype(str).str.strip()

            df = df[df['Ward No.'] != 'Total']
            df = df[df['Ward No.'].apply(lambda x: str(x).isdigit())]
            df = df.dropna(subset=['Date'])
            df['Date'] = pd.to_datetime(df['Date'], dayfirst=True).dt.date

            # Flash preview tables
            html_mcc = df.head(5).to_html(
                index=False, escape=False,
                classes='table table-xl preview-table',
            )
            flash(Markup(f"📊 Preview (MCC):<br>{html_mcc}"), 'info')

            html_dry = dfd.head(5).to_html(
                index=False, escape=False,
                classes='table table-xl preview-table',
            )
            flash(Markup(f"📊 Preview (Dry):<br>{html_dry}"), 'info')

            # Build records to insert
            records = []
            for _, row in df.iterrows():
                records.append({
                    'record_date':      row['Date'],
                    'ward_no':          row['Ward No.'],
                    'vehicle_type':     row['Type of Vehicle'],
                    'workers':          row['Name of the Sanitary Worker'],
                    'total_households': row['Total No. of Households'],
                    'total_waste_kg':   row['Total waste Generated'],
                    'wet_generated_kg': row['Wet waste Generated'],
                    'wet_received_kg':  row['Wet Waste Received'],
                    'dry_received_kg':  row['Dry Waste Received'],
                })

            insert_sql = text("""
                INSERT INTO mcc_collection_daily (
                  record_date, ward_no, vehicle_type, workers,
                  total_households, total_waste_kg, wet_generated_kg,
                  wet_received_kg, dry_received_kg
                )
                VALUES (
                  :record_date, :ward_no, :vehicle_type, :workers,
                  :total_households, :total_waste_kg, :wet_generated_kg,
                  :wet_received_kg, :dry_received_kg
                )
            """)
            db.session.execute(insert_sql, records)
            total_rows += len(records)

        db.session.commit()
        flash(
            f'✅ Imported {total_rows} rows from {len(files)} file(s)',
            'success',
        )

    except Exception as e:
        db.session.rollback()
        flash(f'Import failed: {e}', 'danger')

    return redirect(url_for('home_blueprint.upload_page'))


@blueprint.route('/dss.html')
@login_required
def dss():
    """DSS Forecast interface."""
    return render_template('home/dss.html', segment='dss')


@blueprint.route('/<template>')
@login_required
def route_template(template):
    """Generic page handler – serves any template in home/."""
    try:
        if not template.endswith('.html'):
            template += '.html'

        segment = get_segment(request)
        return render_template("home/" + template, segment=segment)

    except TemplateNotFound:
        return render_template('home/page-404.html'), 404
    except Exception:
        return render_template('home/page-500.html'), 500


def get_segment(request):
    """Extract the current page name from the request path."""
    try:
        segment = request.path.split('/')[-1]
        if segment == '':
            segment = 'index'
        return segment
    except Exception:
        return None
