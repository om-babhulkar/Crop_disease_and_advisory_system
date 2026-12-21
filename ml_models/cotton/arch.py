import torch.nn as nn
from torchvision import models


def build(num_classes):
    m = models.efficientnet_b0(weights=None)
    m.classifier[1] = nn.Linear(m.classifier[1].in_features, num_classes)
    return m
