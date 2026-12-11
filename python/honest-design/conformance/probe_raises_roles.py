from honest_design import read_hd, validate


def probe_raises_roles():
    source = '''
module example
  inputs = { "clock" }
  outputs = { "stdout" }
  boundary_in fn receive : () -> int invokes run raises input_failed side_effect reads "clock" note "receives input"
  orchestrator fn run : () -> int raises bad_work note "works"
  fn compute : () -> int raises bad_value note "computes"
  reader fn load : () -> int raises bad_data side_effect reads "clock" note "reads data"
  fn plain : () -> int note "has no raises"
  boundary_out fn emit : () -> int raises write_failed side_effect writes "stdout" note "outputs"
'''
    module = read_hd(source)["ok"]["modules"][0]
    expected = {("run", "orchestrator"), ("compute", "fn"), ("load", "reader")}
    observed = set()
    for fault in validate(module):
        if fault["code"] == "raises_outside_boundary":
            detail = fault["detail"]
            observed.add((detail.get("function"), detail.get("role")))
            if fault["category"] != "client" or "outside an input or output boundary" not in fault["message"]:
                return [f"invalid raises diagnostic: {fault!r}"]
    return [] if observed == expected else [f"unexpected raises verdicts: {observed!r}"]
