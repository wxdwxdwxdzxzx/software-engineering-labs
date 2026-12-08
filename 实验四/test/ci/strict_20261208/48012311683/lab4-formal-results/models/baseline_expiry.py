current_flag: int = __VERIFIER_nondet_int()
state_code: int = __VERIFIER_nondet_int()
current_id: int = __VERIFIER_nondet_int()
only_id: int = __VERIFIER_nondet_int()
created_at: int = __VERIFIER_nondet_int()
now: int = __VERIFIER_nondet_int()
__ESBMC_assume(0 <= current_flag and current_flag <= 1)
__ESBMC_assume(0 <= state_code and state_code <= 5)
__ESBMC_assume(1 <= current_id and current_id <= 1000000)
__ESBMC_assume(0 <= only_id and only_id <= 1000000)
__ESBMC_assume(0 <= created_at and created_at <= 4102358400000)
__ESBMC_assume(0 <= now and now <= 4102444800000)
has_current: bool = current_flag == 1
deadline: int = created_at + 86400000

expired: bool = False
if has_current and state_code == 0 and (deadline <= now):
    if only_id != 0 and current_id != only_id:
        expired = False
    else:
        expired = True
eligible: bool = has_current and state_code == 0 and (only_id == 0 or only_id == current_id)
if not eligible:
    assert not expired
elif now < deadline:
    assert not expired
else:
    assert expired
