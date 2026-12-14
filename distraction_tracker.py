"""Local web app for an explainable, dataset-trained distraction-risk estimate."""

from __future__ import annotations

import argparse
import json
import secrets
import threading
import webbrowser
from pathlib import Path

import joblib
from flask import Flask, Response, jsonify, request
from werkzeug.serving import make_server

from train_model import DATASET_PATH, MODEL_PATH, REPORT_PATH, train_model

BASE_DIR = Path(__file__).resolve().parent
UI_PATH = BASE_DIR / "ui_distraction_tracker.html"
HOST = "127.0.0.1"

app = Flask(__name__)
_access_token = secrets.token_urlsafe(24)
_model = None
_report = None


def load_artifacts():
    """Load the trained model and its public, non-personal training report."""
    global _model, _report
    if not MODEL_PATH.exists() or not REPORT_PATH.exists():
        print("Model belum tersedia. Melatih model dari dataset...")
        train_model()
    _model = joblib.load(MODEL_PATH)
    _report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))


def local_request():
    host = (request.host or "").split(":", 1)[0].strip("[]").lower()
    return host in {"127.0.0.1", "localhost"}


@app.before_request
def guard_local_access():
    if not local_request():
        return jsonify({"error": "Aplikasi hanya menerima koneksi lokal."}), 403
    if request.path != "/" and request.headers.get("X-App-Token") != _access_token:
        return jsonify({"error": "Sesi aplikasi tidak valid. Muat ulang halaman."}), 403


@app.get("/")
def home():
    html = UI_PATH.read_text(encoding="utf-8").replace("__APP_TOKEN__", _access_token)
    return Response(html, mimetype="text/html")


@app.get("/api/info")
def info():
    return jsonify(_report)


@app.post("/api/predict")
def predict():
    body = request.get_json(silent=True) or {}
    values = body.get("values")
    if not isinstance(values, dict):
        return jsonify({"error": "Isian profil tidak ditemukan."}), 400

    clean = {}
    for spec in _report["features"]:
        name = spec["key"]
        try:
            value = float(values[name])
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": f"{spec['label']} harus diisi dengan angka."}), 400
        if not (value == value and abs(value) != float("inf")):
            return jsonify({"error": f"{spec['label']} harus berupa angka yang valid."}), 400
        if not spec["min"] <= value <= spec["max"]:
            return jsonify({"error": f"{spec['label']} harus di antara {spec['min']} dan {spec['max']} {spec['unit']}"}), 400
        clean[name] = value

    row = [[clean[spec["key"]] for spec in _report["features"]]]
    label = _model.predict(row)[0]
    probabilities = _model.predict_proba(row)[0]
    class_probs = {name: float(prob) for name, prob in zip(_model.classes_, probabilities)}
    # The index is a simple, explicit blend of the class probabilities.
    risk = round(100 * (class_probs["tinggi"] + 0.5 * class_probs["sedang"]))

    # Explain the selected Logistic Regression with standardized coefficient
    # contributions for the predicted class. These are model signals, not causes.
    scaler = _model.named_steps["standardscaler"]
    classifier = _model.named_steps["logisticregression"]
    standardized = scaler.transform(row)[0]
    class_index = list(classifier.classes_).index(label)
    contributions = classifier.coef_[class_index] * standardized
    ranked = sorted(range(len(contributions)), key=lambda i: abs(contributions[i]), reverse=True)
    explanations = []
    for index in ranked[:5]:
        spec = _report["features"][index]
        explanations.append({
            "label": spec["label"], "value": clean[spec["key"]], "unit": spec["unit"],
            "effect": "menguatkan" if contributions[index] >= 0 else "menahan",
            "strength": round(float(abs(contributions[index])), 3),
            "higher_than_typical": clean[spec["key"]] > spec["median"],
        })

    return jsonify({
        "level": label, "risk_index": risk, "probabilities": class_probs,
        "explanations": explanations, "threshold": _report["warning_threshold"],
        "warning": risk >= _report["warning_threshold"],
        "proxy_score_cut_points": _report["proxy_score_cut_points"],
    })


@app.post("/api/demo")
def demo():
    profiles = _report["demo_profiles"]
    return jsonify({"profiles": profiles})


def main():
    parser = argparse.ArgumentParser(description="Fokusly — aplikasi lokal untuk demo risiko paparan digital")
    parser.add_argument("--port", type=int, default=5000, help="port lokal (gunakan 0 untuk memilih port otomatis)")
    parser.add_argument("--no-browser", action="store_true", help="jalankan server tanpa membuka browser otomatis")
    args = parser.parse_args()
    if not UI_PATH.exists():
        raise SystemExit(f"File antarmuka tidak ditemukan: {UI_PATH}")
    if not DATASET_PATH.exists():
        raise SystemExit(f"Dataset tidak ditemukan: {DATASET_PATH}")
    load_artifacts()
    server = make_server(HOST, args.port, app, threaded=True)
    url = f"http://{HOST}:{server.server_port}/"
    print("\nFOCUSLY • Distraction Awareness Studio")
    print(f"Aplikasi berjalan di: {url}")
    print("Lokal di komputer ini. Tekan Ctrl+C di terminal untuk berhenti.\n")
    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nAplikasi ditutup.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
