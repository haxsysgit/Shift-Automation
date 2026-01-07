# email_listener module
# Handles real-time email monitoring and sending via IMAP/SMTP
from .imap_listener import IMAPListener, EmailMessage, create_listener_from_config
from .smtp_sender import EmailSender, create_sender_from_config
