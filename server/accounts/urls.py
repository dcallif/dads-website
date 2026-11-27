from django.contrib.auth.views import (
    LogoutView,
    PasswordResetCompleteView,
    PasswordResetDoneView,
)
from django.urls import path

from . import account_views, mfa_views, views

app_name = "accounts"

urlpatterns = [
    path("login/", views.VaultLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("register/", views.register, name="register"),
    path("mfa/verify/", mfa_views.mfa_verify, name="mfa_verify"),
    path("vault/security/", mfa_views.security, name="security"),
    path("vault/security/mfa/setup/", mfa_views.mfa_setup, name="mfa_setup"),
    path("vault/account/", account_views.account, name="account"),
    path("vault/account/export/", account_views.export_data, name="export_data"),
    path("vault/account/delete/", account_views.delete_account, name="delete_account"),
    path("vault/security/password/", views.password_change, name="password_change"),
    path("vault/security/sessions/revoke/", views.revoke_sessions, name="revoke_sessions"),
    path("vault/security/mfa/disable/", mfa_views.mfa_disable, name="mfa_disable"),
    path(
        "vault/security/mfa/recovery-codes/",
        mfa_views.mfa_recovery_codes,
        name="mfa_recovery_codes",
    ),
    path(
        "vault/security/mfa/recovery-codes/regenerate/",
        mfa_views.mfa_recovery_regenerate,
        name="mfa_recovery_regenerate",
    ),
    path("verify-email/", views.verify_email, name="verify_email"),
    path("verify-email/resend/", views.verify_email_resend, name="verify_email_resend"),
    path(
        "verify-email/<uidb64>/<token>/",
        views.verify_email_confirm,
        name="verify_email_confirm",
    ),
    path("password-reset/", views.ThrottledPasswordResetView.as_view(), name="password_reset"),
    path(
        "password-reset/done/",
        PasswordResetDoneView.as_view(template_name="accounts/password_reset_done.html"),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        views.VerifiedPasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        PasswordResetCompleteView.as_view(template_name="accounts/password_reset_complete.html"),
        name="password_reset_complete",
    ),
]
