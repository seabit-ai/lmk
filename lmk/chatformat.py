"""The per-model-family seam (design §4): how messages + tools become a prompt,
and how the model's tool-call text becomes structured data. Both halves come
from open source — the model's own chat template and mlx-lm's tool parsers —
selected once when the model loads. What differs between families beyond that
(thinking markers, whether thinking is on unless asked, the shape tool results
take) is a `Dialect`, chosen from the template text. Nothing outside this file
knows a format.
"""
import importlib
import json
import re
from dataclasses import dataclass
from typing import Any, Callable, Optional, Protocol

from lmk import log, promptcode
from lmk.splitter import Markers


class ChatFormat(Protocol):
    tool_call_start: Optional[str]
    tool_call_end: Optional[str]
    think_open: Optional[str]
    think_close: Optional[str]

    def render(self, messages: list[dict], tools: Optional[list[dict]]) -> str: ...
    def starts_in_reasoning(self, prompt_text: str) -> bool: ...
    def parse_tool_call(self, block: str, tools: Optional[list[dict]]) -> dict: ...


@dataclass(frozen=True)
class Dialect:
    """What a model family does that its chat template and tool parser do not say for us."""
    name: str
    think_open: Optional[str]
    think_close: Optional[str]
    thinking_default: bool                       # with no enable_thinking passed, does the template turn thinking on?
    prompt_decides_thinking: bool                # Qwen: the prompt opens or closes the think block, so off = no turn
                                                 # thinks; on = the block is open (Qwen3.8 always fills it, Qwen4 may
                                                 # close it at once, Q4-022). Gemma: the prompt only hints; the model
                                                 # decides per turn either way (exp05 F1, F3).
    starts_in_reasoning: Callable[[str], bool]   # does the rendered prompt end inside a think block?
    for_template: Callable[[list[dict]], list[dict]]   # OpenAI wire messages → what this template iterates over
    turn_open: Optional[str] = None              # the marker every message starts with, followed by its role ...
    assistant_role: Optional[str] = None         # ... this role for the model's own turns ...
    turn_close: Optional[str] = None             # ... and the marker that ends a message (context check, design 2026-09-26)


def _qwen_starts_in_reasoning(prompt_text: str) -> bool:
    # Qwen templates put the think-open tag in the generation prompt, so the output
    # begins mid-reasoning (research LMK-003); with thinking off they close it first
    return prompt_text.rstrip().endswith("<think>")


def _gemma_for_template(messages: list[dict]) -> list[dict]:
    """Gemma's template renders tool results from `tool_responses: [{name, response}]`
    on the message, named after the function — OpenAI's wire carries only the call id.
    A JSON-object result becomes a mapping (the template renders key:value); any other
    text goes through as it is."""
    names_by_call_id: dict[str, str] = {}
    out = []
    for message in messages:
        if message.get("role") != "tool":
            converted = _for_template(message)
            for call in converted.get("tool_calls") or []:
                if call.get("id"):
                    names_by_call_id[call["id"]] = (call.get("function") or {}).get("name", "unknown")
            out.append(converted)
            continue
        content = message.get("content")
        response: Any = content if content is not None else ""
        if isinstance(content, str):
            try:
                parsed = json.loads(content)
                if isinstance(parsed, dict):
                    response = parsed
            except ValueError:
                pass
        out.append({"role": "tool", "tool_responses": [
            {"name": names_by_call_id.get(message.get("tool_call_id") or "", "unknown"), "response": response}]})
    return out


QWEN = Dialect(name="qwen", think_open="<think>", think_close="</think>", thinking_default=True, prompt_decides_thinking=True,
               starts_in_reasoning=_qwen_starts_in_reasoning,
               for_template=lambda messages: [_for_template(m) for m in messages],
               turn_open="<|im_start|>", assistant_role="assistant", turn_close="<|im_end|>")

# Gemma 4: thinking is off unless enable_thinking is passed; when on, the model opens its own
# thought channel (the generation prompt is just the model turn); when off, the template closes an
# empty channel for it — and the model may still open one (exp05 F3). The model's answer follows a
# tool result in that same turn (the template adds no model turn after one).
# Tool results: the current mlx-community template (2026-07, commit 0d77464) takes OpenAI's
# `role: tool` + `tool_call_id` and resolves the function name itself; the earlier template only
# knew `tool_responses: [{name, response}]` ("legacy" in the new one's own words). Which one a
# model ships is read off the template.
GEMMA4 = Dialect(name="gemma4", think_open="<|channel>thought\n", think_close="<channel|>", thinking_default=False,
                 prompt_decides_thinking=False, starts_in_reasoning=lambda prompt: False,
                 for_template=lambda messages: [_for_template(m) for m in messages])
