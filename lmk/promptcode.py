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

    def trimmed(self, chars: Optional[str] = None, left: bool = True, right: bool = True) -> "_Prompt":
        """Jinja's `|trim` on the rendered string (whitespace off both ends), or Python's strip of `chars` off the
        ends asked for."""
        parts = list(self.parts)
        for end, wanted in ((0, left), (-1, right)):
            while wanted and parts and isinstance(parts[end], Text):
                kept = parts[end].text.lstrip(chars) if end == 0 else parts[end].text.rstrip(chars)
                if kept:
                    parts[end] = Text(kept)
                    break
                del parts[end]
        return self._of(parts)

    def _of(self, parts: list) -> "_Prompt":
        out = _Prompt(self._markers)
        out.parts = parts
        return out

    def around(self, word: str, last: bool) -> Optional[tuple["_Prompt", "_Prompt"]]:
        """(what is before, what is after) the first — or last — place its text spells `word`; None when it does not.
        A string's `split(word)[0]` and `split(word)[-1]`, on parts."""
        order = range(len(self.parts) - 1, -1, -1) if last else range(len(self.parts))
        for i in order:
            part = self.parts[i]
            at = -1 if isinstance(part, Control) else (part.text.rfind(word) if last else part.text.find(word))
            if at >= 0:
                before, after = self._of(self.parts[:i]), self._of([])
                before.content(part.text[:at])
                after.content(part.text[at + len(word):]).extend(self._of(self.parts[i + 1:]))
                return before, after
        return None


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


def qwen35(messages: list[dict], tools: Optional[list[dict]], markers: re.Pattern,
           enable_thinking: bool = True, reasoning_effort: Optional[str] = None) -> list[Part]:
    """Qwen3.5 122B-A10B's chat_template.jinja (tests/data/qwen3.5-122b-a10b-chat_template.jinja), with the
    generation prompt: the template the 27B's grew from. It has no effort levels (`reasoning_effort` is accepted and
    not read, as the template does), keeps earlier thinking only after the last user message, and takes thinking
    out of an assistant message's text when the message carries none of its own. Not carried over: `add_vision_id`.

    A user message is one by its role (design point 4), which is also what the template path does once
    message text is marked as text (research 2026-12-09-prompt-from-code, PFC-005)."""
    if not messages:
        raise PromptError("No messages provided.")
    p = _Prompt(markers)
    first_is_system = messages[0].get("role") == "system"
    system = _qwen38_content(messages[0].get("content"), markers, system=True).trimmed() if first_is_system else None
    if tools and isinstance(tools, (list, tuple)):
        p.template("<|im_start|>system\n" + _QWEN38_TOOLS_HEAD)
        for tool in tools:
            p.template("\n").content(_tojson(tool))
        p.template(_QWEN38_TOOLS_TAIL)
        if system is not None and system.parts:
            p.template("\n\n").extend(system)
        p.template("<|im_end|>\n")
    elif system is not None:
        p.template("<|im_start|>system\n").extend(system).template("<|im_end|>\n")
    last_user = max((i for i, m in enumerate(messages) if m.get("role") == "user"), default=None)
    if last_user is None:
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
            thinking = _Prompt(markers)
            if isinstance(message.get("reasoning_content"), str):
                thinking.content(message["reasoning_content"])
            elif (cut := content.around("</think>", last=False)) is not None:
                # the template's own reading of an answer that carries its thinking inline
                thinking = cut[0].trimmed("\n", left=False)
                opened = thinking.around("<think>", last=True)
                thinking = (opened[1] if opened else thinking).trimmed("\n", right=False)
                content = content.around("</think>", last=True)[1].trimmed("\n", right=False)
            p.template("<|im_start|>assistant\n")
            if index > last_user:
                p.template("<think>\n").extend(thinking.trimmed()).template("\n</think>\n\n")
            p.extend(content)
            calls = message.get("tool_calls")
            for nth, call in enumerate(calls if calls and isinstance(calls, (list, tuple)) else ()):
                fn = call["function"] if "function" in call else call
                name = fn.get("name")
                if not isinstance(name, str):
                    raise PromptError("A tool call has no function name.")
                lead = "\n" if nth else ("\n\n" if content.trimmed().parts else "")
                p.template(lead + "<tool_call>\n<function=").content(name).template(">\n")
                if "arguments" in fn:
                    if not isinstance(fn["arguments"], dict):
                        raise PromptError("Can only get item pairs from a mapping.")
                    for key, value in fn["arguments"].items():
                        p.template("<parameter=").content(str(key)).template(">\n")
                        p.content(_tojson(value) if isinstance(value, (dict, list, tuple)) else str(value))
                        p.template("\n</parameter>\n")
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


