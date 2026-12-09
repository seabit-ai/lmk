"""exp04: `lmk serve` with the new token path switched off — the engine tokenizes the rendered string, as before."""
import sys

from lmk import chatformat

chatformat.TemplateChatFormat.tokens = lambda self, messages, tools, prompt_text: (None, 0)

from lmk.cli import main  # noqa: E402

sys.argv = ["lmk", "serve"]
sys.exit(main())
