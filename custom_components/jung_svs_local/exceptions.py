"""Exceptions for the JUNG SV Server Local integration."""

from __future__ import annotations


class JungSvsError(Exception):
    """Base integration error."""


class JungSvsAuthError(JungSvsError):
    """Authentication failed."""


class JungSvsConnectionError(JungSvsError):
    """Connection to the SV Server failed."""


class JungSvsApiError(JungSvsError):
    """SV Server API call failed."""

