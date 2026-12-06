from datetime import datetime

PRIORITIES = ["low", "medium", "high", "urgent"]


class Ticket:
    def __init__(self, id, title, description, priority="medium", assignee=None):
        self.id = id
        self.title = title
        self.description = description
        self.priority = priority
        self.assignee = assignee
        self.created_at = datetime.utcnow()
        self.comments = []


def create_ticket(store, title, description, priority="medium"):
    if priority not in PRIORITIES:
        raise ValueError(f"unknown priority {priority}")
    ticket = Ticket(len(store) + 1, title, description, priority)
    store.append(ticket)
    return ticket


def search_tickets(store, query):
    q = query.lower()
    return [t for t in store if q in t.title.lower()]


def delete_ticket(store, ticket_id):
    store[:] = [t for t in store if t.id != ticket_id]
