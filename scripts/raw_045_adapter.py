"""Official CLEWS inference with its raw output retained, separate from the 033 adapter."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Literal

import numpy as np
import numpy.typing as npt
from diagnose_042 import read_json
from pydantic import ConfigDict, TypeAdapter
from spike_033 import Adapter, SonyConfig, inference_device


def resolve_device(requested: Literal["cuda", "cpu"]) -> tuple[str, str | None]:
    if requested == "cpu":
        return "cpu", None
    device, gpu = inference_device("cuda")
    assert device.startswith("cuda"), "GTX1080 CUDA environment is required"
    return device, gpu


def raw_adapter(root: Path, device: Literal["cuda", "cpu"] = "cuda") -> Adapter:
    import librosa
    import torch
    from omegaconf import OmegaConf

    plan = read_json(root / "model-plan.json")
    configuration = SonyConfig.model_validate(
        OmegaConf.to_container(OmegaConf.load(plan["configuration"]), resolve=True)
    )
    sys.path.insert(0, plan["code"])
    module = importlib.import_module("models.clews")
    model = module.Model(OmegaConf.create(configuration.model), sr=configuration.data.samplerate)
    state = torch.load(plan["checkpoint"], map_location="cpu", weights_only=False, mmap=True)
    weights = TypeAdapter(
        dict[str, torch.Tensor], config=ConfigDict(arbitrary_types_allowed=True)
    ).validate_python(state["model"])
    model.load_state_dict(weights)
    model_device, gpu = resolve_device(device)
    torch.set_num_threads(2)
    model.float().eval().to(model_device)

    def embed(wav: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]:
        audio, sr = librosa.load(wav, sr=configuration.data.samplerate, mono=True)
        vectors = []
        with torch.inference_mode():
            for start, end in windows:
                torch.manual_seed(33)
                clip = np.asarray(audio[round(start * sr) : round(end * sr)], dtype=np.float32)
                assert len(clip)
                tensor = torch.from_numpy(clip).unsqueeze(0).to(model_device)
                length = (len(clip) + 0.5) / sr
                output = model(tensor, shingle_len=length, shingle_hop=length)
                if not isinstance(output, torch.Tensor):
                    raise TypeError("official CLEWS did not return a tensor")
                values = np.asarray(output.cpu().numpy(), dtype=np.float32).reshape(-1, output.shape[-1])
                assert values.shape == (1, 1024) and np.isfinite(values).all()
                vectors.append(values[0])
        return np.stack(vectors).astype(np.float32)

    return Adapter(
        "clews_raw@045",
        model_device,
        gpu,
        embed,
        window=20,
        note="Official DVI best; raw outputs; one window per call; upstream short-input padding.",
        provenance={
            "checkpointSha256": plan["checkpoint_sha256"],
            "configurationSha256": plan["configuration_sha256"],
            "codeCommit": plan["code_commit"],
            "precision": "float32; seed33; batch1",
        },
    )
