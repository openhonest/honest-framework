Feature: honest-design — reading, checking, drawing and tracing .hd itself
  One or more scenarios per function. Four doors face the world: read_hd folds source into the IR, validate
  checks a module, render draws it, reach traces what each door touches. One reader asks honest-parse
  for the tree. Four orchestrators carry the four paths. The rest is the pure core: the fold, the
  checks and their shared helpers, the renderer, the reach walk, and the Result constructors.

  # --- the four doors and the one reader ------------------------------------

  Scenario: read_hd reads .hd source text into a Document
    Given .hd source text from another module
    When read_hd receives it
    Then it returns a Document holding the modules, rules, actors and flows the source declares
    But a source that is not text is refused by name, and a malformed source comes back as a fault naming the line and column

  Scenario: validate checks one module's IR and returns the faults
    Given one module's IR
    When validate runs every check over it
    Then it returns the list of faults, empty when the module is sound
    But a document handed where a single module belongs is refused by name

  Scenario: render draws one module's IR as the four-column diagram
    Given one module's IR
    When render lays it out
    Then it returns a Diagram of four columns and the chain edges between them

  Scenario: reach reports what each door's path touches
    Given one module's IR and the declarations of the modules it reaches
    When reach walks each door's path
    Then it returns, per door, the world it reads directly, the world it reaches past a seam, and the seams it could not follow

  Scenario: parse asks honest-parse for the hd syntax tree
    Given .hd source as bytes
    When parse hands it to honest-parse
    Then it returns the syntax tree, located fault and all
    But this is the one place honest-parse is touched

  # --- the four orchestrators -----------------------------------------------

  Scenario: read_declaration folds the parsed tree's top level into a Document
    Given .hd source text
    When read_declaration asks for the tree and folds its top level
    Then it returns a Document, assembling each top-level declaration through its own reader
    But a non-text source and a malformed source each come back as a fault

  Scenario: check_module runs every check over one module and gathers the faults
    Given one module's IR
    When check_module runs each check in turn
    Then it returns every fault the checks found, in one list

  Scenario: draw_module builds the four columns and the chain edges
    Given one module's IR
    When draw_module places each function in its column and reads the chains
    Then it returns the four columns and the edges between chain links

  Scenario: trace_reach walks each door's path and reports what it touches
    Given one module's IR and the declarations it reaches
    When trace_reach walks from each door
    Then it returns the reach report for every door

  # --- the read fold --------------------------------------------------------

  Scenario: _document assembles the four top-level lists into a Document
    Given the folded modules, rules, actors and flows
    When _document gathers them
    Then it returns a Document carrying all four lists

  Scenario: _read_module folds one module node into a Module
    Given a module node and the source
    When _read_module reads each body declaration through its own reader
    Then it returns a Module carrying its layer, envs, stores, surface, types, functions, chains and the rest

  # hd: python/honest-design/honest-design.hd::_read_module
  # spec: 5 (as cited by the declaration)
  Scenario: _read_module preserves the authored version
    Given node: Node for a module declaring version "internal preview 7" and source: bytes for that exact declaration
    When _read_module is called
    Then it returns a Module whose version is "internal preview 7"

  # hd: python/honest-design/honest-design.hd::_read_module
  # spec: 5 (as cited by the declaration)
  Scenario: _read_module returns an empty version when omitted
    Given node: Node for a module without a version declaration and source: bytes for that exact declaration
    When _read_module is called
    Then it returns a Module whose version is the empty string

  Scenario: _read_rule folds one rule node into a Rule
    Given a rule node and the source
    When _read_rule reads it
    Then it returns a Rule carrying the id, the module it names, and the statement

  Scenario: _read_actor folds one actor node into an Actor
    Given an actor node and the source
    When _read_actor reads it
    Then it returns an Actor carrying the name

  Scenario: _read_flow folds one flow node into a Flow
    Given a flow node and the source
    When _read_flow reads it
    Then it returns a Flow carrying the name, the group, and the steps in order

  # hd: python/honest-design/honest-design.hd::_read_version
  Scenario: _read_version preserves the architect's free-text version
    Given node: Node for a version clause and source: bytes for its declaration
    When _read_version is called
    Then it returns the declared version text without the enclosing quotes

  Scenario: _read_layer reads a module's layer name
    Given a layer node and the source
    When _read_layer reads it
    Then it returns the layer name as declared

  Scenario: _read_env folds one env node into an Env
    Given an env node and the source
    When _read_env reads the name and its type
    Then it returns an Env carrying the variable name, its type, and any note

  Scenario: _read_store folds one store node into a Store
    Given a store node and the source
    When _read_store reads it
    Then it returns a Store carrying the pure function whose answers it holds and why it exists

  Scenario: _read_surface folds an inputs or outputs block into its members
    Given an inputs or outputs node and the source
    When _read_surface reads each member
    Then it returns the list of set members, each a side of the world with its description

  Scenario: _read_surfaces folds a surfaces node into a Surfaces
    Given a surfaces node and the source
    When _read_surfaces reads each member
    Then it returns a Surfaces carrying its members in the declared order

  Scenario: _read_surface_member folds one surface member into its id and element
    Given a surface member node and the source
    When _read_surface_member reads it
    Then it returns the id a rendered element must carry and the element it lives in

  Scenario: _read_type_decl folds one type node into a TypeDecl
    Given a type node and the source
    When _read_type_decl reads a record, an alias, or a foreign type
    Then it returns a TypeDecl carrying the fields, the aliased type, or the foreign source, and any note

  # hd: python/honest-design/honest-design.hd::_read_name_and_type
  Scenario: _read_name_and_type folds a record field into a Field
    Given node: Node for one record field and source: bytes for its declaration
    When _read_name_and_type is called
    Then it returns the declared field name and the complete type union with nested generic arguments

  Scenario: _read_type reads a type expression into a list of atoms
    Given a type node and the source
    When _read_type reads the union
    Then it returns the list of atoms the type mentions

  Scenario: _read_atom reads one atom, its name and generic arguments
    Given an atom node and the source
    When _read_atom reads the name and each argument
    Then it returns an Atom carrying the name and its argument types

  Scenario: _read_set folds one set node into a SetDecl
    Given a set node and the source
    When _read_set reads each member
    Then it returns a SetDecl carrying the members and any note

  Scenario: _read_member folds one set member into its value and description
    Given a set member node and the source
    When _read_member reads it
    Then it returns the value and its description, the description empty when none is written

  Scenario: _read_vocab folds one vocabulary node into a Vocabulary
    Given a vocabulary node and the source
    When _read_vocab reads the sets it names
    Then it returns a Vocabulary carrying those set names and any note

  Scenario: _read_dispatch folds one dispatch node into a Dispatch
    Given a dispatch node and the source
    When _read_dispatch reads each entry
    Then it returns a Dispatch carrying its entries and any note

  Scenario: _read_dispatch_entry folds one dispatch entry into key, handler and projection
    Given a dispatch entry node and the source
    When _read_dispatch_entry reads it
    Then it returns the key, the handler, and the slice of the input the handler is fed when one is declared

  Scenario: _read_example folds one example node into an Example
    Given an example node and the source
    When _read_example reads it
    Then it returns an Example carrying the name, the chain it names, and the text

  Scenario: _read_function folds one function node into a Function
    Given a function node and the source
    When _read_function reads the role, parameters, return, side effects, invokes, raises and awaited word
    Then it returns a Function carrying all of them and the column its role derives

  # hd: python/honest-design/honest-design.hd::_read_function
  # spec: 4 and 6 (as cited by the declaration)
  Scenario: _read_function preserves the legacy edge role in column 1
    Given node: Node for a function declared with the legacy edge role and source: bytes for that exact declaration
    When _read_function is called
    Then it returns a Function whose role is "edge" and whose column is 1

  # hd: python/honest-design/honest-design.hd::_read_name_and_type
  Scenario: _read_name_and_type folds a function parameter into a Param
    Given node: Node for one parameter and source: bytes for its declaration
    When _read_name_and_type is called
    Then it returns the declared parameter name and the complete type union in the supplied order

  # hd: python/honest-design/honest-design.hd::_read_pure_call
  Scenario: _read_pure_call returns the target without enclosing quotes
    Given node: Node for a pure_call annotation with the target "utils.answer" and source: bytes for that exact annotation
    When _read_pure_call is called
    Then it returns the text utils.answer without the enclosing quotes

  # hd: python/honest-design/honest-design.hd::_read_function
  Scenario: _read_function preserves repeated pure calls in source order
    Given node: Node for a function with pure_call annotations "utils.answer", "utils.other" and "utils.answer" in that order and source: bytes for that exact declaration
    When _read_function is called
    Then its pure_calls field is ["utils.answer", "utils.other", "utils.answer"] and the annotations add no side effects

  # hd: python/honest-design/honest-design.hd::_read_function
  Scenario: _read_function omits pure_calls when no annotation is present
    Given node: Node for a function without a pure_call annotation and source: bytes for that exact declaration
    When _read_function is called
    Then the function record has no pure_calls key

  Scenario: _read_side_effect folds one side effect, splitting a dotted target
    Given a side effect node and the source
    When _read_side_effect reads the direction and target
    Then it returns a SideEffect, a colon naming a kind and a dot splitting the target into the module and the door it enters

  Scenario: _read_chain folds one chain node into a Chain
    Given a chain node and the source
    When _read_chain reads its links
    Then it returns a Chain carrying the links in order and any note

  Scenario: _read_expose folds one expose node into an Exposed
    Given an expose node and the source
    When _read_expose reads its kind and name
    Then it returns an Exposed carrying the kind, the name and any note

  Scenario: _read_route folds one route node into a Route
    Given a route node and the source
    When _read_route reads it
    Then it returns a Route carrying the method, path, target and label

  Scenario: _read_entry folds one entry node into an Entry
    Given an entry node and the source
    When _read_entry reads it
    Then it returns an Entry carrying the callsite and the target it starts

  Scenario: _read_html_attr folds one html_attr node into an HtmlAttr
    Given an html_attr node and the source
    When _read_html_attr reads it
    Then it returns an HtmlAttr carrying the attribute and its description

  Scenario: _note reads the one kept comment on a node
    Given a node and the source
    When _note looks for a note
    Then it returns the note text, or an empty string when the node has none

  # --- the checks -----------------------------------------------------------

  Scenario: _bad_surfaces faults an empty surfaces block or a repeated id
    Given a module's surfaces blocks
    When _bad_surfaces reads them
    Then it faults a block that declares no member and a block whose ids are not unique

  Scenario: _unknown_links faults a chain link naming an undeclared function
    Given a module's chains
    When _unknown_links checks each link against the declared functions
    Then it faults a link that names a function the module does not declare

  Scenario: _unknown_targets faults a route or entry naming an undeclared function
    Given a module's routes and entries
    When _unknown_targets checks each target against the declared functions
    Then it faults a target the module does not declare

  Scenario: _unknown_envs faults an environment read naming an undeclared variable
    Given a module's functions and env declarations
    When _unknown_envs checks each environment read
    Then it faults a read that names no declared env

  # hd: python/honest-design/honest-design.hd::_unknown_side_kind
  Scenario: _unknown_side_kind reports unknown world-side kinds
    Given module: Module containing known world sides, a cross-module seam, a store target and an unknown world-side kind
    When _unknown_side_kind is called
    Then it returns an unknown_side_kind fault for the unknown kind naming its function, target and kind
    And it returns an empty list when the module contains only the known kinds, seams and stores

  Scenario: _unknown_layer faults a layer that is not one of the known set
    Given a module's layer
    When _unknown_layer checks it
    Then it faults a layer that is a word somebody coined rather than one of the known layers

  Scenario: _duplicate_names faults two declarations of one kind sharing a name
    Given a module's declarations
    When _duplicate_names checks each kind for repeats
    Then it faults two functions, types, sets, chains, vocabularies, envs or stores that share one name

  Scenario: _impure_pure_functions faults a pure fn that declares a side effect
    Given a module's functions
    When _impure_pure_functions checks each plain fn
    Then it faults a pure fn that declares any side effect, because only a boundary may

  # hd: python/honest-design/honest-design.hd::_impure_pure_functions
  # spec: honest-design §§2, 3.2 and 6 (as cited by the declaration)
  Scenario: _impure_pure_functions faults a legacy edge that declares a side effect
    Given module: Module has a function with the legacy edge role and a declared side effect
    When _impure_pure_functions is called
    Then it returns a impure_pure_function diagnostic

  Scenario: _held_not_read faults a pure fn that names a handle in its signature
    Given a module's functions and the names that mean a handle
    When _held_not_read checks each pure fn's signature
    Then it faults a pure fn that names a handle, because a handle is held and passed to a boundary, never read

  # hd: python/honest-design/honest-design.hd::_held_not_read
  # spec: honest-design §§3.2 and 6 (as cited by the declaration)
  Scenario: _held_not_read faults a legacy edge that names handle directly
    Given module: Module has a function with the legacy edge role and a signature naming handle
    When _held_not_read is called
    Then it returns a handle_read diagnostic

  # hd: python/honest-design/honest-design.hd::_held_not_read
  # spec: honest-design §§3.2 and 6 (as cited by the declaration)
  Scenario: _held_not_read faults a legacy edge that names an alias leading to handle
    Given module: Module has a function with the legacy edge role and a signature naming an alias that resolves to handle
    When _held_not_read is called
    Then it returns a handle_read diagnostic

  Scenario: _fault_swallowed faults a caller that cannot return the fault its callee can
    Given a module's call graph and the functions whose return says they can fault
    When _fault_swallowed follows the faults up through the returns
    Then it faults a caller that invokes a faulting callee yet cannot return a fault, unless it is a boundary that raises

  Scenario: _fault_shape faults a Fault declared without fields to explain it
    Given a module that can fault
    When _fault_shape reads the Fault type
    Then it faults a Fault declared as a bare name or with fewer than two fields to say what went wrong and what to do instead

  # hd: python/honest-design/honest-design.hd::_reserved_field
  # spec: honest-type §2 Reserved Fields and honest-design §6 (as cited by the declaration)
  Scenario: _reserved_field faults a record other than Fault that declares is_err
    Given module: Module declares a record other than Fault with an is_err field
    When _reserved_field is called
    Then it returns a reserved_field diagnostic for that declaration
    And the diagnostic explains that is_err belongs to Fault and tells the author to remove or rename the field to keep success and fault distinguishable

  # hd: python/honest-design/honest-design.hd::_reserved_field
  # spec: honest-type §2 Reserved Fields and honest-design §6 (as cited by the declaration)
  Scenario: _reserved_field accepts records without is_err
    Given module: Module declares records without an is_err field
    When _reserved_field is called
    Then it returns an empty list

  # hd: python/honest-design/honest-design.hd::_reserved_field
  # spec: honest-type §2 Reserved Fields and honest-design §6 (as cited by the declaration)
  Scenario: _reserved_field accepts is_err on the Fault record
    Given module: Module declares an is_err field only on the Fault record
    When _reserved_field is called
    Then it returns an empty list

  # hd: python/honest-design/honest-design.hd::_reserved_field
  # spec: honest-type §2 Reserved Fields and honest-design §6 (as cited by the declaration)
  Scenario: _reserved_field ignores the vocabulary member named is_err
    Given module: Module declares is_err as a vocabulary member and no record declares an is_err field
    When _reserved_field is called
    Then it returns an empty list

  # hd: python/honest-design/honest-design.hd::_edge_role_withdrawn
  # spec: honest-design §§4, 6 and 9.3 (as cited by the declaration)
  Scenario: _edge_role_withdrawn faults a function declared an edge
    Given module: Module has a function named find with the legacy edge role preserved in the read IR
    When _edge_role_withdrawn is called
    Then it returns an edge_role_withdrawn diagnostic with category server and detail.function equal to "find"
    And the diagnostic explains that edge is withdrawn and directs the author to give the function a supported home according to its callers, or remove it if nothing reaches it
    And the diagnostic explains that a function no path reaches receives no input and has no defined finite testability

  # hd: python/honest-design/honest-design.hd::_edge_role_withdrawn
  # spec: honest-design §§4, 6 and 9.3 (as cited by the declaration)
  Scenario: _edge_role_withdrawn accepts reader and boundary_in in column 1
    Given module: Module has a reader and a boundary_in in column 1 and no edge role
    When _edge_role_withdrawn is called
    Then it returns an empty list

  # hd: python/honest-design/honest-design.hd::_edge_role_withdrawn
  # spec: honest-design §§4, 6 and 9.3 (as cited by the declaration)
  Scenario: _edge_role_withdrawn accepts the other supported roles
    Given module: Module has an orchestrator, a plain fn and a boundary_out and no edge role
    When _edge_role_withdrawn is called
    Then it returns an empty list

  Scenario: _unawaited_caller faults a caller of an awaited function that is not awaited
    Given a module's awaited functions and its call graph
    When _unawaited_caller follows the awaited word up through the returns
    Then it faults a caller whose callee is awaited but which is not itself awaited

  Scenario: _column_direction refuses calls that cross forbidden columns
    Given direct invocations, invoked dispatches, and ordered chain steps
    When _column_direction checks the declared functions
    Then it faults a pure function invoking an orchestrator or boundary and an output boundary invoking a reader, input boundary, orchestrator, or chain
    And consecutive ordered chain steps do not count as invocations

  Scenario: _door_called faults a function that invokes an input boundary
    Given a module's functions
    When _door_called checks each one's invokes and chain
    Then it faults a function that calls a boundary_in, because the world calls a door and nothing inside the module does

  Scenario: _reader_calls faults a reader that invokes anything
    Given a module's readers
    When _reader_calls checks each one
    Then it faults a reader that invokes a function or heads a chain, because a reader answers the program and asks nothing of it

  Scenario: _store_of_impure faults a store of anything but a plain pure function
    Given a module's stores
    When _store_of_impure checks what each store holds
    Then it faults a store whose named function is not a plain pure fn

  Scenario: _unknown_stores faults a side effect naming an undeclared store
    Given a module's functions and store declarations
    When _unknown_stores checks each store read
    Then it faults a side effect that names no declared store

  Scenario: _store_not_orchestrator faults a boundary that reaches a store
    Given a module's functions
    When _store_not_orchestrator checks who reaches each store
    Then it faults any reader or boundary that reaches a store, because only an orchestrator keeps what each step returned

  Scenario: _surface_undeclared faults a module with boundaries and no surface list
    Given a module that declares boundaries
    When _surface_undeclared checks for an inputs or outputs block
    Then it faults an open surface, one fault for a module that lists neither

  Scenario: _surface_unknown faults a side a boundary touches that the surface omits
    Given a module's boundaries and its surface lists
    When _surface_unknown checks each side read against inputs and each side written against outputs
    Then it faults a side a boundary touches that its surface list does not name

  Scenario: _surface_unused faults a listed side no boundary touches
    Given a module's surface lists and its boundaries
    When _surface_unused checks each listed side
    Then it faults a listed side that no boundary reads or writes, a stale declaration

  Scenario: _boundary_without_surface faults a boundary that touches no side of the world
    Given a module's boundaries
    When _boundary_without_surface checks each one's side effects and entries
    Then it faults a boundary that reads or writes nothing and that no entry or route names

  Scenario: _door_takes_readable faults a door that takes what the module can read for itself
    Given a module's input boundaries
    When _door_takes_readable checks each door's parameters
    Then it faults a door whose parameter type is something a reader of the module already pulls

  Scenario: _bad_projections faults a dispatch projection that names no real field
    Given a module's dispatch tables and the functions that invoke them
    When _bad_projections checks each entry's from against the caller's input and handler
    Then it faults a projection that names no real field of the caller's input, or a handler that does not take it

  # --- the shared check helpers ---------------------------------------------

  Scenario: _declared_functions gathers the names of every declared function
    Given a module
    When _declared_functions reads its functions
    Then it returns the set of their names

  Scenario: _env_reads gathers every function and the env variable it reads
    Given a module
    When _env_reads reads the side effects
    Then it returns every pair of a function and the environment variable it names

  Scenario: _type_names gathers every type name an expression mentions at any depth
    Given a type expression
    When _type_names walks it
    Then it returns every name it mentions, counting both halves of a nested type

  Scenario: _reaches_handle answers whether a name resolves to the handle within budget
    Given a name, the module's type aliases, and a budget of steps
    When _reaches_handle follows the aliases
    Then it answers whether the name is the handle or an alias that leads to it, and a cycle ends when the budget does

  Scenario: _handles gathers the names that mean a handle
    Given a module's type aliases
    When _handles resolves each
    Then it returns the handle scalar and every alias that leads to it

  Scenario: _can_fault gathers the functions whose return says they can fail
    Given a module's functions
    When _can_fault reads each return type
    Then it returns the names of the functions whose return names Fault

  Scenario: _callees gathers every caller and callee whose answer returns to the caller
    Given a module's invokes, dispatch tables and chains
    When _callees reads them
    Then it returns each pair once, a dispatch caller inheriting every handler

  Scenario: _store_reads gathers every function and the store it names
    Given a module
    When _store_reads reads the side effects
    Then it returns every pair of a function and the store it names

  Scenario: _world_targets gathers the world sides a function touches in given directions
    Given a function and a set of directions
    When _world_targets reads its side effects
    Then it returns the world sides it touches in those directions, leaving its own env and store aside

  Scenario: _boundaries gathers a module's boundary functions
    Given a module
    When _boundaries reads its functions
    Then it returns the input and output boundaries

  Scenario: _callers_of gathers the functions that invoke a dispatch table
    Given a module and a dispatch table's name
    When _callers_of reads the invokes
    Then it returns the functions that invoke that table, whose input the table projects from

  Scenario: _record_fields gathers every declared record's fields by type name
    Given a module
    When _record_fields reads its types
    Then it returns each record type's fields, keyed by the type name

  # --- the renderer ---------------------------------------------------------

  Scenario: _node builds a diagram node from a function
    Given a function
    When _node reads its name, role and side-effect targets
    Then it returns a diagram node carrying them

  Scenario: _column builds one column of the diagram
    Given a module and a column index
    When _column gathers the functions whose role sits in that column
    Then it returns the column with its title and nodes

  Scenario: _edges builds the chain edges of the diagram
    Given a module's chains
    When _edges reads each adjacent link pair
    Then it returns one edge per pair, naming the chain, the source and the destination

  # --- reach ----------------------------------------------------------------

  Scenario: _world gathers the sides of the world a function touches directly
    Given a function and the declarations it may reach
    When _world reads its side effects
    Then it returns the world sides it touches directly, leaving out a seam, its own env or store, and the direction a call arrived from

  Scenario: _seams gathers the sides of a function that enter another module
    Given a function and the declarations it may reach
    When _seams reads its side effects
    Then it returns each seam as a module and a door, the door empty when the side names a module alone

  Scenario: _onward gathers who each function hands on to
    Given a module
    When _onward reads the invokes and the chains
    Then it returns, per function, the functions it invokes and the next link of any chain it is on

  Scenario: _walk follows one path from a start and answers what it touches
    Given a module, a starting function, the declarations it may reach, and the paths already seen
    When _walk follows the path, through its seams into other modules
    Then it answers the world touched directly, the world reached past a seam, and the seams it could not follow, once per path already seen

  # --- the Result constructors ----------------------------------------------

  Scenario: ok wraps a value in a successful Result
    Given a value the reader produced
    When ok wraps it
    Then it returns a Result carrying that value under "ok"

  Scenario: err wraps a fault in a failed Result
    Given a fault produced during reading
    When err wraps it
    Then it returns a Result carrying that fault under "err"

  Scenario: fault constructs a fault record as data
    Given a code, a message, a category, and detail
    When fault assembles them
    Then it returns a fault record carrying those four fields, never raised


  # --- reader helpers (restored as they stood at HEAD) ----------------------

  Scenario: _field returns a node's child by field name
    Given a parse node and a field name
    When _field looks it up
    Then it returns that named child node, or nothing

  Scenario: _text returns a node's source text
    Given a parse node and the source
    When _text reads it
    Then it returns the source slice the node spans

  Scenario: _field_text returns the text of a node's named field
    Given a parse node, a field name, and the source
    When _field_text reads the field
    Then it returns the source text of that field

  Scenario: _children returns a node's children of a given type
    Given a parse node and a node type
    When _children filters
    Then it returns the children of exactly that type, in order

  Scenario: _unquote strips a string token's surrounding quotes
    Given a quoted string token
    When _unquote strips it
    Then it returns the text without the surrounding quotes

  # --- checks the .hd declares ----------------------------------------------

  Scenario: _missing_note faults every function that has no note
    Given one module's IR
    When _missing_note reads each function's note
    Then it returns a missing_note fault for each function with no note, the domain description written once at authoring time

  Scenario: _door_orchestrator faults a door that does not hand to exactly one orchestrator
    Given one module's IR
    When _door_orchestrator follows each door's calls
    Then it returns a door_orchestrator fault for a door that reaches no orchestrator or more than one

  # hd: python/honest-design/honest-design-side-policy.hd::couples_on
  Scenario: couples_on says whether a world-side target couples two modules
    Given a world-side target
    When couples_on reads it
    Then a named kind couples and returns True
    But a bare kind, or the reserved name given, returns False

  # hd: python/honest-design/honest-design-result.hd::fault
  Scenario: fault tags the record it builds as a fault
    Given code, message and category are text and detail is a record
    When fault is called
    Then it returns exactly those four fields and is_err set to true

  # hd: python/honest-design/honest-design.hd::read_hd
  Scenario: read_hd keeps the err envelope around a tagged fault
    Given source is malformed .hd text or is not text
    When read_hd is called
    Then the result has the single key err and the record under err carries is_err set to true
    And a valid source still returns the single key ok

  # hd: python/honest-design/honest-design.hd::validate
  Scenario: validate returns tagged bare faults
    Given a module with a fault in it, or a document where a module belongs
    When validate is called
    Then it returns a list of bare records, each carrying is_err set to true and none wrapped in err
    And a sound module still returns an empty list

  # hd: python/honest-design/honest-design-result.hd::fault
  Scenario: fault builds the record with an empty results list
    Given a code, a message, a category and a detail
    When fault is called
    Then the record has exactly is_err, code, message, category, results and detail
    And results is an empty list

  Scenario: _read_ordered_step handles a step with fills and a projection
    Given a step with fills and a projection
    When the step folds into IR
    Then it retains its function, field bindings and parameter projection

  Scenario: _read_ordered_path handles an ordered path with multiple steps
    Given an ordered path with multiple steps
    When the path folds into IR
    Then the steps remain in written order

  Scenario: _named_records handles a type naming a local record and a primitive
    Given a type naming a local record and a primitive
    When its local record names are selected
    Then only the record name is selected

  Scenario: _required_fields handles fields using any, NOTHING and Absent arms
    Given fields using any, NOTHING and Absent arms
    When the required field names are selected
    Then the name using any is required and the absence arms permit omission

  Scenario: _requirements handles a consumer projecting one of two record parameters
    Given a consumer projecting one of two record parameters
    When its field requirements are derived
    Then the projection only narrows the named parameter

  Scenario: _valid_projection handles a step projects a nonexistent field
    Given a step projects a nonexistent field
    When the projection is checked
    Then the projection is rejected

  Scenario: _step_problem handles a step binds a field the return type does not have
    Given a step binds a field the return type does not have
    When the step is checked
    Then the step is rejected and supplies no evidence

  Scenario: _missing handles a consumer requires a field without a preceding binding
    Given a consumer requires a field without a preceding binding
    When the consumer step is checked
    Then a Fault identifies the consumer, record, field and path

  Scenario: _establish handles partial, whole and boundary producers on distinct paths
    Given partial, whole and boundary producers on distinct paths
    When each producer step runs
    Then the partial step establishes only its explicit fields and the others establish the whole record

  Scenario: ordered_path_faults handles alternative paths reach the same consumer
    Given alternative paths reach the same consumer
    When the module is validated
    Then a binding on one path cannot supply a missing field on another path

  Scenario: _return_record identifies an unambiguous successful record
    Given a producer returning a local record or Fault
    When the binding is determined on a continuing path
    Then the local record is established
    But a producer with multiple successful alternatives supplies no record proof

  # hd: python/honest-design/honest-design.hd::extract_type_names
  Scenario: extract_type_names returns every atom name in one parsed Type, including absence atoms and nested atoms
    Given each row of this table is one parsed Type, an Atom with a name and args, where each arg is a Type
      | type_value                  | atom_name | arg_types                 |
      | None                        | None      | none                      |
      | nothing                     | nothing   | none                      |
      | Nothing                     | Nothing   | none                      |
      | NONE                        | NONE      | none                      |
      | absent                      | absent    | none                      |
      | Optional                    | Optional  | none                      |
      | NOTHING                     | NOTHING   | none                      |
      | Absent                      | Absent    | none                      |
      | list<Optional>              | list      | Optional                  |
      | dict<str, list<Optional>>   | dict      | str, list<Optional>       |
    When extract_type_names is called on each type_value
    Then the names returned for each type_value are exactly these, in the order the walk meets them
      | type_value                  | names_returned              |
      | None                        | None                        |
      | nothing                     | nothing                     |
      | Nothing                     | Nothing                     |
      | NONE                        | NONE                        |
      | absent                      | absent                      |
      | Optional                    | Optional                    |
      | NOTHING                     | NOTHING                     |
      | Absent                      | Absent                      |
      | list<Optional>              | list, Optional              |
      | dict<str, list<Optional>>   | dict, str, list, Optional   |
    And the case of every name is returned exactly as stored
    And NOTHING and Absent are returned like any other name

  # hd: python/honest-design/honest-design.hd::resolve_name
  Scenario: resolve_name resolves one reference against its own scope and reports ambiguity, absence and unknown names
    Given these scopes, where every list is written in brackets
      | declaration_id | module  | workspace_complete | local_names | builtin_names | foreign_declared_names | sibling_owners                       |
      | d-001          | billing | true               | [Invoice]   | [str, int]    | [Money]                | [d-002: [Ledger]]                    |
      | d-010          | app     | true               | []          | [str]         | []                     | [d-004: [Tag], d-005: [Tag]]         |
      | d-011          | app     | true               | []          | [str]         | []                     | [d-004: [Tag]]                       |
      | d-020          | billing | true               | [Invoice]   | [str]         | []                     | [d-002: [Invoice], d-003: [Invoice]] |
      | d-030          | billing | true               | []          | [str]         | []                     | [d-002: [Ledger], d-003: [Ledger]]   |
      | d-040          | billing | false              | []          | [str]         | []                     | []                                   |
    And d-004 and d-005 both declare a module named shared and carry different declaration IDs
    And these references, each made by the declaration whose scope is named in referrer_id
      | case              | name     | referrer | referrer_id | site            |
      | local             | Invoice  | billing  | d-001       | fn pay, return  |
      | foreign           | Money    | billing  | d-001       | fn pay, param   |
      | builtin           | str      | billing  | d-001       | fn pay, param   |
      | absence NOTHING   | NOTHING  | billing  | d-001       | fn pay, param   |
      | absence Absent    | Absent   | billing  | d-001       | fn pay, return  |
      | one sibling owner | Ledger   | billing  | d-001       | fn post, param  |
      | same module name  | Tag      | app      | d-010       | fn tag, param   |
      | one of two owners | Tag      | app      | d-011       | fn tag, param   |
      | local beats owners| Invoice  | billing  | d-020       | fn pay, return  |
      | two owners        | Ledger   | billing  | d-030       | fn post, param  |
      | unknown None      | None     | billing  | d-001       | fn a, param     |
      | unknown nothing   | nothing  | billing  | d-001       | fn b, param     |
      | unknown Nothing   | Nothing  | billing  | d-001       | fn c, param     |
      | unknown NONE      | NONE     | billing  | d-001       | fn d, param     |
      | unknown absent    | absent   | billing  | d-001       | fn e, param     |
      | unknown Optional  | Optional | billing  | d-001       | fn f, param     |
      | partial unknown   | Ghost    | billing  | d-040       | fn g, param     |
      | partial absence   | NOTHING  | billing  | d-040       | fn g, return    |
    When resolve_name is called once for each case with the scope whose declaration_id equals that case's referrer_id
    Then each case returns this result
      | case              | result_kind        | sources     | candidate_owners | reason           |
      | local             | Resolved           | not asserted| none             | none             |
      | foreign           | Resolved           | not asserted| none             | none             |
      | builtin           | Resolved           | not asserted| none             | none             |
      | absence NOTHING   | Resolved           | [absence]   | none             | none             |
      | absence Absent    | Resolved           | [absence]   | none             | none             |
      | one sibling owner | Resolved           | [d-002]     | none             | none             |
      | same module name  | UnresolvedEvidence | none        | [d-004, d-005]   | ambiguous_owner  |
      | one of two owners | Resolved           | [d-004]     | none             | none             |
      | local beats owners| Resolved           | not asserted| none             | none             |
      | two owners        | UnresolvedEvidence | none        | [d-002, d-003]   | ambiguous_owner  |
      | unknown None      | UnknownType        | none        | none             | none             |
      | unknown nothing   | UnknownType        | none        | none             | none             |
      | unknown Nothing   | UnknownType        | none        | none             | none             |
      | unknown NONE      | UnknownType        | none        | none             | none             |
      | unknown absent    | UnknownType        | none        | none             | none             |
      | unknown Optional  | UnknownType        | none        | none             | none             |
      | partial unknown   | UnresolvedEvidence | none        | none             | partial_workspace|
      | partial absence   | Resolved           | [absence]   | none             | none             |
    And every UnknownType carries the name, referrer, referrer_id and site of its reference
    And no owner is chosen for the two ambiguous cases, whatever order the owners are listed in
    And the result for each case is the same when the sibling_owners entries are reordered
    And for a name in local_names with scope.workspace_complete true, the result is Resolved and the source label is exactly "local"
    And for a name in foreign_declared_names and not in local_names, the result is Resolved and the source label is exactly "foreign"
    And for a name in builtin_names and not in local_names, the result is Resolved and the source label is exactly "builtin"
    And for a name in local_names and in exactly one sibling_owners entry, the sources list holds 2 entries
    And those 2 entries are the label "local" and that owner's declaration_id
    And for a name in local_names and in two sibling_owners entries, the result is Resolved
    And the sources list holds 3 entries
    And those 3 entries are the label "local", the first owner's declaration_id and the second owner's declaration_id
    And reversing the order of the two sibling_owners entries gives the same 3 sources and the same result
    And for a name in no local_names and in exactly one sibling_owners entry with scope.workspace_complete true, the result is Resolved with that owner's declaration_id as its source
    And for a name not in local_names and in exactly one sibling_owners entry with scope.workspace_complete false, the result is Resolved with that owner's declaration_id as its source
    And for a name not in local_names and in two sibling_owners entries with scope.workspace_complete false, the result is UnresolvedEvidence
    And its reason is ambiguous_owner and its candidate_owners holds both declaration_ids
    And for a name not in local_names and in three sibling_owners entries with scope.workspace_complete true, the result is UnresolvedEvidence
    And its reason is ambiguous_owner and its candidate_owners holds exactly 3 declaration_ids
    And those 3 declaration_ids are the three owners' declaration_ids, each once
    And no owner is chosen, so the result carries no source naming a single owner
    And for a name found nowhere with scope.workspace_complete true, the result is UnknownType and not UnresolvedEvidence
    And for a name found nowhere with scope.workspace_complete false, the result is UnresolvedEvidence with reason partial_workspace and not UnknownType

  # hd: python/honest-design/honest-design.hd::check_type_references
  Scenario: check_type_references resolves each reference against only its own declaration's scope and sorts results into three lists
    Given these scopes, where d-001 and d-002 both name their module app and carry different declaration IDs
      | declaration_id | module | workspace_complete | local_names | builtin_names | foreign_declared_names | sibling_owners    |
      | d-001          | app    | true               | [Invoice]   | [str]         | []                     | []                |
      | d-002          | app    | false              | [Ledger]    | [str]         | []                     | []                |
      | d-003          | app    | true               | []          | [str]         | []                     | [d-001: [Invoice]]|
    And these references
      | name    | referrer | referrer_id | site            |
      | Invoice | app      | d-001       | fn pay, return  |
      | Invoice | app      | d-002       | fn pay, return  |
      | Invoice | app      | d-003       | fn pay, return  |
      | Ghost   | app      | d-001       | fn pay, param   |
      | NOTHING | app      | d-001       | fn pay, param   |
      | Optional| app      | d-001       | fn pay, param   |
      | Money   | app      | d-099       | fn pay, param   |
    When check_type_references is called with the references and the scopes
    Then the resolved list holds exactly these entries
      | name    | referrer_id | sources   |
      | Invoice | d-001       | not asserted |
      | Invoice | d-003       | [d-001]   |
      | NOTHING | d-001       | [absence] |
    And the unresolved list holds exactly these entries
      | name    | referrer_id | candidate_owners | reason                |
      | Invoice | d-002       | none             | partial_workspace     |
      | Money   | d-099       | none             | no_scope_for_referrer |
    And the unknown list holds exactly these entries
      | name     | referrer_id | site           |
      | Ghost    | d-001       | fn pay, param  |
      | Optional | d-001       | fn pay, param  |
    And the Money reference to d-099 does not stop the other six references from being resolved
    And Invoice resolves for d-001 and d-003 and stays unresolved for d-002, although all three declarations name their module app
    And the completeness of d-002 does not change the result for d-001 or d-003
    And for a reference whose referrer_id has no scope in scopes, the result holds one UnresolvedEvidence
    And its reason is no_scope_for_referrer and its candidate_owners is empty
    And its referrer equals the reference's referrer exactly
    And its site equals the reference's site exactly
    And its name equals the reference's name exactly
    And the result's unknown list is empty for that reference
    And a second reference in the same call whose referrer_id has a scope is still resolved

  # hd: python/honest-design/honest-design.hd::collect_type_references
  Scenario: collect_type_references returns one reference per name in every signature and type field of one module
    Given the declaration_id d-001
    And a parsed Module named app with this type
      | type_name | field  | field_type     |
      | Invoice   | amount | Money          |
      | Invoice   | tags   | list<Optional> |
    And the same Module has this function
      | fn_name | param | param_type | return_type |
      | load    | id    | str        | Invoice     |
      | load    | hint  | NOTHING    | Invoice     |
    When collect_type_references is called with d-001 and the Module
    Then the returned references are exactly these
      | name     | referrer | referrer_id | site names                |
      | str      | app      | d-001       | load, param id            |
      | NOTHING  | app      | d-001       | load, param hint          |
      | Invoice  | app      | d-001       | load, return              |
      | Money    | app      | d-001       | Invoice, field amount     |
      | list     | app      | d-001       | Invoice, field tags       |
      | Optional | app      | d-001       | Invoice, field tags       |
    And Invoice is returned although the Module declares it, because resolve_name decides what is local
    And each name that extract_type_names yields for a signature or field produces its own reference
    When collect_type_references is called with d-002 and the same Module
    Then every returned reference has referrer app and referrer_id d-002
    And the module name app does not decide the referrer_id
    And for a module that declares an alias named Cards targeting map<str, list<Card>>, the result holds one TypeReference for each name that extract_type_names yields for that target
    And those names include str and Card
    And every one of those references has the site "Cards, alias"
    And every one of those references has the module's declaration_id as referrer_id and the module's name as referrer
    And the name Card appears in the result with the site "Cards, alias" although the module declares Card itself
    And the alias contributes no reference with a site other than "Cards, alias"

  Scenario: _required_side_names requires names on HTTP and database sides
    Given bare, empty, and named world sides
    When _required_side_names checks the side effects
    Then every HTTP or database side with no resource name is reported

  Scenario: _raises_outside_boundary refuses non-boundary raises clauses
    Given input and output boundaries and interior functions with raises clauses
    When _raises_outside_boundary checks the roles
    Then only clauses outside input and output boundaries are reported
