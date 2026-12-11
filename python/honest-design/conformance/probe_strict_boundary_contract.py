from honest_design import read_hd, validate


def probe_strict_boundary_contract():
    source = '''
module example
  inputs = { "HTTP", "database:", "HTTP:given", "database:reports", "clock" }
  outputs = { "stdout" }
  boundary_in fn receive : () -> int invokes run side_effect reads "HTTP" note "receives input"
  orchestrator fn run : () -> int note "works"
  fn compute : () -> int note "computes"
  reader fn load : () -> int side_effect reads "database:" note "reads data"
  reader fn allowed : () -> int side_effect reads "HTTP:given" side_effect reads "database:reports" side_effect reads "clock" note "reads"
  boundary_out fn emit : () -> int side_effect writes "stdout" note "outputs"
'''
    module = read_hd(source)["ok"]["modules"][0]
    faults = validate(module)
    expected_sides = {("receive", "HTTP", "HTTP"), ("load", "database:", "database")}
    sides = set()
    for fault in faults:
        detail = fault["detail"]
        if fault["code"] == "side_name_required":
            sides.add((detail.get("function"), detail.get("target"), detail.get("kind")))
            if fault["category"] != "client" or f"{detail.get('kind')}:given" not in fault["message"]:
                return [f"invalid side-name diagnostic: {fault!r}"]
    if sides != expected_sides:
        return [f"unexpected named-side verdicts: {sides!r}"]
    return []
