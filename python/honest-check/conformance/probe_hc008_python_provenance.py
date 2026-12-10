# scenario: check_construction distinguishes conditional Python hash and digest provenance
# inherits: hd=python/honest-check/honest-check.hd::check_construction -> feature=specs/features/honest-check.feature::check_construction distinguishes conditional Python hash and digest provenance
"""Run inert source through normal Python construction analysis."""

from honest_check import build_context, check_construction


_CASES = (
    ("mixed set", "", "", ["return hash({1, 'word'})"], True),
    ("mixed frozen set through local", "", "", ["values = frozenset((1, 'word'))", "return hash(values)"], True),
    ("mixed constructed set", "", "", ["return hash(set([b'word', 'word']))"], True),
    ("equal mixed literals collapse", "", "", ["return hash({True, 1, 1.0})"], False),
    ("undecodable literal", "", "", ["return hash({1, b'é'})"], False),
    ("different real numbers", "", "", ["return hash(frozenset([1, 2.0]))"], True),
    ("comment and pass", "", "", ["# ignored", "pass", "return hash({1, 'word'})"], True),
    ("value of comparison is unknown", "", "", ["return hash({1, 2 == 1})"], False),
    ("homogeneous set", "", "", ["return hash(frozenset((1, 2)))"], False),
    ("empty set", "", "", ["return hash(set())"], False),
    ("unknown set", "", "values", ["return hash(frozenset(values))"], False),
    ("shadowed hash", "", "hash", ["return hash({1, 'word'})"], False),
    ("shadowed constructor", "", "frozenset", ["return hash(frozenset((1, 'word')))"], False),
    ("frozen parameter named set", "", "set", ["return hash(set((1, 'word')))"], False),
    ("negative integer member", "", "", ["return hash({-1, 'word'})"], True),
    ("mutable set after call", "", "", ["values = {1, 'word'}", "values.clear()", "return hash(values)"], False),
    ("immutable set after call", "", "callback", ["values = frozenset({1, 'word'})", "callback()", "return hash(values)"], True),
    ("module shadowed hash", "def hash(value): return value\n", "", ["return hash({1, 'word'})"], False),
    ("import after use makes hash local", "", "", ["answer = hash({1, 'word'})", "from fixture import hash", "return answer"], False),
    ("wildcard obscures builtin", "from fixture import *\n", "", ["return hash({1, 'word'})"], False),
    ("unreachable sink", "", "", ["return 1", "hash({1, 'word'})"], False),
    ("aliased entropy into aliased digest", "from os import urandom as entropy\nimport hashlib as hashes\n",
     "", ["data = entropy(8)", "answer = hashes.sha256(data)", "return answer.hexdigest()"], True),
    ("from-import and encoded nondeterminism", "from time import time as clock\nfrom hashlib import sha256 as digest\n",
     "", ["data = f'{clock()}'.encode()", "return digest(data).hexdigest()"], True),
    ("digest binary input", "import os as host\nimport hashlib\n",
     "", ["return hashlib.sha256(b'prefix' + host.urandom(4)).hexdigest()"], True),
    ("named digest data", "from os import urandom as entropy\nimport hashlib\n",
     "", ["return hashlib.new('sha256', data=entropy(4)).hexdigest()"], True),
    ("formatted coerced clock", "from time import time as clock\nimport hashlib\n",
     "", ["return hashlib.sha256(str(clock()).encode()).hexdigest()"], True),
    ("taint captured at assignment", "from os import urandom as entropy\nimport hashlib\n",
     "", ["sample = entropy(4)", "data = sample", "sample = b'clean'", "return hashlib.sha256(data).hexdigest()"], True),
    ("unknown transformation", "from os import urandom as entropy\nimport hashlib\n",
     "normalize", ["return hashlib.sha256(normalize(entropy(4))).hexdigest()"], False),
    ("literal digest", "import hashlib\n", "", ["return hashlib.sha256(b'fixed').hexdigest()"], False),
    ("parameter digest", "import hashlib\n", "data", ["return hashlib.sha256(data).hexdigest()"], False),
    ("rebound data", "from os import urandom as entropy\nimport hashlib\n",
     "", ["data = entropy(8)", "data = b'fixed'", "return hashlib.sha256(data).hexdigest()"], False),
    ("shadowed hashlib", "import hashlib\nfrom os import urandom as entropy\n",
     "hashlib", ["return hashlib.sha256(entropy(8)).hexdigest()"], False),
    ("unrelated receiver", "from os import urandom as entropy\n",
     "other", ["return other.sha256(entropy(8)).hexdigest()"], False),
)


