"""A placeholder test, so that the checks have a test to run before any part is built."""

import expense_example
import permissioned_agent


def test_both_packages_can_be_imported() -> None:
    assert permissioned_agent.__doc__
    assert expense_example.__doc__
