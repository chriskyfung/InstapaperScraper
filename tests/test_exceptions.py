"""Tests for the exception hierarchy in instapaper_scraper.exceptions."""

import pytest

from instapaper_scraper.exceptions import (
    ApiNetworkError,
    ApiParseError,
    ApiResponseError,
    AuthenticationError,
    FolderResolutionError,
    InstapaperAPIError,
    OutputError,
    ScrapeError,
    ServiceError,
    SessionLogoutError,
)


def test_service_error_base_class():
    """ServiceError is a subclass of Exception and can be raised/caught."""
    err = ServiceError("something went wrong")
    assert isinstance(err, Exception)
    assert str(err) == "something went wrong"

    with pytest.raises(ServiceError, match="something went wrong"):
        raise ServiceError("something went wrong")


def test_authentication_error_subclasses_service_error():
    """AuthenticationError is a ServiceError but distinct from others."""
    err = AuthenticationError("login failed")
    assert isinstance(err, ServiceError)
    assert isinstance(err, Exception)
    assert not isinstance(err, FolderResolutionError)
    assert not isinstance(err, ScrapeError)
    assert not isinstance(err, OutputError)

    with pytest.raises(AuthenticationError, match="login failed"):
        raise AuthenticationError("login failed")


def test_folder_resolution_error_subclasses_service_error():
    """FolderResolutionError is a ServiceError but distinct from others."""
    err = FolderResolutionError("folder not found")
    assert isinstance(err, ServiceError)
    assert isinstance(err, Exception)
    assert not isinstance(err, AuthenticationError)
    assert not isinstance(err, ScrapeError)
    assert not isinstance(err, OutputError)

    with pytest.raises(FolderResolutionError, match="folder not found"):
        raise FolderResolutionError("folder not found")


def test_scrape_error_subclasses_service_error():
    """ScrapeError is a ServiceError but distinct from others."""
    err = ScrapeError("scraping failed")
    assert isinstance(err, ServiceError)
    assert isinstance(err, Exception)
    assert not isinstance(err, AuthenticationError)
    assert not isinstance(err, FolderResolutionError)
    assert not isinstance(err, OutputError)

    with pytest.raises(ScrapeError, match="scraping failed"):
        raise ScrapeError("scraping failed")


def test_output_error_subclasses_service_error():
    """OutputError is a ServiceError but distinct from others."""
    err = OutputError("save failed")
    assert isinstance(err, ServiceError)
    assert isinstance(err, Exception)
    assert not isinstance(err, AuthenticationError)
    assert not isinstance(err, FolderResolutionError)
    assert not isinstance(err, ScrapeError)

    with pytest.raises(OutputError, match="save failed"):
        raise OutputError("save failed")


def test_service_error_can_be_caught_by_base_class():
    """ServiceError subclasses can be caught by the ServiceError base class."""
    with pytest.raises(ServiceError, match="caught as base class"):
        raise OutputError("caught as base class")


def test_existing_exceptions_unchanged():
    """Pre-existing exception classes still behave as before."""
    assert issubclass(InstapaperAPIError, Exception)
    assert issubclass(ApiResponseError, InstapaperAPIError)
    assert issubclass(ApiParseError, ApiResponseError)
    assert issubclass(ApiNetworkError, ApiResponseError)
    assert issubclass(SessionLogoutError, OSError)

    # ServiceError is not related to the existing InstapaperAPIError hierarchy.
    assert not issubclass(ServiceError, InstapaperAPIError)
    assert not issubclass(InstapaperAPIError, ServiceError)
