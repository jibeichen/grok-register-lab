"""Multi-locale email signup CTA matching (reg-proxy geo → UI language)."""

from __future__ import annotations

from grok_register.app import EMAIL_SIGNUP_LABELS, is_email_signup_cta_text


# Live-log phrases that previously failed has_email_cta / click.
POSITIVE = [
    "使用邮箱注册",
    "Sign up with email",
    "Continue with email",
    "Regístrate con correo electrónico",
    "Registrate con correo electronico",
    "Mit E-Mail registrieren",
    "Mit E-Mail fortfahren",
    "S'inscrire avec e-mail",
    "Continuer avec e-mail",
    "Zarejestruj się za pomocą e-mail",
    "Cadastre-se com e-mail",
    "Registrati con e-mail",
    "メールで登録",
    "Email",
    "E-Mail",
    "Correo electrónico",
]

NEGATIVE = [
    "",
    "Sign out",
    "Iniciar sesión",
    "Términos de Servicio",
    "Política de Privacidad",
    "Configuración de cookies",
    "Aceptar todas las cookies",
    "Rechazarlas todas",
    "Cerrar",
    "Regístrate con X",
    "Regístrate con Apple",
    "Regístrate con Google",
    "Only enter this code if you just initiated a sign-in from your device.",
]


def test_positive_locale_ctas() -> None:
    for text in POSITIVE:
        assert is_email_signup_cta_text(text), f"should match: {text!r}"


def test_negative_chrome_not_cta() -> None:
    for text in NEGATIVE:
        assert not is_email_signup_cta_text(text), f"should not match: {text!r}"


def test_labels_include_es_de() -> None:
    joined = " | ".join(EMAIL_SIGNUP_LABELS)
    assert "correo" in joined.lower()
    assert any("E-Mail" in x or "e-mail" in x.lower() for x in EMAIL_SIGNUP_LABELS)


if __name__ == "__main__":
    test_positive_locale_ctas()
    test_negative_chrome_not_cta()
    test_labels_include_es_de()
    print(f"OK {len(POSITIVE)} pos / {len(NEGATIVE)} neg")
