"""Generation controls exposed by the NovelAI image editor, checked 2026-12-20."""

import pytest

from novelai_python import GenerateImageInfer
from novelai_python.sdk.ai._enum import (
    V5_MEDIUM_MODEL_LIST,
    V5_MODEL_LIST,
    Model,
    NoiseSchedule,
    Sampler,
    get_supported_noise_schedule,
    get_supported_params,
)


@pytest.mark.parametrize("model", V5_MODEL_LIST)
def test_v5_fixed_schedule(model):
    caps = get_supported_params(model)
    assert caps.noiseSchedule is False
    assert caps.cfgRescale is (model not in V5_MEDIUM_MODEL_LIST)
    assert not caps.cfgDelay
    assert get_supported_noise_schedule(Sampler.K_EULER_ANCESTRAL, model.value) == [NoiseSchedule.KARRAS]


@pytest.mark.parametrize(
    "model", [Model.NAI_DIFFUSION_5_FULL, Model.NAI_DIFFUSION_5_FULL_MEDIUM, Model.NAI_DIFFUSION_5_CURATED]
)
@pytest.mark.parametrize("stream", [False, True])
def test_v5_settings_on_wire_and_after_reload(model, stream):
    gen = GenerateImageInfer.build_generate("landscape", model=model)
    gen.parameters.noise_schedule = NoiseSchedule.EXPONENTIAL
    gen.parameters.cfg_rescale = 0.4
    gen.parameters.skip_cfg_above_sigma = 10
    restored = GenerateImageInfer.model_validate(gen.model_dump(mode="json"))
    assert restored.parameters.noise_schedule == NoiseSchedule.KARRAS
    for request in (gen, restored):
        data, _, _ = request._build_body(stream=stream)
        p = data["parameters"]
        assert p["noise_schedule"] == "karras"
        assert p.get("skip_cfg_above_sigma") is None
        if model in V5_MEDIUM_MODEL_LIST:
            assert "cfg_rescale" not in p
            assert p["steps"] == 14 and p["sampler"] == "k_euler_ancestral" and p["ucPresetId"] == "heavy"
        else:
            assert p["cfg_rescale"] == 0.4


@pytest.mark.parametrize("schedule", [NoiseSchedule.KARRAS, NoiseSchedule.EXPONENTIAL, NoiseSchedule.POLYEXPONENTIAL])
def test_v45_controls(schedule):
    model = Model.NAI_DIFFUSION_4_5_FULL
    caps = get_supported_params(model)
    assert caps.noiseSchedule and caps.cfgRescale and caps.cfgDelay and caps.img2imgInpainting
    assert schedule in get_supported_noise_schedule(Sampler.K_EULER_ANCESTRAL, model)
    gen = GenerateImageInfer.build_generate("landscape", model=model)
    gen.parameters.noise_schedule = schedule
    gen.parameters.cfg_rescale = 0.4
    restored = GenerateImageInfer.model_validate(gen.model_dump(mode="json"))
    data = restored._build_body(stream=False)[0]["parameters"]
    assert data["noise_schedule"] == schedule.value
    assert data["cfg_rescale"] == 0.4
