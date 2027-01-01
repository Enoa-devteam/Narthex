"""An isolated libzim capability check, also runnable without the application."""

import libzim


def check_search_api() -> None:
    missing = [
        f"{name}.{method}"
        for name in ("Search", "SuggestionSearch")
        for method in ("getResults", "getEstimatedMatches")
        if not callable(getattr(getattr(libzim, name, None), method, None))
    ]
    if missing:
        raise RuntimeError(
            "Incompatible libzim search API (missing "
            + ", ".join(missing)
            + "). Restore the locked environment with uv sync --frozen."
        )


if __name__ == "__main__":
    check_search_api()
    print("libzim title and full-text search APIs available")
