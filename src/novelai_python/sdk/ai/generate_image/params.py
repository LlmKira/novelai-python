import base64
import logging
import random
from collections import OrderedDict
from io import BytesIO

from PIL import Image
from pydantic import BaseModel, Field, field_validator, model_serializer, model_validator

from novelai_python.sdk.ai._enum import (
    V5_MEDIUM_MODEL_LIST,
    ControlNetModel,
    ImageBytesTypeAlias,
    ImageFormat,
    Model,
    NoiseSchedule,
    QualityPreset,
    Sampler,
    UCPresetTypeAlias,
    as_model,
    is_v5_model,
)
from novelai_python.sdk.ai.generate_image.schema import Character, V4NegativePrompt, V4Prompt

logger = logging.getLogger(__name__)


def is_multiple_of_01(num, precision=1e-10):
    remainder = num % 0.01
    return abs(remainder) < precision or abs(0.01 - remainder) < precision


_ALWAYS_SERIALIZED = {"skip_cfg_above_sigma"}
"""Sent even when None (params_version < 4; see models before Anime V3)."""
_V4_DROPPED_FIELDS = {"ucPreset", "qualityToggle"}
"""The params_version 4 web client replaces these with ucPresetId / qualityPresetId before sending
(its migration does `delete t.qualityToggle, delete t.ucPreset`)."""