_ALGORITHMS = (
    "md5", "sha1", "sha224", "sha256", "sha384", "sha512", "sha3_224", "sha3_256",
    "sha3_384", "sha3_512", "shake_128", "shake_256", "blake2b", "blake2s",
)
_INPUTS = (
    ("random", "random"), ("secrets", "token_bytes"), ("uuid", "uuid4"),
    ("os", "getpid"), ("time", "time"), ("datetime", "date.today"), ("getpass", "getuser"),
    ("platform", "machine"), ("threading", "get_ident"),
    ("multiprocessing", "cpu_count"), ("asyncio", "current_task"),
)


def _additional_cases():
    entropy = "from os import urandom as entropy\nimport hashlib\n"
    for name in _ALGORITHMS:
        width = "8" if name.startswith("shake_") else ""
        yield name, entropy, "", [f"return hashlib.{name}(entropy(8)).hexdigest({width})"], True
    for module, name in _INPUTS:
        imports = f"import {module} as origin\nimport hashlib\n"
        yield name, imports, "", [f"return hashlib.sha256(str(origin.{name}()).encode()).hexdigest()"], True
    yield "builtin alias", "from builtins import id as object_id\nimport hashlib\n", "value", [
        "return hashlib.sha256(str(object_id(value)).encode()).hexdigest()"
    ], True
    yield "constructor positional data", entropy, "", [
        "return hashlib.new('sha256', entropy(8)).hexdigest()"
    ], True
    yield "constructor algorithm alone", entropy, "", [
        "return hashlib.new(str(entropy(8)), b'fixed').hexdigest()"
    ], False
    yield "initial data keyword", entropy, "", ["return hashlib.sha256(string=entropy(8)).hexdigest()"], True
    yield "other keyword is not input", entropy, "", ["return hashlib.sha256(b'fixed', usedforsecurity=entropy(8)).hexdigest()"], False
    yield "three kinds", "", "", ["return hash({1, 'x', True, None})"], True
    yield "bool and string", "", "", ["return hash({False, 'x'})"], True
    yield "true and string", "", "", ["return hash({True, 'x'})"], True
    yield "literal float sign", "", "", ["return hash({+2.5, 'x'})"], True
    yield "wrapped collection", "", "", ["return hash((frozenset([1, 'x'])))"], True
    yield "binary slice", entropy, "", ["return hashlib.sha256(entropy(8)[1:]).hexdigest()"], True
    yield "concatenated format", entropy, "", ['return hashlib.sha256((f"{entropy(8)}" "prefix").encode()).hexdigest()'], True
    yield "builtin bytes conversion", entropy, "", ["return hashlib.sha256(bytes(entropy(8))).hexdigest()"], True
    yield "unknown hashlib helper", entropy, "", ["return hashlib.other(entropy(8)).hexdigest()"], False
    yield "I/O is not conditional randomness", "import os as host\nimport hashlib\n", "", [
        "return hashlib.sha256(host.read(0, 4)).hexdigest()"
    ], False
    yield "shadow in class", "class hash: pass\n", "", ["return hash({1, 'x'})"], False
    yield "direct imported member", "from hashlib import sha256\nfrom os import urandom as entropy\n", "", [
        "return sha256(entropy(8)).hexdigest()"
    ], True
    yield "rebound module", "import hashlib\nfrom os import urandom as entropy\nhashlib = None\n", "", [
        "return hashlib.sha256(entropy(8)).hexdigest()"
    ], False
    yield "nested lambda", "", "", ["return lambda: hash({1, 'x'})"], False
    yield "nested comprehension", "", "items", ["return [hash({1, 'x'}) for x in items]"], False
    yield "nested set comprehension", "", "items", ["return {hash({1, 'x'}) for x in items}"], False
    yield "nested dictionary comprehension", "", "items", ["return {x: hash({1, 'x'}) for x in items}"], False
    yield "nested generator", "", "items", ["return (hash({1, 'x'}) for x in items)"], False
    yield "uncertain branch", "", "flag", ["if flag:", "    pass", "return hash({1, 'x'})"], False
    yield "comment in literal", "", "", ["return hash({1, # inline", "    'x'})"], True
    yield "comment in argument", "", "", ["return hash( # inline", "    {1, 'x'})"], True
    yield "assignment invalidates prior mutable evidence", "", "callback", [
        "values = {1, 'x'}", "unused = callback(values)", "return hash(values)"
    ], False

    for name, arguments in (
        ("getenv", "'SCOPE'"), ("getlogin", ""), ("getppid", ""),
        ("getcwd", ""), ("uname", ""), ("environ.get", "'SCOPE'"),
    ):
        imports = "import os as host\nimport hashlib\n"
        expression = f"str(host.{name}({arguments})).encode()"
        yield name, imports, "", [f"return hashlib.sha256({expression}).hexdigest()"], True
    yield "configuration only", entropy, "", ["return hashlib.sha256(usedforsecurity=entropy(8)).hexdigest()"], False
    yield "optional configuration with data", entropy, "", [
        "return hashlib.sha256(entropy(8), usedforsecurity=True).hexdigest()"
    ], True
    yield "deterministic integer buffer", "import hashlib\n", "", ["return hashlib.sha256(bytes(4)).hexdigest()"], False
    yield "deterministic signed integer buffer", "import hashlib\n", "", ["return hashlib.sha256(bytes(+4)).hexdigest()"], False
    yield "opaque collection conversion", "from os import getpid as pid\nimport hashlib\n", "", [
        "return hashlib.sha256(bytes(frozenset([pid() % 128]))).hexdigest()"
    ], True
    yield "retain frozen shape through constructor", "", "", ["return hash(set(frozenset([1, 'x'])))"], True
    yield "retain set shape through constructor", "", "", ["return hash(frozenset({1, 'x'}))"], True
    yield "read process environment as value", "import os as host\nimport hashlib\n", "", [
        "return hashlib.sha256(host.environ['KEY'].encode()).hexdigest()"
    ], True
    yield "recorded environment expression", "import os as host\nimport hashlib\n", "", [
        "return hashlib.sha256(str(host.environ['KEY']).encode()).hexdigest()"
    ], True
    yield "ordinary import is clean", "import math\nimport hashlib\n", "", [
        "return hashlib.sha256(str(math).encode()).hexdigest()"
    ], False
    yield "conditional call in argument", "", "callback", ["return callback(hash({1, 'x'}))"], True
    yield "conditional call in receiver", "", "", ["return hash({1, 'x'}).bit_length()"], True
    yield "pure assignment retains mutable evidence", "", "", [
        "values = {1, 'x'}", "anchor = 1", "return hash(values)"
    ], True
    yield "annotated assignment without value", "", "", ["label: str", "return hash({1, 'x'})"], False
    yield "chained assignment adds uncertainty", "", "", ["left = right = 1", "return hash({1, 'x'})"], False
    yield "pattern assignment adds uncertainty", "", "", ["left, right = (1, 2)", "return hash({1, 'x'})"], False
    yield "comment before sink", "", "", ["# no effect", "return hash({1, 'x'})"], True
    yield "wildcard obscures earlier digest alias", entropy + "from fixture import *\n", "", [
        "return hashlib.sha256(entropy(8)).hexdigest()"
    ], False
    yield "decorated module shadow", "@identity\ndef hash(value): return value\n", "", [
        "return hash({1, 'x'})"
    ], False
    yield "qualified id is watched", "import builtins as built\nimport hashlib\n", "value", [
        "return hashlib.sha256(str(built.id(value)).encode()).hexdigest()"
    ], True
    yield "comment inside block", "", "", ["anchor = 1", "# ignore", "return hash({1, 'x'})"], True
    yield "bare builtin id", "import hashlib\n", "value", [
        "return hashlib.sha256(str(id(value)).encode()).hexdigest()"
    ], True
    yield "digest object without hexadecimal sink", entropy, "", ["return hashlib.sha256(entropy(8))"], False
    yield "negative process id converted to bytes", "from os import getpid as pid\nimport hashlib\n", "", [
        "return hashlib.sha256(str(-pid()).encode()).hexdigest()"
    ], True
    yield "clean binary composition", "import hashlib\n", "", [
        "return hashlib.sha256(b'prefix' + b'tail').hexdigest()"
    ], False
    yield "unknown keyword through unsupported shape", entropy, "", [
        "return hashlib.sha256({entropy(8): 1}).hexdigest()"
    ], False
    yield "binary digest is outside the conditional sink", entropy, "", [
        "return hashlib.sha256(entropy(8)).digest()"
    ], False
    yield "unwatched bare builtin is clean", "import hashlib\n", "", [
        "return hashlib.sha256(str(len).encode()).hexdigest()"
    ], False
    for name in ("argv", "path"):
        yield f"read sys.{name} as a string", "import sys as config\nimport hashlib\n", "", [
            f"return hashlib.sha256(config.{name}[0].encode()).hexdigest()"
        ], True
    for label, lines in (
        ("local import", ["import fixture as hash"]),
        ("local function", ["def hash(value): return value"]),
        ("local class", ["class hash: pass"]),
        ("local decorated function", ["@identity", "def hash(value): return value"]),
        ("local augmented assignment", ["hash += 1"]),
        ("local loop target", ["for hash in items:", "    pass"]),
        ("local assignment expression", ["(hash := 0)"]),
        ("local context alias", ["with resource as hash:", "    pass"]),
    ):
        yield label, "", "", ["return hash({1, 'x'})", *lines], False


