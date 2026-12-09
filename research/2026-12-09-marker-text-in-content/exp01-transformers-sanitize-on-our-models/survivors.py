"""exp01 follow-up: which added tokens stay tokens in content under sanitize; what Gemma does with inline thinking."""
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from transformers import AutoTokenizer

from probe import MODELS, THINK, TOOLS, conversation

for name, repo in MODELS.items():
    tok = AutoTokenizer.from_pretrained(sorted(glob.glob(os.path.expanduser(f"~/.cache/huggingface/hub/{repo}/snapshots/*")))[0])
    special = set(tok.all_special_tokens)
    left = []
    for word in tok.added_tokens_encoder:
        ids = tok.apply_chat_template(conversation(f"a {word} b"), tools=TOOLS, tokenize=True, add_generation_prompt=True,
                                      sanitize_control_tokens=True)
        ids = list(ids["input_ids"] if hasattr(ids, "keys") else ids)
        base = tok.apply_chat_template(conversation("a  b"), tools=TOOLS, tokenize=True, add_generation_prompt=True,
                                       sanitize_control_tokens=True)
        base = list(base["input_ids"] if hasattr(base, "keys") else base)
        wid = tok.added_tokens_encoder[word]
        if ids.count(wid) > base.count(wid):
            left.append(f"{word}{'' if word in special else ' (not special)'}{' in-template' if word in (tok.chat_template or '') else ''}")
    print(f"== {name}: still a token when written in a tool result: {left or 'none'}")
    opener, closer = THINK["gemma" if "gemma" in name else "qwen"]
    for label, kw in (("today", {}), ("sanitized", {"sanitize_control_tokens": True})):
        m = conversation("ok", f"{opener}I should read the file.{closer}Reading it now.")
        if kw:
            ids = tok.apply_chat_template(m, tools=TOOLS, tokenize=True, add_generation_prompt=True, **kw)
            text = tok.decode(list(ids["input_ids"] if hasattr(ids, "keys") else ids))
        else:
            text = tok.apply_chat_template(m, tools=TOOLS, tokenize=False, add_generation_prompt=True)
        print(f"  {label}: 'I should read the file' in prompt: {'I should read the file' in text}; 'Reading it now' in prompt: {'Reading it now' in text}")