GEMMA4_LEGACY_TOOLS = Dialect(name="gemma4-legacy-tools", think_open=GEMMA4.think_open, think_close=GEMMA4.think_close,
                              thinking_default=False, prompt_decides_thinking=False,
                              starts_in_reasoning=lambda prompt: False, for_template=_gemma_for_template)

# A template we do not know: no thinking split (everything is answer text or a tool call),
# messages passed as OpenAI shapes them.
PLAIN = Dialect(name="plain", think_open=None, think_close=None, thinking_default=False, prompt_decides_thinking=False,
                starts_in_reasoning=lambda prompt: False,
                for_template=lambda messages: [_for_template(m) for m in messages])


# The words chat templates use for reasoning effort, weakest first: the candidates effort_levels() tries.
# Seen in templates: Qwen3.8 low / medium / xhigh, Qwen4 low / high / xhigh; minimal and max are OpenAI's and others'.
EFFORT_WORDS = ("minimal", "low", "medium", "high", "xhigh", "max")


def dialect_for_template(chat_template: Optional[str]) -> Dialect:
    text = chat_template or ""
    if "<|channel>thought" in text:
        return GEMMA4 if "tool_call_id" in text else GEMMA4_LEGACY_TOOLS
    if "<think>" in text:
        return QWEN
    return PLAIN


