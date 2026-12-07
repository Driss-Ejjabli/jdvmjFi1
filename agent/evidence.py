MAP = [
 ("accounts.google.com/signin", "security"),
 ("mail.google.com/mail/u/0/#spam", "spam"),
 ("accounts.google.com", "login"),
 ("mail.google.com", "inbox"),
 ("google.com/search", "search"),
 ("youtube.com", "youtube"),
 ("contacts.google.com", "contacts"),
 ("myaccount.google.com", "security"),
]


def classify(url):
    u = url.lower()
    for frag, ev in MAP:
        if frag in u:
            return ev, frag.split("/")[0]
    return "other", (u.split("/")[2] if "://" in u else "")
