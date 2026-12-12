# scenario: _door_transformation distinguishes explicit construction from I/O mechanics
# inherits: hd=python/honest-check/honest-check.hd::_door_transformation -> feature=specs/features/honest-check.feature::_door_transformation distinguishes explicit construction from I/O mechanics
from honest_check.thin_doors import _door_transformation
from honest_parse import parse, walk


def probe_door_transformation():
    cases = (
        (b'{"value": value}', True),
        (b'[value]', True),
        (b'{value}', True),
        (b'(value,)', True),
        (b'{key: value for key, value in records}', True),
        (b'{value for value in records}', True),
        (b'(value for value in records)', True),
        (b'[transform(value) for value in values]', True),
        (b'json.dumps(record)', False),
        (b'handle.shape()', False),
        (b'shape(record)', True),
        (b'driver_write(record)', False),
        (b'prefix + suffix', True),
        (b'f"{record}"', True),
    )
    failures = []
    for source, expected in cases:
        nodes = walk(parse(source, "python").root_node)
        actual = any(_door_transformation(node, {"shape"}) for node in nodes)
        if actual != expected:
            failures.append(f"{source!r}: {actual} != {expected}")
    return failures