class TemplateChatFormat:
    def __init__(self, tokenizer: Any, template_kwargs: Optional[dict] = None):
        """template_kwargs: server-level constants handed to the chat template on every render —
        `enable_thinking`, `reasoning_effort`. The template renders them at the very start of the
        prompt, so they must never vary per request or the whole conversation goes cold
        (kitten design 2026-09-19-llm-call-flow-control §6.2)."""
        from mlx_lm.tokenizer_utils import _infer_tool_parser

        self._tokenizer = tokenizer
        self._template_kwargs = dict(template_kwargs or {})
        self._effort_levels: Optional[tuple[list[str], Optional[str]]] = None
        template = getattr(tokenizer, "chat_template", None)
        parser_type = _infer_tool_parser(tokenizer)  # reads the template, then falls back to the vocabulary
        self._parser = importlib.import_module(f"mlx_lm.tool_parsers.{parser_type}") if parser_type else None
        self.tool_call_start = getattr(self._parser, "tool_call_start", None)
        self.tool_call_end = getattr(self._parser, "tool_call_end", None)
        self.parser_type = parser_type
        self.dialect = dialect_for_template(template)
        self.think_open, self.think_close = self.dialect.think_open, self.dialect.think_close
        # every added token is a control token, not only those the library finds in the template: one rule for
        # every model (design 2026-12-08-message-text-is-text, points 3 and 6)
        inner = getattr(tokenizer, "_tokenizer", None)   # mlx-lm wraps the transformers tokenizer
        self._hf = inner if hasattr(inner, "apply_chat_template") else tokenizer
        added = getattr(self._hf, "added_tokens_encoder", None)
        self._marker_ids: Optional[frozenset] = None
        if added and hasattr(self._hf, "chat_control_tokens"):
            self._hf.chat_control_tokens = list(added)
            self._marker_ids = frozenset(added.values())
            self._marker_pattern = re.compile("|".join(re.escape(t) for t in sorted(added, key=len, reverse=True)))
        # the prompt from code when this is a template a renderer was written from, the template itself otherwise
        # (design 2026-12-09-prompt-from-code, point 2)
        self._code = None
        if (self._marker_ids is not None and hasattr(self._hf, "_encode_without_added_tokens")
                and set(self._template_kwargs) <= {"enable_thinking", "reasoning_effort"}
                and getattr(tokenizer, "_thinking_kwarg", "enable_thinking") == "enable_thinking"):
            self._code = promptcode.renderer_for(template)
        log.info("LmkPromptRenderer", "the prompt is built by lmk's own code for this template" if self._code else
                 "the prompt is built by the model's chat template", renderer="code" if self._code else "template",
                 templateSha256=promptcode.template_sha256(template), dialect=self.dialect.name)
        if self.dialect is PLAIN:
            log.warn("LmkTemplateDialectUnknown", "this chat template is not one lmk knows: no thinking will be "
                     "split out of the answer; tool calls follow mlx-lm's parser if any", toolParser=parser_type)

    def _parts(self, messages, tools) -> list:
        # mlx-lm's wrapper passes its own thinking default when none is configured; so does this
        kwargs = {"enable_thinking": bool(getattr(self._tokenizer, "has_thinking", True)), **self._template_kwargs}
        if not messages:
            raise promptcode.PromptError("Cannot apply chat template to an empty conversation. Provide at least one message.")
        # transformers drops a message's null fields before the template sees it (chat_template_utils.
        # _normalize_chat_messages); a template can tell a missing key from a null one — Qwen4's does
        as_the_template_gets_them = [{key: value for key, value in message.items() if value is not None}
                                     for message in self.dialect.for_template(messages)]
        return self._code(as_the_template_gets_them, tools or None, self._marker_pattern, **kwargs)

    def render(self, messages, tools):
        if self._code:
            return promptcode.joined(self._parts(messages, tools))
        return self._tokenizer.apply_chat_template(
            self.dialect.for_template(messages), tools=tools or None,
            tokenize=False, add_generation_prompt=True, **self._template_kwargs)

    def tokens(self, messages, tools, prompt_text: str) -> tuple[Optional[list[int]], int]:
        """(the prompt as tokens — None: let the engine tokenize the text —, how many marker spellings in message
        content were kept as text).
        A marker the template writes is a control token; the same characters inside a message — a file about chat
        templates, a log — are text, on every model (design 2026-12-08-message-text-is-text). transformers does
        the separating; a conversation with no marker text in it gets the tokens it always got (research
        2026-12-09-marker-text-in-content, exp01 / exp02)."""
        if self._marker_ids is None:
            return None, 0   # not a transformers tokenizer with added tokens: the engine tokenizes, as before
        if self._code:
            ids, kept_as_text = [], 0
            for part in self._parts(messages, tools):
                if isinstance(part, promptcode.Control):
                    ids.append(self._hf.added_tokens_encoder[part.text])
                    continue
                encode = lambda text: self._hf.encode(text, add_special_tokens=False)  # noqa: E731
                piece = encode(part.text)
                if not self._marker_ids.isdisjoint(piece):
                    # this text spells a marker. Each spelling is encoded on its own as plain characters and the
                    # text around it as usual: the tokens the template path gives, so a conversation it cached is
                    # still found (research 2026-12-09-prompt-from-code, PFC-001)
                    piece, at = [], 0
                    for found in self._marker_pattern.finditer(part.text):
                        piece += encode(part.text[at:found.start()]) + self._hf._encode_without_added_tokens(found.group())
                        at = found.end()
                        kept_as_text += 1
                    piece += encode(part.text[at:])
                ids.extend(piece)
            return ids, kept_as_text
        try:
            # through the same object as render(): mlx-lm's wrapper adds its own template arguments (thinking on
            # unless told), and a prompt rendered without them is a different prompt (same research, exp03: Gemma)
            out = self._tokenizer.apply_chat_template(
                self.dialect.for_template(messages), tools=tools or None, tokenize=True,
                add_generation_prompt=True, sanitize_control_tokens=True, **self._template_kwargs)
        except Exception as e:  # noqa: BLE001 - e.g. the library's "Can't sanitize": answer as before, and say so
            log.warn("LmkMarkerTextNotSeparated", "could not keep marker-looking text in messages apart from the "
                     "template's markers for this request; it is tokenized as before", error=repr(e))
            return None, 0
        ids = list(out["input_ids"] if hasattr(out, "keys") else out)
        spelled, as_tokens = len(self._marker_pattern.findall(prompt_text)), sum(1 for t in ids if t in self._marker_ids)
        if as_tokens > spelled:   # more markers than the prompt spells: these tokens are not this prompt's
            log.warn("LmkMarkerTextNotSeparated", "the tokens made for this request do not match its prompt; it is "
                     "tokenized as before", markersInTokens=as_tokens, markersInPrompt=spelled)
            return None, 0
        return ids, spelled - as_tokens

    def starts_in_reasoning(self, prompt_text):
        return self.dialect.starts_in_reasoning(prompt_text)

    def effort_levels(self) -> tuple[list[str], Optional[str]]:
        """(the reasoning_effort words this template takes, the one it uses when given none), asked of the
        template itself by rendering a probe with each candidate — every family names its levels differently
        (Qwen3.8 low / medium / xhigh, Qwen4 low / high / xhigh) and the user should not have to look them up.
        ([], None) when the template ignores the setting, or refuses every level next to this thinking setting."""
        if self._effort_levels is None:
            base = {k: v for k, v in self._template_kwargs.items() if k != "reasoning_effort"}
            probe = self.dialect.for_template([{"role": "user", "content": "probe"}])

            def rendered(**kwargs) -> Optional[str]:
                try:
                    return self._tokenizer.apply_chat_template(probe, tools=None, tokenize=False,
                                                               add_generation_prompt=True, **base, **kwargs)
                except Exception:  # noqa: BLE001 - a template refuses a word with its own exception type
                    return None
            by_word = {word: text for word in EFFORT_WORDS if (text := rendered(reasoning_effort=word)) is not None}
            if len(set(by_word.values())) < 2 and len(by_word) != 1:   # all alike: the template never reads it
                by_word = {}
            plain = rendered()
            default = next((word for word, text in by_word.items() if text == plain), None)
            self._effort_levels = (list(by_word), default)
        return self._effort_levels

    def assistant_token_indices(self, tokens: list[int]) -> Optional[list[int]]:
        """Indices of the tokens inside the model's own turns (after `<|im_start|>assistant`, through `<|im_end|>`),
        the open generation prompt included. None when the dialect does not say how turns are marked.
        An instruction-tuned model is trained to predict only these (research 2026-09-26-context-check exp03)."""
        d = self.dialect
        if not (d.turn_open and d.assistant_role and d.turn_close):
            return None
        encode = lambda text: list(self._tokenizer.encode(text, add_special_tokens=False))  # noqa: E731
        open_ids, role_ids, close_ids = encode(d.turn_open), encode(d.assistant_role), encode(d.turn_close)
        if len(open_ids) != 1 or len(close_ids) != 1:
            return None
        out, inside, i = [], False, 0
        while i < len(tokens):
            if tokens[i] == open_ids[0]:
                inside = tokens[i + 1 : i + 1 + len(role_ids)] == role_ids
                i += 1 + (len(role_ids) if inside else 0)
                continue
            if inside:
                out.append(i)
                if tokens[i] == close_ids[0]:
                    inside = False
            i += 1
        return out

    def markers(self) -> Markers:
        return Markers(self.tool_call_start, self.tool_call_end, self.think_open, self.think_close)

    def parse_tool_call(self, block, tools):
        if self._parser is None:
            raise ValueError("this model's chat template declares no tool-call format")
        return self._parser.parse_tool_call(block.strip(), tools)


