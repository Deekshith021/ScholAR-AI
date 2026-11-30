import torch
import torch.nn as nn

class PatchEmbedding(nn.Module):
    def __init__(self, feature_dim=512, embed_dim=256, num_patches=16):
        super().__init__()
        self.num_patches = num_patches
        self.embed_dim   = embed_dim
        self.projection  = nn.Linear(feature_dim // num_patches, embed_dim)
        self.cls_token   = nn.Parameter(torch.zeros(1, 1, embed_dim))
        self.pos_embed   = nn.Parameter(torch.zeros(1, num_patches + 1, embed_dim))
        nn.init.trunc_normal_(self.pos_embed, std=0.02)

    def forward(self, x):
        B = x.shape[0]
        patches = x.reshape(B, self.num_patches, -1)
        patches = self.projection(patches)
        cls = self.cls_token.expand(B, -1, -1)
        x = torch.cat([cls, patches], dim=1)
        return x + self.pos_embed

class TransformerEncoder(nn.Module):
    def __init__(self, feature_dim=512, embed_dim=256, num_heads=8,
                 num_layers=4, mlp_dim=512, dropout=0.1):
        super().__init__()
        self.patch_embed = PatchEmbedding(feature_dim, embed_dim)
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=embed_dim, nhead=num_heads,
            dim_feedforward=mlp_dim, dropout=dropout,
            batch_first=True, norm_first=True
        )
        self.transformer = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)
        self.norm    = nn.LayerNorm(embed_dim)
        self.out_dim = embed_dim

    def forward(self, x):
        x = self.patch_embed(x)
        x = self.transformer(x)
        x = self.norm(x)
        return x[:, 0]
