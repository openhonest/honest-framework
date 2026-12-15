def probe_node_text():
    from honest_parse import node_text, parse, walk

    source = "# é\nname = '日本'\n".encode("utf-8")
    root = parse(source, "python").root_node
    literal = next(node for node in walk(root) if node.type == "string")
    supplied = source.replace("日".encode("utf-8"), b"\xff" + "é".encode("utf-8"))
    cases = ((source, "'日本'"), (supplied, "'�é本'"))
    return [
        f"expected {expected!r}, got {actual!r}"
        for data, expected in cases
        for actual in (node_text(literal, data),)
        if actual != expected
    ]