class ImageInputError(ValueError):
    pass


def split_images(messages: list[dict]) -> tuple[list[dict], list[str]]:
    """OpenAI image parts → what the engine wants: `{"type": "image"}` placeholders
    in the conversation (the template turns them into vision tokens) plus the
    images as base64, in order of appearance. Only inline `data:` URLs — the
    server never fetches a URL on a client's say-so."""
    images: list[str] = []
    out = []
    for message in messages:
        content = message.get("content")
        if not isinstance(content, list):
            out.append(message)
            continue
        parts = []
        for part in content:
            if part.get("type") != "image_url":
                parts.append(part)
                continue
            url = (part.get("image_url") or {}).get("url") or ""
            head, sep, payload = url.partition(";base64,")
            if not (head.startswith("data:image/") and sep and payload):
                raise ImageInputError("images must be inline data:image/...;base64,... URLs")
            images.append(payload)
            parts.append({"type": "image"})
        out.append({**message, "content": parts})
    return out, images


def _for_template(message: dict) -> dict:
    """OpenAI wire → what chat templates iterate over: tool-call arguments are a
    JSON string on the wire but templates expect a mapping."""
    out = dict(message)
    if out.get("content") is None:
        out["content"] = ""
    calls = out.get("tool_calls")
    if calls:
        converted = []
        for call in calls:
            fn = dict(call.get("function") or {})
            args = fn.get("arguments")
            if isinstance(args, str):
                try:
                    fn["arguments"] = json.loads(args) if args.strip() else {}
                except json.JSONDecodeError:
                    fn["arguments"] = {}
            converted.append({**call, "function": fn})
        out["tool_calls"] = converted
    return out
