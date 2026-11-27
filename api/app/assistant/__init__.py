"""Conversational assistant ("Ask"): bilingual rules engine, optional Claude engine, shared tools.

Contract: docs/assistant-api.md. The assistant only reads data and prepares actions; every action
is a button that calls an existing endpoint (which does its own audit).
"""
