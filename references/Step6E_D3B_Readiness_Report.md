# Step 6E-D3B Readiness

**Reference calculation subset: implemented and offline-tested. Full financial policy integration: BLOCKED.**

The reference calculations are explicitly caller-supplied, do not resolve rates, do not select a selling-price mode, and do not create or publish financial quotes. FinancialPreview continues to return blocked totals.

Remaining: approved rate and revenue precedence, unused-capacity/bench rules, saved Additional Costs and IP allocation, vertical-based GM factors, fixed overhead, FX, rounding, role authorization, concurrency policy and Project Track database-level read-only security. Step 6F has not started.

Next: locally rerun tests on Python 3.13, record approvals with source/version and numerical expected values, then implement only approved financial policies with independent tests and reviewed API changes.