class Params(BaseModel):
    params_version: int = 4
    """Params Version For Request (the web client sends 4 for every model)"""
    width: int = Field(default=832, ge=64, le=49152)
    """Width For Image"""
    height: int = Field(default=1216, ge=64, le=49152)
    """Height For Image"""
    scale: float = Field(default=6.0, ge=0, le=10, multiple_of=0.1)
    """Prompt Guidance"""
    sampler: Sampler = Sampler.K_EULER_ANCESTRAL
    """Sampler For Generate Image"""
    steps: int = Field(default=23, ge=1, le=50)
    """Steps"""
    n_samples: int = Field(default=1, ge=1, le=8)
    """Number of samples"""
    ucPreset: UCPresetTypeAlias = Field(default=None, ge=0)
    """The Negative Prompt Preset, Bigger or equal to 0"""
    qualityToggle: bool = True
    """Whether to add the quality prompt"""
    ucPresetId: str | None = None
    """params_version>=4: negative preset by name ("heavy", "light", "human", "furry", "none"); derived from ucPreset when unset"""
    qualityPresetId: QualityPreset | str | None = None
    """params_version>=4: quality preset by name, "standard" when qualityToggle is on"""
    autoSmea: bool | None = False
    dynamic_thresholding: bool = False
    """Decrisp:Reduce artifacts caused by high prompt guidance values"""
    controlnet_strength: float = Field(default=1.0, ge=0.1, le=2, multiple_of=0.1)
    """ControlNet Strength"""
    legacy: bool = False
    """Legacy Mode"""
    add_original_image: bool | None = Field(default=False, description="Overlay Original Image")
    """
    Overlay Original Image.Prevents the existing image from changing,
    but can introduce seams along the edge of the mask.
    """
    cfg_rescale: float | None = Field(default=0, ge=0, le=1, multiple_of=0.02)
    """Prompt Guidance Rescale"""
    noise_schedule: NoiseSchedule | None = None
    """Noise Schedule"""
    legacy_v3_extend: bool | None = False
    """Legacy V3 Extend"""
    skip_cfg_above_sigma: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    """Variety Boost, a new feature to improve the diversity of samples."""
    use_coords: bool = Field(default=False, description="Use Coordinates")
    """Use Coordinates"""
    legacy_uc: bool = False
    normalize_reference_strength_multiple: bool = True
    inpaintImg2ImgStrength: float | None = Field(default=None, ge=0, le=1, multiple_of=0.01)
    """For SameFeel"""
    seed: int = Field(
        default_factory=lambda: random.randint(1, 4294967295 - 7),
        gt=0,
        le=4294967295 - 7,
    )
    """Seed. Image i of a batch is drawn with seed + i. The API reads it as uint64, so -1 is a 400;
    0 is accepted but draws a random image and the metadata still says 0, so it is refused here."""
    characterPrompts: list[Character] = Field(default_factory=list)
    """Character Prompts"""
    straight_alpha: bool | None = None
    """params_version>=4: keep straight (non-premultiplied) alpha in the output"""
    tag_hint_qt: int | None = None
    """params_version>=4: quality-tag hint level sent by the web client (1)"""
    tag_hint_uc_preset: int | None = None
    """params_version>=4: uc-preset hint sent by the web client (2)"""
    tag_hint_transparent_background: bool | None = None
    """V5: ask for a transparent background (web client default False)"""
    v4_prompt: V4Prompt | None = Field(default=None, description="V4 Prompt")
    """V4 Prompt"""
    v4_negative_prompt: V4NegativePrompt | None = Field(default=None, description="V4 Negative Prompt")
    """V4 Negative Prompt"""
    negative_prompt: str | None = ""
    """Negative Prompt"""
    deliberate_euler_ancestral_bug: bool | None = Field(default=False, description="Deliberate Euler Ancestral Bug")
    """Deliberate Euler Ancestral Bug"""
    prefer_brownian: bool = Field(default=True, description="Prefer Brownian")
    """Prefer Brownian"""
    image_format: ImageFormat | str | None = ImageFormat.PNG
    """Output encoding (params_version >= 4). PNG keeps the metadata in text chunks and is lossless;
    the web client asks for WEBP, which is smaller. This is the only place the default is set."""

    # Other fields
    strength: float | None = Field(default=0.7, ge=0.01, le=0.99, multiple_of=0.01)
    """Strength for img2img"""
    noise: float | None = Field(default=0, ge=0, le=0.99, multiple_of=0.01)
    """Noise for img2img"""
    sm: bool | None = False
    # TODO: find out the usage
    sm_dyn: bool | None = False
    # TODO: find out the usage
    mask: ImageBytesTypeAlias = None
    """Mask for Inpainting"""
    image: ImageBytesTypeAlias = None
    """Image for img2img"""
    reference_image_multiple: list[str | bytes] | None = Field(default_factory=list)
    """Reference Image For Vibe Mode"""
    reference_information_extracted_multiple: list[float] | None = Field(default_factory=list)
    """Reference Information Extracted For Vibe Mode"""
    reference_strength_multiple: list[float] | None = Field(
        default_factory=list, description="Reference Strength For Vibe Mode"
    )
    """Reference Strength For Vibe Mode"""
    director_reference_images: list[str] | None = None
    """Precise Reference images, base64: fitted onto a director size on V4.5, cropped to a bucket on V5.
    ``GenerateImageInfer(character_references=...)`` builds them for the model the request goes to."""
    director_reference_descriptions: list[dict] | None = None
    """Precise Reference: ``{"caption": {"base_caption": "character&style", "char_captions": []}, "legacy_uc": False}``"""
    director_reference_information_extracted: list[float] | None = None
    """Precise Reference: 0-1"""
    director_reference_strength_values: list[float] | None = None
    """Precise Reference strength: the slider ends at 1 (V5: 5), typed values may go past it or below 0"""
    director_reference_secondary_strength_values: list[float] | None = None
    """Precise Reference: 1 - fidelity; V5 has no fidelity and sends 0"""
    extra_noise_seed: int | None = Field(default=None, gt=0, le=4294967295 - 7)
    """Extra Noise Seed"""
    color_correct: bool | None = None
    """For Inpaint"""
    controlnet_condition: str | None = None
    """ControlNet Condition"""
    controlnet_model: ControlNetModel | None = None
    """ControlNet Model"""
    uncond_scale: float | None = Field(default=None, ge=0, le=1.5, multiple_of=0.05)
    """Undesired Content Strength"""

    # region Custom serializer

    @model_serializer(mode="wrap")
    def _serialize(self, handler):
        """
        Custom serializer to force include specific fields even when they are None
        """
        data = handler(self)

        # Force include strong fields and ensure proper ordering
        # Create ordered dict following JavaScript field order
        ordered_fields = list(self.__class__.model_fields.keys())
        ordered_data = OrderedDict()
        dropped = _V4_DROPPED_FIELDS if self.params_version >= 4 else set()

        for field_name in ordered_fields:
            if field_name in dropped:
                continue
            if field_name in data:
                # Field exists in data, include it
                ordered_data[field_name] = data[field_name]
            elif field_name in _ALWAYS_SERIALIZED and self.params_version < 4:
                # Since we iterate from `self.__class__.model_fields`,、
                # the field is guaranteed to exist. The previous safety check was redundant.
                ordered_data[field_name] = getattr(self, field_name, None)

        return ordered_data

    # endregion

    @model_validator(mode="after")
    def v_character(self):
        # per-model limit (6 on V4/V4.5, 32 on V5) is checked by GenerateImageInfer, which knows the model
        if len(self.characterPrompts) > 32:
            raise ValueError("Too many characters given (max 32)")
        return self

    @field_validator("uncond_scale")
    def v_uncond_scale(cls, v: float):
        """
        Align
        :param v:
        :return: fixed value
        """
        if v == 0:
            v = 0.00001
        return v

    @field_validator("width")
    def v_width(cls, v: int):
        """
        Must be multiple of 64
        :param v:
        :return: fixed value
        """
        if v % 64 != 0:
            raise ValueError("Invalid width, must be multiple of 64.")
        return v

    @field_validator("height")
    def v_height(cls, v: int):
        """
        Must be multiple of 64
        :param v:
        :return: fixed value
        """
        if v % 64 != 0:
            raise ValueError("Invalid height, must be multiple of 64.")
        return v

    @model_validator(mode="after")
    def _build_image(self):
        # == Mask ==
        if self.mask is not None:
            if isinstance(self.mask, str) and self.mask.startswith("data:"):
                raise ValueError(
                    "Invalid `mask` format, must be base64 encoded directly, you can also provide bytes directly."
                )
            if isinstance(self.mask, bytes):
                self.mask = base64.b64encode(self.mask).decode("utf-8")
            self.mask = self.resize_mask(self.mask, self.width, self.height)

        # == Image ==
        if self.image is not None:
            if isinstance(self.image, str) and self.image.startswith("data:"):
                raise ValueError(
                    "Invalid `image` format, must be base64 encoded directly, you can also provide bytes directly."
                )
            if isinstance(self.image, bytes):
                self.image = base64.b64encode(self.image).decode("utf-8")
            self.image = self.resize_image(self.image, self.width, self.height)
        return self

    @model_validator(mode="after")
    def _build_reference_image(self):
        # Resize the image to the specified size
        if self.reference_image_multiple is not None:
            new_images = []
            for reference_image in self.reference_image_multiple:
                if isinstance(reference_image, str):
                    if reference_image.startswith("data:"):
                        raise ValueError("Invalid `reference_image` format, must be base64 encoded directly.")
                    new_images.append(reference_image)
                elif isinstance(reference_image, bytes):
                    new_image = self.add_image_to_black_background(
                        reference_image, target_size=(448, 448), transparency=True
                    )
                    if isinstance(new_image, bytes):
                        new_image = base64.b64encode(new_image).decode("utf-8")
                    new_images.append(new_image)
                else:
                    raise ValueError("Invalid `reference_image` format, must be base64 encoded directly.")
            self.reference_image_multiple = new_images
        strengths = self.reference_strength_multiple
        images = self.reference_image_multiple
        informations = self.reference_information_extracted_multiple
        has_images = bool(images)
        has_strengths = bool(strengths)
        has_informations = bool(informations)
        if has_images != has_strengths:
            raise ValueError("reference_image_multiple and reference_strength_multiple must be present together")
        if has_informations and not has_images:
            raise ValueError("reference_information_extracted_multiple requires reference_image_multiple")
        if images and strengths:
            if len(images) != len(strengths) or (informations and len(informations) != len(images)):
                raise ValueError(
                    f"All reference_* lists must be of equal length, "
                    f"strength:{len(strengths)}, image:{len(images)}, "
                    f"information:{len(informations) if informations else 0}"
                )
            if len(images) > 16:
                raise ValueError("The maximum number of reference images is 16")
        return self

    @field_validator("reference_strength_multiple")
    def v_reference_strength_multiple(cls, v):
        # Field(0.6,ge=0,le=1,multiple_of=0.01,description="the stronger the AI will try to emulate visual cues.")
        if v is None:
            return v
        for i in v:
            if not 0 <= i <= 1:
                raise ValueError("Invalid reference_strength_multiple, must be in [0, 1].")
            if not is_multiple_of_01(i):
                raise ValueError("Invalid reference_strength_multiple item, must be multiple of 0.01.")
        return v

    @field_validator("reference_information_extracted_multiple")
    def v_reference_information_extracted_multiple(cls, v):
        # List[Field(..., ge=0, le=1, multiple_of=0.01)]
        if v is None:
            return v
        for i in v:
            if not 0 <= i <= 1:
                raise ValueError("Invalid reference_information_extracted_multiple, must be in [0, 1].")
            if not is_multiple_of_01(i):
                raise ValueError("Invalid reference_information_extracted_multiple item, must be multiple of 0.01.")
        return v

    @staticmethod
    def resize_mask(mask: str | bytes, width: int, height: int) -> str:
        """
        Resize an inpainting mask to ``(width, height)`` with nearest-neighbor sampling so
        binary edges stay sharp. Returns unchanged base64 when the size already matches.
        """
        raw = base64.b64decode(mask) if isinstance(mask, str) else mask
        with Image.open(BytesIO(raw)) as open_mask:
            if open_mask.size == (width, height):
                logger.debug("Mask size is same, return directly.")
                return base64.b64encode(raw).decode("utf-8")
            resized = open_mask.resize((width, height), Image.Resampling.NEAREST)
            buffered = BytesIO()
            resized.save(buffered, format="PNG")
            return base64.b64encode(buffered.getvalue()).decode("utf-8")

    @staticmethod
    def resize_image(image: str | bytes, width: int, height: int):
        """
        Resize the image to the specified size.
        :param image: The image to be resized
        :param width: The width of the image
        :param height: The height of the image
        :return: The resized image
        """
        if isinstance(image, str):
            image = base64.b64decode(image)
        open_image = Image.open(BytesIO(image)).convert("RGBA")
        # 如果尺寸相同，直接返回
        if open_image.width == width and open_image.height == height:
            logger.debug("Image size is same, return directly.")
            if isinstance(image, bytes):
                return base64.b64encode(image).decode("utf-8")
            return image
        open_image = open_image.resize((width, height), Image.Resampling.BICUBIC)
        buffered = BytesIO()
        open_image.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode("utf-8")

    @staticmethod
    def add_image_to_black_background(
        image: str | bytes, target_size: tuple[int, int] = (448, 448), transparency: bool = False
    ):
        """
        缩放图像到指定的黑色透明背景上，使其尽可能大且保持比例。
        :param transparency: 是否透明
        :param image: 图像
        :param target_size: 目标尺寸
        :return: 新图像
        """

        if isinstance(image, str):
            image = base64.b64decode(image)
        img = Image.open(BytesIO(image)).convert("RGBA")
        # largest size that fits target_size with the same aspect ratio
        ratio = min(target_size[0] / img.width, target_size[1] / img.height)
        img = img.resize((int(img.width * ratio), int(img.height * ratio)), Image.Resampling.BILINEAR)
        # transparent or opaque black background, image centred on it
        canvas = Image.new("RGBA", target_size, (0, 0, 0, 0) if transparency else (0, 0, 0, 255))
        canvas.paste(img, ((target_size[0] - img.width) // 2, (target_size[1] - img.height) // 2))
        buffered = BytesIO()
        canvas.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode("utf-8")


def get_default_params(model: Model | str | None = None) -> Params:
    """
    Get default parameters for a given model

    :param model: Model to get default parameters for
    :return: Params instance with default values
    """
    model = as_model(model)
    if model in [
        Model.STABLE_DIFFUSION,
        Model.NAI_DIFFUSION,
        Model.SAFE_DIFFUSION,
        Model.WAIFU_DIFFUSION,
        Model.NAI_DIFFUSION_FURRY,
        Model.CURATED_DIFFUSION_TEST,
    ]:
        return Params(
            width=512,
            height=768,
            scale=10.0,
            sampler=Sampler.K_EULER_ANCESTRAL,
            steps=28,
            n_samples=1,
            strength=0.7,
            noise=0.0,
            ucPreset=0,
            qualityToggle=True,
            autoSmea=False,
            sm=False,
            sm_dyn=False,
            dynamic_thresholding=False,
            controlnet_strength=1.0,
            legacy=False,
            add_original_image=True,
            cfg_rescale=0.0,
            noise_schedule=NoiseSchedule.NATIVE,
            legacy_v3_extend=False,
            skip_cfg_above_sigma=None,
            params_version=4,
        )

    if model == Model.NAI_DIFFUSION_2:
        return Params(
            width=832,
            height=1216,
            scale=10.0,
            sampler=Sampler.K_EULER_ANCESTRAL,
            steps=28,
            n_samples=1,
            strength=0.7,
            noise=0.0,
            ucPreset=0,
            qualityToggle=True,
            autoSmea=True,
            sm=False,
            sm_dyn=False,
            dynamic_thresholding=False,
            controlnet_strength=1.0,
            legacy=False,
            add_original_image=True,
            cfg_rescale=0.0,
            noise_schedule=NoiseSchedule.NATIVE,
            legacy_v3_extend=False,
            skip_cfg_above_sigma=None,
            params_version=4,
        )

    if model in [
        Model.NAI_DIFFUSION_4_CURATED_PREVIEW,
        Model.NAI_DIFFUSION_4_FULL,
        Model.NAI_DIFFUSION_4_FULL_INPAINTING,
        Model.NAI_DIFFUSION_4_CURATED_INPAINTING,
    ]:
        return Params(
            width=832,
            height=1216,
            scale=5.5,
            sampler=Sampler.K_EULER_ANCESTRAL,
            steps=23,
            n_samples=1,
            strength=0.7,
            noise=0.0,
            ucPreset=0,
            qualityToggle=True,
            autoSmea=False,
            sm=False,
            sm_dyn=False,
            dynamic_thresholding=False,
            controlnet_strength=1.0,
            legacy=False,
            add_original_image=True,
            cfg_rescale=0.0,
            noise_schedule=NoiseSchedule.KARRAS,
            legacy_v3_extend=False,
            skip_cfg_above_sigma=None,
            use_coords=False,
            legacy_uc=False,
            normalize_reference_strength_multiple=True,
            inpaintImg2ImgStrength=1.0,
            params_version=4,
        )

    if is_v5_model(model):
        # Defaults from the web client bundle for the V5 family (scale 7, steps 23);
        # the "medium" variant pins steps=14 / k_euler_ancestral / heavy.
        return Params(
            width=832,
            height=1216,
            scale=7.0,
            sampler=Sampler.K_EULER_ANCESTRAL,
            steps=14 if model in V5_MEDIUM_MODEL_LIST else 23,
            n_samples=1,
            strength=0.7,
            noise=0.0,
            ucPreset=0,
            qualityToggle=True,
            ucPresetId=None,  # derived from ucPreset
            qualityPresetId=None,  # derived from qualityToggle
            autoSmea=False,
            dynamic_thresholding=False,
            controlnet_strength=1.0,
            legacy=False,
            add_original_image=True,
            cfg_rescale=0.0,
            noise_schedule=NoiseSchedule.KARRAS,
            legacy_v3_extend=False,
            skip_cfg_above_sigma=None,
            use_coords=False,
            legacy_uc=False,
            normalize_reference_strength_multiple=True,
            inpaintImg2ImgStrength=1.0,
            straight_alpha=True,
            tag_hint_qt=1,
            tag_hint_uc_preset=2,
            tag_hint_transparent_background=False,
            deliberate_euler_ancestral_bug=False,
            prefer_brownian=True,
            params_version=4,
        )

    if model in [
        Model.CUSTOM,
        Model.NAI_DIFFUSION_4_5_CURATED,
        Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING,
        Model.NAI_DIFFUSION_4_5_FULL,
        Model.NAI_DIFFUSION_4_5_FULL_INPAINTING,
    ]:
        return Params(
            width=832,
            height=1216,
            scale=5.0,
            sampler=Sampler.K_EULER_ANCESTRAL,
            steps=28,
            n_samples=1,
            strength=0.7,
            noise=0.0,
            ucPreset=0,
            qualityToggle=True,
            autoSmea=False,
            sm=False,
            sm_dyn=False,
            dynamic_thresholding=False,
            controlnet_strength=1.0,
            legacy=False,
            add_original_image=True,
            cfg_rescale=0.0,
            noise_schedule=NoiseSchedule.KARRAS,
            legacy_v3_extend=False,
            skip_cfg_above_sigma=None,
            use_coords=False,
            legacy_uc=False,
            normalize_reference_strength_multiple=True,
            inpaintImg2ImgStrength=1.0,
            tag_hint_qt=1,
            tag_hint_uc_preset=2,
            params_version=4,
        )

    if model == Model.NAI_DIFFUSION_3:
        return Params(
            width=832,
            height=1216,
            scale=5.0,
            sampler=Sampler.K_EULER_ANCESTRAL,
            steps=23,
            n_samples=1,
            strength=0.7,
            noise=0.0,
            ucPreset=0,
            qualityToggle=True,
            autoSmea=True,
            sm=False,
            sm_dyn=False,
            dynamic_thresholding=False,
            controlnet_strength=1.0,
            legacy=False,
            add_original_image=True,
            cfg_rescale=0.0,
            noise_schedule=NoiseSchedule.KARRAS,
            legacy_v3_extend=False,
            skip_cfg_above_sigma=None,
            params_version=4,
        )

    if model == Model.NAI_DIFFUSION_FURRY_3:
        return Params(
            width=832,
            height=1216,
            scale=6.2,
            sampler=Sampler.K_EULER_ANCESTRAL,
            steps=23,
            n_samples=1,
            strength=0.7,
            noise=0.0,
            ucPreset=0,
            qualityToggle=True,
            autoSmea=True,
            sm=False,
            sm_dyn=False,
            dynamic_thresholding=False,
            controlnet_strength=1.0,
            legacy=False,
            add_original_image=True,
            cfg_rescale=0.0,
            noise_schedule=NoiseSchedule.KARRAS,
            legacy_v3_extend=False,
            skip_cfg_above_sigma=None,
            params_version=4,
        )

    # Default parameters if model is not specified or not matched
    return Params(
        width=832,
        height=1216,
        scale=5.0,
        sampler=Sampler.K_EULER_ANCESTRAL,
        steps=23,
        n_samples=1,
        strength=0.7,
        noise=0.0,
        ucPreset=0,
        qualityToggle=True,
        autoSmea=False,
        sm=False,
        sm_dyn=False,
        dynamic_thresholding=False,
        controlnet_strength=1.0,
        legacy=False,
        add_original_image=True,
        cfg_rescale=0.0,
        noise_schedule=NoiseSchedule.NATIVE,
        legacy_v3_extend=False,
        skip_cfg_above_sigma=None,
        params_version=4,
    )
