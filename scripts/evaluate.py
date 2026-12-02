"""
CyberShield-EDU Benchmark & Evaluation Harness
Measures real performance across Text and URL scam detection engines:
- Accuracy
- Precision
- Recall (Sensitivity)
- Specificity
- False Positive Rate (FPR)
- F1-Score
- 2x2 Confusion Matrix (TN, FP, FN, TP)
"""

import os
import sys
import json
import time
import argparse
import asyncio
from typing import Dict, List, Tuple
import pandas as pd
import numpy as np

# Ensure root is in path
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, os.path.join(ROOT_DIR, "backend"))

# Force test/offline mode
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "eval-secret-key-32-chars-long-123456"
os.environ["TESTING"] = "true"

from app.database import engine, Base
from app.models import schema
Base.metadata.create_all(bind=engine)

from app.services.text_detector import text_detector
from app.services.url_detector import url_detector


def compute_metrics(y_true: List[int], y_pred: List[int]) -> Dict[str, float]:
    """
    Computes classification metrics for binary classification:
    1 = Scam / Phishing (Positive)
    0 = Legitimate / Safe (Negative)
    """
    tp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 1 and yp == 1)
    tn = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 0 and yp == 0)
    fp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 0 and yp == 1)
    fn = sum(1 for yt, yp in zip(y_true, y_pred) if yt == 1 and yp == 0)

    total = len(y_true)
    accuracy = (tp + tn) / total if total > 0 else 0.0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

    return {
        "total_samples": total,
        "true_positives": tp,
        "true_negatives": tn,
        "false_positives": fp,
        "false_negatives": fn,
        "accuracy": round(accuracy, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "specificity": round(specificity, 4),
        "false_positive_rate": round(fpr, 4),
        "f1_score": round(f1, 4),
    }


def print_confusion_matrix(metrics: Dict[str, float], title: str = "CONFUSION MATRIX"):
    tp = metrics["true_positives"]
    tn = metrics["true_negatives"]
    fp = metrics["false_positives"]
    fn = metrics["false_negatives"]

    print(f"\n{'='*55}")
    print(f" {title}")
    print(f"{'='*55}")
    print(f" Total Samples Evaluated : {metrics['total_samples']}")
    print(f" Accuracy                : {metrics['accuracy'] * 100:.2f}%")
    print(f" Precision               : {metrics['precision'] * 100:.2f}%")
    print(f" Recall (Sensitivity)    : {metrics['recall'] * 100:.2f}%")
    print(f" Specificity             : {metrics['specificity'] * 100:.2f}%")
    print(f" False Positive Rate     : {metrics['false_positive_rate'] * 100:.2f}%")
    print(f" F1-Score                : {metrics['f1_score'] * 100:.2f}%")
    print(f"{'-'*55}")
    print("                     [ Predicted Safe ]   [ Predicted Scam ]")
    print(f" Actual Safe (0)   :   TN = {tn:<8}        FP = {fp:<8}")
    print(f" Actual Scam (1)   :   FN = {fn:<8}        TP = {tp:<8}")
    print(f"{'='*55}\n")


async def evaluate_text_engine(sample_limit: int = 500, seed: int = 42) -> Dict:
    """Evaluates text detection engine using SMSSpamCollection and student scenarios."""
    print(f"[*] Evaluating Text Scam Detector (Sample limit: {sample_limit})...")
    sms_path = os.path.join(ROOT_DIR, "data", "SMSSpamCollection.csv")
    
    y_true = []
    y_pred = []

    if os.path.exists(sms_path):
        # Robustly parse lines (handles quoted TSV like "ham\t...")
        rows = []
        with open(sms_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip().strip('"').strip("'")
                if "\t" in line:
                    parts = line.split("\t", 1)
                    lbl = 1 if parts[0].strip().lower() == "spam" else 0
                    rows.append({"label": lbl, "text": parts[1].strip()})
        df = pd.DataFrame(rows)

        # Create balanced sample
        spams = df[df["label"] == 1]
        hams = df[df["label"] == 0]
        per_class = min(sample_limit // 2, len(spams), len(hams))

        sample_spams = spams.sample(n=per_class, random_state=seed)
        sample_hams = hams.sample(n=per_class, random_state=seed)
        eval_df = pd.concat([sample_spams, sample_hams]).sample(frac=1, random_state=seed)

        for _, row in eval_df.iterrows():
            text = str(row["text"])
            actual = int(row["label"])
            res = await text_detector.analyze(text)
            # Tri-state handling: consider 'scam' and 'suspicious' as positive detections for safety
            predicted = 1 if res["prediction"] in ("scam", "suspicious") else 0
            y_true.append(actual)
            y_pred.append(predicted)
    else:
        print(f"[!] Warning: {sms_path} not found. Using internal synthetic test battery.")
        synthetic_tests = [
            ("CONGRATULATIONS! You have been selected for an internship. Pay $50 registration fee now.", 1),
            ("URGENT: Click here to verify your student portal password immediately.", 1),
            ("Mubarak ho! Inam mila hai, WhatsApp karein for your cash prize.", 1),
            ("Please submit your project assignment by Friday 5 PM to canvas portal.", 0),
            ("The library will remain open until 10 PM during exam week.", 0),
            ("Join the computer science club orientation this Thursday in Hall B.", 0)
        ]
        for text, actual in synthetic_tests:
            res = await text_detector.analyze(text)
            predicted = 1 if res["prediction"] in ("scam", "suspicious") else 0
            y_true.append(actual)
            y_pred.append(predicted)

    return compute_metrics(y_true, y_pred)


async def evaluate_url_engine(sample_limit: int = 500, seed: int = 42) -> Dict:
    """Evaluates URL engine on PhiUSIIL Phishing URL dataset."""
    print(f"[*] Evaluating 9-Layer URL Engine (Sample limit: {sample_limit})...")
    phi_path = os.path.join(ROOT_DIR, "data", "PhiUSIIL_Phishing_URL_Dataset.csv")

    y_true = []
    y_pred = []

    if os.path.exists(phi_path):
        # NOTE: In official PhiUSIIL, 1 = Legitimate, 0 = Phishing
        # We invert so 1 = Phishing (Scam), 0 = Legitimate (Safe)
        use_cols = ["URL", "label"]
        df = pd.read_csv(phi_path, usecols=use_cols, nrows=sample_limit * 4)
        df["target"] = df["label"].map({0: 1, 1: 0}) # 0 in dataset is Phishing -> target 1
        df = df.dropna(subset=["URL", "target"])

        phish = df[df["target"] == 1]
        legit = df[df["target"] == 0]
        per_class = min(sample_limit // 2, len(phish), len(legit))

        sample_phish = phish.sample(n=per_class, random_state=seed)
        sample_legit = legit.sample(n=per_class, random_state=seed)
        eval_df = pd.concat([sample_phish, sample_legit]).sample(frac=1, random_state=seed)

        for _, row in eval_df.iterrows():
            url_str = str(row["URL"])
            actual = int(row["target"])
            res = await url_detector.analyze(url_str, deep_scan=False)
            predicted = 1 if res["prediction"] in ("scam", "suspicious") else 0
            y_true.append(actual)
            y_pred.append(predicted)
    else:
        print(f"[!] Warning: {phi_path} not found.")

    return compute_metrics(y_true, y_pred)


def main():
    parser = argparse.ArgumentParser(description="CyberShield-EDU Benchmark Evaluator")
    parser.add_argument("--samples", type=int, default=500, help="Number of samples to evaluate per engine")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for sampling")
    args = parser.parse_args()

    t_start = time.time()
    print("=" * 55)
    print(" CYBERSHIELD-EDU COMPREHENSIVE BENCHMARK EVALUATOR")
    print("=" * 55)

    # 1. Text Engine
    text_metrics = asyncio.run(evaluate_text_engine(args.samples, args.seed))
    print_confusion_matrix(text_metrics, "PILLAR 1 & 2: TEXT SCAM DETECTOR BENCHMARK")

    # 2. URL Engine
    url_metrics = asyncio.run(evaluate_url_engine(args.samples, args.seed))
    print_confusion_matrix(url_metrics, "9-LAYER HEURISTIC URL DETECTOR BENCHMARK")

    # 3. Overall Composite
    combined_tp = text_metrics["true_positives"] + url_metrics["true_positives"]
    combined_tn = text_metrics["true_negatives"] + url_metrics["true_negatives"]
    combined_fp = text_metrics["false_positives"] + url_metrics["false_positives"]
    combined_fn = text_metrics["false_negatives"] + url_metrics["false_negatives"]
    total = combined_tp + combined_tn + combined_fp + combined_fn

    acc = (combined_tp + combined_tn) / total if total > 0 else 0
    prec = combined_tp / (combined_tp + combined_fp) if (combined_tp + combined_fp) > 0 else 0
    rec = combined_tp / (combined_tp + combined_fn) if (combined_tp + combined_fn) > 0 else 0
    spec = combined_tn / (combined_tn + combined_fp) if (combined_tn + combined_fp) > 0 else 0
    fpr = combined_fp / (combined_fp + combined_tn) if (combined_fp + combined_tn) > 0 else 0
    f1 = 2 * (prec * rec) / (prec + rec) if (prec + rec) > 0 else 0

    composite = {
        "total_samples": total,
        "true_positives": combined_tp,
        "true_negatives": combined_tn,
        "false_positives": combined_fp,
        "false_negatives": combined_fn,
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "specificity": round(spec, 4),
        "false_positive_rate": round(fpr, 4),
        "f1_score": round(f1, 4),
    }

    print_confusion_matrix(composite, "COMPOSITE SYSTEM OVERALL BENCHMARK")

    # Save to JSON
    results_dir = os.path.join(ROOT_DIR, "results")
    os.makedirs(results_dir, exist_ok=True)
    report_path = os.path.join(results_dir, "evaluation_metrics.json")
    
    full_report = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "sample_size_per_engine": args.samples,
        "random_seed": args.seed,
        "elapsed_seconds": round(time.time() - t_start, 2),
        "text_engine": text_metrics,
        "url_engine": url_metrics,
        "composite_system": composite,
    }

    with open(report_path, "w") as f:
        json.dump(full_report, f, indent=2)

    print(f"[✓] Benchmark complete in {round(time.time() - t_start, 2)}s.")
    print(f"[✓] Raw metrics exported to {report_path}")


if __name__ == "__main__":
    main()
