# Offline tests for the endpoints and request fields added from the official API spec
# (image/text.novelai.net/docs/doc.json) and the web client bundle.
import base64
import io
import json
from unittest import mock

import pytest
from curl_cffi.requests import AsyncSession
from PIL import Image

from novelai_python import (
    APIError,
    AuthError,
    CharacterReference,
    CreatePersistentToken,
    EncodeVibe,
    GenerateImageInfer,
    OAIChatCompletion,
    OAIChatMessage,
    OAIModels,
    OAITokenCount,
    Priority,
)
from novelai_python._response.user.subscription import SubscriptionUsage
from novelai_python.sdk.ai._enum import Model
from novelai_python.sdk.ai.generate_image import Character


def _response(status=200, content=b"{}", content_type="application/json"):
    response = mock.Mock()
    response.status_code = status
    response.content = content
    response.headers = {"Content-Type": content_type}
    response.json = lambda: json.loads(content)
    return response


def _session(response):
    response.aclose = mock.AsyncMock()
    session = mock.MagicMock(spec=AsyncSession)
    session.get = mock.AsyncMock(return_value=response)
    session.request = mock.AsyncMock(return_value=response)
    session.post = mock.AsyncMock(return_value=response)
    session.headers = {}
    session.__aenter__ = mock.AsyncMock(return_value=session)
    session.__aexit__ = mock.AsyncMock(return_value=None)
    return session


def _png(width, height, color=(255, 0, 0)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, "PNG")
    return buf.getvalue()


# --- transparent background (V5) ---


def test_transparent_background_goes_before_quality_suffix():
    gen = GenerateImageInfer.build_generate("1girl", model=Model.NAI_DIFFUSION_5_FULL, transparent_background=True)
    assert gen.input == "1girl, transparent background, very aesthetic, masterpiece, no text"
    assert gen.parameters.straight_alpha is True
    assert gen.parameters.tag_hint_transparent_background is True


def test_transparent_background_without_quality_tags():
    gen = GenerateImageInfer.build_generate(
        "1girl", model=Model.NAI_DIFFUSION_5_FULL, transparent_background=True, qualityToggle=False
    )
    assert gen.input == "1girl, transparent background"


def test_transparent_background_not_duplicated():
    gen = GenerateImageInfer.build_generate(
        "1girl, transparent background", model=Model.NAI_DIFFUSION_5_FULL, transparent_background=True
    )
    assert gen.input.count("transparent background") == 1


def test_transparent_background_ignored_before_v5():
    gen = GenerateImageInfer.build_generate("1girl", model=Model.NAI_DIFFUSION_4_5_FULL, transparent_background=True)
    assert "transparent background" not in gen.input


# --- character limit per model ---


def test_v5_takes_up_to_32_characters():
    chars = [Character.build(prompt=f"girl {i}") for i in range(32)]
    gen = GenerateImageInfer.build_generate("2girls", model=Model.NAI_DIFFUSION_5_FULL, character_prompts=chars)
    assert len(gen.parameters.characterPrompts) == 32


def test_v45_rejects_seventh_character():
    chars = [Character.build(prompt=f"girl {i}") for i in range(7)]
    with pytest.raises(ValueError, match="at most 6"):
        GenerateImageInfer.build_generate("2girls", model=Model.NAI_DIFFUSION_4_5_FULL, character_prompts=chars)


# --- error frame inside the image stream ---


def _frame(payload: dict) -> bytes:
    import msgpack

    packed = msgpack.packb(payload)
    return len(packed).to_bytes(4, "big") + packed


@pytest.mark.asyncio
async def test_stream_error_frame_raises():
    body = _frame({"event_type": "intermediate", "samp_ix": 0, "step_ix": 1, "image": b"p"}) + _frame(
        {"event_type": "error", "code": 500, "message": "Error generating image, an internal error occurred"}
    )

    async def aiter_content():
        yield body

    response = _response(content_type="application/octet-stream")
    response.aiter_content = aiter_content
    gen = GenerateImageInfer.build_generate("1girl", model=Model.NAI_DIFFUSION_5_FULL)
    events = []
    with pytest.raises(APIError) as err:
        async for event in gen.request_stream(_session(response), limiter=False):
            events.append(event)
    assert [e.event_type for e in events] == ["intermediate"]
    assert err.value.code == 500
    assert "internal error" in str(err.value)


# --- character reference (V4.5) ---


