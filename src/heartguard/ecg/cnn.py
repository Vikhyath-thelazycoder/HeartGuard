"""Validation-only raw waveform comparator. Imported only by the training command."""

from typing import Any

import numpy as np
import pandas as pd
import torch
from torch import nn

from heartguard.config.ecg_config import CLASSES, EcgConfig
from heartguard.config.settings import Settings
from heartguard.ecg import model, signal, sources


def compare(settings: Settings, config: EcgConfig, df: pd.DataFrame) -> dict[str, Any]:
    opts = config.candidates["cnn"]
    torch.manual_seed(opts["seed"])
    torch.set_num_threads(4)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    s = config.signal
    filt = signal.design_filter(s)
    stride = opts["downsample"]

    def tensors(split: str) -> tuple[torch.Tensor, torch.Tensor]:
        rows = df[df.split == split]
        data = np.zeros((len(rows), 1, s.samples), dtype=np.float32)
        for i, record in enumerate(rows.record):
            x = signal.prepare(sources.read_cinc(settings.data_dir, record), sources.CINC_FS, s)
            y = signal.robust_scale(signal.filtfilt(filt, x))
            if y is not None:
                data[i, 0, : len(y)] = y.clip(-12, 12)
        return torch.tensor(data[:, :, ::stride], device=device), torch.tensor(
            [CLASSES.index(c) for c in rows.label], device=device
        )

    train, y = tensors("train")
    valid, truth = tensors("validation")
    layers: list[nn.Module] = []
    channels = 1
    for width in opts["channels"]:
        layers.extend(
            [
                nn.Conv1d(channels, width, 9, stride=2, padding=4, bias=False),
                nn.BatchNorm1d(width),
                nn.ReLU(),
                nn.MaxPool1d(2),
            ]
        )
        channels = width
    net = nn.Sequential(*layers, nn.AdaptiveAvgPool1d(1), nn.Flatten(), nn.Linear(channels, 4)).to(
        device
    )
    optimizer = torch.optim.Adam(net.parameters(), lr=opts["learning_rate"])
    loss = nn.CrossEntropyLoss(weight=torch.bincount(y.cpu()).float().reciprocal().to(device))
    best: dict[str, Any] = {}
    for epoch in range(opts["epochs"]):
        net.train()
        for ix in torch.split(torch.randperm(len(y)), opts["batch_size"]):
            optimizer.zero_grad()
            loss(net(train[ix]), y[ix]).backward()
            optimizer.step()
        net.eval()
        with torch.no_grad():
            pred = torch.cat(
                [net(batch).argmax(1) for batch in torch.split(valid, opts["batch_size"])]
            )
        scores = model.metrics(
            np.array(CLASSES)[truth.cpu().numpy()], np.array(CLASSES)[pred.cpu().numpy()]
        )
        print(epoch + 1, scores["challenge_f1"], flush=True)
        if not best or scores["challenge_f1"] > best["challenge_f1"]:
            best = dict(scores, epoch=epoch + 1, device=device)
            torch.save(net.state_dict(), model.artifact_dir(settings) / "cnn.pt")
            model.write_json(model.artifact_dir(settings) / "cnn_validation.json", best)
    return best


if __name__ == "__main__":
    import sys
    from pathlib import Path

    from heartguard.config import load_settings
    from heartguard.config.ecg_config import load_ecg_config

    settings = load_settings(Path(sys.argv[1]))
    compare(settings, load_ecg_config(settings), model.load_dataset(settings))
