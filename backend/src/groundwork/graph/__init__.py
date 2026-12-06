"""Architecture graph module (spec §8.3).

Owns the canonical GraphDocument / GraphLayout contracts, normalization,
deterministic structural validation, and the shared GraphContextProjection.
React Flow objects never cross this boundary. The contract package freezes the
schemas before parallel frontend work starts.
"""