def test_character_reference_fields_match_web_client():
    refs = [
        CharacterReference(image=_png(300, 600)),
        CharacterReference(image=_png(800, 400), description="style", strength=0.5, fidelity=0.75),
    ]
    gen = GenerateImageInfer.build_generate("1girl", model=Model.NAI_DIFFUSION_4_5_FULL, character_references=refs)
    p = gen.parameters.model_dump(mode="json", exclude_none=True)
    assert p["director_reference_descriptions"] == [
        {"caption": {"base_caption": "character&style", "char_captions": []}, "legacy_uc": False},
        {"caption": {"base_caption": "style", "char_captions": []}, "legacy_uc": False},
    ]
    assert p["director_reference_strength_values"] == [1.0, 0.5]
    assert p["director_reference_secondary_strength_values"] == [0.0, 0.25]
    assert p["director_reference_information_extracted"] == [1.0, 1.0]
    sizes = [Image.open(io.BytesIO(base64.b64decode(b))).size for b in p["director_reference_images"]]
    assert sizes == [(1024, 1536), (1536, 1024)]
    # padding is opaque black, the picture stays centred
    portrait = Image.open(io.BytesIO(base64.b64decode(p["director_reference_images"][0]))).convert("RGB")
    assert portrait.getpixel((0, 768)) == (0, 0, 0)
    assert portrait.getpixel((512, 768)) == (255, 0, 0)


# --- usage limit ---


def test_usage_reads_purchased_percent():
    usage = SubscriptionUsage.model_validate(
        {"percent": 40, "purchasedPercent": 120, "isNegative": False, "timeUntilNextPercent": 0}
    )
    assert usage.purchasedPercent == 120
    assert usage.refill_percent_per_day is None  # 0 = refill paused above the cap


# --- simple JSON endpoints ---


@pytest.mark.asyncio
async def test_priority():
    session = _session(_response(content=b'{"maxPriorityActions":10,"nextRefillAt":1792200000,"taskPriority":2.5}'))
    resp = await Priority().request(session)
    assert resp.taskPriority == 2.5 and resp.maxPriorityActions == 10
    assert session.get.await_args.args[0] == "https://image.novelai.net/user/priority"


@pytest.mark.asyncio
async def test_create_persistent_token_and_conflict():
    session = _session(_response(status=201, content=b'{"token":"pst-abc"}'))
    resp = await CreatePersistentToken(overwrite=True).request(session)
    assert resp.token == "pst-abc"
    assert session.post.await_args.kwargs["json"] == {"overwrite": True}

    conflict = _session(_response(status=409, content=b'{"statusCode":409,"message":"Token already exists"}'))
    with pytest.raises(APIError) as err:
        await CreatePersistentToken().request(conflict)
    assert err.value.code == 409


@pytest.mark.asyncio
async def test_error_mapping_401_is_auth_error():
    session = _session(_response(status=401, content=b'{"statusCode":401,"message":"Access Token is incorrect."}'))
    with pytest.raises(AuthError):
        await Priority().request(session)


@pytest.mark.asyncio
async def test_encode_vibe():
    session = _session(_response(status=201, content=b"\x00vibe-binary", content_type="application/binary"))
    resp = await EncodeVibe(image=_png(64, 64), information_extracted=0.7).request(session)
    assert resp.vibe == b"\x00vibe-binary"
    assert resp.vibe_b64 == base64.b64encode(b"\x00vibe-binary").decode()
    assert session.post.await_args.args[0] == "https://image.novelai.net/ai/encode-vibe"
    body = session.post.await_args.kwargs["json"]
    assert body["model"] == "nai-diffusion-4-5-full" and body["information_extracted"] == 0.7
    assert base64.b64decode(body["image"]).startswith(b"\x89PNG")


def test_encode_vibe_rejects_v5():
    with pytest.raises(ValueError, match="encoded vibes"):
        EncodeVibe(image=_png(64, 64), model=Model.NAI_DIFFUSION_5_FULL)


# --- OpenAI-compatible text API ---


@pytest.mark.asyncio
async def test_oa_chat_completion():
    answer = {"choices": [{"message": {"role": "assistant", "content": "hi"}}]}
    session = _session(_response(content=json.dumps(answer).encode()))
    req = OAIChatCompletion(model="glm-4-6", messages=[OAIChatMessage(role="user", content="hello")], min_p=0.05)
    assert await req.request(session) == answer
    assert session.post.await_args.args[0] == "https://text.novelai.net/oa/v1/chat/completions"
    body = session.post.await_args.kwargs["json"]
    assert body == {
        "model": "glm-4-6",
        "messages": [{"role": "user", "content": "hello"}],
        "min_p": 0.05,
        "stream": False,
    }


