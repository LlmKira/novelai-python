# @Time    : 2024/2/13 下午8:10
# @Author  : sudoskys
# @File    : _enum.py
from enum import Enum, IntEnum

from pydantic.dataclasses import dataclass


class Sampler(Enum):
    PLMS = "plms"
    DDIM = "ddim"
    K_EULER = "k_euler"
    K_EULER_ANCESTRAL = "k_euler_ancestral"
    K_DPM_2 = "k_dpm_2"
    K_DPM_2_ANCESTRAL = "k_dpm_2_ancestral"
    K_LMS = "k_lms"
    K_DPMPP_2S_ANCESTRAL = "k_dpmpp_2s_ancestral"
    K_DPMPP_SDE = "k_dpmpp_sde"
    K_DPMPP_2M = "k_dpmpp_2m"
    K_DPM_ADAPTIVE = "k_dpm_adaptive"
    K_DPM_FAST = "k_dpm_fast"
    K_DPMPP_2M_SDE = "k_dpmpp_2m_sde"
    K_DPMPP_3M_SDE = "k_dpmpp_3m_sde"
    DDIM_V3 = "ddim_v3"
    NAI_SMEA = "nai_smea"
    NAI_SMEA_DYN = "nai_smea_dyn"


class NoiseSchedule(Enum):
    NATIVE = "native"
    KARRAS = "karras"
    EXPONENTIAL = "exponential"
    POLYEXPONENTIAL = "polyexponential"


class UCPreset(IntEnum):
    TYPE0 = 0
    TYPE1 = 1
    TYPE2 = 2
    TYPE3 = 3


class Action(Enum):
    GENERATE = "generate"
    """Generate Image"""
    IMG2IMG = "img2img"
    """Image to Image"""
    INFILL = "infill"
    """Inpainting"""


class ControlNetModel(Enum):
    HED = "hed"
    """边缘检测"""
    MIDAS = "midas"
    """景深"""
    FAKE_SCRIBBLE = "fake_scribble"
    """伪涂鸦"""
    UNIFORMER = "uniformer"
    """风景生成"""

    # Unusable
    CANNY = "canny"
    """边缘检测方法之一"""
    DEPTH = "depth"
    """深度信息提取"""
    MLSD = "mlsd"
    """(建筑)线条检测"""
    NORMAL = "normal"
    """法线信息提取"""
    SCRIBBLE = "scribble"
    """手绘涂鸦风格生成"""
    SEG = "seg"
    """分割算法"""


class Resolution(Enum):
    RES_512_768 = (512, 768)
    RES_768_512 = (768, 512)
    RES_640_640 = (640, 640)
    RES_832_1216 = (832, 1216)
    RES_1216_832 = (1216, 832)
    RES_1024_1024 = (1024, 1024)
    RES_1024_1536 = (1024, 1536)
    RES_1536_1024 = (1536, 1024)
    RES_1472_1472 = (1472, 1472)
    RES_1088_1920 = (1088, 1920)
    RES_1920_1088 = (1920, 1088)


class QualityPreset(Enum):
    """qualityPresetId sent by the web client for params_version >= 4"""

    STANDARD = "standard"
    LIGHT = "light"
    NONE = "none"


class ImageFormat(Enum):
    WEBP = "webp"
    PNG = "png"
    JPEG = "jpeg"


class Model(Enum):
    """
    Nai Diffusion series
    """

    NAI_DIFFUSION_5_FULL = "nai-diffusion-5-full"
    NAI_DIFFUSION_5_FULL_INPAINTING = "nai-diffusion-5-full-inpainting"
    NAI_DIFFUSION_5_FULL_MEDIUM = "nai-diffusion-5-full-medium"
    NAI_DIFFUSION_5_FULL_MEDIUM_INPAINTING = "nai-diffusion-5-full-medium-inpainting"
    NAI_DIFFUSION_5_CURATED = "nai-diffusion-5-curated"
    NAI_DIFFUSION_5_CURATED_INPAINTING = "nai-diffusion-5-curated-inpainting"

    NAI_DIFFUSION_4_5_FULL = "nai-diffusion-4-5-full"
    NAI_DIFFUSION_4_5_FULL_INPAINTING = "nai-diffusion-4-5-full-inpainting"

    NAI_DIFFUSION_4_5_CURATED = "nai-diffusion-4-5-curated"
    NAI_DIFFUSION_4_5_CURATED_INPAINTING = "nai-diffusion-4-5-curated-inpainting"

    NAI_DIFFUSION_4_CURATED_PREVIEW = "nai-diffusion-4-curated-preview"
    NAI_DIFFUSION_4_FULL = "nai-diffusion-4-full"
    NAI_DIFFUSION_4_FULL_INPAINTING = "nai-diffusion-4-full-inpainting"
    NAI_DIFFUSION_4_CURATED_INPAINTING = "nai-diffusion-4-curated-inpainting"

    NAI_DIFFUSION_3 = "nai-diffusion-3"
    NAI_DIFFUSION_3_INPAINTING = "nai-diffusion-3-inpainting"
    NAI_DIFFUSION_FURRY_3 = "nai-diffusion-furry-3"
    NAI_DIFFUSION_FURRY_3_INPAINTING = "nai-diffusion-furry-3-inpainting"
    NAI_DIFFUSION = "nai-diffusion"
    NAI_DIFFUSION_2 = "nai-diffusion-2"
    NAI_DIFFUSION_INPAINTING = "nai-diffusion-inpainting"

    SAFE_DIFFUSION = "safe-diffusion"
    SAFE_DIFFUSION_INPAINTING = "safe-diffusion-inpainting"

    NAI_DIFFUSION_FURRY = "nai-diffusion-furry"

    FURRY_DIFFUSION_INPAINTING = "furry-diffusion-inpainting"

    CUSTOM = "custom"
    STABLE_DIFFUSION = "stable-diffusion"
    WAIFU_DIFFUSION = "waifu-diffusion"
    CURATED_DIFFUSION_TEST = "curated-diffusion-test"
    NAI_DIFFUSION_XL = "nai-diffusion-xl"
    DALLE_MINI = "dalle-mini"


