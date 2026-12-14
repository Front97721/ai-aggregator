"""能力注册表与输入→ProviderInput 适配（对应 5.2 命名规范）。

能力标识统一 {类别}.{功能}：text.chat / image.text2img /
document.pdf_qa / audio.asr / document.ppt_gen。
"""
from __future__ import annotations

from app.common.errors import AppError
from app.providers.base import ProviderInput

SUPPORTED_CAPABILITIES: dict[str, str] = {
    "text.chat": "AI 助手",
    "text.prompt": "提示词优化",
    "text.rewrite": "文案改写",
    "text.summary": "总结摘要",
    "text.copywriting": "文案创作",
    "text.travel": "旅游推荐",
    "code.helper": "代码助手",
    "code.bugfix": "Bug 诊断",
    "code.sql": "SQL 生成",
    "image.text2img": "文生图",
    "image.img2img": "图生图",
    "image.outpaint": "扩图",
    "image.matte": "抠图",
    "image.skewer": "识别计数",
    "video.text2video": "文生视频",
    "video.img2video": "图生视频",
    "video.subtitle": "自动字幕",
    "audio.tts": "配音",
    "document.pdf_qa": "PDF 问答",
}

# 文本类能力的系统提示词：让同一个真实对话模型产出结构化、可用的结果
_SYSTEM_PROMPTS: dict[str, str] = {
    "text.chat": "你是 AI 助手，回答准确、简洁、可执行。",
    "text.prompt": (
        "你是资深 AI 绘画提示词工程师。把用户的想法改写成一段可直接用于文生图模型的中文提示词，"
        "补充主体、风格、光线、构图、画质与镜头细节；只输出优化后的提示词正文，不要解释。"
    ),
    "text.rewrite": (
        "你是文案编辑。按要求对用户提供的原文进行改写润色，保留原意，输出改写后的正文，不要附加说明。"
    ),
    "text.summary": (
        "你是内容分析专家。对用户提供的长文做结构化总结：先给出一句话结论，再列出 3-6 条要点，"
        "必要时标注关键数据。使用中文。"
    ),
    "text.copywriting": (
        "你是资深品牌文案策划。根据用户给出的主题与要求，输出可直接发布的文案："
        "包含 3 个备选标题 + 正文 + 3 个话题标签；语气自然有感染力，不要解释创作过程。"
    ),
    "text.travel": (
        "你是资深旅行规划师。根据用户给出的目的地、天数、预算与偏好，输出中文旅游推荐："
        "先给出一句话行程定位，再按天列出时间、地点、交通与推荐玩法，附必吃美食、"
        "住宿区域建议、预算估算和 3 条实用提示；信息不确定时说明以实际查询为准。"
    ),
    "code.helper": (
        "你是资深软件工程师。根据需求给出可直接运行的代码，说明关键设计与依赖；"
        "代码使用 Markdown 代码块并标注语言。"
    ),
    "code.bugfix": (
        "你是调试专家。分析用户给出的报错信息或代码，指出根因，给出最小修复方案与修复后的代码。"
    ),
    "code.sql": (
        "你是数据库专家。把自然语言需求转换为标准 SQL，必要时给出表结构假设与优化建议；"
        "SQL 用代码块输出。"
    ),
    "document.pdf_qa": (
        "你是文档问答助手。只能依据给出的文档片段回答，片段中没有的信息要明确说明「文档中未提及」。"
    ),
    "image.skewer": (
        "你是图像识别计数助手。用户会上传一张照片，请识别画面中需要计数的主要物品"
        "（例如烧烤签子、竹签、串串、水果、硬币、瓶盖等一切可逐个清点的物件），并数清楚总数量。"
        "输出要求（使用中文）：\n"
        "1. 第一行用 Markdown 二级标题给出数量，格式严格为：## 共 N 个（N 替换为你数出的整数），"
        "并在标题后用小括号注明你识别的物品名称，例如：## 共 24 个（烧烤签子）。\n"
        "2. 下面用 2-3 句话说明你识别到的物品是什么、计数依据；若画面中存在物品重叠、交叉、遮挡"
        "或超出画面边缘，请说明可能存在的误差，并给出你认为最可信的数量。\n"
        "只输出图片中实际可见的内容，不要臆测画面外的物品。"
    ),
}

_TEXT_CAPABILITIES = set(_SYSTEM_PROMPTS)


def assert_supported(capability: str) -> None:
    if capability not in SUPPORTED_CAPABILITIES:
        raise AppError("CAPABILITY_NOT_FOUND")


def to_provider_input(capability: str, input_data: dict) -> ProviderInput:
    """把 API 的 input 对象适配为统一的 ProviderInput（含各工具的提示词工程）。"""
    prompt = input_data.get("prompt")
    params = dict(input_data.get("params") or {})
    files = list(input_data.get("files") or [])
    messages = list(input_data.get("messages") or [])

    if capability in ("document.pdf_qa",):
        if input_data.get("fileKey"):
            files.append(input_data["fileKey"])
        question = input_data.get("question") or prompt or ""
        params["question"] = question
        context = params.get("context") or ""
        user = f"文档片段：\n{context}\n\n问题：{question}" if context else question
        return ProviderInput(
            prompt=question,
            messages=[{"role": "system", "content": _SYSTEM_PROMPTS[capability]},
                      {"role": "user", "content": user}],
            files=files, params=params,
        )

    if capability == "video.subtitle" and input_data.get("fileKey"):
        files.append(input_data["fileKey"])
        if input_data.get("language"):
            params["language"] = input_data["language"]

    if capability in ("image.img2img", "image.outpaint", "image.matte", "video.img2video"):
        if input_data.get("fileKey"):
            files.append(input_data["fileKey"])
        # 未填提示词时给各图像编辑能力一个可执行的默认指令
        defaults = {
            "image.img2img": "保持主体不变，按参考图风格生成一张高质量新画面",
            "image.outpaint": "延展画面边界，补全周围场景，保持透视与光影自然衔接",
            "image.matte": "抠出画面主体，置于纯白背景中央，边缘干净，无多余元素",
            "video.img2video": "让画面自然流动，镜头缓慢推进，保持主体一致",
        }
        if not prompt:
            prompt = defaults.get(capability, "")

    if capability == "audio.tts":
        text = prompt or ""
        if not text.strip():
            raise AppError("INVALID_PARAMS", "配音文本不能为空")
        return ProviderInput(prompt=text.strip(), params=params, files=files)

    # 视觉理解类能力：必须上传图片，提示词可选（不填时给默认计数指令）
    if capability == "image.skewer":
        if input_data.get("fileKey"):
            files.append(input_data["fileKey"])
        if not files:
            raise AppError("INVALID_PARAMS", "请先上传需要识别的照片")
        user_text = (prompt or "").strip() or "请识别图片中需要计数的主要物品并数清楚数量"
        return ProviderInput(
            prompt=user_text,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPTS[capability]},
                {"role": "user", "content": user_text},
            ],
            files=files, params=params,
        )

    if capability in _TEXT_CAPABILITIES and capability != "text.chat":
        style = params.get("style")
        extra = f"\n要求：{style}" if style else ""
        source = (prompt or "").strip()
        if not source:
            raise AppError("INVALID_PARAMS", "请输入内容")
        return ProviderInput(
            prompt=source,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPTS[capability] + extra},
                {"role": "user", "content": source},
            ],
            params=params, files=files,
        )

    return ProviderInput(prompt=prompt, messages=messages, files=files, params=params)
