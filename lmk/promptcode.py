"""The prompt built by code instead of by the model's Jinja template (design 2026-12-09-prompt-from-code).

A template turns structured messages into one string, and whoever tokenizes that string has to guess which
marker spellings the template wrote and which came from a message. Here nothing is guessed: what the template
writes goes in through `_Prompt.template`, what a client sent goes in through `_Prompt.content`, and only the
first can ever become a control token.

Each renderer is hand-written from one template and bound to it by the hash of the template's full text
(point 2); any other template is rendered the old way. The unit tests hold every renderer to its template,
character for character.
"""
import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class Control:
    """A marker the template wrote: enters the prompt by its token id."""
    text: str


@dataclass(frozen=True)
class Text:
    """Everything between two markers, template words and message content together (point 1): encoded with the
    tokenizer's added tokens switched off."""
    text: str


Part = Control | Text


class PromptError(ValueError):
    """The conversation is one the model's template refuses, in the template's own words."""


class _Prompt:
    def __init__(self, markers: re.Pattern):
        self._markers = markers
        self.parts: list[Part] = []

    def template(self, text: str) -> "_Prompt":
        """Words copied from the template: its marker spellings are control tokens."""
        at = 0
        for found in self._markers.finditer(text):
            self.content(text[at:found.start()])
            self.parts.append(Control(found.group()))
            at = found.end()
        return self.content(text[at:])

    def content(self, text: str) -> "_Prompt":
        """Words a client sent — a message, a tool's description, a call's arguments: text, whatever they spell."""
        if text:
            if self.parts and isinstance(self.parts[-1], Text):
                self.parts[-1] = Text(self.parts[-1].text + text)
            else:
                self.parts.append(Text(text))
        return self

    def extend(self, other: "_Prompt") -> "_Prompt":
        for part in other.parts:
            if isinstance(part, Text):
                self.content(part.text)
            else:
                self.parts.append(part)
        return self

    def trimmed(self) -> "_Prompt":
        """Jinja's `|trim` on the rendered string: whitespace off both ends."""
        parts = list(self.parts)
        for end, strip in ((0, str.lstrip), (-1, str.rstrip)):
            while parts and isinstance(parts[end], Text):
                kept = strip(parts[end].text)
                if kept:
                    parts[end] = Text(kept)
                    break
                del parts[end]
        out = _Prompt(self._markers)
        out.parts = parts
        return out


def _tojson(value: Any) -> str:
    # transformers' own `tojson` filter (utils/chat_template_utils.py), not Jinja's: no HTML escaping
    return json.dumps(value, ensure_ascii=False)


_QWEN38_EFFORT = {
    "xhigh": "Reasoning effort is set to xhigh. Please think carefully through the task, validate key assumptions, "
             "consider plausible alternatives, and prioritize correctness, consistency, and clarity in the final answer.",
    "medium": "",
    "low": "Reasoning effort is set to low. Keep your thinking brief and focused, moving directly to the conclusion "
           "without unnecessary elaboration.",
}
_QWEN38_TOOLS_HEAD = "# Tools\n\nYou have access to the following functions:\n\n<tools>"
_QWEN38_TOOLS_TAIL = (
    "\n</tools>"
    "\n\nIf you choose to call a function ONLY reply in the following format with NO suffix:\n\n<tool_call>\n"
    "<function=example_function_name>\n<parameter=example_parameter_1>\nvalue_1\n</parameter>\n"
    "<parameter=example_parameter_2>\nThis is the value for the second parameter\nthat can span\nmultiple lines\n"
    "</parameter>\n</function>\n</tool_call>\n\n<IMPORTANT>\nReminder:\n- Function calls MUST follow the specified "
    "format: an inner <function=...></function> block must be nested within <tool_call></tool_call> XML tags\n"
    "- Required parameters MUST be specified\n- You may provide optional reasoning for your function call in natural "
    "language BEFORE the function call, but NOT after\n- If there is no function call available, answer the question "
    "like normal with your current knowledge and do not tell the user about function calls\n</IMPORTANT>")


def _qwen38_content(content: Any, markers: re.Pattern, system: bool = False) -> _Prompt:
    out = _Prompt(markers)
    if isinstance(content, str):
        return out.content(content)
    if content is None:
        return out
    if not isinstance(content, (list, tuple)):
        raise PromptError("Unexpected content type.")
    for item in content:
        kind = item.get("type")
        if "image" in item or "image_url" in item or kind == "image":
            if system:
                raise PromptError("System message cannot contain images.")
            out.template("<|vision_start|><|image_pad|><|vision_end|>")
        elif "video" in item or kind == "video":
            if system:
                raise PromptError("System message cannot contain videos.")
            out.template("<|vision_start|><|video_pad|><|vision_end|>")
        elif "text" in item:
            out.content(str(item["text"]))
        else:
            raise PromptError("Unexpected item type in content.")
    return out