_QWEN4_EFFORTS = ("xhigh", "high", "low", "off")
_QWEN4_TOOLS_HEAD = ("# Tools\n\nYou may call one or more functions to assist with the user query.\n\nYou are provided "
                     "with function signatures within <tools></tools> XML tags:\n<tools>\n")
_QWEN4_TOOLS_TAIL = ("</tools>\n\nIf you choose to call a function, use exactly this format:\n<tool_call>\n"
                     "<function={function-name}>\n<parameter={parameter-name}>\n{parameter-value}\n</parameter>\n"
                     "</function>\n</tool_call>")
_QWEN4_MEDIA = {"image": "<|vision_start|><|image_pad|><|vision_end|>", "video": "<|vision_start|><|video_pad|><|vision_end|>",
                "audio": "<|audio_start|><|audio_pad|><|audio_end|>"}


def _shown(value: Any) -> str:
    """What Jinja prints for `{{ value }}` and for `~ value`."""
    return value if isinstance(value, str) else str(value)


def _qwen4_content(content: Any, markers: re.Pattern) -> _Prompt:
    out = _Prompt(markers)
    if isinstance(content, str):
        return out.content(content)
    if isinstance(content, (list, tuple)):
        for item in content:
            if isinstance(item, str):
                out.content(item)
                continue
            kind = item.get("type")
            if kind == "text":
                out.content(_shown(item.get("text") or ""))
            elif isinstance(kind, str) and kind.removesuffix("_url") in _QWEN4_MEDIA:
                out.template(_QWEN4_MEDIA[kind.removesuffix("_url")])
            else:
                raise PromptError(f"Unexpected content part type {kind}. Supported types are text, image, image_url, "
                                  "video, video_url, audio and audio_url.")
        return out
    return out if content is None else out.content(_tojson(content))


def _qwen4_reasoning(reasoning: Any) -> str:
    if isinstance(reasoning, str):
        return reasoning
    if isinstance(reasoning, (list, tuple)):
        return "".join(item if isinstance(item, str) else
                       _shown(item.get("text") or "") if item.get("type") in (None, "text") else _tojson(item)
                       for item in reasoning)
    return "" if reasoning is None else _tojson(reasoning)


def _qwen4_tool_results_in_call_order(messages: list[dict]) -> list[dict]:
    """A run of tool results is put in the order of the calls it answers, when every result in the run is text and
    names a call of the last assistant message; otherwise the run stays as sent."""
    ordered: list[dict] = []
    call_ids: list[str] = []
    run: list[tuple[Optional[int], dict]] = []
    as_sent = False
    for message in [*messages, None]:
        if message is not None and message.get("role") == "tool":
            content = message.get("content")
            if isinstance(content, (list, tuple)):
                as_sent = as_sent or any(not isinstance(part, str) and (not isinstance(part, dict) or part.get("type") != "text")
                                         for part in content)
            elif content is not None and not isinstance(content, str):
                as_sent = True
            wanted = message.get("tool_call_id")
            position = next((i for i, call_id in enumerate(call_ids) if wanted is not None and call_id == str(wanted)), None)
            as_sent = as_sent or position is None
            run.append((position, message))
            continue
        if not as_sent:
            run.sort(key=lambda item: item[0])
        ordered += [item[1] for item in run]
        run, as_sent = [], False
        if message is not None:
            if message.get("role") == "assistant":
                call_ids = [str(call["id"]) for call in message.get("tool_calls") or []
                            if isinstance(call, dict) and call.get("id") is not None]
            ordered.append(message)
    return ordered


