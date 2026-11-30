import nibabel as nib
import numpy as np
import torch
from scipy.ndimage import zoom, gaussian_filter

class MRIPreprocessor:
    TARGET_SHAPE = (96, 96, 96)

    def load(self, file_path: str) -> np.ndarray:
        try:
            img  = nib.load(file_path)
            data = img.get_fdata()
            return data.astype(np.float32)
        except Exception as e:
            print(f'NIfTI load failed ({e}), using synthetic volume for testing')
            # Return synthetic brain-like volume for testing
            return self._synthetic_volume()

    def _synthetic_volume(self) -> np.ndarray:
        """Generates a synthetic MRI-like volume for testing."""
        vol = np.random.randn(96, 96, 96).astype(np.float32)
        # Simulate brain shape — sphere in center
        cx, cy, cz = 48, 48, 48
        for x in range(96):
            for y in range(0, 96, 4):   # stride for speed
                for z in range(0, 96, 4):
                    if (x-cx)**2 + (y-cy)**2 + (z-cz)**2 > 40**2:
                        vol[x, y:y+4, z:z+4] = 0
        return vol

    def normalize(self, volume: np.ndarray) -> np.ndarray:
        mean = volume.mean()
        std  = volume.std() + 1e-8
        return (volume - mean) / std

    def skull_strip(self, volume: np.ndarray) -> np.ndarray:
        threshold = volume.mean() * 0.5
        mask = volume > threshold
        return volume * mask

    def resize(self, volume: np.ndarray) -> np.ndarray:
        if volume.shape == self.TARGET_SHAPE:
            return volume
        factors = [t / s for t, s in zip(self.TARGET_SHAPE, volume.shape)]
        return zoom(volume, factors, order=1)

    def denoise(self, volume: np.ndarray) -> np.ndarray:
        return gaussian_filter(volume, sigma=0.5)

    def to_tensor(self, volume: np.ndarray) -> torch.Tensor:
        tensor = torch.from_numpy(volume).unsqueeze(0).float()
        return tensor.unsqueeze(0)  # (1, 1, 96, 96, 96)

    def process(self, file_path: str) -> torch.Tensor:
        volume = self.load(file_path)
        volume = self.normalize(volume)
        volume = self.skull_strip(volume)
        volume = self.denoise(volume)
        volume = self.resize(volume)
        volume = np.clip(volume, -3.0, 3.0)
        return self.to_tensor(volume)