class ModelGroups(Enum):
    STABLE_DIFFUSION = "stable_diffusion"
    STABLE_DIFFUSION_GROUP_2 = "stable_diffusion_group2"
    STABLE_DIFFUSION_XL = "stable_diffusion_xl"
    STABLE_DIFFUSION_XL_FURRY = "stable_diffusion_xl_furry"
    V4 = "v4"
    V5 = "v5"


V5_MODEL_LIST = [
    Model.NAI_DIFFUSION_5_FULL,
    Model.NAI_DIFFUSION_5_FULL_INPAINTING,
    Model.NAI_DIFFUSION_5_FULL_MEDIUM,
    Model.NAI_DIFFUSION_5_FULL_MEDIUM_INPAINTING,
    Model.NAI_DIFFUSION_5_CURATED,
    Model.NAI_DIFFUSION_5_CURATED_INPAINTING,
]
"""NovelAI Diffusion V5 family (web client model group "v5")."""

V5_MEDIUM_MODEL_LIST = [
    Model.NAI_DIFFUSION_5_FULL_MEDIUM,
    Model.NAI_DIFFUSION_5_FULL_MEDIUM_INPAINTING,
]
"""Fast V5 variant: the web client pins steps=14, k_euler_ancestral and the heavy preset."""


def as_model(model: "ModelTypeAlias") -> "ModelTypeAlias":
    """A model name that matches a known model becomes that Model; anything else is returned as is."""
    if isinstance(model, str):
        try:
            return Model(model)
        except ValueError:
            return model
    return model


def get_inpainting_model(model: "ModelTypeAlias") -> "ModelTypeAlias":
    """
    Model the web client inpaints with for a model. NovelAI has no V5 Curated inpainting model
    (``nai-diffusion-5-curated-inpainting`` answers "doesn't exist"); the web client inpaints
    V5 Curated images with V4.5 Curated inpainting.
    """
    model = as_model(model)
    mapping = {
        Model.NAI_DIFFUSION: Model.NAI_DIFFUSION_INPAINTING,
        Model.SAFE_DIFFUSION: Model.SAFE_DIFFUSION_INPAINTING,
        Model.NAI_DIFFUSION_FURRY: Model.FURRY_DIFFUSION_INPAINTING,
        Model.NAI_DIFFUSION_3: Model.NAI_DIFFUSION_3_INPAINTING,
        Model.NAI_DIFFUSION_FURRY_3: Model.NAI_DIFFUSION_FURRY_3_INPAINTING,
        Model.NAI_DIFFUSION_4_CURATED_PREVIEW: Model.NAI_DIFFUSION_4_CURATED_INPAINTING,
        Model.NAI_DIFFUSION_4_FULL: Model.NAI_DIFFUSION_4_FULL_INPAINTING,
        Model.NAI_DIFFUSION_4_5_CURATED: Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING,
        Model.NAI_DIFFUSION_4_5_FULL: Model.NAI_DIFFUSION_4_5_FULL_INPAINTING,
        Model.NAI_DIFFUSION_5_CURATED: Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING,
        Model.NAI_DIFFUSION_5_CURATED_INPAINTING: Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING,
        Model.NAI_DIFFUSION_5_FULL: Model.NAI_DIFFUSION_5_FULL_INPAINTING,
        Model.NAI_DIFFUSION_5_FULL_MEDIUM: Model.NAI_DIFFUSION_5_FULL_MEDIUM_INPAINTING,
    }
    return mapping.get(model, model) if isinstance(model, Model) else model


def is_v5_model(model: "ModelTypeAlias") -> bool:
    return as_model(model) in V5_MODEL_LIST


INPAINTING_MODEL_LIST = [
    Model.NAI_DIFFUSION_3_INPAINTING,
    Model.NAI_DIFFUSION_INPAINTING,
    Model.SAFE_DIFFUSION_INPAINTING,
    Model.FURRY_DIFFUSION_INPAINTING,
    Model.NAI_DIFFUSION_FURRY_3_INPAINTING,
    Model.NAI_DIFFUSION_4_CURATED_INPAINTING,
    Model.NAI_DIFFUSION_4_FULL_INPAINTING,
    Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING,
    Model.NAI_DIFFUSION_4_5_FULL_INPAINTING,
    Model.NAI_DIFFUSION_5_FULL_INPAINTING,
    Model.NAI_DIFFUSION_5_FULL_MEDIUM_INPAINTING,
    Model.NAI_DIFFUSION_5_CURATED_INPAINTING,
]

