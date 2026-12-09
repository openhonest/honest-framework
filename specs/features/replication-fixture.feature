Feature: replication-fixture — generated

  Derived from python/honest-persist/conformance/replication-fixture.hd, with honest-persist section 11.1 as the cited spec. Static draft: no scenario has been run.

  # Unproven assumptions. A scenario marked "Needs controlled proof" names the ones it rests on. Scenarios of the pure judges rest on none.
  # A1: tursodb --sync-server stays one process, the one that was started. It forks no child that listens or outlives it.
  # A2: that process holds its own listening socket, and the operating system reports its process id for the port. How listeners are read on each target machine is unchecked; lsof is only a candidate on macOS.
  # A3: tursodb binds only the 127.0.0.1 address it is given, and the driver accepts an empty token there.
  # A4: no second process can bind the same port, on any local address, without appearing in that listener reading.
  # A5: stopping the held child after an interrupt is enough to leave no server.
  # Stated limit: ownership is observed at two moments. A change of listener between them is not detected.
  # Stated limit: SIGKILL of the fixture process can leave a server and its directory.
  # Stated limit: no rule blocks network traffic from the native driver at the operating system level.

  # hd: python/honest-persist/conformance/replication-fixture.hd::preflight
  # spec: honest-persist 11.1
  # Needs controlled proof: A1, A2, A3
  Scenario: preflight answers NOTHING after owning, using and removing a primary
    Given server_program: str | NOTHING naming a working server program, and search_path: str | NOTHING, with the driver importable
    When preflight is called
    Then the answer is NOTHING
    And no process it started is running and no directory it made exists

  # hd: python/honest-persist/conformance/replication-fixture.hd::preflight
  # spec: honest-persist 11.1
  Scenario: preflight names each fixture fault
    Given server_program: str | NOTHING and search_path: str | NOTHING, once for each of: no driver, no server program, a refused server program, data not made, server not started, unreadable listeners, a server never ready, an endpoint never owned, a failed round trip, a failed stop and a failed removal
    When preflight is called for each
    Then the codes are no_driver, no_server_program, server_program_refused, data_not_made, server_not_started, listeners_unreadable, server_not_ready, endpoint_not_owned, round_trip_failed, stop_failed and removal_failed in that order
    And each answer is a FixtureFault whose advice holds no exception text

  # hd: python/honest-persist/conformance/replication-fixture.hd::serve_preflight
  # spec: honest-persist 11.1
  Scenario: serve_preflight calls nothing from the module under test
    Given server_program: str | NOTHING and search_path: str | NOTHING, with every honest_persist function replaced by one that raises
    When serve_preflight is called
    Then the answer is the same as with honest_persist intact

  # hd: python/honest-persist/conformance/replication-fixture.hd::serve_preflight
  # spec: honest-persist 11.1
  Scenario: serve_preflight reads no credential and uses no other primary
    Given server_program: str | NOTHING, once naming a working local server program and once NOTHING, and search_path: str | NOTHING holding programs named turso and tursodb that record each call, with TURSO_KEY set to a dummy value
    When serve_preflight is called for each
    Then the turso program is never called and no file named .env is opened
    And every address given to the driver is http://127.0.0.1:<port> with an empty token
    And with NOTHING the answer is no_server_program, neither program is called and the driver is given no address

  # hd: python/honest-persist/conformance/replication-fixture.hd::open_primary
  # spec: honest-persist 11.1
  # Needs controlled proof: A1, A2
  Scenario: open_primary answers one owned address
    Given law: str and directory: str that does not exist and server_program: str | NOTHING and search_path: str | NOTHING
    When open_primary is called
    Then the answer is a Primary of that law whose address is http://127.0.0.1:<port>
    And the process it started is the one listener on that port

  # hd: python/honest-persist/conformance/replication-fixture.hd::open_primary
  # spec: honest-persist 11.1
  # Needs controlled proof: A1
  Scenario: open_primary leaves nothing behind a fault
    Given law: str and directory: str and server_program: str | NOTHING and search_path: str | NOTHING, for each way an open can fail after the directory is made
    When open_primary is called for each
    Then the answer is a FixtureFault
    And no process it started is running and directory does not exist

  # hd: python/honest-persist/conformance/replication-fixture.hd::close_primary
  # spec: honest-persist 11.1
  # Needs controlled proof: A1, A2
  Scenario: close_primary answers true only for an owned endpoint that is removed
    Given primary: Primary that is owned and removable, then one whose process has exited, then one whose port has a second listener, then one whose directory cannot be removed
    When close_primary is called for each
    Then the answers are true, false, false and false

  # hd: python/honest-persist/conformance/replication-fixture.hd::serve_open
  # spec: honest-persist 11.1
  # Needs controlled proof: A1, A2, A4
  Scenario: serve_open redraws after a lost port
    Given law: str and directory: str and server_program: str | NOTHING and search_path: str | NOTHING, where another process listens on the first drawn port and none on the second
    When serve_open is called
    Then the first server is stopped before a second port is drawn
    And no Primary and no address names the first port

  # hd: python/honest-persist/conformance/replication-fixture.hd::serve_open
  # spec: honest-persist 11.1
  Scenario: serve_open stops after 5 attempts
    Given law: str and directory: str and server_program: str | NOTHING and search_path: str | NOTHING, where every drawn port is lost
    When serve_open is called
    Then start_server runs 5 times and each started server is stopped
    And the answer is endpoint_not_owned and directory does not exist

  # hd: python/honest-persist/conformance/replication-fixture.hd::serve_close
  # spec: honest-persist 11.1
  Scenario: serve_close stops and removes even when ownership is lost
    Given primary: Primary whose observation is lost, then unreadable
    When serve_close is called for each
    Then observe_server runs before stop_server
    And stop_server and remove_data both run and the answer is false

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_laws
  # spec: honest-persist 11.1
  Scenario: run_laws answers 0, 1 or 2
    Given probes: list<Probe> and suite_dir: str and search_path: str | NOTHING and HONEST_SYNC_SERVER naming the server program, with every law passing, then one law failing, then a fixture fault, then a fixture fault together with a failing law
    When run_laws is called for each
    Then the statuses are 0, 1, 2 and 2

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_fixtured
  # spec: honest-persist 11.1
  Scenario: run_fixtured runs zero laws after a preflight fault
    Given probes: list<Probe> and suite_dir: str holding replicating and other laws and server_program: str | NOTHING that is NOTHING and search_path: str | NOTHING
    When run_fixtured is called
    Then announce_law and run_law are never called
    And the status is 2, a PREFLIGHT FAIL line is printed and no law is counted as passed or skipped

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_fixtured
  # spec: honest-persist 11.1
  # Needs controlled proof: A1, A2
  Scenario: run_fixtured gives each replicating law its own primary
    Given probes: list<Probe> and suite_dir: str of two replicating laws and one other law and server_program: str | NOTHING and search_path: str | NOTHING
    When run_fixtured is called
    Then two primaries are opened with different directories, each closed after its own law
    And the other law receives the address NOTHING
    And a row written by the first law is absent from the second law's primary

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_fixtured
  # spec: honest-persist 11.1
  Scenario: run_fixtured discards the result of a law whose fixture failed
    Given probes: list<Probe> and suite_dir: str of two replicating laws and server_program: str | NOTHING and search_path: str | NOTHING, where the first law fails and its endpoint is lost at close
    When run_fixtured is called
    Then the first law's failure is not reported as a law failure and a FIXTURE FAULT line is printed
    And the second law still runs and the status is 2

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_fixtured
  # spec: honest-persist 11.1
  # Needs controlled proof: A1, A5
  Scenario: run_fixtured leaves no server on an exception or interrupt
    Given probes: list<Probe> and suite_dir: str and server_program: str | NOTHING and search_path: str | NOTHING, with an exception and then an interrupt raised while a primary is held
    When run_fixtured is called for each
    Then every started server is stopped

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_fixtured
  # spec: honest-persist 11.1
  Scenario: run_fixtured has no credential lookup and no cloud fallback
    Given probes: list<Probe> and suite_dir: str and server_program: str | NOTHING that is NOTHING and search_path: str | NOTHING holding programs named turso and tursodb that record each call, with TURSO_KEY and a LIBSQL_ variable set to dummy values
    When run_fixtured is called
    Then neither program is called and no file named .env is opened
    And no law runs and the status is 2

  # hd: python/honest-persist/conformance/replication-fixture.hd::verify_server
  # spec: honest-persist 11.1
  Scenario: verify_server answers no_server_program when nothing is configured
    Given server_program: str | NOTHING that is NOTHING, and environment: dict<str, str> whose PATH and account home each hold a program named tursodb
    When verify_server is called for each
    Then the answer is no_server_program and no program is run

  # hd: python/honest-persist/conformance/replication-fixture.hd::verify_server
  # spec: honest-persist 11.1
  Scenario: verify_server refuses a configured value that is not an executable file
    Given server_program: str | NOTHING that is empty, relative, absent, a directory, then a file without execute permission, and environment: dict<str, str>
    When verify_server is called for each
    Then each answer is server_program_refused and no program is run

  # hd: python/honest-persist/conformance/replication-fixture.hd::verify_server
  # spec: honest-persist 11.1
  Scenario: verify_server refuses a program without --sync-server
    Given listener_capability answering verified, server_program: str | NOTHING naming a stand-in executable whose help does not name --sync-server, then exits nonzero, then passes the bound, and environment: dict<str, str>
    When verify_server is called for each
    Then each answer is server_program_refused

  # hd: python/honest-persist/conformance/replication-fixture.hd::verify_server
  # spec: honest-persist 11.1
  Scenario: verify_server answers the configured program and runs only its help
    Given listener_capability answering verified, server_program: str | NOTHING naming a stand-in executable whose help names --sync-server, and environment: dict<str, str>
    When verify_server is called for each
    Then the answer is that path, the one program run is that path with --help, and it receives environment and nothing else

  # hd: python/honest-persist/conformance/replication-fixture.hd::verify_server
  # spec: honest-persist 11.1
  Scenario: verify_server runs nothing while the listener capability is unverified
    Given server_program: str | NOTHING naming an executable file, and environment: dict<str, str>
    When verify_server is called
    Then the answer is listener_unverified and no process is started

  # hd: python/honest-persist/conformance/replication-fixture.hd::listener_capability
  # spec: honest-persist 11.1
  Scenario: listener_capability answers unverified
    Given no argument
    When listener_capability is called
    Then the answer is unverified

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_job_laws
  # spec: honest-persist 11.1
  Scenario: run_job_laws hands on only a decoded object
    Given HONEST_REPLICATION_PRIMARIES that is absent, not JSON, nested past the decoder's depth, a list, then an object
    When run_job_laws is called for each
    Then run_job receives NOTHING for the first four and the object for the last

  # hd: python/honest-persist/conformance/replication-fixture.hd::find_driver
  # spec: honest-persist 11.1
  Scenario: find_driver reports an absent driver
    Given environment: dict<str, str>, with an interpreter where the replication driver does not import, then one where it does
    When find_driver is called for each
    Then the answers are no_driver and NOTHING
    And the calling process has not imported the driver

  # hd: python/honest-persist/conformance/replication-fixture.hd::draw_port
  # spec: honest-persist 11.1
  Scenario: draw_port answers a loopback port
    Given no argument
    When draw_port is called
    Then the answer is a port number from 1 to 65535 that was free on 127.0.0.1 when asked

  # hd: python/honest-persist/conformance/replication-fixture.hd::observe_server
  # spec: honest-persist 11.1
  # Needs controlled proof: A2, A4
  Scenario: observe_server reports a second listener
    Given server: handle and port: int where the child and one other process both listen on the port, the other on a different local address
    When observe_server is called
    Then listeners holds both process ids and pid is the child's

  # hd: python/honest-persist/conformance/replication-fixture.hd::read_clock
  # spec: honest-persist 11.1
  Scenario: read_clock is monotonic
    Given two calls in order
    When read_clock is called twice
    Then the second value is not less than the first

  # hd: python/honest-persist/conformance/replication-fixture.hd::make_scratch
  # spec: honest-persist 11.1
  Scenario: make_scratch makes a private directory
    Given no argument
    When make_scratch is called
    Then the answer names a new temporary directory that only its owner can enter

  # hd: python/honest-persist/conformance/replication-fixture.hd::make_data
  # spec: honest-persist 11.1
  Scenario: make_data makes a private directory and refuses an existing one
    Given directory: str that is absent, then one that exists
    When make_data is called for each
    Then the first answers true with mode 0700 and the second answers false and leaves the directory unchanged

  # hd: python/honest-persist/conformance/replication-fixture.hd::remove_data
  # spec: honest-persist 11.1
  Scenario: remove_data removes only that directory
    Given directory: str holding a symbolic link to a directory outside it
    When remove_data is called
    Then the answer is true, directory is gone and the link's target and its files are unchanged

  # hd: python/honest-persist/conformance/replication-fixture.hd::start_server
  # spec: honest-persist 11.1
  # Needs controlled proof: A1, A3
  Scenario: start_server binds loopback only and gives the child only its environment
    Given program: str and port: int and directory: str and environment: dict<str, str>, with TURSO_KEY, LIBSQL_URL and HOME set in the caller
    When start_server is called
    Then the child's arguments are --sync-server 127.0.0.1:<port> <directory>/primary.db
    And the child's environment is exactly environment
    And it listens on no other address and is not reaped before stop_server

  # hd: python/honest-persist/conformance/replication-fixture.hd::stop_server
  # spec: honest-persist 11.1
  # Needs controlled proof: A1
  Scenario: stop_server signals only the child it holds
    Given server: handle of a child that ignores termination, beside another process with the same program name
    When stop_server is called
    Then it terminates, waits 2 seconds, kills and waits 2 seconds
    And the other process receives no signal

  # hd: python/honest-persist/conformance/replication-fixture.hd::round_trip
  # spec: honest-persist 11.1
  # Needs controlled proof: A3
  Scenario: round_trip carries a row between two replicas
    Given address: str of an owned primary and directory: str and environment: dict<str, str>
    When round_trip is called
    Then a row pushed by one replica is pulled and read by the other and the answer is NOTHING
    And the driver ran in a process whose environment is exactly environment

  # hd: python/honest-persist/conformance/replication-fixture.hd::round_trip
  # spec: honest-persist 11.1
  Scenario: round_trip faults on a dead address
    Given address: str on loopback with no listener and directory: str and environment: dict<str, str>
    When round_trip is called
    Then the answer is round_trip_failed

  # hd: python/honest-persist/conformance/replication-fixture.hd::scrub_environment
  # spec: honest-persist 11.1
  Scenario: scrub_environment removes vendor variables and moves the home
    Given home: str, in an environment with TURSO_KEY, TURSO_DATABASE_URL, LIBSQL_URL, PATH and the user's HOME
    When scrub_environment is called
    Then no variable starting TURSO_ or LIBSQL_ remains and PATH is unchanged
    And HOME and XDG_CONFIG_HOME are home

  # hd: python/honest-persist/conformance/replication-fixture.hd::announce_law
  # spec: honest-persist 11.1
  Scenario: announce_law answers true only when the name was written
    Given path: str | NOTHING and name: str, with a writable path, then NOTHING, then a path that cannot be written
    When announce_law is called for each
    Then the answers are true, true and false
    And the writable path then holds exactly name

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_law
  # spec: honest-persist 11.1
  Scenario: run_law turns an exception into a named failure
    Given law: Law that raises and address: str | NOTHING
    When run_law is called
    Then the LawResult has that law's name and one failure naming the exception type

  # hd: python/honest-persist/conformance/replication-fixture.hd::print_results
  # spec: honest-persist 11.1
  Scenario: print_results names the law on every failure line
    Given results: list<LawResult> with two failures of one law and one of another and faults: list<FixtureFault> with one fault
    When print_results is called
    Then the fault line is first, then three lines LAW FAIL: <name>: <message>, then the counts

  # hd: python/honest-persist/conformance/replication-fixture.hd::begin_open
  Scenario: begin_open starts at make_data
    Given directory: str
    When begin_open is called
    Then step is make_data, attempts is 0 and fault is NOTHING

  # hd: python/honest-persist/conformance/replication-fixture.hd::advance_open
  Scenario: advance_open walks the successful steps
    Given opening: Opening at make_data, draw_port, start_server and observe, with state: EndpointState | NOTHING owned at observe and succeeded: bool true and now: float
    When advance_open is called in turn
    Then the steps follow make_data, draw_port, start_server, observe and then NOTHING with fault NOTHING

  # hd: python/honest-persist/conformance/replication-fixture.hd::advance_open
  Scenario: advance_open observes again while waiting inside the deadline
    Given opening: Opening at observe and state waiting and succeeded: bool and now: float before deadline
    When advance_open is called
    Then step stays observe and fault is NOTHING

  # hd: python/honest-persist/conformance/replication-fixture.hd::advance_open
  Scenario: advance_open stops and redraws a lost endpoint
    Given opening: Opening at observe with attempts below 5, state lost, succeeded: bool and now: float
    When advance_open is called
    Then the next steps are stop_server and then draw_port

  # hd: python/honest-persist/conformance/replication-fixture.hd::advance_open
  Scenario: advance_open cleans up before every failed ending
    Given opening: Opening for an unreadable observation, a fifth lost attempt, a wait past the deadline, a failed make_data and a failed start_server, with state: EndpointState | NOTHING and succeeded: bool and now: float
    When advance_open is called until step is NOTHING
    Then each ends with a fault after stopping any started server and removing any made directory
    And unreadable ends listeners_unreadable and the fifth lost attempt ends endpoint_not_owned

  # hd: python/honest-persist/conformance/replication-fixture.hd::judge_endpoint
  Scenario: judge_endpoint classifies each observation
    Given observed: Observed with listeners [pid] while running, none while running, not running, one foreign listener while running, pid and one foreign listener, and listeners NOTHING
    When judge_endpoint is called for each
    Then the states are owned, waiting, lost, lost, lost and unreadable

  # hd: python/honest-persist/conformance/replication-fixture.hd::primary_of
  Scenario: primary_of answers the primary or the fault
    Given law: str and opening: Opening finished without a fault, then with one
    When primary_of is called for each
    Then the first is a Primary of that law and the second is the opening's fault

  # hd: python/honest-persist/conformance/replication-fixture.hd::judge_preflight
  # spec: honest-persist 11.1
  Scenario: judge_preflight takes the first applicable fault
    Given open_fault: FixtureFault | NOTHING and trip_fault: FixtureFault | NOTHING and stopped: bool and removed: bool, as all bad, then a trip fault with a failed stop, then a failed stop and removal, then only removal failed, then none
    When judge_preflight is called for each
    Then the answers are the open fault, the trip fault, stop_failed, removal_failed and NOTHING

  # hd: python/honest-persist/conformance/replication-fixture.hd::judge_close
  # spec: honest-persist 11.1
  Scenario: judge_close answers NOTHING only when owned, stopped and removed
    Given state: EndpointState and stopped: bool and removed: bool, for every combination
    When judge_close is called for each
    Then only owned with true and true answers NOTHING
    And unreadable gives listeners_unreadable, lost and waiting give endpoint_lost, then a failed stop gives stop_failed and a failed removal gives removal_failed

  # hd: python/honest-persist/conformance/replication-fixture.hd::suite_status
  Scenario: suite_status ranks a fault above a failure
    Given results: list<LawResult> and faults: list<FixtureFault>, as no failure and no fault, a failure only, a fault only, and both
    When suite_status is called for each
    Then the statuses are 0, 1, 2 and 2

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_laws
  # spec: honest-persist 11.1
  Scenario: run_laws refuses to run inside a mutation job
    Given probes: list<Probe> and suite_dir: str and search_path: str | NOTHING with HONEST_MUTATION set to 1 and HONEST_SYNC_SERVER set
    When run_laws is called
    Then the status is 2, no server is started and no law runs

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_job_laws
  # spec: honest-persist 11.1
  Scenario: run_job_laws removes the address variables before any law
    Given probes: list<Probe> and suite_dir: str with a law that reads the environment, and both job variables set
    When run_job_laws is called
    Then the law finds neither HONEST_REPLICATION_PRIMARIES nor HONEST_LAW_FILE

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_job
  # spec: honest-persist 11.1
  Scenario: run_job hands each law only its own address
    Given probes: list<Probe> of two replicating laws and one other and suite_dir: str listing the two and addresses: str | NOTHING naming both and law_file: str | NOTHING
    When run_job is called
    Then each replicating law receives its own address and the other receives NOTHING
    And no server is started and no primary is opened
    And law_file held each law's name while that law ran

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_job
  # spec: honest-persist 11.1
  Scenario: run_job answers 2 for a refused intake or a failed announcement
    Given probes: list<Probe> and suite_dir: str and addresses: str | NOTHING and law_file: str | NOTHING, once with a missing address and once with a law_file that cannot be written
    When run_job is called for each
    Then each status is 2 and the law that was not accepted or announced never runs

  # hd: python/honest-persist/conformance/replication-fixture.hd::clean_environment
  # spec: honest-persist 11.1
  Scenario: clean_environment copies no ambient value
    Given search_path: str | NOTHING present, then NOTHING, and home: str, with TURSO_KEY and LIBSQL_URL set in the caller
    When clean_environment is called for each
    Then the keys are PATH, HOME, XDG_CONFIG_HOME, TMPDIR and LANG, and without a search path PATH is absent
    And HOME, XDG_CONFIG_HOME and TMPDIR are home and LANG is C

  # hd: python/honest-persist/conformance/replication-fixture.hd::admit_intake
  # spec: honest-persist 11.1
  Scenario: admit_intake accepts exactly one loopback address for each replicating law
    Given laws: list<Law> and addresses: dict<str, str> | NOTHING and law_file: str | NOTHING, once valid, then each of: no law_file, no addresses, a missing law, an extra law, a repeated address, another host, a libsql scheme, a path suffix, port 0, and a repeated law name
    When admit_intake is called for each
    Then the first is an Intake and every other is intake_refused

  # hd: python/honest-persist/conformance/replication-fixture.hd::read_law_names
  # spec: honest-persist 11.1
  Scenario: read_law_names reads the listed names
    Given suite_dir: str with two names, then no file, then unreadable, not a list, a repeated name and a value that is not an identifier
    When read_law_names is called for each
    Then the first answers both in order, the second is empty and the rest are law_list_unreadable

  # hd: python/honest-persist/conformance/replication-fixture.hd::build_laws
  # spec: honest-persist 11.1
  Scenario: build_laws marks exactly the listed probes as replicating
    Given probes: list<Probe> of three and listed: list<str> | FixtureFault naming one
    When build_laws is called
    Then three laws come back in order and only the named one replicates

  # hd: python/honest-persist/conformance/replication-fixture.hd::build_laws
  # spec: honest-persist 11.1
  Scenario: build_laws refuses a list that does not fit the suite
    Given probes: list<Probe> and listed: list<str> | FixtureFault, as no probes, a repeated name, a name that is not an identifier, a listed name with no probe, and a fault handed in
    When build_laws is called for each
    Then the first four are law_list_mismatch and the fault is answered unchanged

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_law
  # spec: honest-persist 11.1
  Scenario: run_law hands the address only to a replicating law
    Given law: Law that replicates and one that does not, whose callables record their arguments, and address: str | NOTHING
    When run_law is called for each
    Then the first receives the address and the second receives no argument

  # hd: python/honest-persist/conformance/replication-fixture.hd::trap_signals
  # spec: honest-persist 11.1
  Scenario: trap_signals raises only while a law runs
    Given SIGINT delivered while a law runs, then while a server is starting
    When trap_signals has installed its handler
    Then the first raises out of the law and the second is only recorded

  # hd: python/honest-persist/conformance/replication-fixture.hd::read_interrupt
  # spec: honest-persist 11.1
  Scenario: read_interrupt reports a recorded signal
    Given trap: handle before and after SIGTERM
    When read_interrupt is called
    Then the answers are false and true

  # hd: python/honest-persist/conformance/replication-fixture.hd::restore_signals
  # spec: honest-persist 11.1
  Scenario: restore_signals puts the earlier handlers back
    Given trap: handle
    When restore_signals is called
    Then SIGINT and SIGTERM have their earlier handlers

  # hd: python/honest-persist/conformance/replication-fixture.hd::run_fixtured
  # spec: honest-persist 11.1
  # Needs controlled proof: A1, A5
  Scenario: run_fixtured stops its servers when interrupted
    Given probes: list<Probe> and suite_dir: str and search_path: str | NOTHING, with SIGTERM sent during a replicating law that never returns
    When run_fixtured is called
    Then the status is 2, no later law runs and every started server is stopped
