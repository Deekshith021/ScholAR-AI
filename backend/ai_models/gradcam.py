import torch
import torch.nn.functional as F
import numpy as np
import os

class GradCAM3D:
    def __init__(self, model, target_layer):
        self.model       = model
        self.target_layer = target_layer
        self.gradients   = None
        self.activations = None
        self._register_hooks()

    def _register_hooks(self):
        def forward_hook(module, input, output):
            self.activations = output.detach()
        def backward_hook(module, grad_in, grad_out):
            self.gradients = grad_out[0].detach()
        self.target_layer.register_forward_hook(forward_hook)
        self.target_layer.register_full_backward_hook(backward_hook)

    def generate(self, input_tensor, target_class):
        self.model.eval()
        output = self.model(input_tensor)
        self.model.zero_grad()
        output[0, target_class].backward()
        pooled_grads = self.gradients.mean(dim=[2,3,4], keepdim=True)
        cam = (pooled_grads * self.activations).sum(dim=1, keepdim=True)
        cam = F.relu(cam)
        cam = F.interpolate(cam, size=input_tensor.shape[2:], mode='trilinear', align_corners=False)
        cam = cam.squeeze().cpu().numpy()
        cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
        return cam

    def save_heatmap_slice(self, cam, save_path, slice_idx=48):
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        slice_2d = cam[slice_idx] if cam.ndim == 3 else cam
        plt.figure(figsize=(6, 6))
        plt.imshow(slice_2d, cmap='hot', interpolation='bilinear')
        plt.colorbar(label='Activation intensity')
        plt.title('Grad-CAM Heatmap (Axial Slice)')
        plt.axis('off')
        plt.tight_layout()
        plt.savefig(save_path, dpi=100)
        plt.close()