def probe_hc008_python_provenance():
    failures = []
    for name, imports, params, body, expected in (*_CASES, *_additional_cases()):
        for decorator, verdict in (("@link()", expected), ("@link(boundary=True)", False)):
            source = f"from honest_type import link\n{imports}{decorator}\ndef inspect({params}):\n"
            source += "".join(f"    {line}\n" for line in body)
            ctx = build_context(source.encode(), "probe.py", {})
            found = [item for item in check_construction(ctx) if item["rule_id"] == "HC008"]
            if len(found) != int(verdict):
                failures.append(f"{name} {decorator}: expected {int(verdict)} warnings, got {found!r}")
    from honest_check.analysis import _hc008_python_conditional

    context = build_context(b"def quiet():\n    pass\n", "probe.py", {})
    if _hc008_python_conditional(context, context["root"].named_children[0], set()) is not False:
        failures.append("a link without a sink must return the declared False verdict")
    for params, expected in (("value", True), ("id, value", False)):
        source = f"import hashlib\ndef inspect({params}):\n    return hashlib.sha256(str(id(value)).encode()).hexdigest()\n"
        context = build_context(source.encode(), "probe.py", {})
        found = _hc008_python_conditional(context, context["root"].named_children[1], {"id"})
        if found is not expected:
            failures.append(f"conditional id with parameters {params}: expected {expected}, got {found}")
    return failures
