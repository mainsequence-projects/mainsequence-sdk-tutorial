"""Discoverable API entrypoints for the tutorial CodeRepository."""

from pkgutil import extend_path

# MetaTables ships its standalone service under api.app. Keep that installed
# package reachable alongside this repository's api.tutorial_api and api.tau.
__path__ = extend_path(__path__, __name__)
