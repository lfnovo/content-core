"""The installed version of Content Core."""

from importlib.metadata import PackageNotFoundError, version


def package_version() -> str:
    """Version of the installed package, or ``0.0.0`` when it has no metadata."""
    try:
        return version("content-core")
    except PackageNotFoundError:
        return "0.0.0"