@pytest.mark.asyncio
async def test_oa_chat_stream_reads_sse_until_done():
    lines = [
        b'data: {"choices":[{"delta":{"content":"He"}}]}',
        b"",
        b'data: {"choices":[{"delta":{"content":"llo"}}]}',
        b"data: [DONE]",
        b'data: {"never": "read"}',
    ]

    async def aiter_lines():
        for line in lines:
            yield line

    response = _response(content_type="text/event-stream")
    response.aiter_lines = aiter_lines
    session = _session(response)
    req = OAIChatCompletion(model="glm-4-6", messages=[OAIChatMessage(role="user", content="hi")])
    chunks = [c async for c in req.stream(session)]
    assert "".join(c["choices"][0]["delta"]["content"] for c in chunks) == "Hello"
    assert session.post.await_args.kwargs["json"]["stream"] is True


@pytest.mark.asyncio
async def test_oa_models_and_token_count():
    session = _session(_response(content=b'{"object":"list","data":[{"id":"glm-4-6","object":"model"}]}'))
    models = await OAIModels().request(session)
    assert [m.id for m in models.data] == ["glm-4-6"]

    session = _session(_response(content=b'{"encoded":[1,2,3],"length":3}'))
    count = await OAITokenCount(model="glm-4-6", prompt="a b c").request(session)
    assert count.length == 3 and count.encoded == [1, 2, 3]


# --- response shapes captured from the web client ---


def test_trial_status_current_shape():
    from novelai_python import TrialStatusResp

    resp = TrialStatusResp.model_validate(
        {
            "used_text_actions": 0,
            "remaining_text_actions": 50,
            "used_image_actions": 8,
            "remaining_image_actions": 22,
            "eligible_for_text_gens": False,
            "eligible_for_image_gens": False,
            "trial_activated": True,
        }
    )
    assert resp.remaining_image_actions == 22 and resp.trial_activated is True


def test_user_endpoints_use_image_host():
    # api.novelai.net answers third-party clients "update to the image URL"
    from novelai_python import Information, Login, Subscription, Upscale

    for req in (Subscription(), Information(), Priority(), CreatePersistentToken()):
        assert req.base_url.startswith("https://image.novelai.net/user/")
    assert Login(key="x").base_url == "https://image.novelai.net/user/login"
    assert Upscale(image=_png(64, 64)).base_url == "https://image.novelai.net/ai/upscale"


def test_images_travel_as_form_parts():
    # the server reads image fields of a multipart request as form part names
    from novelai_python.sdk.ai.generate_image import split_image_parts

    img = base64.b64encode(_png(8, 8)).decode()
    vibe = base64.b64encode(b"vibe-bytes").decode()
    data = {
        "parameters": {
            "image": img,
            "reference_image_multiple": [vibe, vibe],
            "director_reference_images": [img],
        }
    }
    parts = split_image_parts(data)
    p = data["parameters"]
    assert p["image"] == "image" and len(p["image_cache_secret_key"]) == 64
    assert "reference_image_multiple" not in p and "director_reference_images" not in p
    assert [x["data"] for x in p["reference_image_multiple_cached"]] == ["ref_multiple_0", "ref_multiple_0"]
    # the same image is sent once: the director reference reuses the "image" part
    assert p["director_reference_images_cached"][0]["data"] == "image"
    assert [name for name, _ in parts] == ["image", "ref_multiple_0"]
    assert parts[1][1] == b"vibe-bytes"


@pytest.mark.asyncio
async def test_400_is_a_validation_error_on_the_newer_endpoints():
    from novelai_python import (
        APIError,
        AuthError,
        CreatePersistentToken,
        EncodeVibe,
        OAITokenCount,
        Priority,
        TrialStatus,
        UserData,
    )

    body = json.dumps({"statusCode": 400, "message": "bad input"}).encode()
    for request in (
        OAITokenCount(model="glm-4-6", prompt="x"),
        EncodeVibe(image=_png(8, 8)),
        UserData(),
        Priority(),
        TrialStatus(),
        CreatePersistentToken(),
    ):
        response = mock.Mock()
        response.status_code = 400
        response.headers = {"Content-Type": "application/json"}
        response.content = body
        with pytest.raises(APIError) as e:
            await request.request(_session(response))
        assert not isinstance(e.value, AuthError)
        assert e.value.message == "bad input"