PROMOTION = {
    "Stable Diffusion 1D44365E": Model.SAFE_DIFFUSION,
    "Stable Diffusion F4D50568": Model.SAFE_DIFFUSION,
    "Stable Diffusion 81274D13": Model.NAI_DIFFUSION,
    "Stable Diffusion 3B3287AF": Model.NAI_DIFFUSION,
    "Stable Diffusion 4CC42576": Model.NAI_DIFFUSION_FURRY,
    "Stable Diffusion 1D09C008": Model.NAI_DIFFUSION_FURRY,
    "Stable Diffusion 1D09D794": Model.NAI_DIFFUSION_FURRY,
    "Stable Diffusion F64BA557": Model.NAI_DIFFUSION_FURRY,
    "Stable Diffusion 49BFAF6A": Model.NAI_DIFFUSION_2,
    "Stable Diffusion F1022D28": Model.NAI_DIFFUSION_2,
    "Stable Diffusion XL B0BDF6C1": Model.NAI_DIFFUSION_3,
    "Stable Diffusion XL C1E1DE52": Model.NAI_DIFFUSION_3,
    "Stable Diffusion XL 7BCCAA2C": Model.NAI_DIFFUSION_3,
    "Stable Diffusion XL 1120E6A9": Model.NAI_DIFFUSION_3,
    "Stable Diffusion XL 8BA2AF87": Model.NAI_DIFFUSION_3,
    "Stable Diffusion XL 4BE8C60C": Model.NAI_DIFFUSION_FURRY_3,
    "Stable Diffusion XL C8704949": Model.NAI_DIFFUSION_FURRY_3,
    "Stable Diffusion XL 37C2B166": Model.NAI_DIFFUSION_FURRY_3,
    "Stable Diffusion XL F306816B": Model.NAI_DIFFUSION_FURRY_3,
    "Stable Diffusion XL 9CC2F394": Model.NAI_DIFFUSION_FURRY_3,
    # 4BDE2A90 / C02D4F98: generations with Precise Reference; the web client also reads them
    # under the "DiffusionModelMetaName.NAIv4next" name
    "NovelAI Diffusion V4.5 4BDE2A90": Model.NAI_DIFFUSION_4_5_FULL,
    "DiffusionModelMetaName.NAIv4next 4BDE2A90": Model.NAI_DIFFUSION_4_5_FULL,
    "NovelAI Diffusion V4.5 1229B44F": Model.NAI_DIFFUSION_4_5_FULL,
    "NovelAI Diffusion V4.5 B9F340FD": Model.NAI_DIFFUSION_4_5_FULL,
    "NovelAI Diffusion V4.5 F3D95188": Model.NAI_DIFFUSION_4_5_FULL,
    "NovelAI Diffusion V4.5 C02D4F98": Model.NAI_DIFFUSION_4_5_CURATED,
    "DiffusionModelMetaName.NAIv4next C02D4F98": Model.NAI_DIFFUSION_4_5_CURATED,
    "NovelAI Diffusion V4.5 5AB81C7C": Model.NAI_DIFFUSION_4_5_CURATED,
    "NovelAI Diffusion V4.5 B5A2A797": Model.NAI_DIFFUSION_4_5_CURATED,
    "NovelAI Diffusion V4 5AB81C7C": Model.NAI_DIFFUSION_4_5_CURATED,
    "NovelAI Diffusion V4 B5A2A797": Model.NAI_DIFFUSION_4_5_CURATED,
    "NovelAI Diffusion V4 37442FCA": Model.NAI_DIFFUSION_4_FULL,
    "NovelAI Diffusion V4 4F49EC75": Model.NAI_DIFFUSION_4_FULL,
    "NovelAI Diffusion V4 CA4B7203": Model.NAI_DIFFUSION_4_FULL,
    "NovelAI Diffusion V4 79F47848": Model.NAI_DIFFUSION_4_FULL,
    "NovelAI Diffusion V4 F6302A9D": Model.NAI_DIFFUSION_4_FULL,
    "NovelAI Diffusion V4 7ABFFA2A": Model.NAI_DIFFUSION_4_CURATED_PREVIEW,
    "NovelAI Diffusion V4 C1CCBA86": Model.NAI_DIFFUSION_4_CURATED_PREVIEW,
    "NovelAI Diffusion V4 770A9E12": Model.NAI_DIFFUSION_4_CURATED_PREVIEW,
    # the web client's metadata import (rQ): the V5 Source names no variant, only the hash
    "NovelAI Diffusion V5 81E2A1BD": Model.NAI_DIFFUSION_5_FULL,  # generations with Precise Reference
    "NovelAI Diffusion V5 657484A5": Model.NAI_DIFFUSION_5_FULL,
    "NovelAI Diffusion V5 0ADF9AB7": Model.NAI_DIFFUSION_5_FULL,
    "NovelAI Diffusion V5 93F4BD30": Model.NAI_DIFFUSION_5_FULL_MEDIUM,
    "NovelAI Diffusion V5 70AB5786": Model.NAI_DIFFUSION_5_FULL_MEDIUM,
    "NovelAI Diffusion V5 AD5A716B": Model.NAI_DIFFUSION_5_CURATED,
    "NovelAI Diffusion V5 DB276663": Model.NAI_DIFFUSION_5_CURATED,
}

ModelTypeAlias = Model | str | None
ImageBytesTypeAlias = str | bytes | None
UCPresetTypeAlias = UCPreset | int | None


@dataclass
class SupportCondition:
    controlnet: bool
    vibetransfer: bool
    scaleMax: int
    negativePromptGuidance: bool
    noiseSchedule: bool
    inpainting: bool
    cfgDelay: bool
    characterPrompts: bool
    v4Prompts: bool
    smea: bool
    smeaDyn: bool
    text: bool
    dynamicThresholding: bool
    autoSmea: bool
    v4_0legacyUC: bool
    scaleRecommendedMin: int
    scaleRecommendedMax: int | None
    numericEmphasis: bool
    encodedVibes: bool
    cfgDelaySigma: int
    enhancePromptAdd: (
        bool  # For enhance mode, see https://github.com/llmkira/novelai-python/blob/main/playground/enhance.py
    )
    hasFurryMode: bool
    img2imgInpainting: bool
    cfgRescale: bool = False


@dataclass(frozen=True)
class CharacterReferenceSupport:
    """Precise Reference flags of the web client (characterReferences and the rest)."""

    bucket: bool
    """bucketCharacterReferences: crop to the closest of 97 one-megapixel buckets. Off (V4.5,
    resizeCharacterReferences): fit onto 1024x1536, 1536x1024 or 1472x1472 with black bars."""
    fidelity: bool
    """characterReferenceFidelity: the Fidelity slider exists; without it fidelity is 1."""
    outfits: bool
    """outfitReferences: "costume" and the "Prefer same outfit" descriptions."""


_V45_REFERENCES = CharacterReferenceSupport(bucket=False, fidelity=True, outfits=False)
_V5_REFERENCES = CharacterReferenceSupport(bucket=True, fidelity=False, outfits=True)
# Keyed by the model the request goes to. Absent: V5 Full Medium (the web client switches to V5 Full while a
# reference is set) and V5 Full inpainting (charRefInpainting off). V5 Curated inpaints with V4.5 Curated.
_CHARACTER_REFERENCE_SUPPORT = {
    Model.NAI_DIFFUSION_4_5_FULL: _V45_REFERENCES,
    Model.NAI_DIFFUSION_4_5_FULL_INPAINTING: _V45_REFERENCES,
    Model.NAI_DIFFUSION_4_5_CURATED: _V45_REFERENCES,
    Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING: _V45_REFERENCES,
    Model.NAI_DIFFUSION_5_FULL: _V5_REFERENCES,
    Model.NAI_DIFFUSION_5_CURATED: _V5_REFERENCES,
    # does not exist: GenerateImageInfer sends it to V4.5 Curated inpainting
    Model.NAI_DIFFUSION_5_CURATED_INPAINTING: _V45_REFERENCES,
}


