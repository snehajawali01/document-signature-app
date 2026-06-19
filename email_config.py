from fastapi_mail import ConnectionConfig

conf = ConnectionConfig(
    MAIL_USERNAME="snehakancharla22@gmail.com",
    MAIL_PASSWORD="upqz kfhs reot wiaf",
    MAIL_FROM="snehakancharla22@gmail.com",
    MAIL_PORT=587,
    MAIL_SERVER="smtp.gmail.com",
    MAIL_STARTTLS=True,
    MAIL_SSL_TLS=False,
    USE_CREDENTIALS=True
)