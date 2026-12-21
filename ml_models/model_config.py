"""
CENTRAL MODEL CONFIGURATION  -  the only file you edit to plug in your trained models.

Paths are relative to the project root (or absolute). Cotton and Soybean are independent.
Replace the model file any time; the app detects the changed file and reloads it.

Keys
  framework            "pytorch" | "tensorflow"   (selects the adapter in app/services/model_adapters.py)
  model_path           your trained model file
  class_names_path     JSON list ["A","B"] or dict {"0":"A","1":"B"}, same order as model outputs
  image_size           square input size
  scale                pixels are divided by this (255.0 -> [0,1]; use 1.0 if the model rescales internally)
  mean / std           optional per-channel normalisation (None to skip)
  output               "auto" | "logits" | "probabilities"
  confidence_threshold below this the result is reported as "Uncertain"
  architecture         (PyTorch state_dict only) "package.module:function" returning an nn.Module;
                       called as function(num_classes). Not needed for TorchScript / full-model files.
  disease_info_path    optional JSON {"ClassName": {"severity": "Low|Medium|High|Critical"}} used by the
                       risk assessment. Without it, diseases default to Medium and healthy classes to Low.
"""
CROP_MODELS = {
    "cotton": {
        "framework": "pytorch",
        "model_path": "ml_models/cotton/best_model.pth",
        "architecture": "ml_models.cotton.arch:build",
        "class_names_path": "ml_models/cotton/classes.json",
        "image_size": 224,
        "scale": 255.0,
        "mean": [0.485, 0.456, 0.406],
        "std": [0.229, 0.224, 0.225],
        "output": "auto",
        "confidence_threshold": 0.60,
        "model_name": "Cotton disease model",
        "model_version": "1.0",
        "disease_info_path": "ml_models/cotton/disease_info.json",
    },
    "soybean": {
        "framework": "pytorch",
        "model_path": "ml_models/soybean/disease_model.pth",
        "class_names_path": "ml_models/soybean/classes.json",
        "image_size": 224,
        "scale": 255.0,
        "mean": [0.485, 0.456, 0.406],
        "std": [0.229, 0.224, 0.225],
        "output": "auto",
        "confidence_threshold": 0.60,
        "model_name": "Soybean disease model",
        "model_version": "1.0",
        "architecture": "ml_models.soybean.arch:build",
        "disease_info_path": "ml_models/soybean/disease_info.json",
    },
}
