"""Tests for the header user check in runner/login.py (verify_user), with a fake page.

No Chrome, no network: the fake page plays a list of header states, one per poll.
Each state is (placeholder_showing, text_in_header). Emails are made up.
"""
import pytest

from runner import login

BACKOFFICE = login.APP_CHECKS["backoffice"]
FINANCE = login.APP_CHECKS["finance"]
PLACEHOLDER = (True, "Admin")  # Backoffice header while the real user loads: "Admin", role "Backoffice"


class FakePage:
    def __init__(self, states):
        self.states = list(states)
        self.current = self.states[0]
        self.polls = 0

    def next_state(self):
        self.current = self.states[min(self.polls, len(self.states) - 1)]
        self.polls += 1

    def locator(self, selector):
        return FakeLocator(self, is_loading=selector == BACKOFFICE.user_loading)


class FakeLocator:
    def __init__(self, page, is_loading):
        self.page, self.is_loading = page, is_loading

    @property
    def first(self):
        return self

    def filter(self, has_text=None):
        return self

    def wait_for(self, **kwargs):
        pass

    def count(self):  # the loading check runs first in every poll
        self.page.next_state()
        return 1 if self.page.current[0] else 0

    def get_attribute(self, name):
        return None

    def text_content(self):
        return self.page.current[1]


class FakeFinancePage(FakePage):
    """Finance has no placeholder check: advance on every read of the profile button instead."""

    def locator(self, selector):
        return FakeFinanceLocator(self, is_loading=False)


class FakeFinanceLocator(FakeLocator):
    def get_attribute(self, name):
        self.page.next_state()
        return self.page.current[1]


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(login.time, "sleep", lambda s: None)
    monkeypatch.setattr(login, "USER_LOAD", 0.2)
    monkeypatch.setattr(login, "USER_SETTLE", 0.1)


ENV = {"QA_ADMIN_DISPLAY_NAME": "admin"}


def test_placeholder_admin_never_passes():
    # "Admin" equals "admin" ignoring case, so only the placeholder check stops it from passing.
    page = FakePage([PLACEHOLDER])
    with pytest.raises(login.LoginError, match="placeholder 'Admin'"):
        login.verify_user(page, BACKOFFICE, ENV, "QA_ADMIN")


def test_real_name_after_placeholder_passes():
    page = FakePage([PLACEHOLDER, PLACEHOLDER, (False, "admin")])
    assert login.verify_user(page, BACKOFFICE, ENV, "QA_ADMIN") == ""
    assert page.polls == 3


def test_other_user_fails():
    page = FakePage([(False, "admin-2")])
    with pytest.raises(login.LoginError, match="WRONG USER: window shows 'admin-2', expected 'admin'"):
        login.verify_user(page, BACKOFFICE, ENV, "QA_ADMIN")


def test_backoffice_name_must_match_exactly():
    page = FakePage([(False, "admin-root")])
    with pytest.raises(login.LoginError, match="WRONG USER"):
        login.verify_user(page, BACKOFFICE, ENV, "QA_ADMIN")


def test_expected_name_from_login_email():
    page = FakePage([(False, "admin-2")])
    env = {"QA_CHECKER_USER": "admin-2@example.test"}
    assert login.verify_user(page, BACKOFFICE, env, "QA_CHECKER") == ""


def test_no_expected_user_skips_check():
    note = login.verify_user(FakePage([PLACEHOLDER]), BACKOFFICE, {}, "QA_ADMIN")
    assert "user not checked" in note


def test_finance_email_contained_in_button():
    page = FakeFinancePage([(False, "Customer Name customer@example.test")])
    assert login.verify_user(page, FINANCE, {"QA_FIN_USER": "customer@example.test"}, "QA_FIN") == ""


def test_finance_other_email_fails():
    page = FakeFinancePage([(False, "other@example.test")])
    with pytest.raises(login.LoginError, match="WRONG USER"):
        login.verify_user(page, FINANCE, {"QA_FIN_USER": "customer@example.test"}, "QA_FIN")
