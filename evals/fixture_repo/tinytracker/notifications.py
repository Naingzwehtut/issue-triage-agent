import smtplib

SMTP_HOST = "localhost"


def notify_assignee(ticket, users):
    user = users.get(ticket.assignee)
    if not user:
        return
    with smtplib.SMTP(SMTP_HOST) as smtp:
        smtp.sendmail("noreply@tinytracker.test", user.email, f"Assigned: {ticket.title}")
