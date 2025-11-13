"""Small wrapper around the installed google.generativeai client.

Provides:
- inspect_client(): returns a dictionary of available client capabilities (no network calls).
- configure_client(api_key): configure the client in-process (best-effort).
- call_google_model(system, user, model_name, api_key=None, temperature=0.2, timeout=30):
    Best-effort call; tries a few shapes and returns textual content or raises RuntimeError with details.

This wrapper is defensive: it attempts multiple call shapes to accommodate different client versions.
"""
from __future__ import annotations

import os
from typing import Optional, Any, Dict
import traceback


def inspect_client() -> Dict[str, Any]:
    """Inspect the installed google.generativeai module and return capabilities.

    This makes no network calls.
    """
    info = {"installed": False, "capabilities": {}, "version": None}
    try:
        import google.generativeai as gg

        info["installed"] = True
        info["version"] = getattr(gg, "__version__", None)
        caps = {}
        for name in ("get_model", "GenerativeModel", "configure", "generate", "generate_text", "responder"):
            caps[name] = hasattr(gg, name)
        info["capabilities"] = caps
    except Exception as e:
        info["error"] = str(e)
    return info


def configure_client(api_key: Optional[str]) -> None:
    """Try to configure the google.generativeai client with the provided API key.

    Best-effort: calls gg.configure(api_key=...) if present; otherwise sets env var.
    """
    if not api_key:
        return
    try:
        import google.generativeai as gg

        if hasattr(gg, "configure"):
            try:
                gg.configure(api_key=api_key)
                return
            except Exception:
                # fallthrough to env var
                pass
    except Exception:
        pass
    # Fallback: set environment variable
    os.environ["GOOGLE_API_KEY"] = api_key


def _extract_text_from_response(resp: Any) -> Optional[str]:
    """Try several heuristics to extract textual output from a response object."""
    if resp is None:
        return None
    # common direct string
    if isinstance(resp, str):
        return resp
    # common attributes
    for attr in ("content", "text", "message", "output", "candidates"):
        if hasattr(resp, attr):
            val = getattr(resp, attr)
            if val is None:
                continue
            if isinstance(val, (list, tuple)) and val:
                first = val[0]
                if hasattr(first, "content"):
                    return getattr(first, "content")
                if hasattr(first, "text"):
                    return getattr(first, "text")
                try:
                    return str(first)
                except Exception:
                    continue
            try:
                return str(val)
            except Exception:
                continue
    # as a last resort
    try:
        return str(resp)
    except Exception:
        return None


