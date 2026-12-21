"""Framework adapters. An adapter only loads a file and maps a (1,H,W,3) float32 array
to a raw output vector. Add a new framework by writing a class and registering it in ADAPTERS."""
import importlib
import numpy as np


class ModelError(Exception):
    """Raised for missing/incompatible models. Shown to the user; never replaced by fake output."""


class BaseAdapter:
    layout = "NHWC"

    def __init__(self, cfg, path):
        self.cfg, self.path = cfg, path
        self.model = None

    def load(self):
        raise NotImplementedError

    def predict(self, batch):
        raise NotImplementedError


class PyTorchAdapter(BaseAdapter):
    layout = "NCHW"

    def load(self):
        try:
            import torch
        except ImportError:
            raise ModelError("PyTorch is not installed. Run: pip install -r requirements-torch.txt")
        self.torch = torch
        path = str(self.path)
        arch = self.cfg.get("architecture")
        try:
            if arch:
                mod, fn = arch.split(":")
                n = int(self.cfg["_num_classes"])
                model = getattr(importlib.import_module(mod), fn)(n)
                state = torch.load(path, map_location="cpu")
                if isinstance(state, dict):
                    for k in ("model_state_dict", "model_state", "state_dict"):
                        if k in state:
                            state = state[k]
                            break
                model.load_state_dict(state)
            else:
                try:
                    model = torch.jit.load(path, map_location="cpu")
                except Exception:
                    # Full pickled model. Only load files you trained yourself (pickle is unsafe).
                    model = torch.load(path, map_location="cpu", weights_only=False)
                if isinstance(model, dict) and isinstance(model.get("architecture"), str):
                    from ml_models.torchvision_arch import build
                    ck = model
                    model = build(ck["architecture"], int(self.cfg["_num_classes"]))
                    model.load_state_dict(ck.get("model_state_dict") or ck.get("state_dict") or ck)
                if not hasattr(model, "eval"):
                    raise ModelError(
                        "The file contains a state_dict, not a model. Set 'architecture' "
                        "(\"package.module:function\") in ml_models/model_config.py, or export "
                        "with torch.jit.script/trace.")
        except ModelError:
            raise
        except Exception as e:
            raise ModelError(f"Could not load PyTorch model '{path}': {e}")
        self.model = model.eval()

    def predict(self, batch):
        torch = self.torch
        x = torch.from_numpy(np.ascontiguousarray(batch.transpose(0, 3, 1, 2)))
        with torch.no_grad():
            out = self.model(x)
        if isinstance(out, (tuple, list)):
            out = out[0]
        return out.detach().cpu().numpy().reshape(-1)


class TensorFlowAdapter(BaseAdapter):
    def load(self):
        try:
            import tensorflow as tf
        except ImportError:
            raise ModelError("TensorFlow is not installed. Run: pip install -r requirements-tf.txt")
        try:
            self.model = tf.keras.models.load_model(str(self.path), compile=False)
        except Exception as e:
            raise ModelError(f"Could not load Keras model '{self.path}': {e}")

    def predict(self, batch):
        out = self.model(batch, training=False)
        if isinstance(out, (list, tuple)):
            out = out[0]
        return np.asarray(out).reshape(-1)


ADAPTERS = {"pytorch": PyTorchAdapter, "tensorflow": TensorFlowAdapter}


def register_adapter(name, cls):
    ADAPTERS[name] = cls
