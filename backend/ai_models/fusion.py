import torch
import torch.nn as nn

class ClinicalEncoder(nn.Module):
    def __init__(self, input_dim=8, hidden_dim=64, output_dim=128):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim, output_dim),
            nn.GELU(),
        )
    def forward(self, x):
        return self.net(x)

class MultimodalFusion(nn.Module):
    def __init__(self, mri_dim=256, clinical_dim=128, num_classes=3):
        super().__init__()
        self.metric_encoder = nn.Sequential(
            nn.Linear(3, 32), nn.ReLU(), nn.Linear(32, 64)
        )
        fused_dim = mri_dim + clinical_dim + 64
        self.fusion = nn.Sequential(
            nn.Linear(fused_dim, 512),
            nn.LayerNorm(512),
            nn.GELU(),
            nn.Dropout(0.3),
            nn.Linear(512, 256),
            nn.GELU(),
            nn.Dropout(0.2),
        )
        self.classifier = nn.Linear(256, num_classes)

    def forward(self, mri_feat, brain_metrics, clinical_feat):
        metric_feat = self.metric_encoder(brain_metrics)
        fused = torch.cat([mri_feat, metric_feat, clinical_feat], dim=1)
        fused = self.fusion(fused)
        return self.classifier(fused)
