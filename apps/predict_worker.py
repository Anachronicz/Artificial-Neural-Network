# -*- encoding: utf-8 -*-
"""
predict_worker.py – Pure NumPy / H5Py Inference Engine
======================================================
Performs ANN inference WITHOUT TensorFlow to avoid native DLL crashes.
Reads JSON from stdin, writes GeoJSON to stdout.
"""

import sys
import json
import os
import traceback


def load_weights(h5_path):
    """Load ANN layer weights from an HDF5 file."""
    import h5py

    weights = []
    with h5py.File(h5_path, 'r') as f:
        w = f['model_weights']
        for layer_name in ['dense', 'dense_1', 'dense_2', 'dense_3']:
            group = w[layer_name]['sequential'][layer_name]
            kernel = group['kernel'][:]
            bias   = group['bias'][:]
            weights.append((kernel, bias))
    return weights


def numpy_predict(X, weights):
    """
    Forward-pass through the bottleneck ANN:
      Dense(256, relu) → Dense(16, relu) → Dense(64, relu) → Dense(2, linear)
    """
    import numpy as np

    # Layer 1: Dense 256 + ReLU
    W1, b1 = weights[0]
    A1 = np.maximum(0, np.dot(X, W1) + b1)

    # Layer 2: Dense 16 + ReLU (bottleneck)
    W2, b2 = weights[1]
    A2 = np.maximum(0, np.dot(A1, W2) + b2)

    # Layer 3: Dense 64 + ReLU
    W3, b3 = weights[2]
    A3 = np.maximum(0, np.dot(A2, W3) + b3)

    # Layer 4: Dense 2 – Linear output (wet_waste, dry_waste)
    W4, b4 = weights[3]
    return np.dot(A3, W4) + b4


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE = {}


def _load_assets():
    """Load model weights, preprocessors and ward geometry once per process."""
    if not _CACHE:
        import joblib
        import geopandas as gpd
        _CACHE['weights'] = load_weights(os.path.join(BASE_DIR, 'models', 'msw_bottleneck_model.h5'))
        _CACHE['scaler']  = joblib.load(os.path.join(BASE_DIR, 'models', 'msw_standard_scaler.pkl'))
        _CACHE['encoder'] = joblib.load(os.path.join(BASE_DIR, 'models', 'msw_ordinal_encoder.pkl'))
        _CACHE['gdf']     = gpd.read_file(os.path.join(BASE_DIR, 'kundrathur.gpkg'), engine='pyogrio')
    return _CACHE


def predict_geojson(data):
    """Run the ANN for the given request dict and return a GeoJSON string."""
    import numpy as np
    import pandas as pd

    FEATURE_COLUMNS = ['ward_no', 'population', 'year', 'season', 'day']

    assets      = _load_assets()
    weights     = assets['weights']
    scaler      = assets['scaler']
    ordinal_enc = assets['encoder']
    gdf         = assets['gdf'].copy()

    # Build prediction DataFrame
    records = [
        {
            'ward_no':    int(w['ward_no']),
            'population': int(w['population']),
            'year':       int(data['year']),
            'season':     data['season'],
            'day':        data['day'],
        }
        for w in data['wards']
    ]
    df_predict = pd.DataFrame(records)

    # Encode categoricals
    df_encoded = df_predict.copy()
    df_encoded[['season', 'day']] = ordinal_enc.transform(df_encoded[['season', 'day']])

    # Scale features
    X_scaled = scaler.transform(df_encoded[FEATURE_COLUMNS])

    # Predict
    predictions = numpy_predict(X_scaled, weights)
    df_predict['pred_wet_waste'] = np.round(predictions[:, 0], 2)
    df_predict['pred_dry_waste'] = np.round(predictions[:, 1], 2)

    # Merge with geometry
    gdf['ward_no']        = gdf['ward_no'].astype(int)
    df_predict['ward_no'] = df_predict['ward_no'].astype(int)

    merged_gdf = gdf.merge(df_predict, on='ward_no', how='inner')
    return merged_gdf.to_json()


def run_prediction(input_json):
    """CLI entry point: JSON on stdin -> GeoJSON on stdout."""
    sys.stdout.write(predict_geojson(json.loads(input_json)))
    sys.stdout.flush()


if __name__ == '__main__':
    try:
        input_data = sys.stdin.read()
        run_prediction(input_data)
    except Exception:
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
