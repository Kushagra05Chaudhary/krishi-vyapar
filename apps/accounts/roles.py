"""Roles and least-privilege permission matrix (FR-015, NFR-SEC-008). See docs/roles-permissions.md."""
from django.utils.translation import gettext_lazy as _

FARMER = "farmer"
FPO = "fpo_operator"
BUYER = "buyer"
TRANSPORTER = "transporter"
FACILITATOR = "facilitator"
SUPPORT = "support_agent"
VERIFIER = "verification_staff"
MODERATOR = "listing_moderator"
PRICE_MANAGER = "price_manager"
DISPUTE_OFFICER = "dispute_officer"
FINANCE = "finance_staff"
ADMIN = "admin"

ROLE_LABELS = {
    FARMER: _("Farmer"),
    FPO: _("FPO / Group Operator"),
    BUYER: _("Buyer"),
    TRANSPORTER: _("Transporter"),
    FACILITATOR: _("Field Facilitator"),
    SUPPORT: _("Support Agent"),
    VERIFIER: _("Verification Staff"),
    MODERATOR: _("Listing Moderator"),
    PRICE_MANAGER: _("Price Data Manager"),
    DISPUTE_OFFICER: _("Dispute Officer"),
    FINANCE: _("Finance / Reconciliation Staff"),
    ADMIN: _("Administrator / Security Auditor"),
}

# Roles a member of the public may self-register as. Staff are provisioned only by an admin.
SELF_REGISTER_ROLES = (FARMER, BUYER, TRANSPORTER, FPO)
STAFF_ROLES = (SUPPORT, VERIFIER, MODERATOR, PRICE_MANAGER, DISPUTE_OFFICER, FINANCE, ADMIN, FACILITATOR)

PERMISSIONS = {
    "verification.review": {VERIFIER, ADMIN},
    "listing.moderate": {MODERATOR, ADMIN},
    "price.manage": {PRICE_MANAGER, ADMIN},
    "reference.manage": {PRICE_MANAGER, MODERATOR, ADMIN},
    "dispute.manage": {DISPUTE_OFFICER, ADMIN},
    "support.manage": {SUPPORT, ADMIN},
    "payment.verify": {FINANCE, ADMIN},
    "audit.view": {ADMIN},
    "users.view": {SUPPORT, ADMIN},
    "profiles.view": {SUPPORT, VERIFIER, DISPUTE_OFFICER, ADMIN},
    "profiles.correct": {SUPPORT, ADMIN},
    "consents.view": {SUPPORT, DISPUTE_OFFICER, ADMIN},
    "roles.manage": {ADMIN},
    "reports.export": {ADMIN, FINANCE},
    "orders.view_all": {SUPPORT, DISPUTE_OFFICER, FINANCE, ADMIN},
    "orders.manage": {ADMIN},
    "offers.view_all": {SUPPORT, DISPUTE_OFFICER, ADMIN},
    "notifications.failures": {SUPPORT, ADMIN},
    "account.recover": {SUPPORT, ADMIN},
    "data_requests.manage": {SUPPORT, ADMIN},
    "transport.view": {SUPPORT, DISPUTE_OFFICER, ADMIN},
    "transport.assign": {SUPPORT, ADMIN},
    "system.health": {ADMIN},
    "facilitate": {FACILITATOR},
}


def has_perm(user: dict | None, perm: str) -> bool:
    if not user or user.get("account_status") != "active":
        return False
    return user.get("role") in PERMISSIONS.get(perm, set())


def is_staff(user: dict | None) -> bool:
    return bool(user) and user.get("role") in STAFF_ROLES