def get_character_reference_support(
    model: ModelTypeAlias, *, inpainting: bool = False
) -> CharacterReferenceSupport | None:
    """Precise Reference support of the model a request goes to (``inpainting``: with a mask), or None."""
    model = as_model(model)
    model = get_inpainting_model(model) if inpainting else model
    return _CHARACTER_REFERENCE_SUPPORT.get(model) if isinstance(model, Model) else None


def model_name(model: ModelTypeAlias) -> str:
    return str(getattr(model, "value", model))


def character_reference_error(model: ModelTypeAlias, *, inpainting: bool = False) -> str:
    """Why ``model`` takes no Precise Reference, and what to use instead."""
    model = as_model(model)
    name = model_name(model)
    if inpainting or model == Model.NAI_DIFFUSION_5_FULL_MEDIUM_INPAINTING:
        return (
            f"{name} takes no Precise Reference when inpainting (the web client leaves the references "
            "out). Inpaint with NovelAI Diffusion V4.5, or V5 Curated, which inpaints with V4.5 Curated."
        )
    if model == Model.NAI_DIFFUSION_5_FULL_MEDIUM:
        return (
            "Precise Reference needs High effort: use nai-diffusion-5-full instead of nai-diffusion-5-full-medium "
            "(the web client switches to it while a reference is set)."
        )
    return f"{name} takes no Precise Reference. Use NovelAI Diffusion V4.5 Full / Curated or V5 Full / Curated."


def get_max_characters(model: ModelTypeAlias) -> int:
    """Character prompts the model takes (web client maxCharacters: V5 32, V4/V4.5 6, older 0)."""
    if is_v5_model(model):
        return 32
    return 6 if get_supported_params(model).characterPrompts else 0


def get_supported_params(model: ModelTypeAlias):
    """
    Get supported parameters for a given model
    :param model: Model
    :return: SupportCondition
    """
    model = as_model(model)
    if model in [
        Model.STABLE_DIFFUSION,
        Model.NAI_DIFFUSION,
        Model.SAFE_DIFFUSION,
        Model.WAIFU_DIFFUSION,
        Model.NAI_DIFFUSION_FURRY,
        Model.CURATED_DIFFUSION_TEST,
        Model.NAI_DIFFUSION_INPAINTING,
        Model.SAFE_DIFFUSION_INPAINTING,
        Model.FURRY_DIFFUSION_INPAINTING,
    ]:
        return SupportCondition(
            controlnet=True,
            vibetransfer=False,
            scaleMax=25,
            negativePromptGuidance=False,
            noiseSchedule=False,
            inpainting=True,
            cfgDelay=False,
            characterPrompts=False,
            v4Prompts=False,
            smea=True,
            smeaDyn=False,
            text=False,
            dynamicThresholding=True,
            autoSmea=True,
            v4_0legacyUC=False,
            scaleRecommendedMin=6,
            scaleRecommendedMax=25,
            numericEmphasis=False,
            encodedVibes=False,
            cfgDelaySigma=19,
            enhancePromptAdd=False,
            hasFurryMode=False,
            img2imgInpainting=False,
        )
    if model in [Model.NAI_DIFFUSION_2]:
        return SupportCondition(
            controlnet=True,
            vibetransfer=False,
            scaleMax=25,
            negativePromptGuidance=True,
            noiseSchedule=False,
            inpainting=True,
            cfgDelay=False,
            characterPrompts=False,
            v4Prompts=False,
            smea=True,
            smeaDyn=False,
            text=False,
            dynamicThresholding=True,
            autoSmea=True,
            v4_0legacyUC=False,
            scaleRecommendedMin=6,
            scaleRecommendedMax=25,
            numericEmphasis=False,
            encodedVibes=False,
            cfgDelaySigma=19,
            enhancePromptAdd=False,
            hasFurryMode=False,
            img2imgInpainting=False,
        )
    if model in [
        Model.NAI_DIFFUSION_XL,
        Model.NAI_DIFFUSION_3,
        Model.NAI_DIFFUSION_3_INPAINTING,
        Model.NAI_DIFFUSION_FURRY_3,
        Model.NAI_DIFFUSION_FURRY_3_INPAINTING,
    ]:
        return SupportCondition(
            controlnet=False,
            vibetransfer=True,
            scaleMax=10,
            negativePromptGuidance=True,
            noiseSchedule=True,
            cfgRescale=True,
            inpainting=True,
            cfgDelay=True,
            characterPrompts=False,
            v4Prompts=False,
            smea=True,
            smeaDyn=True,
            text=False,
            dynamicThresholding=True,
            autoSmea=True,
            v4_0legacyUC=False,
            scaleRecommendedMin=2,
            scaleRecommendedMax=8,
            numericEmphasis=False,
            encodedVibes=False,
            cfgDelaySigma=19,
            enhancePromptAdd=False,
            hasFurryMode=False,
            img2imgInpainting=False,
        )
    if model in [
        Model.NAI_DIFFUSION_4_CURATED_PREVIEW,
        Model.NAI_DIFFUSION_4_CURATED_INPAINTING,
        Model.NAI_DIFFUSION_4_FULL,
        Model.NAI_DIFFUSION_4_FULL_INPAINTING,
    ]:
        return SupportCondition(
            controlnet=False,
            vibetransfer=True,
            scaleMax=10,
            negativePromptGuidance=True,
            noiseSchedule=True,
            cfgRescale=True,
            inpainting=True,
            cfgDelay=True,
            characterPrompts=True,
            v4Prompts=True,
            smea=False,
            smeaDyn=False,
            text=True,
            dynamicThresholding=False,
            autoSmea=False,
            v4_0legacyUC=True,
            scaleRecommendedMin=2,
            scaleRecommendedMax=6,
            numericEmphasis=True,
            encodedVibes=True,
            cfgDelaySigma=19,
            enhancePromptAdd=False,
            hasFurryMode=True,
            img2imgInpainting=False,
        )
    if model in [Model.CUSTOM]:
        return SupportCondition(
            controlnet=False,
            vibetransfer=True,
            scaleMax=10,
            negativePromptGuidance=True,
            noiseSchedule=True,
            cfgRescale=True,
            inpainting=True,
            cfgDelay=True,
            characterPrompts=True,
            v4Prompts=True,
            smea=False,
            smeaDyn=False,
            text=True,
            dynamicThresholding=False,
            autoSmea=False,
            v4_0legacyUC=True,
            scaleRecommendedMin=0,
            scaleRecommendedMax=None,
            numericEmphasis=True,
            encodedVibes=True,
            cfgDelaySigma=58,
            enhancePromptAdd=False,
            hasFurryMode=True,
            img2imgInpainting=False,
        )
    if model in [
        Model.NAI_DIFFUSION_4_5_CURATED,
        Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING,
        Model.NAI_DIFFUSION_4_5_FULL,
        Model.NAI_DIFFUSION_4_5_FULL_INPAINTING,
    ]:
        # vibe transfer with encoded vibes, as the web client allows it for V4.5
        return SupportCondition(
            controlnet=False,
            vibetransfer=True,
            scaleMax=10,
            negativePromptGuidance=True,
            noiseSchedule=True,
            cfgRescale=True,
            inpainting=True,
            cfgDelay=True,
            characterPrompts=True,
            v4Prompts=True,
            smea=False,
            smeaDyn=False,
            text=True,
            dynamicThresholding=False,
            autoSmea=False,
            v4_0legacyUC=False,
            scaleRecommendedMin=0,
            scaleRecommendedMax=None,
            numericEmphasis=True,
            encodedVibes=True,
            cfgDelaySigma=58,
            enhancePromptAdd=True,
            hasFurryMode=True,
            img2imgInpainting=True,
        )
    if model in V5_MODEL_LIST:
        # The editor fixes Karras across V5. Only Medium has no CFG rescale.
        return SupportCondition(
            controlnet=False,
            vibetransfer=False,
            scaleMax=10,
            negativePromptGuidance=True,
            noiseSchedule=False,
            cfgRescale=model not in V5_MEDIUM_MODEL_LIST,
            inpainting=True,
            cfgDelay=False,
            characterPrompts=True,
            v4Prompts=True,
            smea=False,
            smeaDyn=False,
            text=True,
            dynamicThresholding=False,
            autoSmea=False,
            v4_0legacyUC=False,
            scaleRecommendedMin=0,
            scaleRecommendedMax=None,
            numericEmphasis=True,
            encodedVibes=False,
            cfgDelaySigma=58,
            enhancePromptAdd=True,
            hasFurryMode=True,
            img2imgInpainting=True,
        )
    return SupportCondition(
        controlnet=False,
        vibetransfer=False,
        scaleMax=25,
        negativePromptGuidance=False,
        noiseSchedule=False,
        inpainting=False,
        cfgDelay=False,
        characterPrompts=False,
        v4Prompts=False,
        smea=False,
        smeaDyn=False,
        text=False,
        dynamicThresholding=False,
        autoSmea=False,
        v4_0legacyUC=False,
        scaleRecommendedMin=0,
        scaleRecommendedMax=99,
        numericEmphasis=False,
        encodedVibes=False,
        cfgDelaySigma=19,
        enhancePromptAdd=False,
        hasFurryMode=False,
        img2imgInpainting=False,
    )


