"""
Full evaluation pipeline.
Generates:
- Accuracy, F1, Recall, Precision, ROC-AUC
- Confusion matrix (PNG)
- ROC curves (PNG)
- Per-class metrics
- Saves all results to training/trained_models/evaluation.json
"""

import os
import sys
import json
import pickle
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from sklearn.metrics import (
    accuracy_score, f1_score, recall_score, precision_score,
    roc_auc_score, confusion_matrix, classification_report,
    roc_curve, auc
)
from sklearn.preprocessing import label_binarize
from torch.utils.data import Dataset, DataLoader

SAVE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'trained_models')
DATA_DIR = os.path.dirname(os.path.abspath(__file__))
CLASS_NAMES = ['CN', 'MCI', 'AD']

# ── Reuse model and dataset classes ──────────────────────────────────────────

class AlzheimerDataset(Dataset):
    def __init__(self, csv_path, scaler=None):
        self.df = pd.read_csv(csv_path)
        self.labels = self.df['label'].values.astype(np.int64)
        feature_cols = (
            ['age', 'gender', 'education', 'mmse', 'memory_score',
             'hippocampus_vol', 'ventricle_vol', 'cortical_thickness', 'apoe4'] +
            [f'mri_feat_{i}' for i in range(64)]
        )
        self.features = self.df[feature_cols].values.astype(np.float32)
        if scaler is not None:
            self.features = scaler.transform(self.features)

    def __len__(self):
        return len(self.df)

    def __getitem__(self, idx):
        return (
            torch.tensor(self.features[idx], dtype=torch.float32),
            torch.tensor(self.labels[idx],   dtype=torch.long),
        )

class AlzheimerNet(nn.Module):
    def __init__(self, input_dim=73, num_classes=3):
        super().__init__()
        self.clinical_branch = nn.Sequential(
            nn.Linear(9, 64), nn.BatchNorm1d(64), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(64, 128), nn.BatchNorm1d(128), nn.ReLU(), nn.Dropout(0.2),
        )
        self.mri_branch = nn.Sequential(
            nn.Linear(64, 128), nn.BatchNorm1d(128), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(128, 256), nn.BatchNorm1d(256), nn.ReLU(), nn.Dropout(0.2),
        )
        self.fusion = nn.Sequential(
            nn.Linear(384, 256), nn.BatchNorm1d(256), nn.ReLU(), nn.Dropout(0.4),
            nn.Linear(256, 128), nn.BatchNorm1d(128), nn.ReLU(), nn.Dropout(0.3),
            nn.Linear(128, num_classes),
        )
    def forward(self, x):
        c_out = self.clinical_branch(x[:, :9])
        m_out = self.mri_branch(x[:, 9:])
        return self.fusion(torch.cat([c_out, m_out], dim=1))

# ── Evaluation ────────────────────────────────────────────────────────────────

def evaluate():
    print('='*60)
    print('  Alzheimer Model Evaluation')
    print('='*60)

    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

    # Load scaler
    with open(os.path.join(SAVE_DIR, 'scaler.pkl'), 'rb') as f:
        scaler = pickle.load(f)

    # Load test data
    test_ds     = AlzheimerDataset(os.path.join(DATA_DIR, 'test.csv'), scaler=scaler)
    test_loader = DataLoader(test_ds, batch_size=64, shuffle=False, num_workers=0)

    # Load model
    model = AlzheimerNet(input_dim=73, num_classes=3).to(device)
    model.load_state_dict(torch.load(
        os.path.join(SAVE_DIR, 'best_model.pth'),
        map_location=device
    ))
    model.eval()
    print('Model loaded.')

    # Inference
    all_preds, all_labels, all_probs = [], [], []
    with torch.no_grad():
        for X, y in test_loader:
            X = X.to(device)
            out   = model(X)
            probs = torch.softmax(out, dim=1).cpu().numpy()
            preds = out.argmax(1).cpu().numpy()
            all_probs.extend(probs)
            all_preds.extend(preds)
            all_labels.extend(y.numpy())

    y_true  = np.array(all_labels)
    y_pred  = np.array(all_preds)
    y_probs = np.array(all_probs)

    # ── Metrics ───────────────────────────────────────────────────
    accuracy  = accuracy_score(y_true, y_pred)
    f1_macro  = f1_score(y_true, y_pred, average='macro')
    f1_weight = f1_score(y_true, y_pred, average='weighted')
    recall    = recall_score(y_true, y_pred, average='macro')
    precision = precision_score(y_true, y_pred, average='macro')

    # ROC-AUC (one-vs-rest)
    y_bin   = label_binarize(y_true, classes=[0, 1, 2])
    roc_auc = roc_auc_score(y_bin, y_probs, multi_class='ovr', average='macro')

    # Per-class metrics
    report = classification_report(y_true, y_pred,
                                   target_names=CLASS_NAMES, output_dict=True)

    print(f'\n{"="*40}')
    print(f'  EVALUATION RESULTS')
    print(f'{"="*40}')
    print(f'  Accuracy       : {accuracy:.4f} ({accuracy*100:.2f}%)')
    print(f'  F1 (macro)     : {f1_macro:.4f}')
    print(f'  F1 (weighted)  : {f1_weight:.4f}')
    print(f'  Recall (macro) : {recall:.4f}')
    print(f'  Precision      : {precision:.4f}')
    print(f'  ROC-AUC        : {roc_auc:.4f}')
    print(f'{"="*40}')
    print('\nPer-class report:')
    print(classification_report(y_true, y_pred, target_names=CLASS_NAMES))

    # ── Confusion Matrix ──────────────────────────────────────────
    cm = confusion_matrix(y_true, y_pred)
    plot_confusion_matrix(cm)

    # ── ROC Curves ────────────────────────────────────────────────
    plot_roc_curves(y_bin, y_probs)

    # ── Training curves ───────────────────────────────────────────
    plot_training_curves()

    # ── Save evaluation JSON ──────────────────────────────────────
    per_class = {}
    for i, name in enumerate(CLASS_NAMES):
        per_class[name] = {
            'precision': round(report[name]['precision'], 4),
            'recall':    round(report[name]['recall'],    4),
            'f1_score':  round(report[name]['f1-score'],  4),
            'support':   int(report[name]['support']),
        }

    evaluation = {
        'accuracy':         round(float(accuracy),  4),
        'f1_macro':         round(float(f1_macro),  4),
        'f1_weighted':      round(float(f1_weight), 4),
        'recall_macro':     round(float(recall),    4),
        'precision_macro':  round(float(precision), 4),
        'roc_auc':          round(float(roc_auc),   4),
        'per_class':        per_class,
        'confusion_matrix': cm.tolist(),
        'total_test_samples': int(len(y_true)),
        'class_distribution': {
            'CN':  int((y_true==0).sum()),
            'MCI': int((y_true==1).sum()),
            'AD':  int((y_true==2).sum()),
        },
    }

    out_path = os.path.join(SAVE_DIR, 'evaluation.json')
    with open(out_path, 'w') as f:
        json.dump(evaluation, f, indent=2)

    print(f'\nEvaluation saved to: {out_path}')
    print('Plots saved to: training/trained_models/')
    return evaluation

