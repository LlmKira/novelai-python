# @Author  : sudoskys
# @File    : __init__.py

import base64
import hashlib
import hmac
import json
import logging
import math
import os
import random
import re
import string
from collections.abc import AsyncIterator
from copy import deepcopy
from enum import Enum
from io import BytesIO
from typing import TYPE_CHECKING, Literal, Union, override
from zipfile import BadZipFile, ZipFile

import curl_cffi
import msgpack
from curl_cffi.requests import AsyncSession
from pydantic import ConfigDict, Field, PrivateAttr, field_validator, model_validator

from novelai_python._retry import retry_on_server_error
from novelai_python.sdk.ai._cost import CostCalculator
from novelai_python.sdk.ai._enum import (
    INPAINTING_MODEL_LIST,
    V5_MEDIUM_MODEL_LIST,
    Action,
    ImageFormat,
    Model,
    ModelGroups,
    ModelTypeAlias,
    NoiseSchedule,
    QualityPreset,
    Sampler,
    UCPresetTypeAlias,
    as_model,
    character_reference_error,
    get_character_reference_support,
    get_default_noise_schedule,
    get_default_uc_preset,
    get_inpainting_model,
    get_max_characters,
    get_model_group,
    get_quality_suffix,
    get_supported_noise_schedule,
    get_supported_params,
    get_uc_preset_id,
    get_uc_preset_index,
    is_v5_model,
    model_name,
)
from novelai_python.sdk.ai._enum import (
    UCPreset as UCPreset,  # re-export
)
from novelai_python.sdk.ai._enum import (
    get_modifiers as get_modifiers,
)

from ...._exceptions import APIError, AuthError, ConcurrentGenerationError, DataSerializationError, SessionHttpError
from ...._response.ai.generate_image import ImageGenerateResp, ImageInfo, ImageStreamEvent, RequestParams
from ....credential import CredentialBase
from ....metrics import STATUS_STREAM_ERROR, observe_retry
from ....utils import try_jsonfy
from ....utils.daily_limit import DailyImageLimiter, get_default_limiter
from ....utils.pacing import RequestPacer, paced
from ...schema import ApiBaseModel, close_stream, observed_session
from .auto_text import USER_TEXT_RE, apply_auto_text
from .auto_text import strip_auto_text as strip_auto_text  # re-export
from .params import Params, get_default_params
from .schema import (
    MAX_CHARACTER_REFERENCES,
    OUTFIT_DESCRIPTIONS,
    Character,
    CharacterPosition,
    CharacterReference,
    PositionMap,
    V4NegativePrompt,
    V4Prompt,
    warn_left_out,
)
from .suggest_tags import SuggestTags as SuggestTags  # re-export

if TYPE_CHECKING:
    from novelai_python.tool.image_metadata import ImageMetadata

logger = logging.getLogger(__name__)

ZIP_CONTENT_TYPES = (
    "binary/octet-stream",
    "application/octet-stream",
    "application/x-zip-compressed",
    "application/zip",
)
IMAGE_CONTENT_TYPES = ("image/webp", "image/png", "image/jpeg")


def _sniff_image_extension(data: bytes) -> str | None:
    """Return the file extension when ``data`` is a bare image rather than a zip."""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    return None


def decode_image_json(payload: bytes) -> tuple[list[tuple[str, bytes]], list[ImageInfo]]:
    """Decode opt-in JSON responses, preserving server indices and seeds in response order."""
    doc = json.loads(payload)
    rows = doc.get("images") if isinstance(doc, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("Missing image list")
    files: list[tuple[str, bytes]] = []
    samples: list[ImageInfo] = []
    seen: set[int] = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("image"), str):
            raise ValueError("Invalid image record")
        info = ImageInfo.model_validate(row)
        content = base64.b64decode(row["image"], validate=True)
        suffix = _sniff_image_extension(content)
        if suffix not in {"png", "webp"} or info.index in seen:
            raise ValueError("Invalid image or duplicate index")
        seen.add(info.index)
        files.append((f"image_{info.index}.{suffix}", content))
        samples.append(info)
    return files, samples


def build_multipart_request(request_json: bytes, files: list[tuple[str, bytes]] | None = None) -> tuple[bytes, str]:
    """
    Wrap the request JSON the way the web client does for params_version >= 4:
    image parts first (``image/png``, filename ``blob``), then the JSON part ``request``.
    :param files: (part name, raw bytes) for every image the JSON references by part name.
    :return: (body, Content-Type header value)
    """
    boundary = "----WebKitFormBoundary" + "".join(random.choices(string.ascii_letters + string.digits, k=16))
    body = b""
    for name, data in files or []:
        body += (
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{name}"; filename="blob"\r\n'
                f"Content-Type: image/png\r\n\r\n"
            ).encode()
            + data
            + b"\r\n"
        )
    body += (
        (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="request"; filename="blob"\r\n'
            f"Content-Type: application/json\r\n\r\n"
        ).encode()
        + request_json
        + f"\r\n--{boundary}--\r\n".encode()
    )
    return body, f"multipart/form-data; boundary={boundary}"


# Per-process secret for image cache keys; the web client keys its cache the same way
# (HMAC-SHA256 of the base64 string with a random per-session key).
_IMAGE_CACHE_SECRET = os.urandom(32)


def _image_cache_key(b64: str) -> str:
    return hmac.new(_IMAGE_CACHE_SECRET, b64.encode("utf-8"), hashlib.sha256).hexdigest()


def split_image_parts(request_data: dict) -> list[tuple[str, bytes]]:
    """
    Move base64 images out of a multipart request into their own form parts, in place.

    The server reads every image field of a multipart request as the NAME of a form part
    ("image field references unknown form part" otherwise). Mirrors the web client
    (applyCacheTransformation + form building): ``image`` / ``mask`` /
    ``reference_image`` keep their key with the part name and get ``*_cache_secret_key``;
    ``reference_image_multiple`` / ``director_reference_images`` become ``*_cached`` lists of
    ``{cache_secret_key, data: <part name>}``. The image data is always sent, so the
    server-side cache is never relied on.
    :return: (part name, raw bytes) in the order the web client appends them.
    """
    params = request_data.get("parameters") or {}
    names: dict[str, str] = {}  # base64 -> part name; the same image is sent once

    def part(b64: str, name: str) -> str:
        return names.setdefault(b64, name)

    for key in ("image", "mask", "reference_image"):
        value = params.get(key)
        if isinstance(value, str) and value:
            params[key] = part(value, key)
            params[f"{key}_cache_secret_key"] = _image_cache_key(value)
    for key, prefix in (("reference_image_multiple", "ref_multiple_"), ("director_reference_images", "director_ref_")):
        values = params.pop(key, None)
        if values:
            params[f"{key}_cached"] = [
                {"cache_secret_key": _image_cache_key(v), "data": part(v, f"{prefix}{i}")} for i, v in enumerate(values)
            ]
    return [(name, base64.b64decode(b64)) for b64, name in names.items()]


def _is_raw_image_b64(value: str) -> bool:
    """True when ``value`` is base64-encoded PNG, WebP or JPEG image bytes rather than an encoded vibe."""
    try:
        # 16 base64 chars decode to 12 bytes, enough to sniff PNG (8 B), WebP (12 B) and JPEG (3 B).
        prefix = base64.b64decode(value[:16])
    except Exception:
        return False
    return _sniff_image_extension(prefix) is not None


