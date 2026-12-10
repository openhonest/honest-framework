"""The language-agnostic intermediate representation honest-design's reader produces.

Plain data (TypedDicts): the single value the validator, the diagram renderer, and honest-check's
conformance tier all read, so none of them touches the tree-sitter grammar. A `.hd` file folds to a
Document; a module file fills `modules`, a workspace file fills `rules` / `actors` / `flows`.

A type is a union of atoms (`Manifest | Fault` -> two atoms); an atom is a name with generic
arguments, each argument itself a type, so `dict<str, set<str>>` nests. The `column` on a function
is derived from its role, not authored.
"""

from typing import NotRequired, TypedDict


class Atom(TypedDict):
    name: str
    args: list  # list[Type]; a Type is list[Atom]


class Field(TypedDict):
    name: str
    type: list  # Type = list[Atom]


class Param(TypedDict):
    name: str
    type: list  # Type = list[Atom]


class SideEffect(TypedDict):
    direction: str  # "reads" | "writes" | "reads_writes"
    target: str
    # A side string may be qualified two ways that do not mean the same. A colon names a kind
    # (env:NAME, store:name), each with its own rules. A dot names a path inside the thing: which
    # door of another module this side enters. These two carry the dot's halves, and both are ""
    # when the target has no dot, never None: a field that answers "" in one place and None in
    # another makes every caller check twice.
    module: str
    door: str


class Function(TypedDict):
    name: str
    role: str  # "boundary_in" | "orchestrator" | "fn" | "boundary_out"
    params: list  # list[Param]
    ret: list  # Type = list[Atom]
    side_effects: list  # list[SideEffect]
    invokes: list  # list[str]
    raises: list  # list[str]
    column: int
    awaited: bool  # the caller must await the answer; False when the word is absent, which honest-check HC-R003 verifies against the code
    note: str  # the one comment the parser keeps; "" when the declaration has none


class Env(TypedDict):
    name: str
    type: list  # Type = list[Atom]; a union with Absent says the variable may be missing
    note: str  # the one comment the parser keeps; "" when the declaration has none


class Store(TypedDict):
    name: str
    fn: str  # the pure function whose answers it holds, keyed by that function's arguments
    why: str  # the measurement or reason it exists


class TypeDecl(TypedDict):
    name: str
    record: list  # list[Field]; empty when the type is an alias
    alias: list  # Type = list[Atom]; empty when the type is a record
    foreign: str  # the source a foreign type names (e.g. "tree-sitter"); "" when the type is the module's own
    note: str  # the one comment the parser keeps; "" when the declaration has none


class SetMember(TypedDict):
    value: str
    description: str  # "" when the member has none


class SetDecl(TypedDict):
    name: str
    members: list  # list[SetMember]
    note: str  # the one comment the parser keeps; "" when the declaration has none


class Vocabulary(TypedDict):
    name: str
    sets: list  # list[str]
    note: str  # the one comment the parser keeps; "" when the declaration has none


class DispatchEntry(TypedDict):
    key: str
    handler: str
    projection: str  # the slice of the input the handler is fed; "" when none is declared


class SurfaceMember(TypedDict):
    id: str       # the id the rendered element must carry
    element: str  # the element it lives in: header, main, footer, div


class Surfaces(TypedDict):
    name: str
    members: list  # list[SurfaceMember], in the document order the page requires


class Dispatch(TypedDict):
    name: str
    entries: list  # list[DispatchEntry]
    note: str  # the one comment the parser keeps; "" when the declaration has none


class Example(TypedDict):
    name: str
    chain: str
    text: str


class Chain(TypedDict):
    name: str
    links: list  # list[str]
    note: str  # the one comment the parser keeps; "" when the declaration has none


class Exposed(TypedDict):
    kind: str   # "machine" | "schema" | "component" | "provider" | "gate"
    name: str   # the name the module exposes the value under; the runner resolves it to the live value
    note: str  # the one comment the parser keeps; "" when the declaration has none


class Route(TypedDict):
    method: str
    path: str
    target: str
    label: str


class Entry(TypedDict):
    callsite: str
    target: str


class HtmlAttr(TypedDict):
    attr: str
    description: str


class OrderedPathStep(TypedDict):
    function: str
    whole: bool
    bindings: list[str]
    parameter: str
    field: str


class OrderedPath(TypedDict):
    name: str
    steps: list[OrderedPathStep]


class Module(TypedDict):
    name: str
    layer: str
    version: str  # the version the architect gives this declaration; "" when it declares none
    note: str  # one line saying what the module is for; "" when the module declares none
    envs: list  # list[Env]
    stores: list  # list[Store]
    inputs: list  # list[SetMember]: every side of the world the module reads
    outputs: list  # list[SetMember]: every side of the world the module writes
    surface_declared: bool  # an inputs or outputs block is present, even empty; silence is an open surface
    types: list
    sets: list
    vocabularies: list
    dispatches: list
    surfaces: list  # list[Surfaces]
    examples: list
    functions: list
    chains: list
    exposes: list  # list[Exposed]: the values the module presents to the honest-test runner for checking
    routes: list
    entries: list
    html_attrs: list
    ordered_paths: NotRequired[list[OrderedPath]]


class Rule(TypedDict):
    id: str
    module: str  # "" for a global rule
    statement: str


class Actor(TypedDict):
    name: str


class Flow(TypedDict):
    name: str
    group: str
    steps: list  # list[str]


class Document(TypedDict):
    modules: list  # list[Module]
    rules: list  # list[Rule]
    actors: list  # list[Actor]
    flows: list  # list[Flow]


# --- the rendered 4-column diagram ---------------------------------------------


class Node(TypedDict):
    name: str
    role: str
    effects: list  # list[str]; a boundary's side_effect targets, empty otherwise


class Column(TypedDict):
    index: int  # 1..4
    title: str
    nodes: list  # list[Node], in declared order


class Edge(TypedDict):
    chain: str
    src: str
    dst: str


class Diagram(TypedDict):
    module: str
    columns: list  # list[Column], the four columns left to right
    edges: list  # list[Edge], each adjacent link pair of every chain
