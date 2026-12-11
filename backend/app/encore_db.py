"""Encore-managed PostgreSQL database declaration for pagent."""

from __future__ import annotations

from encore.storage import postgres

pagent_db = postgres.Database("pagent")
