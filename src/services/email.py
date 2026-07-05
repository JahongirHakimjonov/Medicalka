from loguru import logger


# Real SMTP is out of scope: the verification link goes to the application log.
def send_verification_email(email: str, token: str) -> None:
    logger.info(
        "Verification email for {}: confirm via GET /api/auth/verify-email?token={}",
        email,
        token,
    )
