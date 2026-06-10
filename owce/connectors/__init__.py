"""Connector base class and built-in example connectors.

Heavier connectors that talk to third-party APIs (GitHub, Slack, Notion)
are importable as ``owce.connectors.github`` / ``.slack`` / ``.notion``
but are NOT re-exported here, to keep the top-level import cheap and
side-effect free.
"""

from owce.connectors.base import Connector
from owce.connectors.csv_connector import CSVConnector
from owce.connectors.webhook import WebhookConnector

__all__ = ["Connector", "CSVConnector", "WebhookConnector"]