def qwen38(messages: list[dict], tools: Optional[list[dict]], markers: re.Pattern,
           enable_thinking: bool = True, reasoning_effort: Optional[str] = None) -> list[Part]:
    """Qwen3.8 27B's chat_template.jinja (tests/data/qwen3.8-27b-chat_template.jinja), with the generation prompt.
    `messages` as the template gets them (chatformat._for_template). Not carried over: `add_vision_id` and
    `preserve_thinking`, which lmk never passes.

    One deliberate departure (design point 4): the template takes a user message wrapped in
    `<tool_response>…</tool_response>` for a tool result and refuses a conversation with no other user message;
    here a user message is whatever has `role: "user"`."""
    if not messages:
        raise PromptError("No messages provided.")
    instructions = ""
    if enable_thinking:
        effort = "xhigh" if reasoning_effort is None else reasoning_effort
        if effort not in _QWEN38_EFFORT:
            raise PromptError(f"Unexpected reasoning effort {effort}. Supported types are xhigh (default), medium, and low.")
        instructions = _QWEN38_EFFORT[effort]
    p = _Prompt(markers)
    first_is_system = messages[0].get("role") == "system"
    system = _qwen38_content(messages[0].get("content"), markers, system=True).trimmed() if first_is_system else None
    if tools and isinstance(tools, (list, tuple)):
        p.template("<|im_start|>system\n" + (instructions + "\n\n" if instructions else "") + _QWEN38_TOOLS_HEAD)
        for tool in tools:
            p.template("\n").content(_tojson(tool))
        p.template(_QWEN38_TOOLS_TAIL)
        if system is not None and system.parts:
            p.template("\n\n").extend(system)
        p.template("<|im_end|>\n")
    elif system is not None and system.parts:
        p.template("<|im_start|>system\n" + (instructions + "\n\n" if instructions else "")).extend(system)
        p.template("<|im_end|>\n")
    elif instructions:
        p.template("<|im_start|>system\n" + instructions + "<|im_end|>\n")
    if not any(m.get("role") == "user" for m in messages):
        raise PromptError("No user query found in messages.")
    for index, message in enumerate(messages):
        role = message.get("role")
        content = _qwen38_content(message.get("content"), markers).trimmed()
        if role == "system":
            if index:
                raise PromptError("System message must be at the beginning.")
        elif role == "user":
            p.template("<|im_start|>user\n").extend(content).template("<|im_end|>\n")
        elif role == "assistant":
            thinking = message.get("reasoning_content")
            thinking = thinking.strip() if isinstance(thinking, str) else ""
            p.template("<|im_start|>assistant\n<think>\n").content(thinking).template("\n</think>\n\n").extend(content)
            calls = message.get("tool_calls")
            for nth, call in enumerate(calls if calls and isinstance(calls, (list, tuple)) else ()):
                fn = call["function"] if "function" in call else call
                name = fn.get("name")
                if not isinstance(name, str):
                    raise PromptError("A tool call has no function name.")
                lead = "\n" if nth else ("\n\n" if content.parts else "")
                p.template(lead + "<tool_call>\n<function=").content(name).template(">\n")
                arguments = fn.get("arguments", "")
                if arguments != "":
                    if not isinstance(arguments, dict):
                        raise PromptError("Can only get item pairs from a mapping.")
                    for key, value in arguments.items():
                        p.template("<parameter=").content(str(key)).template(">\n")
                        p.content(value if isinstance(value, str) else _tojson(value)).template("\n</parameter>\n")
                p.template("</function>\n</tool_call>")
            p.template("<|im_end|>\n")
        elif role == "tool":
            if index and messages[index - 1].get("role") != "tool":
                p.template("<|im_start|>user")
            p.template("\n<tool_response>\n").extend(content).template("\n</tool_response>")
            if index == len(messages) - 1 or messages[index + 1].get("role") != "tool":
                p.template("<|im_end|>\n")
        else:
            raise PromptError("Unexpected message role.")
    p.template("<|im_start|>assistant\n" + ("<think>\n" if enable_thinking else "<think>\n\n</think>\n\n"))
    return p.parts


Renderer = Callable[..., list[Part]]

# SHA-256 of the template's full text → the renderer written from it (point 2). One entry per template revision.
RENDERERS: dict[str, Renderer] = {
    # lmstudio-community/Qwen3.8-27B-MLX-4bit / 5bit / 6bit / 8bit, as uploaded 2026-08-14
    "c3cf9e34abf4f9e36c2d72165aa9c132d3e2a725b6c2586aaa3a8af9d7a81041": qwen38,
}


def template_sha256(chat_template: Optional[str]) -> str:
    return hashlib.sha256((chat_template or "").encode("utf-8")).hexdigest()


def renderer_for(chat_template: Optional[str]) -> Optional[Renderer]:
    return RENDERERS.get(template_sha256(chat_template))


def joined(parts: list[Part]) -> str:
    return "".join(part.text for part in parts)