@dataclass
class Modifier:
    qualityTags: str
    suffix: str


@dataclass
class QualityPresetDef:
    id: str
    suffix: str


def get_quality_presets(model: ModelTypeAlias) -> list[QualityPresetDef]:
    """
    Quality presets the web client offers per model (qualityPresetId -> suffix).
    "none" is always available.
    """
    model = as_model(model)
    if model in V5_MODEL_LIST or model == Model.CUSTOM:
        return [
            QualityPresetDef("standard", "very aesthetic, masterpiece, no text"),
            QualityPresetDef("light", "very aesthetic, amazing quality, no text"),
            QualityPresetDef("none", ""),
        ]
    modifier = get_modifiers(model)
    suffix = modifier.suffix.lstrip(", ") if modifier.suffix else modifier.qualityTags.rstrip(", ")
    return [QualityPresetDef("standard", suffix), QualityPresetDef("none", "")]


def get_quality_suffix(model: ModelTypeAlias, preset_id: str | QualityPreset | None) -> Modifier:
    """Modifier for a named quality preset; falls back to the model's standard modifier."""
    if isinstance(preset_id, Enum):
        preset_id = preset_id.value
    if preset_id in (None, "standard"):
        return get_modifiers(model)
    for preset in get_quality_presets(model):
        if preset.id == preset_id:
            return Modifier(qualityTags="", suffix=f", {preset.suffix}" if preset.suffix else "")
    return get_modifiers(model)


def find_model_by_hashcode(hashcode: str) -> ModelTypeAlias:
    if "NovelAI Diffusion V5" in hashcode:
        # an unknown V5 hash is Curated, as in the web client
        return PROMOTION.get(hashcode, Model.NAI_DIFFUSION_5_CURATED)
    if "NovelAI Diffusion V4.5" in hashcode:
        return PROMOTION.get(hashcode, Model.NAI_DIFFUSION_4_5_FULL)
    if "NovelAI Diffusion V4" in hashcode:
        return PROMOTION.get(hashcode, Model.NAI_DIFFUSION_4_CURATED_PREVIEW)
    return PROMOTION.get(hashcode)


def get_modifiers(model: ModelTypeAlias) -> Modifier:
    """
    Get modifiers from model
    :param model:
    :return:
    """
    model = as_model(model)
    if model in [
        Model.CUSTOM,
        *V5_MODEL_LIST,
    ]:
        # V5: qualityPresetId "standard" in the web client
        return Modifier(qualityTags="", suffix=", very aesthetic, masterpiece, no text")
    # Strings below follow docs.novelai.net "Quality Tags":
    # V4.5 Full keeps `location`, V4.5 Curated has no `very aesthetic`,
    # V4 Curated uses `amazing quality`. V5 dropped location/rating/absurdres.
    if model in [
        Model.NAI_DIFFUSION_4_5_FULL,
        Model.NAI_DIFFUSION_4_5_FULL_INPAINTING,
    ]:
        return Modifier(qualityTags="", suffix=", location, very aesthetic, masterpiece, no text")
    if model in [Model.NAI_DIFFUSION_4_5_CURATED, Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING]:
        return Modifier(qualityTags="", suffix=", location, masterpiece, no text, -0.8::feet::, rating:general")
    if model in [
        Model.NAI_DIFFUSION_4_FULL,
        Model.NAI_DIFFUSION_4_FULL_INPAINTING,
    ]:
        return Modifier(qualityTags="", suffix=", no text, best quality, very aesthetic, absurdres")
    if model in [
        Model.NAI_DIFFUSION_4_CURATED_PREVIEW,
        Model.NAI_DIFFUSION_4_CURATED_INPAINTING,
    ]:
        return Modifier(qualityTags="", suffix=", rating:general, amazing quality, very aesthetic, absurdres")
    if model in [Model.NAI_DIFFUSION_2]:
        return Modifier(qualityTags="very aesthetic, best quality, absurdres, ", suffix="")
    if model in [Model.NAI_DIFFUSION_3, Model.NAI_DIFFUSION_3_INPAINTING]:
        return Modifier(qualityTags="", suffix=", best quality, amazing quality, very aesthetic, absurdres")
    if model in [Model.NAI_DIFFUSION_FURRY_3, Model.NAI_DIFFUSION_FURRY_3_INPAINTING]:
        return Modifier(qualityTags="", suffix=", {best quality}, {amazing quality}")
    return Modifier(qualityTags="masterpiece, best quality, ", suffix="")


