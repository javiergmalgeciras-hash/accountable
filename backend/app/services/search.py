from backend.app.services.groups import list_groups
from backend.app.services.students import list_students


def global_search(engine, query: str, limit: int = 8) -> dict[str, list[dict]]:
    term = query.strip()
    if not term:
        return {"students": [], "groups": []}
    return {
        "students": list_students(engine, term)[:limit],
        "groups": list_groups(engine, term)[:limit],
    }
