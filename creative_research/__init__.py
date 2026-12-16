"""The Creative Research Engine: how good human editors cut, as reusable knowledge.

Standalone. It reads nothing of a creator's project and changes nothing in
the editor: discovery (YouTube Data API), analysis (Gemini on a public
YouTube URL, or an authorized local file), a versioned library of general
editing patterns, and one retrieval call for the editing agent:

    from creative_research import retrieve_editing_patterns

See creative_research/README.md.
"""

from .retrieve import retrieve_editing_patterns  # noqa: F401