def _has_quality(prompt: str, quality_tags: str, suffix: str) -> bool:
    """True when the base prompt already holds the quality tags this model adds."""
    if not (quality_tags or suffix):
        return False
    first = prompt.split("|")[0]
    match = USER_TEXT_RE.search(first)
    base = first[: match.end() - 5] if match else first
    base = re.sub(r":[\d.]+$", "", base.rstrip()).rstrip(",.、。 ")
    if quality_tags and base.startswith(quality_tags):
        return True
    if not suffix:
        return False
    return base.endswith(suffix) or base == suffix.lstrip(", ")


class GenerateImageInfer(ApiBaseModel):
    _endpoint: str = PrivateAttr("https://image.novelai.net")
    """Endpoint"""

    _mutual_exclusion: bool = PrivateAttr(False)
    """Positive words and negative words are mutually exclusive, and conflicting negative words are deleted first."""

    def set_mutual_exclusion(self, value: bool):
        """
        **Enable This will modify the negative prompt.**
        Default is False.

        Positive words and negative words are mutually exclusive, and conflicting negative words are deleted first.
        :param value: bool
        :return: self
        """
        self._mutual_exclusion = bool(value)
        return self

    input: str = "1girl"
    model: ModelTypeAlias = Model.NAI_DIFFUSION_5_FULL
    action: Action = Field(default=Action.GENERATE, description="Mode for img generate")

    @field_validator("action", mode="before")
    @classmethod
    def _coerce_action(cls, value: Action | str) -> Action:
        # JSON brings "infill" / "img2img" as a string; the validators compare with Action
        return Action(value)

    @field_validator("model", mode="after")
    @classmethod
    def _model_enum(cls, value: ModelTypeAlias) -> ModelTypeAlias:
        # A JSON body brings the model as a string, and the smart union keeps it a str
        value = as_model(value)
        if value == Model.NAI_DIFFUSION_5_CURATED_INPAINTING:
            logger.warning(
                "nai-diffusion-5-curated-inpainting does not exist on NovelAI; "
                "inpainting with V4.5 Curated, as the web client does"
            )
            return get_inpainting_model(value)
        return value

    parameters: Params
    use_new_shared_trial: bool = False
    recaptcha_token: str | None = None
    """
    reCAPTCHA Enterprise token the web client attaches to free-trial generations.
    Not produced by this library; pass one through only if you already hold it.
    """
    auto_text: bool = Field(default=True)
    """V5: append ``teXt:`` with the quoted texts of the prompt, as novelai.net does (see auto_text.py)."""
    model_config = ConfigDict(extra="ignore")

    @override
    def model_post_init(self, *args) -> None:
        """
        Post-initialization hook.
        Simulate website logic to add negative prompt based on ucPreset and qualityToggle.
        :param args: Any
        :return: None
        """
        # Must be a string
        if self.parameters.negative_prompt is None:
            self.parameters.negative_prompt = ""

        # ucPresetId (what params_version 4 sends) names the preset; the text below must be the same one
        if self.model in V5_MEDIUM_MODEL_LIST:
            self.parameters.ucPresetId = "heavy"  # fixedSettings in the web client
        if self.parameters.ucPresetId is not None:
            index = get_uc_preset_index(self.model, self.parameters.ucPresetId)
            if index is not None:
                self.parameters.ucPreset = index

        # Add negative prompt based on ucPreset
        if self.parameters.ucPreset is not None:
            uc_preset = self.parameters.ucPreset

            # If ucPreset is Enum, get the value
            if isinstance(self.parameters.ucPreset, Enum):
                uc_preset = self.parameters.ucPreset.value
            default_negative_prompt = get_default_uc_preset(self.model, uc_preset)

            # Lowres means we don't found any negative prompt.
            # If the default negative prompt is lowres, and the user has set a negative prompt,
            # then the default negative prompt is not added.
            if self.parameters.negative_prompt and default_negative_prompt == "lowres":
                default_negative_prompt = ""

            # A body that went through JSON (the server routes) already carries the preset
            # (maybe without the nsfw tag, removed below when the prompt asks for it)
            have = {t.strip() for t in self.parameters.negative_prompt.split(",")}
            if default_negative_prompt and {t.strip() for t in default_negative_prompt.split(",")} - {"nsfw"} <= have:
                default_negative_prompt = ""

            # Combine the negative prompt preset and the user's negative prompt
            self.parameters.negative_prompt = ", ".join(
                filter(None, [default_negative_prompt, self.parameters.negative_prompt])
            )

        # Add quality prompt based on qualityToggle / qualityPresetId
        modifier = get_quality_suffix(self.model, self.parameters.qualityPresetId)
        quality_tags, suffix = modifier.qualityTags, modifier.suffix
        quality_preset = self.parameters.qualityPresetId
        if isinstance(quality_preset, Enum):
            quality_preset = quality_preset.value
        use_quality = bool(self.parameters.qualityToggle and quality_preset != "none")
        if not use_quality or _has_quality(self.input, quality_tags, suffix):
            # off, or already applied: a body that went through JSON comes back enhanced
            quality_tags, suffix = "", ""
        # Transparent BG (V5): the web client puts "transparent background" in front of the
        # quality suffix, or alone when quality tags are off (addQualityToPrompt).
        transparent = bool(self.parameters.tag_hint_transparent_background) and is_v5_model(self.model)
        if transparent:
            self.parameters.straight_alpha = True
            if "transparent background" not in self.input:
                suffix = ", transparent background" + suffix
            else:
                transparent = False  # already written by the user, only the quality tags are left to add

        def enhance_text_part(_part, _quality_tags, _suffix):
            match = USER_TEXT_RE.search(_part)
            if match is None:
                return _quality_tags + _part + _suffix
            # Insert quality / transparent tags immediately before the Text: block so the
            # rendered text block stays at the end of the prompt (as NovelAI requires).
            text_start = match.end() - 5
            head, tail = _part[:text_start], _part[text_start:]
            core = head.rstrip()
            ws = head[len(core) :]
            if not core:
                prefix = (_quality_tags + _suffix.lstrip(", ")).rstrip(", ")
                return f"{prefix}. {tail}" if prefix else _part
            if core[-1] in (",", ".", "、", "。"):
                sep = core[-1]
                body = core[:-1].rstrip()
                if not body:
                    prefix = (_quality_tags + _suffix.lstrip(", ")).rstrip(", ")
                    return f"{prefix}{sep}{ws}{tail}" if prefix else _part
                return f"{_quality_tags}{body}{_suffix}{sep}{ws}{tail}"
            dot = "." if _suffix and "\n" not in ws else ""
            return f"{_quality_tags}{core}{_suffix}{dot}{ws}{tail}"

        def enhance_simple_part(_part, _quality_tags, _suffix):
            match = re.search(r"(:[\d.]+$)", _part)
            matched_value = match.group(0) if match else None
            core_part = _part[: -len(matched_value)] if matched_value else _part
            return _quality_tags + core_part + _suffix + (matched_value or "")

        def enhance_message(_prompt):
            try:
                if get_supported_params(self.model).characterPrompts:
                    parts = _prompt.split("|")
                    enhanced_parts = [
                        quality_tags + part + suffix
                        if index == 0 and not get_supported_params(self.model).text
                        else enhance_text_part(part, quality_tags, suffix)
                        if index == 0
                        else part
                        for index, part in enumerate(parts)
                    ]
                    return "|".join(enhanced_parts)
                else:
                    parts = _prompt.split("|")
                    enhanced_parts = [enhance_simple_part(part, quality_tags, suffix) for part in parts]
                    return "|".join(enhanced_parts)
            except Exception as e:
                logger.error(
                    f"Failed to enhance `{_prompt}` because {e},"
                    f"Report this issue to https://github.com/LLMKIRA/novelai-python/issues"
                )
                return _prompt

        if use_quality or transparent:
            logger.debug("Adding quality / transparent-background tags to the input prompt.")
            self.input = enhance_message(self.input)

        # Last, after the quality suffix: the text block has to end the base prompt
        if self.auto_text and is_v5_model(self.model):
            chars = [
                {
                    "prompt": c.prompt,
                    "enabled": c.enabled,
                    "center": (c.center.value if isinstance(c.center, PositionMap) else c.center).model_dump(),
                }
                for c in self.parameters.characterPrompts
            ]
            use_coords = any(c.center != PositionMap.AUTO for c in self.parameters.characterPrompts)
            self.input = apply_auto_text(self.input, chars, use_coords)

        if self._mutual_exclusion:
            logger.debug("Mutual exclusion is enabled, will modify negative prompt.")
            input_prompt = {x.strip(): x for x in self.input.split(",")}
            uc_prompt = {x.strip(): x for x in self.parameters.negative_prompt.split(",")}
            # Remove conflicting negative words
            for key in input_prompt:
                if key in uc_prompt:
                    uc_prompt.pop(key)
            self.parameters.negative_prompt = ",".join(uc_prompt.values()).strip()

        # Instantly remove nsfw if input contains it
        elif "nsfw" in self.input and "nsfw" in self.parameters.negative_prompt:
            uc_prompt = {x.strip(): x for x in self.parameters.negative_prompt.split(",")}
            uc_prompt.pop("nsfw", None)

            self.parameters.negative_prompt = ",".join(uc_prompt.values()).strip()

    @model_validator(mode="after")
    def _build_v5_params(self):
        """
        params_version 4 (NAI V5): the web client names presets instead of numbering them.
        :return: self
        """
        if is_v5_model(self.model) and self.parameters.params_version < 4:
            logger.warning(f"{self.model} requires params_version 4, upgrading request shape.")
            self.parameters.params_version = 4
        if self.parameters.tag_hint_transparent_background is not True or not is_v5_model(self.model):
            # the web client deletes the key unless Transparent BG (a V5 feature) is on
            self.parameters.tag_hint_transparent_background = None
        if self.parameters.params_version < 4:
            return self
        if self.model in V5_MEDIUM_MODEL_LIST:
            # fixedSettings in the web client
            self.parameters.steps = 14
            self.parameters.sampler = Sampler.K_EULER_ANCESTRAL
            self.parameters.ucPresetId = "heavy"
        if self.parameters.ucPresetId is None and self.parameters.ucPreset is not None:
            uc_preset = self.parameters.ucPreset
            if isinstance(uc_preset, Enum):
                uc_preset = uc_preset.value
            self.parameters.ucPresetId = get_uc_preset_id(self.model, uc_preset)
        if self.parameters.qualityPresetId is None:
            self.parameters.qualityPresetId = (
                QualityPreset.STANDARD if self.parameters.qualityToggle else QualityPreset.NONE
            )
        return self

    character_references: list[CharacterReference] | None = Field(default=None, exclude=True)
    """Precise Reference images, turned into ``director_reference_*`` for the model the request goes to."""

    @model_validator(mode="after")
    def _precise_reference(self):
        inpainting = self.action == Action.INFILL
        if not (self.character_references or self.parameters.director_reference_images):
            return self
        support = get_character_reference_support(self.model, inpainting=inpainting)
        if support is None:
            raise ValueError(character_reference_error(self.model, inpainting=inpainting))
        if self.character_references:
            model = get_inpainting_model(self.model) if inpainting else self.model
            for key, value in CharacterReference.to_params(self.character_references, model=model).items():
                setattr(self.parameters, key, value)
            self.character_references = None
        references = self.parameters.director_reference_images or []
        if len(references) > MAX_CHARACTER_REFERENCES:
            raise ValueError(f"At most {MAX_CHARACTER_REFERENCES} Precise Reference images, got {len(references)}")
        if not support.outfits and any(
            d["caption"]["base_caption"] in OUTFIT_DESCRIPTIONS
            for d in self.parameters.director_reference_descriptions or []
        ):
            raise ValueError(
                f"{model_name(self.model)} takes no outfit reference: build the fields with "
                "CharacterReference.to_params(..., model=...) for this model, or pass character_references."
            )
        if self.parameters.reference_image_multiple:
            # the web client sends no vibes while a Precise Reference is set
            warn_left_out(
                "Vibe Transfer does not work together with Precise Reference: the vibes are left out of the "
                "request, as the web client does."
            )
            self.parameters.reference_image_multiple = None
            self.parameters.reference_information_extracted_multiple = None
            self.parameters.reference_strength_multiple = None
        return self

    @model_validator(mode="after")
    def _build_nai4_prompt(self):
        """
        Build V4Prompt and V4NegativePrompt from character prompts.
        :return: self
        """
        if get_supported_params(self.model).v4_0legacyUC:
            self.parameters.legacy_uc = get_supported_params(self.model).v4_0legacyUC
        if get_supported_params(self.model).v4Prompts:
            if self.parameters.v4_prompt is None:
                # Remove furry tag from base caption
                base_caption = self.input
                if get_supported_params(self.model).hasFurryMode and base_caption.startswith("fur dataset, "):
                    base_caption = base_caption.replace("fur dataset, ", "")
                self.parameters.v4_prompt = V4Prompt.build_from_character_prompts(
                    base_caption=base_caption, character_prompts=self.parameters.characterPrompts
                )
            if self.parameters.v4_negative_prompt is None:
                self.parameters.v4_negative_prompt = V4NegativePrompt.build_from_character_prompts(
                    negative_prompt=self.parameters.negative_prompt or "",
                    character_prompts=self.parameters.characterPrompts,
                    legacy_uc=self.parameters.legacy_uc,
                )
        caps = get_supported_params(self.model)
        if not caps.vibetransfer:
            if self.parameters.reference_image_multiple:
                warn_left_out(
                    f"{model_name(self.model)} does not support Vibe Transfer: the vibes are left out of the request."
                )
            self.parameters.reference_image_multiple = None  # Auto exclude None values
            self.parameters.reference_information_extracted_multiple = None  # Auto exclude None values
            self.parameters.reference_strength_multiple = None  # Auto exclude None values
        elif self.parameters.reference_image_multiple:
            if caps.encodedVibes:
                if any(
                    isinstance(ref, str) and _is_raw_image_b64(ref) for ref in self.parameters.reference_image_multiple
                ):
                    raise ValueError(
                        f"{model_name(self.model)} takes encoded vibes, not raw images: "
                        "encode the image first with EncodeVibe(image=..., model=...).request(session).vibe_b64."
                    )
                if not self.parameters.reference_information_extracted_multiple:
                    self.parameters.reference_information_extracted_multiple = None
            elif not self.parameters.reference_information_extracted_multiple:
                raise ValueError(
                    f"{model_name(self.model)} requires reference_information_extracted_multiple with Vibe Transfer."
                )

        if not get_supported_params(self.model).controlnet:
            if self.parameters.controlnet_condition is not None:
                logger.warning("ControlNet is not supported for this model.")
                self.parameters.controlnet_condition = None
            if self.parameters.controlnet_model is not None:
                logger.warning("ControlNet is not supported for this model.")
                self.parameters.controlnet_model = None
        return self

    @model_validator(mode="after")
    def _backend_logic(self):
        """
        Calibration results.

        **NOTE: It is forbidden to write logic that does not belong to novelai.net here**
        :return: self
        """
        if self.parameters.characterPrompts:
            limit = get_max_characters(self.model)
            if len(self.parameters.characterPrompts) > limit:
                raise ValueError(
                    f"{self.model} takes at most {limit} characters, got {len(self.parameters.characterPrompts)}"
                )
            self.parameters.use_coords = any([c.center != PositionMap.AUTO for c in self.parameters.characterPrompts])

            if get_supported_params(self.model).v4Prompts and self.parameters.v4_prompt is not None:
                self.parameters.v4_prompt.use_coords = self.parameters.use_coords
        # Mix Prompt Warning
        if self.input.count("|") > 6:
            logger.warning("Maximum prompt mixes exceeded. Extra will be ignored.")

        # Remove the image if the model does not support it
        if self.parameters.image is None:
            self.parameters.strength = None
            self.parameters.noise = None

        # == Sampler ==
        if self.parameters.sampler in [Sampler.NAI_SMEA]:
            self.parameters.sm = True
            self.parameters.sampler = Sampler.K_EULER_ANCESTRAL

        if self.parameters.sampler in [Sampler.NAI_SMEA_DYN]:
            if not self.parameters.sm_dyn:
                logger.warning("sm and sm_dyn is enabled when using nai_smea_dyn sampler.")
            self.parameters.sampler = Sampler.K_EULER_ANCESTRAL
            self.parameters.sm = True
            self.parameters.sm_dyn = True

        if self.parameters.sm_dyn and (not self.parameters.sm):
            logger.warning("sm_dyn is disabled when sm is disabled.")
            self.parameters.sm_dyn = False

        # DDIM DON'T SUPPORT sm and sm_dyn
        if self.parameters.sampler in [Sampler.DDIM, Sampler.DDIM_V3]:
            if self.parameters.sm_dyn or self.parameters.sm:
                logger.warning("sm and sm_dyn is disabled when using ddim sampler.")
            self.parameters.sm = False
            self.parameters.sm_dyn = False

        if self.action != Action.INFILL:
            self.parameters.mask = None

        if self.parameters.uncond_scale == 0:
            self.parameters.uncond_scale = 0.00001
        if get_model_group(self.model) == ModelGroups.STABLE_DIFFUSION:
            self.parameters.uncond_scale = None

        caps = get_supported_params(self.model)
        if not caps.cfgRescale:
            self.parameters.cfg_rescale = None
        if not caps.noiseSchedule:
            self.parameters.noise_schedule = None

        if (self.model in INPAINTING_MODEL_LIST) and (self.parameters.sampler in [Sampler.DDIM, Sampler.DDIM_V3]):
            self.parameters.sampler = Sampler.K_EULER_ANCESTRAL

        # AUTO SMEA SETTING
        """
        def sm_size_cast(model: Model):
            if model in [
                Model.NAI_DIFFUSION_V3,
                Model.NAI_DIFFUSION_V3_INPAINTING,
                Model.NAI_DIFFUSION_FURRY_V3,
                Model.NAI_DIFFUSION_FURRY_V3_INPAINTING,
                Model.CUSTOM
            ]:
                return 2166785
            return 1064961
        if self.parameters.autoSmea and (self.parameters.width * self.parameters.height < sm_size_cast(self.model)):
            self.parameters.autoSmea = False
        """

        if self.parameters.sampler in [
            Sampler.DDIM,
            Sampler.PLMS,
            Sampler.K_LMS,
            Sampler.NAI_SMEA,
            Sampler.NAI_SMEA_DYN,
            Sampler.DDIM_V3,
            Sampler.K_DPM_FAST,
        ]:
            self.parameters.noise_schedule = None

        if (
            self.parameters.sampler == Sampler.K_EULER_ANCESTRAL
            and self.parameters.noise_schedule != NoiseSchedule.NATIVE
        ):
            self.parameters.deliberate_euler_ancestral_bug = False
            self.parameters.prefer_brownian = True

        # An explicit sigma is already the final wire value, including on queue reload.
        if not get_supported_params(self.model).cfgDelay:
            self.parameters.skip_cfg_above_sigma = None

        if not get_supported_params(self.model).smea:
            self.parameters.sm = None
            self.parameters.sm_dyn = None

        if not get_supported_params(self.model).dynamicThresholding:
            self.parameters.dynamic_thresholding = False

        if self.model == Model.CUSTOM and self.action == Action.INFILL:
            self.endpoint = "http://custom-exposed-full-inpaint-anime-v4-staging.ai.svc.cluster.local/"

        # == Noise Schedule ==
        if is_v5_model(self.model):
            self.parameters.noise_schedule = NoiseSchedule.KARRAS
        elif self.parameters.noise_schedule is None:
            self.parameters.noise_schedule = get_default_noise_schedule(self.parameters.sampler)
        supported_noise_schedule = get_supported_noise_schedule(sample_type=self.parameters.sampler, model=self.model)
        if supported_noise_schedule:
            if self.parameters.noise_schedule not in supported_noise_schedule:
                raise ValueError(f"Invalid noise_schedule, must be one of {supported_noise_schedule}")
        else:
            logger.warning(f"Inactive sampler {self.parameters.sampler} does not support noise_schedule.")

        # == Action ==
        if self.action == Action.GENERATE:
            if self.parameters.image is not None:
                raise ValueError("You are using generate action, image is not required for non-generate mode.")
            if self.parameters.mask is not None:
                raise ValueError("You are using generate action, mask is not required for non-generate mode.")
        if self.action == Action.INFILL:
            if self.model not in INPAINTING_MODEL_LIST:
                raise ValueError(f"You must use {INPAINTING_MODEL_LIST}")
            if not self.parameters.mask:
                logger.warning("Mask maybe required for infill mode!")
        if self.action == Action.IMG2IMG and self.parameters.extra_noise_seed is None:
            self.parameters.extra_noise_seed = self.parameters.seed
        if self.action == Action.IMG2IMG:
            if self.parameters.sm_dyn is True:
                logger.warning("sm_dyn be disabled when sm in Img2Img mode.")
            if self.parameters.sm is True:
                logger.warning("sm be disabled when sm_dyn in Img2Img mode.")
            self.parameters.sm = False
            self.parameters.sm_dyn = False
            if self.parameters.image is None:
                raise ValueError("image is must required for img2img mode.")
        # == Color Correction ==
        if self.action == Action.IMG2IMG:
            self.parameters.color_correct = True

        if (
            get_supported_params(self.model).img2imgInpainting
            and self.parameters.mask
            and self.parameters.inpaintImg2ImgStrength != 1
        ):
            self.parameters.color_correct = True

        return self

    @property
    def base_url(self) -> str:
        return f"{self.endpoint.strip('/')}/ai/generate-image"

    @property
    def stream_url(self) -> str:
        return f"{self.endpoint.strip('/')}/ai/generate-image-stream"

    def calculate_cost(self, is_opus: bool = False, usage_negative: bool = False):
        """
        Calculate the Anlas cost of current parameters, as the web client shows it.
        :param is_opus: Whether the account is Opus.
        :param usage_negative: The Opus usage bar is below zero (``SubscriptionUsage.isNegative``).
        :return: The cost of the current parameters.
        :raises ValueError: If failed to calculate cost.
        """
        try:
            return CostCalculator.calculate(
                width=self.parameters.width,
                height=self.parameters.height,
                steps=self.parameters.steps,
                model=self.model,
                image=bool(self.parameters.image),
                n_samples=self.parameters.n_samples,
                account_tier=3 if is_opus else 1,
                strength=self.parameters.strength,
                sampler=self.parameters.sampler,
                is_sm_enabled=bool(self.parameters.sm),
                is_sm_dynamic=bool(self.parameters.sm_dyn),
                is_account_active=True,
                mask=bool(self.parameters.mask),
                inpaint_strength=self.parameters.inpaintImg2ImgStrength,
                character_references=len(self.parameters.director_reference_images or []),
                vibe_references=len(self.parameters.reference_image_multiple or []),
                usage_negative=usage_negative,
            )
        except Exception as e:
            raise ValueError("Failed to calculate cost") from e

    @classmethod
    def from_metadata(
        cls,
        metadata: "ImageMetadata",
        *,
        model: ModelTypeAlias | None = None,
        image: bytes | str | None = None,
    ) -> "GenerateImageInfer":
        """
        Rebuild the request that produced an image from its NovelAI metadata.

        The prompt and negative prompt in the metadata are final (quality tags and the
        negative preset are already in them), so quality toggle, uc preset and auto text
        are switched off, and characters come back with their own negative prompt and
        position.

        :param metadata: ``ImageMetadata.load_image(...)`` of the image.
        :param model: Override when the metadata hash does not map to a model.
        :param image: Source image of an img2img generation. It is not stored in the
            metadata; without it an Img2ImgRequest is rebuilt as a plain generation.
        :return: GenerateImageInfer
        :raises ValueError: The metadata has no comment or the model is unknown.
        """
        meta = metadata.Comment
        if meta is None:
            raise ValueError("Image metadata has no Comment, nothing to rebuild")
        model = model or metadata.used_model
        if model is None:
            raise ValueError(f"Unknown model {metadata.Source!r}, pass model=")

        v4p = meta.v4_prompt or {}
        v4n = meta.v4_negative_prompt or {}
        base = (v4p.get("caption") or {}).get("base_caption")
        prompt = base if base is not None else meta.prompt or ""
        negative = (v4n.get("caption") or {}).get("base_caption")
        negative = negative if negative is not None else meta.uc or ""
        neg_chars = (v4n.get("caption") or {}).get("char_captions") or []
        characters = []
        for i, cc in enumerate((v4p.get("caption") or {}).get("char_captions") or []):
            centers = cc.get("centers") or []
            characters.append(
                Character(
                    prompt=cc.get("char_caption") or "",
                    uc=(neg_chars[i].get("char_caption") or "") if i < len(neg_chars) else "",
                    center=CharacterPosition(**centers[0]) if centers else PositionMap.AUTO,
                )
            )

        params = get_default_params(model)
        params.qualityToggle = False
        params.ucPreset = None
        params.negative_prompt = negative
        params.characterPrompts = characters
        params.legacy_uc = bool(v4n.get("legacy_uc", False))
        for field in (
            "width",
            "height",
            "steps",
            "scale",
            "cfg_rescale",
            "seed",
            "n_samples",
            "sm",
            "sm_dyn",
            "dynamic_thresholding",
            "controlnet_strength",
            "legacy",
            "legacy_v3_extend",
            "deliberate_euler_ancestral_bug",
            "prefer_brownian",
            "straight_alpha",
            "tag_hint_qt",
            "tag_hint_uc_preset",
        ):
            value = getattr(meta, field, None)
            if value is not None:
                setattr(params, field, value)
        if meta.sampler:
            params.sampler = Sampler(meta.sampler)
        if meta.noise_schedule:
            params.noise_schedule = NoiseSchedule(meta.noise_schedule)
        if meta.uncond_scale not in (None, 0, 1):
            params.uncond_scale = meta.uncond_scale
        if meta.reference_strength_multiple:
            logger.warning("The metadata keeps vibe strengths but not the vibe images, vibe transfer is dropped")

        action = Action.GENERATE
        if meta.request_type == "Img2ImgRequest":
            if image is None:
                logger.warning("Img2ImgRequest without the source image, rebuilding as a plain generation")
            else:
                action = Action.IMG2IMG
                params.image = image
                for field in ("strength", "noise", "extra_noise_seed"):
                    value = getattr(meta, field, None)
                    if value is not None:
                        setattr(params, field, value)

        infer = cls(input=prompt, model=model, action=action, parameters=params, auto_text=False)
        color_correct = getattr(meta, "color_correct", None)
        if action == Action.IMG2IMG and color_correct is not None:
            infer.parameters.color_correct = color_correct  # the validators force True for img2img
        # Metadata stores the final threshold, including any fractional part.
        if get_supported_params(model).cfgDelay:
            sigma = meta.skip_cfg_above_sigma
            infer.parameters.skip_cfg_above_sigma = sigma
        if infer.parameters.v4_prompt is not None and "use_coords" in v4p:
            infer.parameters.use_coords = infer.parameters.v4_prompt.use_coords = bool(v4p["use_coords"])
        return infer

    @staticmethod
    def _apply_overrides(
        params: Params,
        model: Model | str,
        *,
        negative_prompt: str | None = None,
        ucPreset: UCPresetTypeAlias = None,
        sm: bool | None = None,
        steps: int | None = None,
        seed: int | None = None,
        sampler: Sampler | str | None = None,
        width: int | None = None,
        height: int | None = None,
        add_original_image: bool | None = None,
        character_prompts: list[Character] | None = None,
        reference_image_multiple: list[str | bytes] | None = None,
        reference_strength_multiple: list[float] | None = None,
        reference_information_extracted_multiple: list[float] | None = None,
        qualityToggle: bool | None = None,
        decrisp_mode: bool | None = None,
        variety_boost: bool | None = None,
    ) -> None:
        """Apply the overrides shared by ``build_generate``, ``build_img2img`` and ``build_infill``."""
        if negative_prompt is not None:
            params.negative_prompt = negative_prompt
        if ucPreset is not None:
            params.ucPreset = ucPreset
        if sm is not None:
            params.sm = sm
        if steps is not None:
            params.steps = steps
        if seed is not None:
            params.seed = seed
        if sampler is not None:
            params.sampler = Sampler(sampler)
        if width is not None:
            params.width = width
        if height is not None:
            params.height = height
        if add_original_image is not None:
            params.add_original_image = add_original_image
        if character_prompts is not None:
            params.characterPrompts = character_prompts
        if reference_image_multiple is not None:
            params.reference_image_multiple = reference_image_multiple
        if reference_strength_multiple is not None:
            params.reference_strength_multiple = reference_strength_multiple
        if reference_information_extracted_multiple is not None:
            params.reference_information_extracted_multiple = reference_information_extracted_multiple
        if qualityToggle is not None:
            params.qualityToggle = qualityToggle
        if decrisp_mode is not None:
            params.dynamic_thresholding = decrisp_mode
        if variety_boost is not None:
            # Scale only a UI toggle. Raw parameters and metadata already carry the final threshold.
            params.skip_cfg_above_sigma = None
            caps = get_supported_params(model)
            if variety_boost and caps.cfgDelay:
                divisor, weight = (1, 3) if as_model(model) == Model.DALLE_MINI else (8, 4)
                area = weight * (params.width // divisor) * (params.height // divisor)
                params.skip_cfg_above_sigma = math.ceil(caps.cfgDelaySigma * math.sqrt(area / (4 * 104 * 152)))

    @staticmethod
    def build_generate(
        prompt: str,
        *,
        model: Model | str = Model.NAI_DIFFUSION_5_FULL,
        negative_prompt: str | None = None,
        ucPreset: UCPresetTypeAlias = None,
        sm: bool | None = None,
        steps: int | None = None,
        seed: int | None = None,
        sampler: Sampler | str | None = None,
        width: int | None = None,
        height: int | None = None,
        add_original_image: bool | None = None,
        character_prompts: list[Character] | None = None,
        reference_image_multiple: list[str | bytes] | None = None,
        reference_strength_multiple: list[float] | None = None,
        reference_information_extracted_multiple: list[float] | None = None,
        qualityToggle: bool | None = None,
        decrisp_mode: bool | None = None,
        variety_boost: bool | None = None,
        furry_mode: bool | None = None,
        use_trial: bool = False,
        transparent_background: bool | None = None,
        character_references: list[CharacterReference] | None = None,
    ):
        """
        Quickly construct a parameter class that meets the requirements.

        If you need to define more parameters, you should initialize the Param class yourself.

        :param sm:
        :param reference_information_extracted_multiple:
        :param reference_strength_multiple:
        :param reference_image_multiple:
        :param prompt: Given prompt.
        :param model: Model for generation.
        :param negative_prompt: The things you don't want to see in the image.
        :param ucPreset: The negative prompt preset.
        :param steps: The steps for generation.
        :param seed: The seed for generation.
        :param sampler: The sampler for generation.
        :param width: The width of the image.
        :param height: The height of the image.
        :param add_original_image: Overlay Original Image. Prevents the existing image from changing,
                                    but can introduce seams along the edge of the mask.
        :param character_prompts: Character Prompts.
        :param qualityToggle: Use modifiers to make your images look more hentai.
        :param decrisp_mode: Reduce artifacts caused by high prompt guidance values.
        :param variety_boost: A new feature to improve the diversity of samples.
        :param furry_mode: Whether to use furry mode.
        :param transparent_background: V5 only: transparent background, as the web client's "Transparent BG".
        :param character_references: Precise Reference images; which models take them, and the errors and
            warnings, are in ``CharacterReference``.
        :return:
        """
        params = get_default_params(model)
        GenerateImageInfer._apply_overrides(
            params,
            model,
            negative_prompt=negative_prompt,
            ucPreset=ucPreset,
            sm=sm,
            steps=steps,
            seed=seed,
            sampler=sampler,
            width=width,
            height=height,
            add_original_image=add_original_image,
            character_prompts=character_prompts,
            reference_image_multiple=reference_image_multiple,
            reference_strength_multiple=reference_strength_multiple,
            reference_information_extracted_multiple=reference_information_extracted_multiple,
            qualityToggle=qualityToggle,
            decrisp_mode=decrisp_mode,
            variety_boost=variety_boost,
        )
        if furry_mode is True:
            prompt = f"fur dataset, {prompt}"
        if transparent_background is not None:
            params.tag_hint_transparent_background = transparent_background
        return GenerateImageInfer(
            input=prompt,
            model=model,
            action=Action.GENERATE,
            parameters=params,
            use_new_shared_trial=use_trial,
            character_references=character_references,
        )

    @staticmethod
    def build_img2img(
        prompt: str,
        *,
        model: Model | str = Model.NAI_DIFFUSION_4_5_FULL,
        image: bytes | str,
        strength: float | None = None,
        noise: float | None = None,
        seed: int | None = None,
        extra_noise_seed: int | None = None,
        negative_prompt: str | None = None,
        ucPreset: UCPresetTypeAlias = None,
        steps: int | None = None,
        sampler: Sampler | str | None = None,
        width: int | None = None,
        height: int | None = None,
        add_original_image: bool | None = None,
        character_prompts: list[Character] | None = None,
        reference_image_multiple: list[str | bytes] | None = None,
        reference_strength_multiple: list[float] | None = None,
        reference_information_extracted_multiple: list[float] | None = None,
        qualityToggle: bool | None = None,
        decrisp_mode: bool | None = None,
        variety_boost: bool | None = None,
        use_trial: bool = True,
        character_references: list[CharacterReference] | None = None,
    ):
        """
        Quickly construct a parameter class that meets the requirements.

        If you need to define more parameters, you should initialize the Param class yourself.

        :param character_references: Precise Reference images; which models take them, and the errors and
            warnings, are in ``CharacterReference``.
        :param strength:
        :param image:
        :param noise: For image to image
        :param extra_noise_seed: Get extra_noise_seed
        :param reference_information_extracted_multiple:
        :param reference_strength_multiple:
        :param reference_image_multiple:
        :param prompt: Given prompt.
        :param model: Model for generation, which NOT end with 'inpainting'.
        :param negative_prompt: The things you don't want to see in the image.
        :param ucPreset: The negative prompt preset.
        :param steps: The steps for generation.
        :param seed: The seed for generation.
        :param sampler: The sampler for generation.
        :param width: The width of the image.
        :param height: The height of the image.
        :param add_original_image: Overlay Original Image. Prevents the existing image from changing,
                                    but can introduce seams along the edge of the mask.
        :param character_prompts: Character Prompts.
        :param qualityToggle: Use modifiers to make your images look more hentai.
        :param decrisp_mode: Reduce artifacts caused by high prompt guidance values.
        :param variety_boost: A new feature to improve the diversity of samples.
        :return:
        """
        params = get_default_params(model)
        params.image = image  # image is required for img2img
        if strength is not None:
            params.strength = strength
        if noise is not None:
            params.noise = noise
        if extra_noise_seed is not None:
            params.extra_noise_seed = extra_noise_seed
        GenerateImageInfer._apply_overrides(
            params,
            model,
            negative_prompt=negative_prompt,
            ucPreset=ucPreset,
            steps=steps,
            seed=seed,
            sampler=sampler,
            width=width,
            height=height,
            add_original_image=add_original_image,
            character_prompts=character_prompts,
            reference_image_multiple=reference_image_multiple,
            reference_strength_multiple=reference_strength_multiple,
            reference_information_extracted_multiple=reference_information_extracted_multiple,
            qualityToggle=qualityToggle,
            decrisp_mode=decrisp_mode,
            variety_boost=variety_boost,
        )
        return GenerateImageInfer(
            input=prompt,
            model=model,
            action=Action.IMG2IMG,
            parameters=params,
            use_new_shared_trial=use_trial,
            character_references=character_references,
        )

    @staticmethod
    def build_infill(
        prompt: str,
        *,
        model: Model | str,
        image: bytes | str,
        mask: bytes | str,
        strength: float | None = None,
        negative_prompt: str | None = None,
        ucPreset: UCPresetTypeAlias = None,
        steps: int | None = None,
        seed: int | None = None,
        sampler: Sampler | str | None = None,
        width: int | None = None,
        height: int | None = None,
        add_original_image: bool | None = None,
        character_prompts: list[Character] | None = None,
        reference_image_multiple: list[str | bytes] | None = None,
        reference_strength_multiple: list[float] | None = None,
        reference_information_extracted_multiple: list[float] | None = None,
        qualityToggle: bool | None = None,
        decrisp_mode: bool | None = None,
        variety_boost: bool | None = None,
        character_references: list[CharacterReference] | None = None,
    ):
        """
        Quickly construct a parameter class that meets the requirements.

        If you need to define more parameters, you should initialize the Param class yourself.

        :param character_references: Precise Reference images; which models take them, and the errors and
            warnings, are in ``CharacterReference``.
        :param strength: The strength
        :param mask: Given mask
        :param image: Given image
        :param reference_information_extracted_multiple:
        :param reference_strength_multiple:
        :param reference_image_multiple:
        :param prompt: Given prompt.
        :param model: Model for generation.
        :param negative_prompt: The things you don't want to see in the image.
        :param ucPreset: The negative prompt preset.
        :param steps: The steps for generation.
        :param seed: The seed for generation.
        :param sampler: The sampler for generation.
        :param width: The width of the image.
        :param height: The height of the image.
        :param add_original_image: Overlay Original Image. Prevents the existing image from changing,
                                    but can introduce seams along the edge of the mask.
        :param character_prompts: Character Prompts.
        :param qualityToggle: Use modifiers to make your images look more hentai.
        :param decrisp_mode: Reduce artifacts caused by high prompt guidance values.
        :param variety_boost: A new feature to improve the diversity of samples.
        :return:
        """
        # A base model is inpainted with its inpainting model, as in the web client
        model = get_inpainting_model(model) or model
        params = get_default_params(model)
        params.image = image  # image is required for infill
        params.mask = mask  # mask is required for infill
        if strength is not None:
            params.strength = strength
        GenerateImageInfer._apply_overrides(
            params,
            model,
            negative_prompt=negative_prompt,
            ucPreset=ucPreset,
            steps=steps,
            seed=seed,
            sampler=sampler,
            width=width,
            height=height,
            add_original_image=add_original_image,
            character_prompts=character_prompts,
            reference_image_multiple=reference_image_multiple,
            reference_strength_multiple=reference_strength_multiple,
            reference_information_extracted_multiple=reference_information_extracted_multiple,
            qualityToggle=qualityToggle,
            decrisp_mode=decrisp_mode,
            variety_boost=variety_boost,
        )
        return GenerateImageInfer(
            input=prompt,
            model=model,
            action=Action.INFILL,
            parameters=params,
            character_references=character_references,
        )

    def _resolve_limiter(self, limiter: DailyImageLimiter | bool | None) -> DailyImageLimiter | None:
        """The limiter a request uses (``True`` = the process-wide one); checks the budget first."""
        resolved = get_default_limiter() if limiter is True else limiter or None
        if resolved is not None:
            resolved.check(self.parameters.n_samples)
        return resolved

    def _build_body(
        self, *, stream: bool, stream_format: Literal["msgpack", "sse"] = "msgpack"
    ) -> tuple[dict, bytes, str]:
        """(request data, body, content type) of a generate-image call, the same for both endpoints."""
        request_data = self.model_dump(mode="json", exclude_none=True)
        # auto_text travels in a serialized request (the server reads it) but is not an API field
        request_data.pop("auto_text", None)
        # Params are mutable. Enforce the web constraints even after a caller edits a built request.
        if is_v5_model(self.model):
            params = request_data["parameters"]
            params["noise_schedule"] = NoiseSchedule.KARRAS.value
            params["skip_cfg_above_sigma"] = None
            if self.model in V5_MEDIUM_MODEL_LIST:
                params.pop("cfg_rescale", None)
                params.update(steps=14, sampler=Sampler.K_EULER_ANCESTRAL.value, ucPresetId="heavy")
        if self.parameters.params_version < 4:
            if stream:
                request_data["parameters"]["stream"] = stream_format
            return request_data, json.dumps(request_data).encode("utf-8"), "application/json"
        # the web client sends this key as null, and wraps the call in multipart/form-data
        # with every image as its own part
        request_data["parameters"].setdefault("skip_cfg_above_sigma", None)
        if stream:
            request_data["parameters"]["stream"] = stream_format
        files = split_image_parts(request_data)
        body, content_type = build_multipart_request(json.dumps(request_data).encode("utf-8"), files)
        return request_data, body, content_type

    @staticmethod
    def _iter_msgpack_frames(buffer: bytearray):
        """Yield complete [uint32 BE length][msgpack] frames from ``buffer``, leaving partial data in place."""
        while len(buffer) >= 4:
            length = int.from_bytes(buffer[:4], "big")
            if len(buffer) < 4 + length:
                return
            frame = bytes(buffer[4 : 4 + length])
            del buffer[: 4 + length]
            yield msgpack.unpackb(frame, raw=False)

    @classmethod
    async def _stream_frames(cls, response, *, request_data: dict | None = None) -> AsyncIterator[dict]:
        req = request_data if request_data is not None else {}
        media = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if media == "text/event-stream":
            event_type = ""
            data: list[str] = []
            async for raw in response.aiter_lines():
                try:
                    line = raw.decode("utf-8") if isinstance(raw, bytes) else raw
                except UnicodeDecodeError as exc:
                    raise DataSerializationError(
                        "Invalid image SSE event", request=req, code=response.status_code, response={}
                    ) from exc
                if line:
                    key, sep, value = line.partition(":")
                    if sep and key == "event":
                        event_type = value.strip()
                    if sep and key == "data":
                        data.append(value.removeprefix(" "))
                    continue
                if data:
                    try:
                        frame = json.loads("\n".join(data))
                        if not isinstance(frame, dict):
                            raise ValueError("Invalid SSE frame")
                        if not frame.get("event_type"):
                            frame["event_type"] = event_type
                        if isinstance(frame.get("image"), str):
                            frame["image"] = base64.b64decode(frame["image"], validate=True)
                    except ValueError as exc:
                        raise DataSerializationError(
                            "Invalid image SSE event", request=req, code=response.status_code, response={}
                        ) from exc
                    yield frame
                data.clear()
                event_type = ""
            if data:
                raise APIError(
                    "The image stream ended inside a frame", request=req, code=response.status_code, response=None
                )
            return
        buffer = bytearray()
        async for chunk in response.aiter_content():
            buffer.extend(chunk)
            for frame in cls._iter_msgpack_frames(buffer):
                yield frame
        if buffer:
            raise APIError(
                f"The image stream ended inside a frame ({len(buffer)} bytes left)",
                request=req,
                code=response.status_code,
                response=None,
            )

    async def request_stream(
        self,
        session: Union[AsyncSession, "CredentialBase"],
        *,
        stream_format: Literal["msgpack", "sse"] = "msgpack",
        override_headers: dict | None = None,
        limiter: DailyImageLimiter | bool | None = None,
        pacer: RequestPacer | bool | None = None,
    ) -> AsyncIterator[ImageStreamEvent]:
        """
        **Stream a generation**: intermediate previews and the final image per sample,
        the way the web client does for models with ``streamedResponses`` (V5 family).

        Yields ImageStreamEvent; ``event.is_final`` carries the finished sample bytes.
        :param stream_format: length-prefixed msgpack (default) or server-sent events.

        :param session: Async session object or credential-based session.
        :param override_headers: Headers to override the default headers.
        :param limiter: see :meth:`request`.
        :param pacer: see :meth:`request`.
        :raises DailyLimitExceeded: If the local image budget is used up (no request is sent).
        :raises APIError / AuthError / ConcurrentGenerationError / SessionHttpError: as :meth:`request`.
        """
        limiter = self._resolve_limiter(limiter)
        if stream_format not in ("msgpack", "sse"):
            raise ValueError("Invalid image stream format")
        request_data, body, content_type = self._build_body(stream=True, stream_format=stream_format)
        async with paced(pacer), observed_session(session, self.stream_url, self.model) as (sess, observed):
            if override_headers:
                sess.headers.clear()
                sess.headers.update(override_headers)
            try:
                response = await observed.send(
                    sess,
                    "POST",
                    self.stream_url,
                    data=body,
                    headers={"Content-Type": content_type},
                    stream=True,
                )
                try:
                    if response.status_code >= 400:
                        self._raise_for_status(
                            response.status_code,
                            await response.acontent(),
                            request_data,
                            self._legacy_400_as_auth,
                        )

                    try:
                        async for frame in self._stream_frames(response, request_data=request_data):
                            event = ImageStreamEvent(
                                event_type=str(frame.get("event_type", "")),
                                samp_ix=int(frame.get("samp_ix", 0) or 0),
                                step_ix=frame.get("step_ix"),
                                image=frame.get("image"),
                                message=frame.get("message"),
                            )
                            observed.observe_stream_frame()
                            if event.event_type == "error":
                                # NovelAI fails mid-stream with HTTP 200 and an error frame, e.g.
                                # {event_type: error, code: 500, message: "Error generating image..."}
                                code = frame.get("code") or 500
                                raise APIError(
                                    event.message or "Error event in the image stream",
                                    request=request_data,
                                    code=code,
                                    response=frame,
                                )
                            if event.is_final:
                                observed.observe_images(1)
                                if limiter is not None:
                                    # before the yield: a caller may stop iterating at the first final image
                                    limiter.consume(1)
                                    observed.observe_limiter(limiter)
                            yield event
                    except APIError:
                        observed.report(STATUS_STREAM_ERROR)
                        raise
                finally:
                    await close_stream(response)
            except curl_cffi.requests.errors.RequestsError as exc:
                logger.exception(exc)
                raise SessionHttpError("A RequestsError occurred (e.g., SSL error). Try again later.") from exc

    @retry_on_server_error(on_retry=observe_retry)
    async def request(
        self,
        session: Union[AsyncSession, "CredentialBase"],
        *,
        override_headers: dict | None = None,
        limiter: DailyImageLimiter | bool | None = None,
        pacer: RequestPacer | bool | None = None,
    ) -> ImageGenerateResp:
        """
        **Generate images using NovelAI's diffusion models.**

        According to our Terms of Service, all generation requests must be initiated by a human action. Automating text
        or image generation to create excessive load on our systems is not allowed.

        :param override_headers: Headers to override the default headers.
        :param session: Async session object or credential-based session.
        :param limiter: Optional local image budget, off by default. ``True`` uses the process-wide
                        limiter (``NOVELAI_DAILY_IMAGE_LIMIT``, default 2500 per 24h window), a
                        ``DailyImageLimiter`` instance uses that one.
        :param pacer: Optional gap between requests, off by default. ``True`` uses the process-wide
                      ``RequestPacer`` (``NOVELAI_REQUEST_GAP``, default a random 1-10 s **after** the
                      previous request; a request after a longer pause goes out at once), a
                      ``RequestPacer`` instance uses that one.
        :return: ImageGenerateResp containing the response data and metadata.
        :raises DailyLimitExceeded: If the local image budget is used up (no request is sent).
        :raises AuthError: If the request is unauthorized.
        :raises APIError: If the API returns an error.
        :raises ConcurrentGenerationError: If the request is rate-limited.
        :raises SessionHttpError: If an HTTP error occurs.
        :raises DataSerializationError: If an error occurs while processing the response data.
        """
        limiter = self._resolve_limiter(limiter)
        request_data, body, content_type = self._build_body(stream=False)
        async with paced(pacer), observed_session(session, self.base_url, self.model) as (sess, observed):
            if override_headers:
                sess.headers.clear()
                sess.headers.update(override_headers)

            # Keep prompts and image payloads out of debug logs.
            logger.debug("Image generation model=%s action=%s", self.model, self.action)

            # Perform request and handle response
            try:
                response = await observed.send(
                    sess,
                    "POST",
                    self.base_url,
                    data=body,
                    headers={"Content-Type": content_type},
                )
                # Validate response content type and status code
                response_type = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if (
                    response_type not in ZIP_CONTENT_TYPES + IMAGE_CONTENT_TYPES + ("application/json",)
                    or response.status_code >= 400
                ):
                    self._raise_for_status(
                        response.status_code,
                        response.content,
                        request_data,
                        self._legacy_400_as_auth,
                    )

                # Unpack the response (opt-in JSON, bare image, or ZIP)
                try:
                    unzip_content = []
                    samples = None
                    if response_type == "application/json":
                        try:
                            unzip_content, samples = decode_image_json(response.content)
                        except ValueError as e:
                            logger.exception("The response content is not a valid image JSON payload.")
                            raise DataSerializationError(
                                "Invalid image JSON received from the API.",
                                request=request_data,
                                response={},
                                code=response.status_code,
                            ) from e
                    elif bare_ext := _sniff_image_extension(response.content):
                        unzip_content.append((f"image_0.{bare_ext}", response.content))
                    else:
                        zip_file = ZipFile(BytesIO(response.content))
                        with zip_file as zf:
                            file_list = zf.namelist()
                            if not file_list:
                                raise DataSerializationError(
                                    "The ZIP response contains no files.",
                                    request=request_data,
                                    response=try_jsonfy(response.content),
                                    code=response.status_code,
                                )
                            for filename in file_list:
                                data = zip_file.read(filename)
                                unzip_content.append((filename, data))
                    observed.observe_images(len(unzip_content))
                    if limiter is not None:
                        limiter.consume(max(len(unzip_content), 1))
                        observed.observe_limiter(limiter)
                    return ImageGenerateResp(
                        meta=RequestParams(
                            endpoint=self.base_url,
                            raw_request=request_data,
                        ),
                        files=unzip_content,
                        samples=samples,
                    )
                except DataSerializationError:
                    raise
                except BadZipFile as e:
                    # Invalid ZIP file - indicate serialization error
                    logger.exception("The response content is not a valid ZIP file.")
                    raise DataSerializationError(
                        "Invalid ZIP file received from the API.",
                        request=request_data,
                        response={},
                        code=response.status_code,
                    ) from e
                except Exception as e:
                    logger.exception("Unexpected error while unpacking image response.")
                    raise DataSerializationError(
                        "An unexpected error occurred while processing image response data.",
                        request=request_data,
                        response={},
                        code=response.status_code,
                    ) from e
            except curl_cffi.requests.errors.RequestsError as exc:
                logger.exception(exc)
                raise SessionHttpError("A RequestsError occurred (e.g., SSL error). Try again later.") from exc
            except APIError:
                raise  # not an unexpected error: keep it out of the handler below
            except Exception as e:
                logger.exception("Unexpected error occurred during the request.")
                raise Exception("An unexpected error occurred.") from e
