from app.services.mailer import send_test_email

result = send_test_email(
    recipient_email="krishah1367@gmail.com",
    subject="LaunchReach - Email Sending Test",
    body="Hello! This is a test email from the test application.",
    profile_id=1,
    founder_id=1,
)

print(result)
