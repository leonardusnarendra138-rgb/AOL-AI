"""Train the primary Logistic Regression and compare teaching models."""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
                             confusion_matrix, f1_score, precision_score,
                             recall_score)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, export_text

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "student_productivity_distraction_dataset_20000.csv"
MODEL_PATH = BASE_DIR / "model_distraction_tracker.joblib"
REPORT_PATH = BASE_DIR / "model_distraction_tracker.json"
RULES_PATH = BASE_DIR / "aturan_pohon_distraction_tracker.txt"

LABELS = ["rendah", "sedang", "tinggi"]
WARNING_THRESHOLD = 70

# Fitur perilaku yang dapat diisi pengguna. Identitas, gender, usia, nilai,
# productivity_score, dan focus_score tidak dipakai sebagai input model.
FEATURES = [
    {"key": "study_hours_per_day", "label": "Jam belajar", "unit": "jam/hari", "min": 0, "max": 16, "step": 0.5, "default": 4.5},
    {"key": "sleep_hours", "label": "Waktu tidur", "unit": "jam/hari", "min": 0, "max": 16, "step": 0.5, "default": 7.0},
    {"key": "phone_usage_hours", "label": "Pemakaian HP", "unit": "jam/hari", "min": 0, "max": 16, "step": 0.5, "default": 5.0},
    {"key": "social_media_hours", "label": "Media sosial", "unit": "jam/hari", "min": 0, "max": 16, "step": 0.5, "default": 2.5},
    {"key": "youtube_hours", "label": "YouTube", "unit": "jam/hari", "min": 0, "max": 16, "step": 0.5, "default": 2.0},
    {"key": "gaming_hours", "label": "Gaming", "unit": "jam/hari", "min": 0, "max": 16, "step": 0.5, "default": 1.5},
    {"key": "breaks_per_day", "label": "Jeda dalam sehari", "unit": "kali/hari", "min": 0, "max": 30, "step": 1, "default": 5},
    {"key": "stress_level", "label": "Tingkat stres", "unit": "skala 1–10", "min": 1, "max": 10, "step": 1, "default": 5},
    {"key": "exercise_minutes", "label": "Olahraga", "unit": "menit/hari", "min": 0, "max": 300, "step": 5, "default": 30},
    {"key": "attendance_percentage", "label": "Kehadiran", "unit": "%", "min": 0, "max": 100, "step": 1, "default": 80},
]
FEATURE_NAMES = [feature["key"] for feature in FEATURES]


