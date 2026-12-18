from dataclasses import dataclass, field


@dataclass
class Attachment:
    filename: str
    text: str
    warning: str | None = None


@dataclass
class ParsedMail:
    message_id: str
    sender: str
    subject: str
    body: str
    attachments: list[Attachment] = field(default_factory=list)

    @property
    def full_text(self) -> str:
        return "\n".join([self.subject, self.body, *(a.text for a in self.attachments)])
