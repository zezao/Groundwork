# Architecture

Status: skeleton. The canonical architecture rules live in `docs/spec/spec.md`
§7, §8, and §8.1. ADRs are in `docs/adr/`.

Groundwork is a modular monolith: React frontend, FastAPI backend, SQLite, one
Docker container. Module boundaries and their ownership are described in spec
§8. Cross-module calls go through a module's public interface.

This document will be filled in as modules land.