@pytest.mark.asyncio
async def test_image_json_accept_keeps_index_seed_and_bytes():
    import base64

    from novelai_python.sdk.ai.upscale import Upscale

    png = b"\x89PNG\r\n\x1a\nexample"
    record = {"image": base64.b64encode(png).decode(), "index": 0, "seed": 123}
    raw = json.dumps({"images": [record]}).encode()
    session = _session(_response(status=201, content=raw, content_type="application/json; charset=utf-8"))
    gen = GenerateImageInfer.build_generate("a lake", model=Model.NAI_DIFFUSION_4_5_FULL)
    reply = await gen.request(session, override_headers={"Accept": "application/json"})
    assert reply.files == [("image_0.png", png)]
    assert reply.samples[0].model_dump() == {"index": 0, "seed": 123}
    up = Upscale(image=png, width=832, height=1216)
    result = await up.request(_session(_response(content=raw)))
    assert result.files == ("image_0.png", png)
    assert result.sample == reply.samples[0]


@pytest.mark.parametrize(
    "records", [None, [], [{}], [{"image": "%%%", "seed": 42, "index": 0}], [{"image": "Zm9v", "seed": 42, "index": 0}]]
)
def test_bad_json_images_are_not_returned(records):
    from novelai_python.sdk.ai.generate_image import decode_image_json

    with pytest.raises(ValueError):
        decode_image_json(json.dumps({"images": records}).encode())


def test_json_image_order_is_independent_of_sample_number():
    import base64

    from novelai_python.sdk.ai.generate_image import decode_image_json

    record = {"image": base64.b64encode(b"RIFF....WEBP").decode(), "index": 1, "seed": 70}
    files, samples = decode_image_json(json.dumps({"images": [record, dict(record, index=0, seed=12)]}).encode())
    assert [f[0] for f in files] == ["image_1.webp", "image_0.webp"]
    assert [s.seed for s in samples] == [70, 12]
    with pytest.raises(ValueError):
        decode_image_json(json.dumps({"images": [record, record]}).encode())


def test_fractional_sigma_is_a_wire_value():
    req = GenerateImageInfer.build_generate(
        "a lake", model=Model.NAI_DIFFUSION_4_5_FULL, width=512, height=512, variety_boost=True
    )
    threshold = req.parameters.skip_cfg_above_sigma
    assert threshold and threshold < 58
    for value in (threshold, 19.375, 0):
        req.parameters.skip_cfg_above_sigma = value
        for _ in range(3):
            req = GenerateImageInfer.model_validate(req.model_dump(mode="json"))
        assert req._build_body(stream=False)[0]["parameters"]["skip_cfg_above_sigma"] == value


@pytest.mark.parametrize("prompt", ["lake", ["lake", "sea"], [0, 2, 3], [[3, 4], [1]]])
def test_oa_prompt_variants(prompt):
    from novelai_python.sdk.ai.openai_compat import OAICompletion, OAITokenCount

    assert OAICompletion(model="test", prompt=prompt)._body(False)["prompt"] == prompt
    assert OAITokenCount(model="test", prompt=prompt).model_dump()["prompt"] == prompt


def test_single_tag_and_legacy_array():
    from novelai_python._response.ai.generate_image import SuggestTagsResp

    tag = {"tag": "sea", "confidence": 0.9, "count": 23}
    assert SuggestTagsResp.model_validate({"tags": tag}) == SuggestTagsResp.model_validate({"tags": [tag]})


@pytest.mark.asyncio
async def test_lm_text_and_logprobs_preserved():
    from novelai_python.sdk.ai.generate import LLM
    from novelai_python.sdk.ai.generate._schema import AdvanceLLMSetting, LLMGenerationParams

    with mock.patch("novelai_python.sdk.ai.generate.get_tokenizer") as get:
        get.return_value.total_tokens.return_value = 65536
        get.return_value.encode.return_value = [1]
        req = LLM(
            input="hello",
            advanced_setting=AdvanceLLMSetting(use_string=True, num_logprobs=3),
            parameters=LLMGenerationParams(max_length=180),
            n_samples=1,
        )
    probs = [{"chosen": None, "before": None, "after": None}]
    session = _session(_response(content=json.dumps({"output": "world", "logprobs": probs}).encode()))
    answer = await req.request(session)
    data = session.post.call_args.kwargs["json"]
    assert data["n_samples"] == 1 and data["input"] == "hello" and data["parameters"]["num_logprobs"] == 3
    assert answer.text == "world" and answer.logprobs == probs