def qwen4(messages: list[dict], tools: Optional[list[dict]], markers: re.Pattern,
          enable_thinking: Optional[bool] = None, reasoning_effort: Optional[str] = None) -> list[Part]:
    """Qwen4 35B-A3B's chat_template.jinja (tests/data/qwen4-35b-a3b-chat_template.jinja), with the generation
    prompt. `messages` as the template gets them (chatformat._for_template). Not carried over: `preserve_thinking`,
    which lmk never passes (the template then keeps all earlier thinking)."""
    if enable_thinking is not None and not isinstance(enable_thinking, bool):
        raise PromptError(f"Unexpected enable_thinking {enable_thinking}. Expected true, false or none.")
    if reasoning_effort is not None and reasoning_effort not in _QWEN4_EFFORTS:
        raise PromptError(f"Unexpected reasoning effort {reasoning_effort}. Supported efforts are xhigh, high, low and off.")
    if enable_thinking is False:
        if reasoning_effort not in (None, "off"):
            raise PromptError(f"Conflicting thinking settings: enable_thinking=false with reasoning_effort={reasoning_effort}.")
        effort = "off"
    else:
        if enable_thinking and reasoning_effort == "off":
            raise PromptError("Conflicting thinking settings: enable_thinking=true with reasoning_effort=off.")
        effort = reasoning_effort or "high"
    p = _Prompt(markers)
    p.template("<|im_start|>system\nReasoning effort is set to " + effort + ".")
    if tools:
        p.template("\n\n" + _QWEN4_TOOLS_HEAD)
        for tool in tools:
            if not isinstance(tool, dict):
                raise PromptError(f"Unexpected tool spec {tool}. Expected a function schema dict.")
            if not (tool.get("type") == "function" and "function" in tool):
                tool = {"type": "function", "function": tool["function"] if "function" in tool else tool}
            p.content(_tojson(tool)).template("\n")
        p.template(_QWEN4_TOOLS_TAIL)
    p.template("<|im_end|>\n")
    for message in _qwen4_tool_results_in_call_order(messages):
        role = message.get("role")
        role = "system" if role == "developer" else role
        if role in ("system", "user"):
            p.template("<|im_start|>" + role + "\n").extend(_qwen4_content(message.get("content"), markers))
            p.template("<|im_end|>\n")
        elif role == "assistant":
            thinking = ""
            for key in ("reasoning_content", "reasoning"):
                if key in message:
                    thinking = _qwen4_reasoning(message[key]).strip()
                    break
            p.template("<|im_start|>assistant\n<think>").content(thinking).template("</think>").extend(_qwen4_content(message.get("content"), markers).trimmed())
            for call in message.get("tool_calls") or ():
                fn = call["function"] if isinstance(call.get("function"), dict) else call
                p.template("<tool_call>\n<function=").content(_shown(fn.get("name", ""))).template(">\n")
                arguments = fn.get("arguments")
                if isinstance(arguments, dict):
                    for key, value in arguments.items():
                        p.template("<parameter=").content(key if isinstance(key, str) else _tojson(key)).template(">\n")
                        p.content(value if isinstance(value, str) else _tojson(value)).template("\n</parameter>\n")
                elif arguments is not None and (not isinstance(arguments, str) or arguments.strip() != ""):
                    raise PromptError("Unexpected argument types. Expected dict.")
                p.template("</function>\n</tool_call>")
            p.template("<|im_end|>\n")
        elif role == "tool":
            p.template("<|im_start|>tool\n").extend(_qwen4_content(message.get("content"), markers))
            p.template("\n<|im_end|>\n")
        else:
            raise PromptError(f"Unexpected message role {role}. Supported roles are system, developer, user, assistant and tool.")
    p.template("<|im_start|>assistant\n<think>" + ("</think>" if effort == "off" else ""))
    return p.parts


Renderer = Callable[..., list[Part]]

# SHA-256 of the template's full text → the renderer written from it (point 2). One entry per template revision.
RENDERERS: dict[str, Renderer] = {
    # lmstudio-community/Qwen3.8-27B-MLX-4bit / 5bit / 6bit / 8bit, as uploaded 2026-08-14
    "c3cf9e34abf4f9e36c2d72165aa9c132d3e2a725b6c2586aaa3a8af9d7a81041": qwen38,
    # mlx-community/Qwen3.5-122B-A10B-4bit @e9c67b0 and baa-ai/Qwen3.5-122B-A10B-RAM-48GB-MLX (the same file)
    "a4aee8afcf2e0711942cf848899be66016f8d14a889ff9ede07bca099c28f715": qwen35,
    # lmstudio-community/Qwen4-35B-A3B-MLX-4bit @6a3a6ed (2026-12-04)
    "fa5c7fb06ab489f810663114f507c0473460162d89721c3b6b85081a1b65da4f": qwen4,
}


def template_sha256(chat_template: Optional[str]) -> str:
    return hashlib.sha256((chat_template or "").encode("utf-8")).hexdigest()


def renderer_for(chat_template: Optional[str]) -> Optional[Renderer]:
    return RENDERERS.get(template_sha256(chat_template))


def joined(parts: list[Part]) -> str:
    return "".join(part.text for part in parts)
