import csv
import io


def export_csv(tickets):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id", "title", "priority", "assignee", "created_at"])
    for t in tickets:
        writer.writerow([t.id, t.title, t.priority, t.assignee, t.created_at.strftime("%Y-%m-%d")])
    return out.getvalue().encode("ascii")
