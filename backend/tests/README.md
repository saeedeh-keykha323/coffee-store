# Cross-domain regression tests

Django's default `DiscoverRunner` discovers tests under installed applications.
The cross-domain checkout, payment, inventory, and architecture regression
suites therefore live in `apps/orders/tests/` so `python manage.py test`
executes them together with each domain app's tests. Account/mobile tests live
in `apps/accounts/tests/`. The test assertions from the earlier top-level test
files were moved without removing their coverage.