def call_google_model(system: str, user: str, model_name: str = "gemini-2.0-flash", api_key: Optional[str] = None, temperature: float = 0.2, timeout: int = 30) -> str:
    """Best-effort call to the installed google.generativeai client.

    Returns the textual assistant reply on success. Raises RuntimeError with diagnostics on failure.
    """
    diagnostics: list[str] = []
    try:
        import google.generativeai as gg
    except ModuleNotFoundError:
        raise RuntimeError("google.generativeai is not installed in this Python environment")
    except Exception as e:
        raise RuntimeError(f"Failed importing google.generativeai: {e}\n{traceback.format_exc()}")

    # configure key if given
    if api_key:
        try:
            configure_client(api_key)
        except Exception:
            pass

    prompt = system + "\n" + user

    # Try getting a model object first (may make a network call for some clients)
    model_obj = None
    try:
        if hasattr(gg, "get_model"):
            try:
                model_obj = gg.get_model(model_name)
            except Exception as e:
                diagnostics.append(f"get_model('{model_name}') raised: {e}")
                diagnostics.append(traceback.format_exc())
                model_obj = None
    except Exception as e:
        diagnostics.append(f"get_model lookup failed: {e}")
        diagnostics.append(traceback.format_exc())
        model_obj = None

    # 1) If model_obj and it supports start_chat, try chat-style calls
    if model_obj is not None and hasattr(model_obj, "start_chat"):
        try:
            chat = model_obj.start_chat()
            # candidate chat methods
            for method_name in ("send_message", "send", "create_message", "respond"):
                if hasattr(chat, method_name):
                    fn = getattr(chat, method_name)
                    try:
                        # try a few common signatures
                        try:
                            resp = fn(system=system, user=user)
                        except TypeError as e:
                            # remember TypeError shape mismatch
                            diagnostics.append(f"chat.{method_name} TypeError on (system=..., user=...): {e}")
                            try:
                                resp = fn(system + "\n" + user)
                            except Exception as e2:
                                diagnostics.append(f"chat.{method_name} call with single string raised: {e2}")
                                try:
                                    resp = fn(user)
                                except Exception as e3:
                                    diagnostics.append(f"chat.{method_name} call with user-only raised: {e3}")
                                    raise
                        text = _extract_text_from_response(resp)
                        if text:
                            return text
                    except Exception as e:
                        diagnostics.append(f"chat.{method_name} attempt raised: {e}")
                        diagnostics.append(traceback.format_exc())
                        continue
        except Exception as e:
            diagnostics.append(f"start_chat() raised: {e}")
            diagnostics.append(traceback.format_exc())

    # 2) Try model_obj.generate_content
    if model_obj is not None and hasattr(model_obj, "generate_content"):
        try:
            try:
                gen = model_obj.generate_content(prompt=prompt, temperature=temperature)
            except TypeError as e:
                diagnostics.append(f"model_obj.generate_content TypeError with kwargs: {e}")
                try:
                    gen = model_obj.generate_content({"prompt": prompt, "temperature": temperature})
                except Exception as e2:
                    diagnostics.append(f"model_obj.generate_content with dict raised: {e2}")
                    diagnostics.append(traceback.format_exc())
                    gen = None
            text = _extract_text_from_response(gen)
            if text:
                return text
        except Exception as e:
            diagnostics.append(f"generate_content attempt raised: {e}")
            diagnostics.append(traceback.format_exc())

    # 3) Try top-level helpers
    for top_fn in ("generate", "generate_text", "create"):
        if hasattr(gg, top_fn):
            try:
                fn = getattr(gg, top_fn)
                try:
                    res = fn(model=model_name, input=prompt)
                except TypeError as e:
                    diagnostics.append(f"top-level {top_fn} TypeError with (model=..., input=...): {e}")
                    try:
                        res = fn(model=model_name, prompt=prompt)
                    except TypeError as e2:
                        diagnostics.append(f"top-level {top_fn} TypeError with (model=..., prompt=...): {e2}")
                        try:
                            res = fn(prompt)
                        except Exception as e3:
                            diagnostics.append(f"top-level {top_fn} call with single prompt raised: {e3}")
                            diagnostics.append(traceback.format_exc())
                            res = None
                text = _extract_text_from_response(res)
                if text:
                    return text
            except Exception as e:
                diagnostics.append(f"top-level {top_fn} attempt raised: {e}")
                diagnostics.append(traceback.format_exc())
                continue

    # Additional patterns observed in some client versions
    # 4) Try model_obj.respond if available (some GenerativeModel variants expose respond)
    if model_obj is not None and hasattr(model_obj, "respond"):
        try:
            try:
                resp = model_obj.respond(input=prompt)
            except TypeError as e:
                diagnostics.append(f"model_obj.respond TypeError with input=...: {e}")
                try:
                    resp = model_obj.respond(prompt)
                except Exception as e2:
                    diagnostics.append(f"model_obj.respond fallback raised: {e2}")
                    resp = None
            text = _extract_text_from_response(resp)
            if text:
                return text
        except Exception as e:
            diagnostics.append(f"model_obj.respond attempt raised: {e}")
            diagnostics.append(traceback.format_exc())

    # 5) Try module-level 'responder' helper if present (some versions expose gg.responder)
    if hasattr(gg, "responder"):
        try:
            responder = getattr(gg, "responder")
            # responder may be a module-like object with methods
            tried = False
            if hasattr(responder, "respond"):
                tried = True
                try:
                    res = responder.respond(model=model_name, input=prompt)
                    text = _extract_text_from_response(res)
                    if text:
                        return text
                except Exception as e:
                    diagnostics.append(f"gg.responder.respond raised: {e}")
                    diagnostics.append(traceback.format_exc())
            if hasattr(responder, "create"):
                tried = True
                try:
                    res = responder.create(model=model_name, input=prompt)
                    text = _extract_text_from_response(res)
                    if text:
                        return text
                except Exception as e:
                    diagnostics.append(f"gg.responder.create raised: {e}")
                    diagnostics.append(traceback.format_exc())
            # if responder is callable (factory) try calling it
            if not tried and callable(responder):
                try:
                    res = responder(model=model_name, input=prompt)
                    text = _extract_text_from_response(res)
                    if text:
                        return text
                except Exception as e:
                    diagnostics.append(f"gg.responder callable raised: {e}")
                    diagnostics.append(traceback.format_exc())
        except Exception as e:
            diagnostics.append(f"responder helper lookup/attempt raised: {e}")
            diagnostics.append(traceback.format_exc())

    # 6) Try instantiating GenerativeModel if present and using its methods
    if hasattr(gg, "GenerativeModel"):
        try:
            GM = getattr(gg, "GenerativeModel")
            gm = None
            try:
                gm = GM(model_name)
            except TypeError as e:
                diagnostics.append(f"GenerativeModel(...) TypeError: {e}")
                try:
                    # some versions may have from_name/classmethod
                    if hasattr(GM, "from_name"):
                        gm = GM.from_name(model_name)
                    elif hasattr(GM, "from_pretrained"):
                        gm = GM.from_pretrained(model_name)
                except Exception as e2:
                    diagnostics.append(f"GenerativeModel.from_name/from_pretrained attempt raised: {e2}")
                    diagnostics.append(traceback.format_exc())
            if gm is not None:
                # Try common methods on gm
                for meth in ("start_chat", "generate_content", "respond", "generate"):
                    if hasattr(gm, meth):
                        try:
                            fn = getattr(gm, meth)
                            try:
                                candidate = fn(prompt)
                            except TypeError:
                                try:
                                    candidate = fn(prompt=prompt)
                                except TypeError:
                                    candidate = fn(input=prompt)
                            text = _extract_text_from_response(candidate)
                            if text:
                                return text
                        except Exception as e:
                            diagnostics.append(f"GenerativeModel.{meth} attempt raised: {e}")
                            diagnostics.append(traceback.format_exc())
        except Exception as e:
            diagnostics.append(f"GenerativeModel instantiation/usage raised: {e}")
            diagnostics.append(traceback.format_exc())
    # If we reach here, build a helpful diagnostics payload
    try:
        client_info = inspect_client()
    except Exception:
        client_info = {"inspect_error": traceback.format_exc()}

    diag_text = "\n--- Diagnostics (attempted patterns) ---\n"
    diag_text += "\n".join(diagnostics or ["(no detailed diagnostics captured)"])
    diag_text += "\n--- Client inspect info ---\n"
    diag_text += str(client_info)

    raise RuntimeError("Tried several client call patterns but could not obtain a textual response. "
                       "Check your client version and consult the Google Generative AI docs.\n" + diag_text)
