# Declarative route map read by honest-check HC-REF001 to verify HTMX hx-* template actions.


def route_table() -> list[dict[str, str]]:
    return [
        {"method": "GET", "path": "/", "chain": "pricing_page"},
        {"method": "POST", "path": "/quote", "chain": "quote_fragment"},
    ]
