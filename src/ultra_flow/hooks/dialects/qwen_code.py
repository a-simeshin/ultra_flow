"""Bind the shared Qwen family parser to the upstream tool map."""

from functools import partial

from ultra_flow.hooks.dialects import gigacode

KINDS = gigacode.KINDS
REQUIRED = gigacode.REQUIRED
render = gigacode.render
parse = partial(gigacode.parse, runtime="qwen-code")
