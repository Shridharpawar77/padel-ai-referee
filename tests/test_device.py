"""padel.device: CUDA if there is one, else MPS, else the CPU; PADEL_DEVICE=cpu forces the CPU (session M)."""

import pytest
import torch

from padel import device


@pytest.mark.parametrize("cuda, mps, expected", [(True, True, "cuda"), (True, False, "cuda"), (False, True, "mps"),
                                                 (False, False, None)])
def test_cuda_first_then_mps_then_the_cpu(monkeypatch, cuda, mps, expected):
    monkeypatch.delenv(device.FORCE_ENV, raising=False)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: cuda)
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: mps)
    assert device.accelerator() == expected


def test_padel_device_cpu_forces_the_cpu(monkeypatch):
    monkeypatch.setenv(device.FORCE_ENV, "cpu")
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: True)
    assert device.accelerator() is None