@pytest.mark.asyncio
async def test_image_sse_and_cleanup():
    response = _response(content_type="text/event-stream; charset=utf-8")

    async def lines():
        for line in (b": keepalive", b"", b"event: final", b'data: {"samp_ix":0,', b'data: "image":"aW1n"}', b""):
            yield line

    response.aiter_lines = lines
    gen = GenerateImageInfer.build_generate("lake", model=Model.NAI_DIFFUSION_4_5_FULL)
    session = _session(response)
    events = [event async for event in gen.request_stream(session, stream_format="sse")]
    assert len(events) == 1 and events[0].is_final and events[0].image == b"img"
    assert b'"stream": "sse"' in session.post.call_args.kwargs["data"]
    response.aclose.assert_awaited_once()


@pytest.mark.asyncio
async def test_image_sse_truncated():
    response = _response(content_type="text/event-stream")

    async def lines():
        yield b'data: {"event_type": "final"}'

    response.aiter_lines = lines
    gen = GenerateImageInfer.build_generate("lake", model=Model.NAI_DIFFUSION_4_5_FULL)
    with pytest.raises(APIError, match="inside a frame"):
        async for _ in gen.request_stream(_session(response), stream_format="sse"):
            pytest.fail("Incomplete SSE event")
    response.aclose.assert_awaited_once()


@pytest.mark.parametrize(
    "key,upper",
    [
        ("max_length", 2048),
        ("min_length", 2048),
        ("temperature", 100),
        ("min_p", 1),
        ("repetition_penalty_range", 8192),
        ("repetition_penalty_frequency", 16),
        ("top_g", 65536),
    ],
)
def test_sampling_bounds(key, upper):
    from novelai_python.sdk.ai.generate._schema import LLMGenerationParams

    LLMGenerationParams.model_validate({key: upper})
    with pytest.raises(ValueError):
        LLMGenerationParams.model_validate({key: upper + 1})


@pytest.mark.asyncio
async def test_lm_stream_preserves_use_string_and_build_n_samples():
    from novelai_python.sdk.ai.generate import LLM
    from novelai_python.sdk.ai.generate._schema import AdvanceLLMSetting
    from novelai_python.sdk.ai.generate_stream import LLMStream

    with mock.patch("novelai_python.sdk.ai.generate.get_tokenizer") as get:
        get.return_value.total_tokens.return_value = 65536
        get.return_value.encode.return_value = [1]
        assert LLM.build("hello", n_samples=2).n_samples == 2
        stream_req = LLMStream.build("hello", advanced_setting=AdvanceLLMSetting(use_string=True), n_samples=2)

    response = _response(content_type="text/event-stream")

    async def lines():
        yield b'data: {"token": " world", "ptr": 0, "final": true, "logprobs": null}'

    response.aiter_lines = lines
    session = _session(response)
    chunks = [chunk async for chunk in stream_req.request(session)]
    sent = session.post.call_args.kwargs["json"]
    assert sent["n_samples"] == 2 and sent["input"] == "hello" and sent["parameters"]["use_string"] is True
    assert [c.text for c in chunks] == [" world"]
    response.aclose.assert_awaited_once()


@pytest.mark.asyncio
async def test_image_json_and_empty_zip_errors_keep_their_reason():
    import zipfile

    from novelai_python._exceptions import DataSerializationError

    gen = GenerateImageInfer.build_generate("a lake", model=Model.NAI_DIFFUSION_4_5_FULL)
    bad_json = _response(content=b'{"images": []}', content_type="application/json")
    with pytest.raises(DataSerializationError, match="Invalid image JSON"):
        await gen.request(_session(bad_json))

    empty_zip = io.BytesIO()
    with zipfile.ZipFile(empty_zip, "w"):
        pass
    zip_resp = _response(content=empty_zip.getvalue(), content_type="application/zip")
    with pytest.raises(DataSerializationError, match="contains no files"):
        await gen.request(_session(zip_resp))