def get_supported_noise_schedule(sample_type: Sampler, model: ModelTypeAlias) -> list[NoiseSchedule]:
    """
    Get supported noise schedule for a given sample type and model
    :param sample_type: Sampler
    :param model: Model
    :return: List[NoiseSchedule]
    """
    noise_schedule = get_sampler_supported_noise_schedule(sample_type)
    schedules = filter_by_model_noise_schedule(model, noise_schedule)
    return schedules


def filter_by_model_noise_schedule(model: ModelTypeAlias, noise_schedule: list[NoiseSchedule]) -> list[NoiseSchedule]:
    """
    Filter noise schedule by model
    :param model:
    :param noise_schedule:
    :return:
    """
    # V5 sends Karras even though the editor has no schedule picker.
    if is_v5_model(model):
        return [NoiseSchedule.KARRAS] if NoiseSchedule.KARRAS in noise_schedule else []
    if as_model(model) in [
        Model.NAI_DIFFUSION_4_5_CURATED,
        Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING,
        Model.NAI_DIFFUSION_4_5_FULL,
        Model.NAI_DIFFUSION_4_5_FULL_INPAINTING,
        Model.NAI_DIFFUSION_4_CURATED_PREVIEW,
        Model.NAI_DIFFUSION_4_FULL,
        Model.NAI_DIFFUSION_4_FULL_INPAINTING,
        Model.NAI_DIFFUSION_4_CURATED_INPAINTING,
    ]:
        return [schedule for schedule in noise_schedule if schedule != NoiseSchedule.NATIVE]
    return noise_schedule


def get_sampler_supported_noise_schedule(sample_type: Sampler) -> list[NoiseSchedule]:
    """
    Get supported noise schedule for a given sample type
    :param sample_type: Sampler
    :return: List[NoiseSchedule]
    """
    if sample_type in [
        Sampler.K_EULER_ANCESTRAL,
        Sampler.K_DPMPP_2S_ANCESTRAL,
        Sampler.K_DPMPP_2M,
        Sampler.K_DPMPP_2M_SDE,
        Sampler.K_DPMPP_SDE,
        Sampler.K_EULER,
    ]:
        return [NoiseSchedule.NATIVE, NoiseSchedule.KARRAS, NoiseSchedule.EXPONENTIAL, NoiseSchedule.POLYEXPONENTIAL]
    elif sample_type in [Sampler.K_DPM_2]:
        return [NoiseSchedule.EXPONENTIAL, NoiseSchedule.POLYEXPONENTIAL]
    else:
        return []


def get_default_noise_schedule(sample_type: Sampler) -> NoiseSchedule:
    """
    Get default noise schedule for a given sample type
    :param sample_type: Sampler
    :return: NoiseSchedule
    """
    if sample_type in [
        Sampler.K_EULER_ANCESTRAL,
        Sampler.K_DPMPP_2S_ANCESTRAL,
        Sampler.K_DPMPP_2M,
        Sampler.K_DPMPP_2M_SDE,
        Sampler.K_DPMPP_SDE,
        Sampler.K_EULER,
    ]:
        return NoiseSchedule.KARRAS
    elif sample_type in [Sampler.K_DPM_2]:
        return NoiseSchedule.EXPONENTIAL
    else:
        return NoiseSchedule.NATIVE


def get_model_group(model: ModelTypeAlias) -> ModelGroups:
    """
    Get model group
    If the model is not in the mapping, return STABLE_DIFFUSION
    :param model: Model enum or model name string
    :return: Model group
    """
    model = as_model(model)
    if model is None or isinstance(model, str):
        return ModelGroups.STABLE_DIFFUSION
    mapping = {
        Model.STABLE_DIFFUSION: ModelGroups.STABLE_DIFFUSION,
        Model.NAI_DIFFUSION: ModelGroups.STABLE_DIFFUSION,
        Model.SAFE_DIFFUSION: ModelGroups.STABLE_DIFFUSION,
        Model.WAIFU_DIFFUSION: ModelGroups.STABLE_DIFFUSION,
        Model.NAI_DIFFUSION_FURRY: ModelGroups.STABLE_DIFFUSION,
        Model.CURATED_DIFFUSION_TEST: ModelGroups.STABLE_DIFFUSION,
        Model.NAI_DIFFUSION_INPAINTING: ModelGroups.STABLE_DIFFUSION,
        Model.SAFE_DIFFUSION_INPAINTING: ModelGroups.STABLE_DIFFUSION,
        Model.FURRY_DIFFUSION_INPAINTING: ModelGroups.STABLE_DIFFUSION,
        Model.NAI_DIFFUSION_2: ModelGroups.STABLE_DIFFUSION_GROUP_2,
        Model.NAI_DIFFUSION_XL: ModelGroups.STABLE_DIFFUSION_XL,
        Model.NAI_DIFFUSION_3: ModelGroups.STABLE_DIFFUSION_XL,
        Model.NAI_DIFFUSION_3_INPAINTING: ModelGroups.STABLE_DIFFUSION_XL,
        Model.CUSTOM: ModelGroups.V4,
        Model.NAI_DIFFUSION_FURRY_3: ModelGroups.STABLE_DIFFUSION_XL_FURRY,
        Model.NAI_DIFFUSION_FURRY_3_INPAINTING: ModelGroups.STABLE_DIFFUSION_XL_FURRY,
        Model.NAI_DIFFUSION_4_CURATED_PREVIEW: ModelGroups.V4,
        Model.NAI_DIFFUSION_4_FULL: ModelGroups.V4,
        Model.NAI_DIFFUSION_4_FULL_INPAINTING: ModelGroups.V4,
        Model.NAI_DIFFUSION_4_CURATED_INPAINTING: ModelGroups.V4,
        Model.NAI_DIFFUSION_4_5_CURATED: ModelGroups.V4,
        Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING: ModelGroups.V4,
        Model.NAI_DIFFUSION_4_5_FULL: ModelGroups.V4,
        Model.NAI_DIFFUSION_4_5_FULL_INPAINTING: ModelGroups.V4,
        Model.NAI_DIFFUSION_5_FULL: ModelGroups.V5,
        Model.NAI_DIFFUSION_5_FULL_INPAINTING: ModelGroups.V5,
        Model.NAI_DIFFUSION_5_FULL_MEDIUM: ModelGroups.V5,
        Model.NAI_DIFFUSION_5_FULL_MEDIUM_INPAINTING: ModelGroups.V5,
        Model.NAI_DIFFUSION_5_CURATED: ModelGroups.V5,
        Model.NAI_DIFFUSION_5_CURATED_INPAINTING: ModelGroups.V5,
    }
    return mapping.get(model, ModelGroups.STABLE_DIFFUSION)