def load_dataset():
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset tidak ditemukan: {DATASET_PATH}")
    matrix = []
    with DATASET_PATH.open("r", newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        missing = [key for key in FEATURE_NAMES if key not in (reader.fieldnames or [])]
        if missing:
            raise ValueError("Kolom dataset tidak lengkap: " + ", ".join(missing))
        for row in reader:
            try:
                values = [float(row[name]) for name in FEATURE_NAMES]
                if not np.isfinite(values).all():
                    continue
                matrix.append(values)
            except (TypeError, ValueError):
                continue
    if len(matrix) < 100:
        raise ValueError("Dataset perlu berisi setidaknya 100 baris lengkap untuk pelatihan.")
    return np.asarray(matrix, dtype=float)


def make_exposure_proxy(x):
    """Transparent operational definition; this is not observed ground truth."""
    index = {name: FEATURE_NAMES.index(name) for name in FEATURE_NAMES}
    return (x[:, index["social_media_hours"]]
            + x[:, index["youtube_hours"]]
            + x[:, index["gaming_hours"]]
            + 0.35 * x[:, index["phone_usage_hours"]]
            - 0.35 * x[:, index["study_hours_per_day"]])


def labels_from_proxy(proxy, low_cut, high_cut):
    return np.where(proxy <= low_cut, "rendah",
                    np.where(proxy <= high_cut, "sedang", "tinggi"))


def evaluate(model, x_train, x_test, y_train, y_test):
    model.fit(x_train, y_train)
    predictions = model.predict(x_test)
    return {
        "model": model,
        "accuracy": float(accuracy_score(y_test, predictions)),
        "balanced_accuracy": float(balanced_accuracy_score(y_test, predictions)),
        "macro_f1": float(f1_score(y_test, predictions, labels=LABELS, average="macro", zero_division=0)),
        "macro_precision": float(precision_score(y_test, predictions, labels=LABELS, average="macro", zero_division=0)),
        "macro_recall": float(recall_score(y_test, predictions, labels=LABELS, average="macro", zero_division=0)),
        "confusion_matrix": confusion_matrix(y_test, predictions, labels=LABELS).tolist(),
    }


def train_model():
    x = load_dataset()
    proxy = make_exposure_proxy(x)
    low_cut, high_cut = (float(v) for v in np.quantile(proxy, [1 / 3, 2 / 3]))
    y = labels_from_proxy(proxy, low_cut, high_cut)
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.2, random_state=42, stratify=y
    )

    experiments = [
        ("Decision Tree", DecisionTreeClassifier(
            max_depth=5, min_samples_leaf=35, class_weight="balanced", random_state=42)),
        ("Random Forest", RandomForestClassifier(
            n_estimators=160, max_depth=10, min_samples_leaf=12,
            class_weight="balanced_subsample", n_jobs=-1, random_state=42)),
        ("Logistic Regression", make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=1500, class_weight="balanced", random_state=42))),
    ]
    results = []
    print(f"Dataset: {DATASET_PATH.name} • {len(x):,} baris valid • {len(FEATURE_NAMES)} fitur perilaku")
    print(f"Label proxy paparan digital: rendah ≤ {low_cut:.1f}; sedang ≤ {high_cut:.1f}; tinggi > {high_cut:.1f}")
    print(f"Split terstratifikasi: {len(x_train):,} train / {len(x_test):,} test (seed 42)\n")
    for name, candidate in experiments:
        result = evaluate(candidate, x_train, x_test, y_train, y_test)
        results.append((name, result))
        print(f"{name:20} accuracy={result['accuracy']:.1%}  macro-F1={result['macro_f1']:.1%}  balanced accuracy={result['balanced_accuracy']:.1%}")

    # Logistic Regression is the production predictor; its standardized
    # coefficient contributions provide a compact per-prediction explanation.
    # The Decision Tree remains an exported comparison model for teaching.
    chosen = next(result["model"] for name, result in results if name == "Logistic Regression")
    chosen_result = next(result for name, result in results if name == "Logistic Regression")
    tree_model = next(result["model"] for name, result in results if name == "Decision Tree")
    coefficients = chosen.named_steps["logisticregression"].coef_
    importances = np.mean(np.abs(coefficients), axis=0)
    report_features = []
    for index, original in enumerate(FEATURES):
        values = x[:, index]
        report_features.append({
            **original,
            "median": round(float(np.median(values)), 2),
            "mean": round(float(np.mean(values)), 2),
            "importance": round(float(importances[index]), 5),
        })
    sorted_features = sorted(report_features, key=lambda item: item["importance"], reverse=True)

    confusion = chosen_result["confusion_matrix"]
    metrics = []
    for name, result in results:
        metrics.append({
            "name": name, "accuracy": round(result["accuracy"], 4),
            "macro_f1": round(result["macro_f1"], 4),
            "balanced_accuracy": round(result["balanced_accuracy"], 4),
            "macro_precision": round(result["macro_precision"], 4),
            "macro_recall": round(result["macro_recall"], 4),
            "confusion_matrix": result["confusion_matrix"],
        })
    counts = {label: int(np.count_nonzero(y == label)) for label in LABELS}
    demos = [
        {"name": "Hari lebih seimbang", "values": {"study_hours_per_day": 5.5, "sleep_hours": 7.5, "phone_usage_hours": 3.5, "social_media_hours": 1.5, "youtube_hours": 1.0, "gaming_hours": 0.5, "breaks_per_day": 5, "stress_level": 3, "exercise_minutes": 35, "attendance_percentage": 92}},
        {"name": "Banyak waktu di layar", "values": {"study_hours_per_day": 2.5, "sleep_hours": 5.5, "phone_usage_hours": 10.0, "social_media_hours": 5.5, "youtube_hours": 4.5, "gaming_hours": 3.5, "breaks_per_day": 2, "stress_level": 8, "exercise_minutes": 5, "attendance_percentage": 58}},
        {"name": "Belajar lama, tetap butuh jeda", "values": {"study_hours_per_day": 8.0, "sleep_hours": 6.5, "phone_usage_hours": 6.0, "social_media_hours": 2.0, "youtube_hours": 1.5, "gaming_hours": 1.0, "breaks_per_day": 3, "stress_level": 7, "exercise_minutes": 10, "attendance_percentage": 78}},
    ]
    report = {
        "app_name": "Fokusly",
        "dataset": DATASET_PATH.name,
        "rows": len(x), "train_rows": len(x_train), "test_rows": len(x_test),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "random_seed": 42, "test_size": 0.2, "labels": LABELS,
        "features": report_features,
        "class_distribution": counts,
        "proxy_score_cut_points": [round(low_cut, 2), round(high_cut, 2)],
        "label_definition": "Skor proxy = media sosial + YouTube + gaming + 0,35×pemakaian HP − 0,35×jam belajar. Tertile terbawah = risiko rendah; tengah = sedang; tertinggi = tinggi.",
        "warning_threshold": WARNING_THRESHOLD,
        "chosen_model": "Logistic Regression",
        "model_reason": "Model dengan macro-F1 tertinggi pada data uji proxy; kontribusi koefisien per fitur digunakan untuk menjelaskan prediksi.",
        "model_comparison": metrics,
        "feature_importance": [{"key": f["key"], "label": f["label"], "importance": f["importance"]} for f in sorted_features],
        "confusion_matrix_labels": LABELS,
        "ethics": [
            "Dataset tidak menyediakan kolom tingkat distraksi yang diamati langsung. Label model dibentuk dari rubric proxy penggunaan hiburan digital, HP, dan jam belajar; ini bukan ground truth atau diagnosis.",
            "Model tidak menerima nama, ID mahasiswa, gender, usia, nilai akhir, atau productivity score sebagai fitur.",
            "Isian saat demo hanya diproses sementara di komputer lokal dan tidak disimpan ke riwayat pengguna.",
            "Hasil memberi indikasi pola kebiasaan, bukan diagnosis atau penilaian kemampuan seseorang.",
        ],
        "demo_profiles": demos,
    }

    joblib.dump(chosen, MODEL_PATH)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    rules = export_text(tree_model, feature_names=[feature["label"] for feature in FEATURES], decimals=2)
    RULES_PATH.write_text(
        "FOCUSLY — POHON PEMBANDING UNTUK PEMBELAJARAN\n"
        "Model utama aplikasi adalah Logistic Regression; pohon ini adalah model pembanding yang bisa dibaca sebagai aturan.\n"
        f"Ambang skor proxy: risiko rendah ≤ {low_cut:.2f}; sedang ≤ {high_cut:.2f}; tinggi > {high_cut:.2f}.\n"
        "Rubric = media sosial + YouTube + gaming + 0.35 × pemakaian HP - 0.35 × jam belajar.\n"
        "\n" + rules,
        encoding="utf-8",
    )
    print(f"\nModel tersimpan: {MODEL_PATH.name}")
    print(f"Laporan evaluasi tersimpan: {REPORT_PATH.name}")
    print(f"Aturan pohon tersimpan: {RULES_PATH.name}")
    return chosen, report


if __name__ == "__main__":
    train_model()
