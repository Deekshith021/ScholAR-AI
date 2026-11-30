"""
Synthetic ADNI-like dataset generator.
Produces realistic MRI feature vectors + clinical data
with class distributions matching real ADNI statistics.

CN  : ~35% of samples
MCI : ~40% of samples
AD  : ~25% of samples
"""

import numpy as np
import pandas as pd
import os

np.random.seed(42)

def generate_adni_like_dataset(n_samples=3000, save_dir='training'):
    os.makedirs(save_dir, exist_ok=True)

    labels, rows = [], []

    per_class = {
        0: int(n_samples * 0.35),   # CN
        1: int(n_samples * 0.40),   # MCI
        2: n_samples - int(n_samples * 0.35) - int(n_samples * 0.40),  # AD
    }

    class_params = {
        # CN — healthy
        0: {
            'age_mean': 68, 'age_std': 6,
            'mmse_mean': 28.5, 'mmse_std': 1.2,
            'memory_mean': 85, 'memory_std': 8,
            'hipp_mean': 7.2, 'hipp_std': 0.5,       # cm³ — large hippocampus
            'vent_mean': 18,  'vent_std': 4,           # cm³ — small ventricles
            'cortex_mean': 4.8, 'cortex_std': 0.3,    # mm — thick cortex
            'apoe4_prob': 0.15,                        # low APOE4 prevalence
        },
        # MCI — mild impairment
        1: {
            'age_mean': 73, 'age_std': 7,
            'mmse_mean': 24.0, 'mmse_std': 2.5,
            'memory_mean': 62, 'memory_std': 12,
            'hipp_mean': 5.8, 'hipp_std': 0.7,
            'vent_mean': 28,  'vent_std': 6,
            'cortex_mean': 4.2, 'cortex_std': 0.4,
            'apoe4_prob': 0.40,
        },
        # AD — Alzheimer's
        2: {
            'age_mean': 76, 'age_std': 7,
            'mmse_mean': 16.0, 'mmse_std': 4.5,
            'memory_mean': 35, 'memory_std': 15,
            'hipp_mean': 4.1, 'hipp_std': 0.8,        # atrophied hippocampus
            'vent_mean': 42,  'vent_std': 8,            # enlarged ventricles
            'cortex_mean': 3.4, 'cortex_std': 0.5,    # thin cortex
            'apoe4_prob': 0.65,
        },
    }

    gender_edu_map = {
        'gender': ['M', 'F'],
        'education': ['primary', 'secondary', 'graduate', 'postgraduate'],
    }

    for cls, n in per_class.items():
        p = class_params[cls]
        for _ in range(n):
            age     = int(np.clip(np.random.normal(p['age_mean'], p['age_std']), 50, 95))
            mmse    = float(np.clip(np.random.normal(p['mmse_mean'], p['mmse_std']), 0, 30))
            memory  = float(np.clip(np.random.normal(p['memory_mean'], p['memory_std']), 0, 100))
            hipp    = float(np.clip(np.random.normal(p['hipp_mean'], p['hipp_std']), 2, 10))
            vent    = float(np.clip(np.random.normal(p['vent_mean'], p['vent_std']), 8, 70))
            cortex  = float(np.clip(np.random.normal(p['cortex_mean'], p['cortex_std']), 2, 6))
            apoe4   = np.random.choice([0, 1, 2], p=[
                1 - p['apoe4_prob'],
                p['apoe4_prob'] * 0.6,
                p['apoe4_prob'] * 0.4,
            ])
            gender  = np.random.choice([0, 1])           # 0=M, 1=F
            edu     = np.random.choice([0, 1, 2, 3])     # 0-3

            # Simulated MRI deep features (ResNet-like embedding, 64-dim)
            base_feat = np.random.randn(64) * 0.3
            # Class-specific signal embedded in features
            base_feat += cls * 0.4 * np.random.randn(64) * 0.5

            row = {
                'label': cls,
                'age': age,
                'gender': gender,
                'education': edu,
                'mmse': mmse,
                'memory_score': memory,
                'hippocampus_vol': hipp,
                'ventricle_vol': vent,
                'cortical_thickness': cortex,
                'apoe4': apoe4,
            }
            # Add MRI features
            for i, v in enumerate(base_feat):
                row[f'mri_feat_{i}'] = float(v)

            rows.append(row)
            labels.append(cls)

    df = pd.DataFrame(rows)
    df = df.sample(frac=1, random_state=42).reset_index(drop=True)

    train_end = int(len(df) * 0.70)
    val_end   = int(len(df) * 0.85)

    train_df = df.iloc[:train_end]
    val_df   = df.iloc[train_end:val_end]
    test_df  = df.iloc[val_end:]

    train_df.to_csv(os.path.join(save_dir, 'train.csv'), index=False)
    val_df.to_csv(os.path.join(save_dir,   'val.csv'),   index=False)
    test_df.to_csv(os.path.join(save_dir,  'test.csv'),  index=False)

    print(f'Dataset generated:')
    print(f'  Train : {len(train_df)} samples')
    print(f'  Val   : {len(val_df)} samples')
    print(f'  Test  : {len(test_df)} samples')
    print(f'  Class distribution (full):')
    print(f'    CN  (0): {(df.label==0).sum()}')
    print(f'    MCI (1): {(df.label==1).sum()}')
    print(f'    AD  (2): {(df.label==2).sum()}')
    return train_df, val_df, test_df

if __name__ == '__main__':
    generate_adni_like_dataset(n_samples=3000, save_dir='training')
