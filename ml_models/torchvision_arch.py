import torch.nn as nn
from torchvision import models


def build(name, num_classes):
    m = getattr(models, name.lower())(weights=None)
    if hasattr(m, "classifier"):
        c = m.classifier
        if isinstance(c, nn.Sequential):
            idx = max(i for i, l in enumerate(c) if isinstance(l, nn.Linear))
            c[idx] = nn.Linear(c[idx].in_features, num_classes)
        else:
            m.classifier = nn.Linear(c.in_features, num_classes)
    elif hasattr(m, "fc"):
        m.fc = nn.Linear(m.fc.in_features, num_classes)
    elif hasattr(m, "heads"):
        m.heads.head = nn.Linear(m.heads.head.in_features, num_classes)
    else:
        raise ValueError("Unsupported architecture: " + name)
    return m
