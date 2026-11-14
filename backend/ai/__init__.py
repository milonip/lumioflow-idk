"""AI subsystem: modular provider abstraction for LumioFlow.

Design goals (per product decision):
- Never hardwire a specific vendor. The app talks to any OpenAI-compatible
  endpoint (self-hosted vLLM serving Qwen / DeepSeek, OpenRouter, etc.).
- Model routing is per-task via environment config so different models can be
  routed to different jobs (chat vs analysis vs embeddings).
- With no provider configured, AI features return a clear "AI not connected" error —
  there are no demo/template answers anywhere, never pretending to
  be real AI.
"""
