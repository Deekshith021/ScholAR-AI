"""
Full training pipeline for Alzheimer classification.
Uses synthetic ADNI-like dataset.
Trains a MultimodalNet (MRI features + clinical data).
Saves best model weights to training/trained_models/
"""

import os
import sys
import json
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_class_weight
import pickle

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'backend'))

SAVE_DIR  = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'trained_models')
DATA_DIR  = os.path.dirname(os.path.abspath(__file__))
os.makedirs(SAVE_DIR, exist_ok=True)

CLASS_NAMES = ['CN', 'MCI', 'AD']

# ── Dataset ───────────────────────────────────────────────────────────────────

class AlzheimerDataset(Dataset):
    def __init__(self, csv_path, scaler=None, fit_scaler=False):
        self.df = pd.read_csv(csv_path)
        self.labels = self.df['label'].values.astype(np.int64)

        feature_cols = (
            ['age', 'gender', 'education', 'mmse', 'memory_score',
             'hippocampus_vol', 'ventricle_vol', 'cortical_thickness', 'apoe4'] +
            [f'mri_feat_{i}' for i in range(64)]
        )
        self.features = self.df[feature_cols].values.astype(np.float32)

        if fit_scaler:
            self.scaler = StandardScaler()
            self.features = self.scaler.fit_transform(self.features)
        elif scaler is not None:
            self.scaler = scaler
            self.features = scaler.transform(self.features)
        else:
            self.scaler = None

    def __len__(self):
        return len(self.df)

    def __getitem__(self, idx):
        return (
            torch.tensor(self.features[idx], dtype=torch.float32),
            torch.tensor(self.labels[idx],   dtype=torch.long),
        )

# ── Model ─────────────────────────────────────────────────────────────────────

class AlzheimerNet(nn.Module):
    """
    Multimodal network:
    - Clinical branch  : age, gender, edu, mmse, memory, apoe4
    - MRI branch       : 64-dim ResNet-like features + brain metrics
    - Fusion           : concatenate + deep classifier
    """
    def __init__(self, input_dim=73, num_classes=3):
        super().__init__()

        # Clinical branch (first 9 features)
        self.clinical_branch = nn.Sequential(
            nn.Linear(9, 64),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(64, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(0.2),
        )

        # MRI feature branch (64 mri_feat + 3 brain metrics embedded in clinical)
        self.mri_branch = nn.Sequential(
            nn.Linear(64, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(128, 256),
            nn.BatchNorm1d(256),
            nn.ReLU(),
            nn.Dropout(0.2),
        )

        # Fusion classifier
        self.fusion = nn.Sequential(
            nn.Linear(128 + 256, 256),
            nn.BatchNorm1d(256),
            nn.ReLU(),
            nn.Dropout(0.4),
            nn.Linear(256, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(128, num_classes),
        )

    def forward(self, x):
        clinical = x[:, :9]
        mri      = x[:, 9:]          # 64 mri features
        c_out = self.clinical_branch(clinical)
        m_out = self.mri_branch(mri)
        fused = torch.cat([c_out, m_out], dim=1)
        return self.fusion(fused)

# ── Training ──────────────────────────────────────────────────────────────────

def train():
    print('='*60)
    print('  Alzheimer Classification Training Pipeline')
    print('='*60)

    # Load data
    train_ds = AlzheimerDataset(os.path.join(DATA_DIR, 'train.csv'), fit_scaler=True)
    val_ds   = AlzheimerDataset(os.path.join(DATA_DIR, 'val.csv'),   scaler=train_ds.scaler)
    test_ds  = AlzheimerDataset(os.path.join(DATA_DIR, 'test.csv'),  scaler=train_ds.scaler)

    # Save scaler
    with open(os.path.join(SAVE_DIR, 'scaler.pkl'), 'wb') as f:
        pickle.dump(train_ds.scaler, f)
    print('Scaler saved.')

    train_loader = DataLoader(train_ds, batch_size=64, shuffle=True,  num_workers=0)
    val_loader   = DataLoader(val_ds,   batch_size=64, shuffle=False, num_workers=0)
    test_loader  = DataLoader(test_ds,  batch_size=64, shuffle=False, num_workers=0)

    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f'Device: {device}')

    model = AlzheimerNet(input_dim=73, num_classes=3).to(device)

    # Class weights to handle imbalance
    labels_all = train_ds.labels
    class_weights = compute_class_weight('balanced', classes=np.array([0,1,2]), y=labels_all)
    weights = torch.tensor(class_weights, dtype=torch.float32).to(device)
    criterion = nn.CrossEntropyLoss(weight=weights)

    optimizer = optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=50, eta_min=1e-5)

    best_val_acc = 0.0
    history = {'train_loss': [], 'val_loss': [], 'train_acc': [], 'val_acc': []}
    EPOCHS = 80

    for epoch in range(1, EPOCHS + 1):
        # ── Train ──
        model.train()
        t_loss, t_correct, t_total = 0.0, 0, 0
        for X, y in train_loader:
            X, y = X.to(device), y.to(device)
            optimizer.zero_grad()
            out  = model(X)
            loss = criterion(out, y)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            t_loss    += loss.item() * len(y)
            t_correct += (out.argmax(1) == y).sum().item()
            t_total   += len(y)

        scheduler.step()

        # ── Validate ──
        model.eval()
        v_loss, v_correct, v_total = 0.0, 0, 0
        with torch.no_grad():
            for X, y in val_loader:
                X, y = X.to(device), y.to(device)
                out  = model(X)
                loss = criterion(out, y)
                v_loss    += loss.item() * len(y)
                v_correct += (out.argmax(1) == y).sum().item()
                v_total   += len(y)

        t_acc = t_correct / t_total
        v_acc = v_correct / v_total
        t_l   = t_loss / t_total
        v_l   = v_loss / v_total

        history['train_loss'].append(round(t_l, 4))
        history['val_loss'].append(round(v_l, 4))
        history['train_acc'].append(round(t_acc, 4))
        history['val_acc'].append(round(v_acc, 4))

        if epoch % 10 == 0 or epoch == 1:
            print(f'Epoch {epoch:3d}/{EPOCHS} | '
                  f'Train Loss: {t_l:.4f} Acc: {t_acc:.4f} | '
                  f'Val Loss: {v_l:.4f} Acc: {v_acc:.4f}')

        # Save best model
        if v_acc > best_val_acc:
            best_val_acc = v_acc
            torch.save(model.state_dict(), os.path.join(SAVE_DIR, 'best_model.pth'))

    print(f'\nBest Val Accuracy: {best_val_acc:.4f}')

    # Save final model
    torch.save(model.state_dict(), os.path.join(SAVE_DIR, 'final_model.pth'))

    # Save model config
    config = {
        'input_dim': 73,
        'num_classes': 3,
        'class_names': CLASS_NAMES,
        'best_val_accuracy': round(best_val_acc, 4),
        'epochs_trained': EPOCHS,
    }
    with open(os.path.join(SAVE_DIR, 'model_config.json'), 'w') as f:
        json.dump(config, f, indent=2)

    # Save training history
    with open(os.path.join(SAVE_DIR, 'training_history.json'), 'w') as f:
        json.dump(history, f, indent=2)

    print('Model saved to training/trained_models/')
    return model, test_loader, device

if __name__ == '__main__':
    # First generate dataset if not exists
    if not os.path.exists(os.path.join(DATA_DIR, 'train.csv')):
        print('Generating synthetic ADNI-like dataset...')
        from generate_dataset import generate_adni_like_dataset
        generate_adni_like_dataset(n_samples=3000, save_dir=DATA_DIR)
    train()