@dataclass
class UcPrompt:
    category: str
    name: str
    text: str


def get_uc_preset(model: ModelTypeAlias) -> list[UcPrompt]:
    prompts: list[UcPrompt] = []
    model = as_model(model)
    if model in [
        Model.SAFE_DIFFUSION,
        Model.NAI_DIFFUSION,
        Model.NAI_DIFFUSION_INPAINTING,
        Model.SAFE_DIFFUSION_INPAINTING,
    ]:
        prompts = [
            UcPrompt(
                category="heavy",
                name="lowQualityPlusBadAnatomy",
                text="nsfw, lowres, bad anatomy, bad hands, text, error, missing fingers, extra digit, fewer digits, cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark, username, blurry",
            ),
            UcPrompt(
                category="light",
                name="lowQuality",
                text="nsfw, lowres, text, cropped, worst quality, low quality, normal quality, jpeg artifacts, signature, watermark, username, blurry",
            ),
            UcPrompt(category="none", name="none", text="lowres"),
        ]
    elif model in [
        Model.NAI_DIFFUSION_FURRY,
        Model.FURRY_DIFFUSION_INPAINTING,
    ]:
        prompts = [
            UcPrompt(
                category="light",
                name="lowQuality",
                text="nsfw, worst quality, low quality, what has science done, what, nightmare fuel, eldritch horror, where is your god now, why",
            ),
            UcPrompt(
                category="heavy",
                name="badAnatomy",
                text="nsfw, {worst quality}, low quality, distracting watermark, [nightmare fuel], {{unfinished}}, deformed, outline, pattern, simple background",
            ),
            UcPrompt(category="none", name="none", text="low res"),
        ]
    elif model in [
        Model.NAI_DIFFUSION_2,
    ]:
        prompts = [
            UcPrompt(
                category="heavy",
                name="heavy",
                text="nsfw, lowres, bad, text, error, missing, extra, fewer, cropped, jpeg artifacts, worst quality, bad quality, watermark, displeasing, unfinished, chromatic aberration, scan, scan artifacts",
            ),
            UcPrompt(
                category="light",
                name="light",
                text="nsfw, lowres, jpeg artifacts, worst quality, watermark, blurry, very displeasing",
            ),
            UcPrompt(category="none", name="none", text="lowres"),
        ]
    elif model in [
        Model.NAI_DIFFUSION_3,
        Model.NAI_DIFFUSION_3_INPAINTING,
    ]:
        prompts = [
            UcPrompt(
                category="heavy",
                name="heavy",
                text="nsfw, lowres, {bad}, error, fewer, extra, missing, worst quality, jpeg artifacts, bad quality, watermark, unfinished, displeasing, chromatic aberration, signature, extra digits, artistic error, username, scan, [abstract]",
            ),
            UcPrompt(
                category="light",
                name="light",
                text="nsfw, lowres, jpeg artifacts, worst quality, watermark, blurry, very displeasing",
            ),
            UcPrompt(
                category="human",
                name="humanFocus",
                text="nsfw, lowres, {bad}, error, fewer, extra, missing, worst quality, jpeg artifacts, bad quality, watermark, unfinished, displeasing, chromatic aberration, signature, extra digits, artistic error, username, scan, [abstract], bad anatomy, bad hands, @_@, mismatched pupils, heart-shaped pupils, glowing eyes",
            ),
            UcPrompt(category="none", name="none", text="lowres"),
        ]
    elif model in [
        Model.NAI_DIFFUSION_FURRY_3,
        Model.NAI_DIFFUSION_FURRY_3_INPAINTING,
    ]:
        prompts = [
            UcPrompt(
                category="heavy",
                name="heavy",
                text="nsfw, {{worst quality}}, [displeasing], {unusual pupils}, guide lines, {{unfinished}}, {bad}, url, artist name, {{tall image}}, mosaic, {sketch page}, comic panel, impact (font), [dated], {logo}, ych, {what}, {where is your god now}, {distorted text}, repeated text, {floating head}, {1994}, {widescreen}, absolutely everyone, sequence, {compression artifacts}, hard translated, {cropped}, {commissioner name}, unknown text, high contrast",
            ),
            UcPrompt(
                category="light",
                name="light",
                text="nsfw, {worst quality}, guide lines, unfinished, bad, url, tall image, widescreen, compression artifacts, unknown text",
            ),
            UcPrompt(category="none", name="none", text="lowres"),
        ]
    elif model in [
        Model.NAI_DIFFUSION_4_CURATED_PREVIEW,
        Model.NAI_DIFFUSION_4_CURATED_INPAINTING,
    ]:
        prompts = [
            UcPrompt(
                category="heavy",
                name="heavy",
                text="blurry, lowres, error, film grain, scan artifacts, worst quality, bad quality, jpeg artifacts, very displeasing, chromatic aberration, logo, dated, signature, multiple views, gigantic breasts",
            ),
            UcPrompt(
                category="light",
                name="light",
                text="blurry, lowres, error, worst quality, bad quality, jpeg artifacts, very displeasing, logo, dated, signature",
            ),
            UcPrompt(category="none", name="none", text=""),
        ]
    elif model in [
        Model.NAI_DIFFUSION_4_FULL,
        Model.NAI_DIFFUSION_4_FULL_INPAINTING,
    ]:
        prompts = [
            UcPrompt(
                category="heavy",
                name="heavy",
                text="nsfw, blurry, lowres, error, film grain, scan artifacts, worst quality, bad quality, jpeg artifacts, very displeasing, chromatic aberration, multiple views, logo, too many watermarks, white blank page, blank page",
            ),
            UcPrompt(
                category="light",
                name="light",
                text="nsfw, blurry, lowres, error, worst quality, bad quality, jpeg artifacts, very displeasing, white blank page, blank page",
            ),
            UcPrompt(category="none", name="none", text=""),
        ]
    elif model in [
        Model.CUSTOM,
        Model.NAI_DIFFUSION_4_5_CURATED,
        Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING,
    ]:
        prompts = [
            UcPrompt(
                category="heavy",
                name="heavy",
                text="blurry, lowres, upscaled, artistic error, film grain, scan artifacts, worst quality, bad quality, jpeg artifacts, very displeasing, chromatic aberration, halftone, multiple views, logo, too many watermarks, negative space, blank page",
            ),
            UcPrompt(
                category="light",
                name="light",
                text="blurry, lowres, upscaled, artistic error, scan artifacts, jpeg artifacts, logo, too many watermarks, negative space, blank page",
            ),
            UcPrompt(
                category="human",
                name="humanFocus",
                text="blurry, lowres, upscaled, artistic error, film grain, scan artifacts, bad anatomy, bad hands, worst quality, bad quality, jpeg artifacts, very displeasing, chromatic aberration, halftone, multiple views, logo, too many watermarks, @_@, mismatched pupils, glowing eyes, negative space, blank page",
            ),
            UcPrompt(category="none", name="none", text=""),
        ]
    elif model in V5_MODEL_LIST:
        # From the web client bundle. The client prepends "nsfw" to every preset except
        # "none" unless the prompt already contains it; that prefix is reproduced here.
        prompts = [
            UcPrompt(
                category="heavy",
                name="heavy",
                text="nsfw, lowres, artistic error, film grain, scan artifacts, worst quality, bad quality, jpeg artifacts, very displeasing, chromatic aberration, dithering, halftone, screentone, multiple views, logo, too many watermarks, negative space, blank page",
            ),
            UcPrompt(
                category="light",
                name="light",
                text="nsfw, lowres, bad hands, bad anatomy, artistic error, sepia, white haze, worst quality, very displeasing, jpeg artifacts, 0::ai-generated::",
            ),
            UcPrompt(
                category="furry",
                name="furryFocus",
                text="nsfw, {worst quality}, distracting watermark, unfinished, bad quality, {widescreen}, upscale, {sequence}, {{grandfathered content}}, blurred foreground, chromatic aberration, sketch, everyone, [sketch background], simple, [flat colors], ych (character), outline, multiple scenes, [[horror (theme)]], comic",
            ),
            UcPrompt(
                category="human",
                name="humanFocus",
                text="nsfw, lowres, artistic error, film grain, scan artifacts, worst quality, bad quality, jpeg artifacts, very displeasing, chromatic aberration, dithering, halftone, screentone, multiple views, logo, too many watermarks, negative space, blank page, @_@, mismatched pupils, glowing eyes, bad anatomy",
            ),
            UcPrompt(category="none", name="none", text=""),
        ]
    elif model in [
        Model.NAI_DIFFUSION_4_5_FULL,
        Model.NAI_DIFFUSION_4_5_FULL_INPAINTING,
    ]:
        prompts = [
            UcPrompt(
                category="heavy",
                name="heavy",
                text="nsfw, lowres, artistic error, film grain, scan artifacts, worst quality, bad quality, jpeg artifacts, very displeasing, chromatic aberration, dithering, halftone, screentone, multiple views, logo, too many watermarks, negative space, blank page",
            ),
            UcPrompt(
                category="light",
                name="light",
                text="nsfw, lowres, artistic error, scan artifacts, worst quality, bad quality, jpeg artifacts, multiple views, very displeasing, too many watermarks, negative space, blank page",
            ),
            UcPrompt(
                category="furry",
                name="furryFocus",
                text="nsfw, {worst quality}, distracting watermark, unfinished, bad quality, {widescreen}, upscale, {sequence}, {{grandfathered content}}, blurred foreground, chromatic aberration, sketch, everyone, [sketch background], simple, [flat colors], ych (character), outline, multiple scenes, [[horror (theme)]], comic",
            ),
            UcPrompt(
                category="human",
                name="humanFocus",
                text="nsfw, lowres, artistic error, film grain, scan artifacts, worst quality, bad quality, jpeg artifacts, very displeasing, chromatic aberration, dithering, halftone, screentone, multiple views, logo, too many watermarks, negative space, blank page, @_@, mismatched pupils, glowing eyes, bad anatomy",
            ),
            UcPrompt(category="none", name="none", text=""),
        ]
    return prompts


def get_default_uc_preset(model: ModelTypeAlias, uc_preset: int) -> str:
    prompts = get_uc_preset(model)
    if 0 <= uc_preset < len(prompts):
        return prompts[uc_preset].text
    else:
        return "lowres"


def get_uc_preset_index(model: ModelTypeAlias, uc_preset_id: str) -> int | None:
    """Index (``ucPreset``) of the preset category ``uc_preset_id`` for a model; None when it has none."""
    for index, prompt in enumerate(get_uc_preset(model)):
        if prompt.category == uc_preset_id:
            return index
    return None


def get_uc_preset_id(model: ModelTypeAlias, uc_preset: int) -> str | None:
    """
    Category name ("heavy", "light", "human", "furry", "none") that the web client
    sends as ``ucPresetId`` for params_version >= 4. None when the index is unknown.
    """
    prompts = get_uc_preset(model)
    if 0 <= uc_preset < len(prompts):
        return prompts[uc_preset].category
    return None
