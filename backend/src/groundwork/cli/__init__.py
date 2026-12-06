"""Command-line helpers for the running application.

Milestone 0 ships three development-time control surfaces (spec §11):

- ``groundwork.cli.keys``: save, delete, and inspect per-provider credentials.
- ``groundwork.cli.settings``: select the active provider/model, the optional
  evaluation-model override, and per-provider base URLs.
- ``groundwork.cli.smoke_llm``: one manual real-provider gateway call.

These are not part of the product runtime and are replaced as the primary path
by the Settings screen in Milestone 4; the CLIs remain available.
"""
