"""Compile block-based email layouts to HTML."""

from __future__ import annotations

from html import escape
from typing import Any


def compile_blocks_to_html(
    blocks: list[dict],
    *,
    primary: str = "#2A6BFF",
    footer_html: str = "",
) -> str:
    parts: list[str] = [
        '<div style="font-family:Inter,Arial,sans-serif;max-width:600px;margin:0 auto;'
        'background:#ffffff;color:#1a1a2e;">'
    ]
    for block in blocks:
        btype = block.get("type", "text")
        props = block.get("props") or {}
        if btype == "header":
            parts.append(
                f'<div style="background:{primary};padding:24px;text-align:center;">'
                f'<h1 style="margin:0;color:#fff;font-size:24px;">'
                f'{escape(str(props.get("text", "Header")))}</h1></div>'
            )
        elif btype == "text":
            parts.append(
                f'<div style="padding:20px 24px;font-size:15px;line-height:1.6;color:#334155;">'
                f'{escape(str(props.get("content", ""))).replace(chr(10), "<br>")}</div>'
            )
        elif btype == "button":
            url = escape(str(props.get("url", "#")))
            label = escape(str(props.get("label", "Click here")))
            parts.append(
                f'<div style="padding:8px 24px 24px;text-align:center;">'
                f'<a href="{url}" style="display:inline-block;background:{primary};'
                f'color:#fff;text-decoration:none;padding:12px 28px;border-radius:8px;'
                f'font-weight:600;">{label}</a></div>'
            )
        elif btype == "image":
            url = escape(str(props.get("url", "")))
            alt = escape(str(props.get("alt", "")))
            if url:
                parts.append(
                    f'<div style="padding:12px 24px;text-align:center;">'
                    f'<img src="{url}" alt="{alt}" style="max-width:100%;border-radius:8px;" />'
                    f"</div>"
                )
        elif btype == "divider":
            parts.append(
                '<hr style="border:none;border-top:1px solid #e2e8f0;margin:16px 24px;" />'
            )
    footer = footer_html or (
        '<div style="padding:16px 24px;font-size:11px;color:#94a3b8;text-align:center;">'
        "You received this email because you opted in. "
        '<a href="{{unsubscribe_url}}" style="color:#64748b;">Unsubscribe</a>'
        "</div>"
    )
    parts.append(f"{footer}</div>")
    return "".join(parts)


def personalize_html(html: str, contact: dict[str, Any]) -> str:
    name = contact.get("name") or "there"
    email = contact.get("email") or ""
    return (
        html.replace("{{name}}", escape(name))
        .replace("{{email}}", escape(email))
        .replace("{{first_name}}", escape(name.split()[0] if name else "there"))
    )