@pytest.mark.asyncio
async def test_image_sse_empty_event_type_and_bad_utf8():
    from novelai_python._exceptions import DataSerializationError

    gen = GenerateImageInfer.build_generate("lake", model=Model.NAI_DIFFUSION_4_5_FULL)

    resp_empty = _response(content_type="text/event-stream")

    async def lines_empty():
        for line in (b"event: final", b'data: {"event_type": "", "samp_ix": 0, "image": "aW1n"}', b""):
            yield line

    resp_empty.aiter_lines = lines_empty
    events = [event async for event in gen.request_stream(_session(resp_empty), stream_format="sse")]
    assert len(events) == 1 and events[0].is_final and events[0].image == b"img"

    resp_bad = _response(content_type="text/event-stream")

    async def lines_bad():
        yield b"\xff"

    resp_bad.aiter_lines = lines_bad
    with pytest.raises(DataSerializationError) as err:
        async for _ in gen.request_stream(_session(resp_bad), stream_format="sse"):
            pytest.fail("Invalid UTF-8 SSE line should fail")
    assert err.value.request["model"] == Model.NAI_DIFFUSION_4_5_FULL.value
    resp_bad.aclose.assert_awaited_once()


def test_vibe_mode_validation_across_model_generations():
    raw_png = _png(64, 64)
    raw_jpeg_b64 = base64.b64encode(b"\xff\xd8\xff\xe0jpeg").decode()
    raw_webp_b64 = base64.b64encode(b"RIFF\x00\x00\x00\x00WEBP").decode()
    encoded_vibe = base64.b64encode(b"\x00encoded-vibe-tensor").decode()

    # V4 / V4.5 refuse raw images in reference_image_multiple and point to EncodeVibe.
    for raw in (raw_png, raw_jpeg_b64, raw_webp_b64):
        with pytest.raises(ValueError, match="EncodeVibe"):
            GenerateImageInfer.build_generate(
                "1girl",
                model=Model.NAI_DIFFUSION_4_5_FULL,
                reference_image_multiple=[raw],
                reference_strength_multiple=[0.6],
            )

    # Encoded vibes on V4.5 work without reference_information_extracted_multiple.
    v45 = GenerateImageInfer.build_generate(
        "1girl",
        model=Model.NAI_DIFFUSION_4_5_FULL,
        reference_image_multiple=[encoded_vibe],
        reference_strength_multiple=[0.6],
    )
    assert v45.parameters.reference_image_multiple == [encoded_vibe]
    assert v45.parameters.reference_information_extracted_multiple is None

    # V3 still accepts raw images when reference_information_extracted_multiple is provided,
    # and refuses omitting it.
    v3 = GenerateImageInfer.build_generate(
        "1girl",
        model=Model.NAI_DIFFUSION_3,
        reference_image_multiple=[raw_png],
        reference_strength_multiple=[0.6],
        reference_information_extracted_multiple=[0.8],
    )
    assert v3.parameters.reference_image_multiple
    with pytest.raises(ValueError, match="reference_information_extracted_multiple"):
        GenerateImageInfer.build_generate(
            "1girl",
            model=Model.NAI_DIFFUSION_3,
            reference_image_multiple=[raw_png],
            reference_strength_multiple=[0.6],
        )

    # V5 drops vibes with a UserWarning instead of sending them.
    with pytest.warns(UserWarning, match="does not support Vibe Transfer"):
        v5 = GenerateImageInfer.build_generate(
            "1girl",
            model=Model.NAI_DIFFUSION_5_FULL,
            reference_image_multiple=[encoded_vibe],
            reference_strength_multiple=[0.6],
        )
    assert v5.parameters.reference_image_multiple is None


def test_infill_resizes_mask_to_match_target_dimensions():
    src = _png(512, 512, (20, 40, 60))
    mask_img = Image.new("L", (512, 512), 0)
    mask_img.paste(255, (128, 128, 384, 384))
    buf = io.BytesIO()
    mask_img.save(buf, "PNG")
    mask = buf.getvalue()

    gen = GenerateImageInfer.build_infill(
        "1girl",
        model=Model.NAI_DIFFUSION_4_5_CURATED_INPAINTING,
        image=src,
        mask=mask,
        width=832,
        height=1216,
    )
    resized_img = Image.open(io.BytesIO(base64.b64decode(gen.parameters.image)))
    resized_mask = Image.open(io.BytesIO(base64.b64decode(gen.parameters.mask)))
    assert resized_img.size == (832, 1216)
    assert resized_mask.size == (832, 1216)
    # Nearest-neighbor resize keeps the mask strictly binary (0 or 255).
    assert set(resized_mask.tobytes()) == {0, 255}