def plot_confusion_matrix(cm):
    fig, ax = plt.subplots(figsize=(8, 6))
    colors = ['#dcfce7', '#fef9c3', '#fee2e2']
    im = ax.imshow(cm, interpolation='nearest', cmap='Blues')
    plt.colorbar(im, ax=ax)

    ax.set_xticks([0,1,2]); ax.set_yticks([0,1,2])
    ax.set_xticklabels(CLASS_NAMES, fontsize=13)
    ax.set_yticklabels(CLASS_NAMES, fontsize=13)
    ax.set_xlabel('Predicted Label', fontsize=13)
    ax.set_ylabel('True Label', fontsize=13)
    ax.set_title('Confusion Matrix — Alzheimer Classification', fontsize=14, pad=15)

    thresh = cm.max() / 2.0
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f'{cm[i,j]}\n({cm[i,j]/cm[i].sum()*100:.1f}%)',
                    ha='center', va='center', fontsize=12,
                    color='white' if cm[i,j] > thresh else 'black')

    plt.tight_layout()
    plt.savefig(os.path.join(SAVE_DIR, 'confusion_matrix.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('confusion_matrix.png saved.')

def plot_roc_curves(y_bin, y_probs):
    fig, ax = plt.subplots(figsize=(8, 6))
    colors = ['#2563eb', '#d97706', '#dc2626']

    for i, (cls, color) in enumerate(zip(CLASS_NAMES, colors)):
        fpr, tpr, _ = roc_curve(y_bin[:, i], y_probs[:, i])
        roc_auc_i   = auc(fpr, tpr)
        ax.plot(fpr, tpr, color=color, lw=2,
                label=f'{cls} (AUC = {roc_auc_i:.3f})')

    ax.plot([0,1],[0,1], 'k--', lw=1.5, label='Random classifier')
    ax.set_xlim([0.0, 1.0]); ax.set_ylim([0.0, 1.02])
    ax.set_xlabel('False Positive Rate', fontsize=12)
    ax.set_ylabel('True Positive Rate', fontsize=12)
    ax.set_title('ROC Curves — One vs Rest', fontsize=14, pad=15)
    ax.legend(loc='lower right', fontsize=11)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(SAVE_DIR, 'roc_curves.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('roc_curves.png saved.')

def plot_training_curves():
    hist_path = os.path.join(SAVE_DIR, 'training_history.json')
    if not os.path.exists(hist_path):
        return
    with open(hist_path) as f:
        h = json.load(f)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

    epochs = range(1, len(h['train_loss']) + 1)

    ax1.plot(epochs, h['train_loss'], '#2563eb', label='Train loss', lw=2)
    ax1.plot(epochs, h['val_loss'],   '#dc2626', label='Val loss',   lw=2)
    ax1.set_xlabel('Epoch'); ax1.set_ylabel('Loss')
    ax1.set_title('Training & Validation Loss')
    ax1.legend(); ax1.grid(True, alpha=0.3)

    ax2.plot(epochs, h['train_acc'], '#2563eb', label='Train acc', lw=2)
    ax2.plot(epochs, h['val_acc'],   '#dc2626', label='Val acc',   lw=2)
    ax2.set_xlabel('Epoch'); ax2.set_ylabel('Accuracy')
    ax2.set_title('Training & Validation Accuracy')
    ax2.legend(); ax2.grid(True, alpha=0.3)

    plt.suptitle('Alzheimer Model Training Curves', fontsize=14, y=1.02)
    plt.tight_layout()
    plt.savefig(os.path.join(SAVE_DIR, 'training_curves.png'), dpi=150, bbox_inches='tight')
    plt.close()
    print('training_curves.png saved.')

if __name__ == '__main__':
    evaluate()
