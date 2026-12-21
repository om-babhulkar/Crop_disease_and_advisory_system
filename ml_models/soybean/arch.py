import torch.nn as nn
from torchvision import models


def build(num_classes):
    m = models.mobilenet_v3_small(weights=None)
    m.classifier[3] = nn.Linear(m.classifier[3].in_features, num_classes)
    return m
