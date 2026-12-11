from honest_design import read_hd, validate


def probe_column_direction():
    source = '''
module example
  inputs = { "clock" }
  outputs = { "stdout" }
  dispatch choices = { "back" -> run, "read" -> pull, "allowed" -> calculate }
  chain ordered = calculate -> emit
  reader fn pull : () -> int side_effect reads "clock" note "reads the clock"
  orchestrator fn run : () -> int invokes ordered note "owns the chain"
  fn calculate : () -> int note "computes a number"
  fn bad_compute : () -> int invokes choices, emit, dangling note "crosses columns"
  boundary_out fn emit : () -> int invokes calculate side_effect writes "stdout" note "writes a number"
  boundary_out fn bad_emit : () -> int invokes ordered, choices, emit, receive side_effect writes "stdout" note "re-enters the pipeline"
  boundary_in fn receive : () -> int invokes run side_effect reads "clock" note "hands off the input"
  fn bad_receive : () -> int invokes receive note "invokes the door"
'''
    module = read_hd(source)["ok"]["modules"][0]
    wanted = {
        ("bad_compute", "fn", "run", "orchestrator"),
        ("bad_compute", "fn", "pull", "reader"),
        ("bad_compute", "fn", "emit", "boundary_out"),
        ("bad_emit", "boundary_out", "ordered", "chain"),
        ("bad_emit", "boundary_out", "run", "orchestrator"),
        ("bad_emit", "boundary_out", "pull", "reader"),
        ("bad_emit", "boundary_out", "receive", "boundary_in"),
        ("bad_receive", "fn", "receive", "boundary_in"),
    }
    faults = [f for f in validate(module) if f["code"] == "column_direction"]
    observed = {
        (detail["caller"], detail["caller_role"], detail["target"], detail["target_role"])
        for detail in (f["detail"] for f in faults)
    }
    if observed != wanted or len(faults) != len(wanted):
        return [f"one-way invocation faults were {sorted(observed)!r}, expected {sorted(wanted)!r}"]
    for fault in faults:
        detail = fault["detail"]
        if fault["category"] != "client" or not all(
            f"'{detail[key]}'" in fault["message"]
            for key in ("caller", "caller_role", "target", "target_role")
        ):
            return [f"column diagnostic must identify both endpoint roles and names: {fault!r}"]
    return []
